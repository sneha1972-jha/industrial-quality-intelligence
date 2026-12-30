"""Endpoints for analysing an inspection with the AI model."""

from uuid import UUID

from fastapi import APIRouter

from app.api.v1.dependencies import RunnerDependency, document_errors
from app.api.v1.security import AnalysisStarter, InspectionReader
from app.db.models import Analysis, Inspection
from app.db.session import SessionDependency
from app.schemas.analyses import AnalysisListResponse, AnalysisResponse, StartAnalysisRequest
from app.services import analyses as service
from app.services.analyses import AnalysisRunner

router = APIRouter(prefix="/inspections/{inspection_id}/analyses", tags=["analyses"])


def describe_analyses(
    inspection: Inspection, items: list[Analysis], runner: AnalysisRunner
) -> AnalysisListResponse:
    latest = items[0] if items else None
    return AnalysisListResponse(
        supported=service.is_supported(inspection),
        can_start=service.find_obstacle(inspection, latest, runner.stale_after) is None,
        items=[AnalysisResponse.model_validate(item) for item in items],
    )


@router.get("", responses=document_errors(401, 403, 404, 422, 503))
def list_analyses(
    inspection_id: UUID,
    session: SessionDependency,
    _account: InspectionReader,
    runner: RunnerDependency,
) -> AnalysisListResponse:
    """Return every analysis with its detections and exact model, newest first."""
    inspection, items = service.list_analyses(session, inspection_id)
    return describe_analyses(inspection, items, runner)


@router.post("", status_code=202, responses=document_errors(401, 403, 404, 409, 422, 503))
def start_analysis(
    inspection_id: UUID,
    session: SessionDependency,
    account: AnalysisStarter,
    runner: RunnerDependency,
    request: StartAnalysisRequest | None = None,
) -> AnalysisResponse:
    """Start an analysis in the background. Read the analyses again to see its progress."""
    analysis = service.start_analysis(
        session,
        account.actor,
        inspection_id,
        request.replaces_analysis_id if request else None,
        runner.stale_after,
    )
    response = AnalysisResponse.model_validate(analysis)
    runner.submit(analysis.id)
    return response
