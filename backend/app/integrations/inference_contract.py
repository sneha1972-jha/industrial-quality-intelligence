"""The answer of the inference service, checked before anything is stored.

It mirrors ml/docs/output-contract.md. The backend does not import the machine learning code,
because that would need PyTorch.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.inspection_types import ModelKind

Text = Annotated[str, StringConstraints(min_length=1, max_length=100)]
Fraction = Annotated[float, Field(ge=0, le=1)]


class ContractModel(BaseModel):
    # Newer versions 1.x may add fields. Numbers must be real numbers, never NaN.
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False, frozen=True)


class ModelIdentity(ContractModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    version: Text
    sha256: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class AnalysedImage(ContractModel):
    """The upright image, after applying the rotation that phones store separately."""

    width: Annotated[int, Field(ge=1)]
    height: Annotated[int, Field(ge=1)]
    coordinates: Literal["original_image_pixels_origin_top_left"]


class FoundDefect(ContractModel):
    class_id: Annotated[int, Field(ge=1)]
    class_name: Text
    confidence: Fraction
    # Left, top, right, bottom
    box: tuple[float, float, float, float]


class InferenceResult(ContractModel):
    schema_version: Annotated[str, StringConstraints(pattern=r"^1\.\d{1,9}$")]
    model: ModelIdentity
    image: AnalysedImage
    confidence_threshold: Fraction
    detections: Annotated[list[FoundDefect], Field(max_length=1000)]

    @model_validator(mode="after")
    def check_detections(self) -> Self:
        for item in self.detections:
            x1, y1, x2, y2 = item.box
            if not (0 <= x1 < x2 <= self.image.width and 0 <= y1 < y2 <= self.image.height):
                raise ValueError("a box is empty or outside the image")
            if item.confidence < self.confidence_threshold:
                raise ValueError("a detection is below the confidence threshold")
        return self


class InferenceReply(ContractModel):
    kind: ModelKind
    # English class names by class ID
    class_labels: dict[int, Text]
    result: InferenceResult

    @model_validator(mode="after")
    def check_labels(self) -> Self:
        if any(item.class_id not in self.class_labels for item in self.result.detections):
            raise ValueError("a class has no label")
        return self


class InferenceHealth(ContractModel):
    status: Literal["ready", "unavailable"]
    kind: ModelKind | None = None
    model: ModelIdentity | None = None

    @model_validator(mode="after")
    def check_ready(self) -> Self:
        if self.status == "ready" and (self.kind is None or self.model is None):
            raise ValueError("a ready service must name its model")
        return self
