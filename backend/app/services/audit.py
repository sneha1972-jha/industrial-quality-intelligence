"""Records what people do. Events are only added, in the same transaction as the action."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit_actions import AuditAction
from app.db.models import AuditEvent

# Reading the same history again within this time is one visit and not a new event.
SAME_VISIT = timedelta(hours=1)


@dataclass(frozen=True)
class Actor:
    """Who does something, and from where. Without an account, it is the system."""

    user_id: UUID | None = None
    username: str | None = None
    ip_address: str | None = None


SYSTEM = Actor()


def record(
    session: Session,
    action: AuditAction,
    actor: Actor,
    subject_id: UUID | None = None,
    **details: Any,
) -> None:
    """Add an event. It becomes permanent when the caller commits. Never pass secrets."""
    session.add(
        AuditEvent(
            action=action,
            actor_id=actor.user_id,
            actor_username=actor.username,
            subject_id=subject_id,
            ip_address=actor.ip_address,
            details=details,
        )
    )


def record_visit(session: Session, action: AuditAction, actor: Actor, subject_id: UUID) -> None:
    """Record that somebody read something, but not every time a page refreshes itself."""
    recent = session.scalar(
        select(AuditEvent.id)
        .where(
            AuditEvent.subject_id == subject_id,
            AuditEvent.actor_id == actor.user_id,
            AuditEvent.action == action,
            AuditEvent.created_at > datetime.now(UTC) - SAME_VISIT,
        )
        .limit(1)
    )
    if recent is None:
        record(session, action, actor, subject_id)
        session.commit()


def list_events(
    session: Session,
    action: AuditAction | None,
    username: str | None,
    before: int | None,
    limit: int,
) -> tuple[list[AuditEvent], int | None]:
    """Return one page, newest first, and the value of `before` for the next page."""
    query = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit + 1)
    if action:
        query = query.where(AuditEvent.action == action)
    if username:
        query = query.where(AuditEvent.actor_username == username)
    if before:
        query = query.where(AuditEvent.id < before)
    events = list(session.scalars(query))
    has_more = len(events) > limit
    page = events[:limit]
    return page, page[-1].id if has_more else None
