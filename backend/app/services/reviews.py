"""Records what people decide. The AI never makes a decision."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.audit_actions import AuditAction
from app.core.errors import ApiError
from app.core.inspection_types import (
    FindingVerdict,
    InspectionStatus,
    ReviewDecision,
    ReviewStatus,
)
from app.db.models import Review, ReviewFinding
from app.services.analyses import latest_analysis
from app.services.audit import Actor, record
from app.services.inspections import get_inspection, lock_inspection


@dataclass(frozen=True)
class NewReview:
    request_id: UUID
    analysis_id: UUID | None
    reviewer: str
    decision: ReviewDecision
    notes: str | None
    verdicts: list[tuple[UUID, FindingVerdict]]


def list_reviews(session: Session, inspection_id: UUID) -> list[Review]:
    """The complete history, newest first."""
    get_inspection(session, inspection_id)
    return list(
        session.scalars(
            select(Review)
            .where(Review.inspection_id == inspection_id)
            .options(selectinload(Review.findings))
            .order_by(Review.created_at.desc(), Review.id.desc())
        )
    )


def create_review(session: Session, actor: Actor, inspection_id: UUID, new: NewReview) -> Review:
    inspection = lock_inspection(session, inspection_id)

    existing = session.scalar(select(Review).where(Review.request_id == new.request_id))
    if existing:
        if existing.inspection_id != inspection_id or existing.reviewer_id != actor.user_id:
            raise ApiError(409, "request_id_used", "This request ID belongs to another review")
        return existing  # the same request arrived twice

    if inspection.status is InspectionStatus.PROCESSING:
        raise ApiError(409, "analysis_running", "Wait until the analysis has finished")

    # The decision must be about the result that is shown now, not about an older one.
    analysis = (
        latest_analysis(session, inspection_id)
        if inspection.status is InspectionStatus.COMPLETED
        else None
    )
    if new.analysis_id != (analysis.id if analysis else None):
        raise ApiError(409, "review_outdated", "The analysis has changed. Load the page again")

    detections = {item.id for item in analysis.detections} if analysis else set()
    judged = [detection_id for detection_id, _ in new.verdicts]
    if len(judged) != len(set(judged)) or set(judged) != detections:
        raise ApiError(422, "incomplete_review", "Every detection needs exactly one verdict")

    review = Review(
        request_id=new.request_id,
        inspection_id=inspection_id,
        analysis_id=new.analysis_id,
        reviewer=new.reviewer,
        reviewer_id=actor.user_id,
        decision=new.decision,
        notes=new.notes,
        findings=[
            ReviewFinding(detection_id=detection_id, verdict=verdict)
            for detection_id, verdict in new.verdicts
        ],
    )
    session.add(review)
    session.flush()
    record(
        session,
        AuditAction.REVIEW_SUBMITTED,
        actor,
        inspection_id,
        review_id=str(review.id),
        decision=new.decision.value,
    )
    inspection.review_status = ReviewStatus(new.decision.value)
    session.commit()
    return review
