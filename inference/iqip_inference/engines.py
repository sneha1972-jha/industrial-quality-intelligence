"""What produces the detections: the packaged model, or a mock while no model exists.

Both return a result in the format of ml/docs/output-contract.md.
"""

import hashlib
import json
import math
import pickle
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from steel_defects.classes import CLASSES
from steel_defects.inference.contract import SCHEMA_VERSION
from steel_defects.inference.package import DESCRIPTION, WEIGHTS
from steel_defects.inference.predictor import Predictor, open_image

from iqip_inference.config import Settings

PACKAGE_FILES = (WEIGHTS, DESCRIPTION, "MODEL_CARD.md")


class EngineKind(StrEnum):
    """Says how far a result can be trusted. It is part of every answer."""

    MODEL = "model"
    # A real package, but trained for a moment only to check the program.
    SMOKE_TEST = "smoke_test"
    MOCK = "mock"


class Engine(Protocol):
    kind: EngineKind
    # Name, version and SHA-256, as in the output contract.
    identity: dict[str, str]
    # English names for people, by class ID.
    class_labels: dict[int, str]

    def predict(self, file: Path) -> dict[str, Any]: ...


class ModelUnavailableError(Exception):
    """No predictions are possible. The message says what to do."""


class PackageEngine:
    """The trained model, loaded once from its package."""

    def __init__(self, package: Path, device: str) -> None:
        missing = [name for name in PACKAGE_FILES if not (package / name).is_file()]
        if missing:
            raise ModelUnavailableError(
                f"The model package {package} is incomplete. Missing: {', '.join(missing)}"
            )
        try:
            description = json.loads((package / DESCRIPTION).read_text(encoding="utf-8"))
            if description["weights"]["file"] != WEIGHTS:
                raise ValueError(f"The weights must be in {WEIGHTS}")
            threshold = description["confidence_threshold"]
            if not (isinstance(threshold, int | float) and 0 <= threshold <= 1):
                raise ValueError("The confidence threshold must be between 0 and 1")
            if not isinstance(description["smoke_test"], bool):
                raise ValueError("smoke_test must be true or false")
            self.kind = EngineKind.SMOKE_TEST if description["smoke_test"] else EngineKind.MODEL
            self.class_labels = {int(c["id"]): str(c["english"]) for c in description["classes"]}
            # Compares the checksum, classes and output version, then loads the weights.
            self._predictor = Predictor(package, device)
        # Loading reports a bad package through many unrelated exception types.
        except (
            *(AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError),
            *(EOFError, pickle.UnpicklingError),
        ) as error:
            raise ModelUnavailableError(
                f"The model package {package} cannot be used: {type(error).__name__}: {error}"
            ) from error
        self.identity: dict[str, str] = self._predictor.identity

    def predict(self, file: Path) -> dict[str, Any]:
        result: dict[str, Any] = self._predictor.predict(file)
        return result


class MockEngine:
    """Invents detections to develop and test the software. It does not look for defects.

    The number, classes and positions come from the checksum of the file, so the same image always
    gives the same result. About one image in five gets no detections.
    """

    THRESHOLD = 0.5
    MAX_DETECTIONS = 4

    def __init__(self) -> None:
        self.kind = EngineKind.MOCK
        # There are no weights. The zeros cannot be mistaken for the checksum of a file.
        self.identity = {
            "name": "mock-no-real-model",
            "version": "0.0.0-mock",
            "sha256": "0" * 64,
        }
        self.class_labels = {c.id: c.english for c in CLASSES}

    def predict(self, file: Path) -> dict[str, Any]:
        # The same image checks and the same upright size as with the real model.
        image = open_image(file)
        digest = hashlib.sha256(file.read_bytes()).digest()
        detections = [
            self._detection(digest[1 + index * 6 :], image.width, image.height)
            for index in range(digest[0] % (self.MAX_DETECTIONS + 1))
        ]
        return {
            "schema_version": SCHEMA_VERSION,
            "model": self.identity,
            "image": {
                "width": image.width,
                "height": image.height,
                "coordinates": "original_image_pixels_origin_top_left",
            },
            "confidence_threshold": self.THRESHOLD,
            "detections": sorted(detections, key=lambda item: item["confidence"], reverse=True),
        }

    def _detection(self, numbers: bytes, width: int, height: int) -> dict[str, Any]:
        """Turn six bytes into a box that covers 10 to 40 % of each side."""
        kind, score, left, top, wide, high = (value / 255 for value in numbers[:6])
        defect = CLASSES[math.floor(kind * (len(CLASSES) - 1))]
        box_width, box_height = width * (0.1 + 0.3 * wide), height * (0.1 + 0.3 * high)
        x, y = (width - box_width) * left, (height - box_height) * top
        return {
            "class_id": defect.id,
            "class_name": defect.name,
            "confidence": round(self.THRESHOLD + (1 - self.THRESHOLD) * score, 4),
            "box": [round(value, 2) for value in (x, y, x + box_width, y + box_height)],
        }


def load_engine(settings: Settings) -> Engine:
    if settings.mode == "mock":
        return MockEngine()
    package = settings.package_folder()
    if package is None:
        raise ModelUnavailableError(
            "No model package is configured. Set INFERENCE_MODEL_PACKAGE_DIR to its folder, or "
            "set INFERENCE_MODE=mock to test the software with invented results."
        )
    return PackageEngine(package, settings.device)
