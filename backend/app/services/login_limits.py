"""Slows down people who guess passwords."""

import hashlib
import math
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import LoginAttempt

WINDOW = timedelta(minutes=15)
MAX_FAILURES_PER_ACCOUNT = 10
# Higher, because everybody in a company can share one address.
MAX_FAILURES_PER_ADDRESS = 50


def account_key(username: str) -> str:
    return _hash(f"account:{username}")


def address_key(ip_address: str | None) -> str:
    return _hash(f"address:{ip_address}")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def reserve_attempt(session: Session, username: str, ip_address: str | None) -> list[LoginAttempt]:
    """Count this attempt before the password is checked, or refuse it.

    Counting first means that many simultaneous guesses cannot slip through together.
    """
    now = datetime.now(UTC)
    limits = {
        account_key(username): MAX_FAILURES_PER_ACCOUNT,
        address_key(ip_address): MAX_FAILURES_PER_ADDRESS,
    }
    session.execute(delete(LoginAttempt).where(LoginAttempt.created_at <= now - WINDOW))
    # Refused attempts are not added. Otherwise, an attacker could lock an account forever.
    _check(session, limits, now, reserved=0)
    attempts = [LoginAttempt(key_sha256=key, created_at=now) for key in limits]
    session.add_all(attempts)
    session.commit()
    _check(session, limits, now, reserved=1)
    return attempts


def _check(session: Session, limits: dict[str, int], now: datetime, reserved: int) -> None:
    for key, limit in limits.items():
        count, oldest = session.execute(
            select(func.count(), func.min(LoginAttempt.created_at)).where(
                LoginAttempt.key_sha256 == key
            )
        ).one()
        if count >= limit + reserved:
            session.commit()
            wait = math.ceil((oldest + WINDOW - now).total_seconds())
            raise ApiError(
                429,
                "too_many_attempts",
                "Too many failed attempts. Wait up to 15 minutes, then try again",
                headers={"Retry-After": str(max(wait, 1))},
            )


def forget_failures(session: Session, username: str, attempts: Iterable[LoginAttempt]) -> None:
    """After the right password, the account starts at zero, but the address keeps its failures."""
    ids = [attempt.id for attempt in attempts]
    session.execute(
        delete(LoginAttempt).where(
            (LoginAttempt.key_sha256 == account_key(username)) | LoginAttempt.id.in_(ids)
        )
    )
