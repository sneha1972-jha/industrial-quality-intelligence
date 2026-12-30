"""Response models for the health endpoint."""

from typing import Literal

from pydantic import BaseModel

from app.core.inspection_types import ModelKind


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str


class ReadinessResponse(BaseModel):
    status: Literal["ready"]
    database: Literal["ok"]


class InferenceHealthResponse(BaseModel):
    status: Literal["ready"]
    # Only "model" is a real, trained model.
    model_kind: ModelKind
    model_name: str
    model_version: str
