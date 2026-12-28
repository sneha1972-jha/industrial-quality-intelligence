"""The result format that Phase 6 will use. Described in ml/docs/output-contract.md."""

from typing import Any

from steel_defects.classes import CLASS_BY_ID
from steel_defects.evaluation.predict import Detections

# Increase the first number when existing readers would no longer understand the result.
SCHEMA_VERSION = "1.0"

_NUMBER = {"type": "number"}
OUTPUT_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Steel defect detections in one image",
    "type": "object",
    "additionalProperties": False,
    "required": ["schema_version", "model", "image", "confidence_threshold", "detections"],
    "properties": {
        "schema_version": {"const": SCHEMA_VERSION},
        "model": {
            "type": "object",
            "additionalProperties": False,
            "required": ["name", "version", "sha256"],
            "properties": {
                "name": {"type": "string"},
                "version": {"type": "string"},
                "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
            },
        },
        "image": {
            "type": "object",
            "additionalProperties": False,
            "required": ["width", "height", "coordinates"],
            "properties": {
                "width": {"type": "integer", "minimum": 1},
                "height": {"type": "integer", "minimum": 1},
                "coordinates": {"const": "original_image_pixels_origin_top_left"},
            },
        },
        "confidence_threshold": {**_NUMBER, "minimum": 0, "maximum": 1},
        "detections": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["class_id", "class_name", "confidence", "box"],
                "properties": {
                    "class_id": {"enum": sorted(CLASS_BY_ID)},
                    "class_name": {"enum": [c.name for c in CLASS_BY_ID.values()]},
                    "confidence": {**_NUMBER, "minimum": 0, "maximum": 1},
                    "box": {
                        "description": "[x1, y1, x2, y2] with x1 < x2 and y1 < y2",
                        "type": "array",
                        "items": {**_NUMBER, "minimum": 0},
                        "minItems": 4,
                        "maxItems": 4,
                    },
                },
            },
        },
    },
}


def to_result(
    found: Detections, width: int, height: int, confidence: float, model: dict[str, str]
) -> dict[str, Any]:
    """Create the result for one image, best detection first."""
    kept = found.above(confidence)
    detections = []
    for box, score, class_id in zip(
        kept.boxes.tolist(), kept.scores.tolist(), kept.class_ids.tolist(), strict=True
    ):
        x1, x2 = (round(min(max(x, 0.0), width), 2) for x in (box[0], box[2]))
        y1, y2 = (round(min(max(y, 0.0), height), 2) for y in (box[1], box[3]))
        # Rounding can leave nothing of an extremely thin box.
        if x1 < x2 and y1 < y2:
            detections.append(
                {
                    "class_id": class_id,
                    "class_name": CLASS_BY_ID[class_id].name,
                    "confidence": round(score, 4),
                    "box": [x1, y1, x2, y2],
                }
            )
    return {
        "schema_version": SCHEMA_VERSION,
        "model": model,
        "image": {
            "width": width,
            "height": height,
            "coordinates": "original_image_pixels_origin_top_left",
        },
        "confidence_threshold": confidence,
        "detections": detections,
    }
