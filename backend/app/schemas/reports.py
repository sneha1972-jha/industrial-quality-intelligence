"""Request and response models for inspection reports."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.schemas.analyses import AnalysisListResponse
from app.schemas.inspections import InspectionResponse
from app.schemas.reviews import ReviewListResponse


class ReportResponse(BaseModel):
    """Everything in a report, read at one moment."""

    reference: str
    created_at: datetime
    created_by: str
    inspection: InspectionResponse
    analyses: AnalysisListResponse
    reviews: ReviewListResponse


class ReportExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: Annotated[str, StringConstraints(max_length=100)]


class ReportExportResponse(BaseModel):
    reference: str
