"""Use a model package offline. Phase 6 will build its service on this class."""

import json
from pathlib import Path
from typing import Any

import torch
from PIL import Image, ImageOps

from steel_defects.classes import CLASSES
from steel_defects.config import Config
from steel_defects.data.dataset import load_image
from steel_defects.evaluation.predict import to_detections
from steel_defects.inference.contract import SCHEMA_VERSION, to_result
from steel_defects.inference.package import DESCRIPTION, INPUT_REQUIREMENTS, file_sha256
from steel_defects.models.detector import build_model, choose_device
from steel_defects.training.checkpoint import load_checkpoint


class InvalidImageError(ValueError):
    """The image cannot be used. The message is safe to show to users."""


class Predictor:
    def __init__(self, package: Path, device: str = "auto") -> None:
        description = json.loads((package / DESCRIPTION).read_text(encoding="utf-8"))
        weights = package / description["weights"]["file"]
        if file_sha256(weights) != description["weights"]["sha256"]:
            raise ValueError("The model file is damaged or was changed")
        if description["output_schema_version"] != SCHEMA_VERSION:
            raise ValueError("This package needs another version of the program")
        if [(c["id"], c["name"]) for c in description["classes"]] != [
            (c.id, c.name) for c in CLASSES
        ]:
            raise ValueError("The classes of this package differ from the program")
        self.confidence: float = description["confidence_threshold"]
        self.identity = {
            "name": description["name"],
            "version": description["version"],
            "sha256": description["weights"]["sha256"],
        }
        self.device = choose_device(device)
        self.model = build_model(Config.from_dict(description["training_config"]))
        self.model.load_state_dict(load_checkpoint(weights))
        self.model.to(self.device).eval()

    @torch.inference_mode()
    def predict(self, file: Path, confidence: float | None = None) -> dict[str, Any]:
        """Return the detections in pixels of the original image."""
        threshold = self.confidence if confidence is None else confidence
        if not 0 <= threshold <= 1:
            raise ValueError("confidence must be between 0 and 1")
        image = open_image(file)
        found = to_detections(self.model([load_image(image).to(self.device)])[0])
        return to_result(found, image.width, image.height, threshold, self.identity)


def open_image(file: Path) -> Image.Image:
    try:
        with Image.open(file, formats=INPUT_REQUIREMENTS["formats"]) as image:
            # Check the size before decoding, so that a tiny file cannot fill the memory.
            if min(image.size) < INPUT_REQUIREMENTS["min_side_px"]:
                raise InvalidImageError("The image is too small")
            if image.width * image.height > INPUT_REQUIREMENTS["max_pixels"]:
                raise InvalidImageError("The image has too many pixels")
            image.load()
            # A phone stores the rotation separately. Boxes refer to the upright image.
            return ImageOps.exif_transpose(image)
    except InvalidImageError:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise InvalidImageError("The file is not a readable JPEG or PNG image") from error
