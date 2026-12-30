"""Request and response models for inspections."""

import unicodedata
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.core.inspection_types import (
    ImagingMethod,
    InspectionStage,
    InspectionStatus,
    InspectionTarget,
    ReviewStatus,
)


def reject_control_characters(value: str) -> str:
    if any(unicodedata.category(char) == "Cc" for char in value):
        raise ValueError("must not contain control characters")
    return value


BatchReference = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=100),
    AfterValidator(reject_control_characters),
]


class ImageResponse(BaseModel):
    """Image facts. The storage key is internal and deliberately not included."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_filename: str
    media_type: str
    byte_size: int
    width: int
    height: int
    sha256: str
    created_at: datetime


class InspectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    target: InspectionTarget
    imaging_method: ImagingMethod
    stage: InspectionStage
    batch_reference: str | None
    status: InspectionStatus
    review_status: ReviewStatus
    # Null for inspections from the time before accounts existed
    created_by: str | None
    created_at: datetime
    updated_at: datetime
    images: list[ImageResponse]


class InspectionListResponse(BaseModel):
    items: list[InspectionResponse]
    total: int
    limit: int
    offset: int
