"""Endpoints for inspection reports."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter

from app.api.v1.analyses import describe_analyses
from app.api.v1.dependencies import RunnerDependency, document_errors
from app.api.v1.security import ReportCreator
from app.db.session import SessionDependency
from app.schemas.inspections import InspectionResponse
from app.schemas.reports import ReportExportRequest, ReportExportResponse, ReportResponse
from app.schemas.reviews import ReviewListResponse, ReviewResponse
from app.services import reports as service
from app.services.analyses import list_analyses
from app.services.inspections import lock_inspection
from app.services.reviews import list_reviews

router = APIRouter(prefix="/inspections/{inspection_id}/reports", tags=["reports"])


@router.post("", status_code=201, responses=document_errors(401, 403, 404, 422, 503))
def create_report(
    inspection_id: UUID,
    session: SessionDependency,
    account: ReportCreator,
    runner: RunnerDependency,
) -> ReportResponse:
    """Return all data of a report. It is not stored, but the audit log records it."""
    # Every change waits for this lock, so all parts of the report belong together.
    lock_inspection(session, inspection_id)
    inspection, analyses = list_analyses(session, inspection_id)
    reviews = list_reviews(session, inspection_id)
    reference = service.create_reference(inspection, analyses, reviews)
    report = ReportResponse(
        reference=reference,
        created_at=datetime.now(UTC),
        created_by=account.full_name,
        inspection=InspectionResponse.model_validate(inspection),
        analyses=describe_analyses(inspection, analyses, runner),
        reviews=ReviewListResponse(items=[ReviewResponse.model_validate(item) for item in reviews]),
    )
    service.record_report(session, account.actor, inspection_id, reference)
    return report


@router.post("/exports", status_code=201, responses=document_errors(401, 403, 409, 422, 503))
def export_report(
    inspection_id: UUID,
    session: SessionDependency,
    account: ReportCreator,
    request: ReportExportRequest,
) -> ReportExportResponse:
    """Record that the print dialog is opened. What happens in the dialog stays unknown."""
    service.record_export(session, account.actor, inspection_id, request.reference)
    return ReportExportResponse(reference=request.reference)
