"""Endpoints for creating and reading inspections."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, Response, UploadFile

from app.api.v1.dependencies import StorageDependency, document_errors
from app.api.v1.security import InspectionCreator, InspectionReader
from app.core.inspection_types import (
    ImagingMethod,
    InspectionStage,
    InspectionStatus,
    InspectionTarget,
    ReviewStatus,
)
from app.core.request_checks import MAX_REQUEST_BYTES
from app.db.session import SessionDependency
from app.schemas.inspections import BatchReference, InspectionListResponse, InspectionResponse
from app.services import inspections as service

router = APIRouter(prefix="/inspections", tags=["inspections"])

# These endpoints use "def" instead of "async def" on purpose. FastAPI then runs them in
# worker threads, so database access and image decoding do not block other requests.


@router.post(
    "",
    status_code=201,
    responses=document_errors(400, 401, 403, 413, 415, 422, 503),
    max_body_size=MAX_REQUEST_BYTES,  # counted while the upload arrives
    form_limits={"max_files": 1, "max_fields": 10},
)
def create_inspection(
    response: Response,
    session: SessionDependency,
    account: InspectionCreator,
    storage: StorageDependency,
    target: Annotated[InspectionTarget, Form()],
    imaging_method: Annotated[ImagingMethod, Form()],
    stage: Annotated[InspectionStage, Form()],
    image: Annotated[UploadFile, File(description="JPEG or PNG, at most 20 MB")],
    batch_reference: Annotated[BatchReference | None, Form()] = None,
) -> InspectionResponse:
    """Create an inspection with one image. It stays pending until an analysis is started."""
    details = service.InspectionDetails(
        target=target,
        imaging_method=imaging_method,
        stage=stage,
        batch_reference=batch_reference or None,
    )
    inspection = service.create_inspection(
        session, storage, account.actor, details, image.file, image.filename
    )
    response.headers["Location"] = f"/api/v1/inspections/{inspection.id}"
    return InspectionResponse.model_validate(inspection)


@router.get("", responses=document_errors(401, 403, 422, 503))
def list_inspections(
    session: SessionDependency,
    _account: InspectionReader,
    target: InspectionTarget | None = None,
    imaging_method: ImagingMethod | None = None,
    stage: InspectionStage | None = None,
    status: InspectionStatus | None = None,
    review_status: ReviewStatus | None = None,
    batch_reference: Annotated[BatchReference | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> InspectionListResponse:
    """List inspections, newest first. All filters must match."""
    filters = service.InspectionFilters(
        target=target,
        imaging_method=imaging_method,
        stage=stage,
        status=status,
        review_status=review_status,
        batch_reference=batch_reference or None,
    )
    inspections, total = service.list_inspections(session, filters, limit, offset)
    return InspectionListResponse(
        items=[InspectionResponse.model_validate(inspection) for inspection in inspections],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{inspection_id}", responses=document_errors(401, 403, 404, 422, 503))
def get_inspection(
    inspection_id: UUID, session: SessionDependency, _account: InspectionReader
) -> InspectionResponse:
    return InspectionResponse.model_validate(service.get_inspection(session, inspection_id))
