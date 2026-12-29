"""Allowed values for inspections, shared by the database models and the API."""

from enum import StrEnum


class InspectionTarget(StrEnum):
    """What is being inspected."""

    STEEL_SURFACE = "steel_surface"
    WELD = "weld"
    CASTING = "casting"


class ImagingMethod(StrEnum):
    """How the image was made. Separate from the target: a weld can be photographed or X-rayed."""

    VISUAL = "visual"
    RADIOGRAPHIC = "radiographic"


class InspectionStage(StrEnum):
    """When the inspection takes place in production."""

    INCOMING = "incoming"
    IN_PROCESS = "in_process"
    FINAL = "final"


class InspectionStatus(StrEnum):
    """Progress of the AI analysis. It says nothing about the quality of the part."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ReviewStatus(StrEnum):
    """The current decision of a person about an inspection. Only people change it."""

    NOT_REVIEWED = "not_reviewed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_FOLLOW_UP = "needs_follow_up"


class ReviewDecision(StrEnum):
    """What a person can decide about the inspected part."""

    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_FOLLOW_UP = "needs_follow_up"


class FindingVerdict(StrEnum):
    """What a person thinks about one detection of the AI."""

    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    FLAGGED = "flagged"


class AnalysisStatus(StrEnum):
    """Progress of one attempt to analyse an image."""

    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ModelKind(StrEnum):
    """What produced a result. Only "model" is a real, trained model."""

    MODEL = "model"
    SMOKE_TEST = "smoke_test"
    MOCK = "mock"
