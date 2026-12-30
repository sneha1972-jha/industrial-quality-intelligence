"""Management of accounts by administrators."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit_actions import AuditAction
from app.core.errors import ApiError
from app.core.passwords import generate_temporary_password, hash_password
from app.core.permissions import Role
from app.db.models import User, UserRole
from app.services.accounts import end_sessions
from app.services.audit import Actor, record

TEMPORARY_PASSWORD_LIFETIME = timedelta(hours=72)

# Any fixed number. It makes changes to accounts wait for each other.
ACCOUNT_CHANGES_LOCK = 8_001


def list_users(session: Session, limit: int, offset: int) -> tuple[list[User], int]:
    total = session.scalar(select(func.count()).select_from(User)) or 0
    users = session.scalars(select(User).order_by(User.username).limit(limit).offset(offset))
    return list(users), total


def create_user(
    session: Session,
    actor: Actor,
    username: str,
    full_name: str,
    roles: frozenset[Role],
    password: str | None = None,
) -> tuple[User, str]:
    """Create an account. Without a password, it gets a temporary one."""
    secret = password or generate_temporary_password()
    user = User(
        username=username,
        full_name=full_name,
        password_hash=hash_password(secret),
        temporary_password_expires_at=(
            None if password else datetime.now(UTC) + TEMPORARY_PASSWORD_LIFETIME
        ),
        is_active=True,
        role_entries=[UserRole(role=role) for role in sorted(roles)],
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:
        session.rollback()
        raise ApiError(409, "username_taken", "This user name already exists") from error
    record(
        session, AuditAction.USER_CREATED, actor, user.id, username=username, roles=sorted(roles)
    )
    session.commit()
    return user, secret


def change_user(
    session: Session,
    actor: Actor,
    user_id: UUID,
    full_name: str | None,
    roles: frozenset[Role] | None,
    is_active: bool | None,
) -> User:
    """Change what is given. New roles or a deactivation end all sessions of the person."""
    user = _lock_for_change(session, user_id)
    changes: dict[str, object] = {}
    if full_name is not None and full_name != user.full_name:
        changes["full_name"] = {"from": user.full_name, "to": full_name}
        user.full_name = full_name
    ends_sessions = False
    if roles is not None and roles != user.roles:
        changes["roles"] = {"from": sorted(user.roles), "to": sorted(roles)}
        keep = [entry for entry in user.role_entries if entry.role in roles]
        user.role_entries = keep + [UserRole(role=role) for role in sorted(roles - user.roles)]
        ends_sessions = True
    if is_active is not None and is_active != user.is_active:
        changes["is_active"] = {"from": user.is_active, "to": is_active}
        user.is_active = is_active
        ends_sessions = True
    if not changes:
        return user

    session.flush()
    if ends_sessions and not _has_administrator(session):
        session.rollback()
        raise ApiError(409, "last_administrator", "At least one active administrator must remain")
    if ends_sessions:
        end_sessions(session, user.id)
    record(session, AuditAction.USER_CHANGED, actor, user.id, username=user.username, **changes)
    session.commit()
    return user


def reset_password(
    session: Session, actor: Actor, user_id: UUID, password: str | None = None
) -> tuple[User, str]:
    """Replace a lost password and log the person out everywhere."""
    secret = password or generate_temporary_password()
    new_hash = hash_password(secret)
    user = _lock_for_change(session, user_id)
    user.password_hash = new_hash
    user.temporary_password_expires_at = (
        None if password else datetime.now(UTC) + TEMPORARY_PASSWORD_LIFETIME
    )
    end_sessions(session, user.id)
    record(session, AuditAction.PASSWORD_RESET, actor, user.id, username=user.username)
    session.commit()
    return user, secret


def revoke_sessions(session: Session, actor: Actor, user_id: UUID) -> int:
    user = _lock_for_change(session, user_id)
    count = end_sessions(session, user.id)
    record(
        session,
        AuditAction.SESSIONS_REVOKED,
        actor,
        user.id,
        username=user.username,
        sessions=count,
    )
    session.commit()
    return count


def _lock_for_change(session: Session, user_id: UUID) -> User:
    session.execute(text("SELECT pg_advisory_xact_lock(:number)"), {"number": ACCOUNT_CHANGES_LOCK})
    user = session.get(User, user_id, with_for_update=True, populate_existing=True)
    if user is None:
        raise ApiError(404, "user_not_found", "The user does not exist")
    return user


def _has_administrator(session: Session) -> bool:
    query = (
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .where(User.is_active, UserRole.role == Role.ADMINISTRATOR)
        .limit(1)
    )
    return session.scalar(query) is not None
