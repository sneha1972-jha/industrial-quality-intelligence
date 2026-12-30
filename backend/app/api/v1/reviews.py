"""Endpoints for the decisions of people."""

from uuid import UUID

from fastapi import APIRouter

from app.api.v1.dependencies import document_errors
from app.db.session import SessionDependency
from app.schemas.reviews import ReviewListResponse, ReviewRequest, ReviewResponse
from app.services import reviews as service

router = APIRouter(prefix="/inspections/{inspection_id}/reviews", tags=["reviews"])


@router.get("", responses=document_errors(404, 422, 503))
def list_reviews(inspection_id: UUID, session: SessionDependency) -> ReviewListResponse:
    """Return the complete review history, newest first."""
    reviews = service.list_reviews(session, inspection_id)
    return ReviewListResponse(items=[ReviewResponse.model_validate(item) for item in reviews])


@router.post("", status_code=201, responses=document_errors(403, 404, 409, 422, 503))
def create_review(
    inspection_id: UUID, session: SessionDependency, request: ReviewRequest
) -> ReviewResponse:
    """Add a decision. Earlier reviews stay unchanged."""
    review = service.create_review(
        session,
        inspection_id,
        service.NewReview(
            request_id=request.request_id,
            analysis_id=request.analysis_id,
            reviewer=request.reviewer,
            decision=request.decision,
            notes=request.notes or None,
            verdicts=[(item.detection_id, item.verdict) for item in request.findings],
        ),
    )
    return ReviewResponse.model_validate(review)
