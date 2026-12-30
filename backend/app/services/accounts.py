"""Login, sessions and passwords."""

import hashlib
import secrets
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.orm import Session

from app.core.audit_actions import AuditAction
from app.core.errors import ApiError
from app.core.passwords import (
    find_password_problem,
    hash_password,
    needs_new_hash,
    verify_password,
)
from app.core.permissions import Permission, Role, permissions_of
from app.db.models import User, UserSession
from app.services.audit import Actor, record
from app.services.login_limits import forget_failures, reserve_attempt

# The time of the last use is only saved this often, to avoid a write for every request.
USE_PRECISION = timedelta(minutes=1)


@dataclass(frozen=True)
class SessionLimits:
    idle: timedelta
    total: timedelta


@dataclass(frozen=True)
class Account:
    """The person behind a request, as proven by the session."""

    user_id: UUID
    session_id: UUID
    username: str
    full_name: str
    roles: frozenset[Role]
    must_change_password: bool
    ip_address: str | None

    @property
    def permissions(self) -> frozenset[Permission]:
        return permissions_of(self.roles)

    @property
    def actor(self) -> Actor:
        return Actor(self.user_id, self.username, self.ip_address)


def _hash_token(token: str) -> str:
    # A fast hash is enough here, because the token is long and random, unlike a password.
    return hashlib.sha256(token.encode()).hexdigest()


def _to_account(user: User, session_id: UUID, ip_address: str | None) -> Account:
    return Account(
        user_id=user.id,
        session_id=session_id,
        username=user.username,
        full_name=user.full_name,
        roles=user.roles,
        must_change_password=user.temporary_password_expires_at is not None,
        ip_address=ip_address,
    )


def open_session(
    session: Session, user: User, limits: SessionLimits, ip_address: str | None
) -> tuple[Account, str]:
    """Add a session and return its secret token. The caller commits."""
    now = datetime.now(UTC)
    token = secrets.token_urlsafe(32)
    entry = UserSession(
        user_id=user.id,
        token_sha256=_hash_token(token),
        created_at=now,
        last_used_at=now,
        expires_at=now + limits.total,
    )
    session.add(entry)
    session.flush()
    return _to_account(user, entry.id, ip_address), token


def end_sessions(session: Session, user_id: UUID) -> int:
    """Log a person out everywhere. The caller commits."""
    result = session.execute(delete(UserSession).where(UserSession.user_id == user_id))
    assert isinstance(result, CursorResult)
    return result.rowcount


def find_account(
    session: Session, token: str, limits: SessionLimits, ip_address: str | None
) -> Account | None:
    """Return the account of a valid session. Roles are read again for every request."""
    now = datetime.now(UTC)
    row = session.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(
            UserSession.token_sha256 == _hash_token(token),
            UserSession.expires_at > now,
            UserSession.last_used_at > now - limits.idle,
            User.is_active,
        )
    ).one_or_none()
    if row is None:
        return None
    entry, user = row
    account = _to_account(user, entry.id, ip_address)
    if now - entry.last_used_at > USE_PRECISION:
        entry.last_used_at = now
        session.commit()
    return account


def log_in(
    session: Session, username: str, password: str, limits: SessionLimits, ip_address: str | None
) -> tuple[Account, str]:
    username = username.strip().lower()
    attempts = reserve_attempt(session, username, ip_address)

    user = session.scalar(select(User).where(User.username == username))
    checked_hash = user.password_hash if user and user.is_active else None
    session.commit()  # gives the connection back during the slow calculation
    if not verify_password(checked_hash, password) or user is None:
        # An unknown name is not recorded, because it could be a password typed by mistake.
        failed = Actor(user.id, user.username, ip_address) if user else Actor(ip_address=ip_address)
        record(session, AuditAction.LOGIN_FAILED, failed)
        session.commit()
        raise ApiError(401, "invalid_credentials", "The user name or password is wrong")

    # The account may have been changed since the hash was read.
    user = _lock_user(session, user.id)
    if not user.is_active or user.password_hash != checked_hash:
        raise ApiError(401, "invalid_credentials", "The user name or password is wrong")
    now = datetime.now(UTC)
    if user.temporary_password_expires_at and user.temporary_password_expires_at <= now:
        raise ApiError(
            403,
            "temporary_password_expired",
            "The temporary password has expired. Ask an administrator for a new one",
        )
    if needs_new_hash(user.password_hash):
        user.password_hash = hash_password(password)
    forget_failures(session, username, attempts)
    session.execute(delete(UserSession).where(UserSession.expires_at <= now))
    account, token = open_session(session, user, limits, ip_address)
    record(session, AuditAction.LOGIN, account.actor)
    session.commit()
    return account, token


def _lock_user(session: Session, user_id: UUID) -> User:
    return session.get_one(User, user_id, with_for_update=True, populate_existing=True)


def log_out(session: Session, account: Account) -> None:
    session.execute(delete(UserSession).where(UserSession.id == account.session_id))
    record(session, AuditAction.LOGOUT, account.actor)
    session.commit()


def change_password(
    session: Session, account: Account, current: str, new: str, limits: SessionLimits
) -> tuple[Account, str]:
    """Replace the password, end every session of the person and open a new one."""
    # A stolen session must not allow endless guessing of the password.
    attempts = reserve_attempt(session, account.username, account.ip_address)
    user = session.get_one(User, account.user_id)
    checked_hash = user.password_hash
    session.commit()
    if not verify_password(checked_hash, current):
        raise ApiError(422, "wrong_password", "The current password is wrong")
    check_new_password(new, account.username)
    if verify_password(checked_hash, new):
        raise ApiError(422, "password_not_allowed", "The new password must be different")
    new_hash = hash_password(new)

    user = _lock_user(session, account.user_id)
    if not user.is_active or user.password_hash != checked_hash:
        raise ApiError(409, "account_changed", "The account has changed. Log in again")
    user.password_hash = new_hash
    user.temporary_password_expires_at = None
    forget_failures(session, account.username, attempts)
    end_sessions(session, user.id)
    changed, token = open_session(session, user, limits, account.ip_address)
    record(session, AuditAction.PASSWORD_CHANGED, account.actor, user.id)
    session.commit()
    return replace(changed, must_change_password=False), token


def check_new_password(password: str, username: str) -> None:
    problem = find_password_problem(password, username)
    if problem:
        raise ApiError(422, "password_not_allowed", problem)
