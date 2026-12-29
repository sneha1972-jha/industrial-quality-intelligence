"""Request and response models for analyses."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.inspection_types import AnalysisStatus, ModelKind


class StartAnalysisRequest(BaseModel):
    """Only needed to replace the result of a mock or smoke test."""

    model_config = ConfigDict(extra="forbid")

    replaces_analysis_id: UUID | None = None


class DetectionResponse(BaseModel):
    """One possible defect. The box is in pixels of the upright original image."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    position: int
    class_id: int
    class_name: str
    class_label: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    image_id: UUID
    status: AnalysisStatus
    created_at: datetime
    finished_at: datetime | None
    error_code: str | None
    model_kind: ModelKind | None
    model_name: str | None
    model_version: str | None
    model_sha256: str | None
    schema_version: str | None
    confidence_threshold: float | None
    image_width: int | None
    image_height: int | None
    detections: list[DetectionResponse]


class AnalysisListResponse(BaseModel):
    # False for everything except visual images of steel surfaces
    supported: bool
    # Whether a new analysis would be accepted now
    can_start: bool
    # Newest first
    items: list[AnalysisResponse]
