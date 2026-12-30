"""Records who creates and exports reports. The browser draws and prints them."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit_actions import AuditAction
from app.core.errors import ApiError
from app.core.inspection_types import AnalysisStatus
from app.db.models import Analysis, AuditEvent, Inspection, Review
from app.services.audit import Actor, record


def create_reference(
    inspection: Inspection, analyses: list[Analysis], reviews: list[Review]
) -> str:
    """Changes with every new analysis and review, because both change the report."""
    latest = analyses[0] if analyses else None
    result = str(latest.id)[:8] if latest and latest.status is AnalysisStatus.SUCCEEDED else "NO-AI"
    return f"IQIP-{str(inspection.id)[:8]}-{result}-R{len(reviews)}".upper()


def record_report(session: Session, actor: Actor, inspection_id: UUID, reference: str) -> None:
    record(session, AuditAction.REPORT_GENERATED, actor, inspection_id, reference=reference)
    session.commit()


def record_export(session: Session, actor: Actor, inspection_id: UUID, reference: str) -> None:
    """Accept only a report that this person has really created before."""
    created = session.scalar(
        select(AuditEvent.id)
        .where(
            AuditEvent.subject_id == inspection_id,
            AuditEvent.actor_id == actor.user_id,
            AuditEvent.action == AuditAction.REPORT_GENERATED,
            AuditEvent.details["reference"].astext == reference,
        )
        .limit(1)
    )
    if created is None:
        raise ApiError(409, "report_not_created", "Create the report before exporting it")
    record(session, AuditAction.REPORT_EXPORTED, actor, inspection_id, reference=reference)
    session.commit()
