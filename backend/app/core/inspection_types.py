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
    """Progress of the analysis. Inspections stay pending until an AI service exists."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
