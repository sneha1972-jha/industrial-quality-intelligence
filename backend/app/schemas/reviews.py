"""Request and response models for human reviews."""

import unicodedata
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.core.inspection_types import FindingVerdict, ReviewDecision
from app.schemas.inspections import reject_control_characters


def check_notes(value: str) -> str:
    """Notes may have several lines, but no other control characters."""
    value = value.replace("\r\n", "\n")
    if any(unicodedata.category(char) == "Cc" and char not in "\n\t" for char in value):
        raise ValueError("must not contain control characters")
    return value


class FindingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    detection_id: UUID
    verdict: FindingVerdict


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # A new random ID per review. Sending the same one again does not add a second review.
    request_id: UUID
    # The analysis that the person saw, or null if there is no result.
    analysis_id: UUID | None
    reviewer: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
        AfterValidator(reject_control_characters),
    ]
    decision: ReviewDecision
    notes: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, max_length=2000),
            AfterValidator(check_notes),
        ]
        | None
    ) = None
    findings: Annotated[list[FindingInput], Field(max_length=1000)] = []


class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    detection_id: UUID
    verdict: FindingVerdict


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_id: UUID | None
    reviewer: str
    decision: ReviewDecision
    notes: str | None
    created_at: datetime
    findings: list[FindingResponse]


class ReviewListResponse(BaseModel):
    # Newest first. The first one is the current decision if it belongs to the newest analysis.
    items: list[ReviewResponse]
