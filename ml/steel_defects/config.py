"""Training settings, read from a TOML file."""

import tomllib
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

ARCHITECTURES = ("fasterrcnn_resnet50_fpn", "fasterrcnn_mobilenet_v3_large_fpn")


@dataclass(frozen=True)
class Config:
    # Name of the run; its results go to <output folder>/<name>.
    name: str
    architecture: str
    pretrained: bool
    # First parts of the pretrained backbone, which stay unchanged.
    frozen_layers: tuple[str, ...]
    # The image is enlarged or reduced, with unchanged proportions, until its short side has
    # `min_size` pixels, but its long side never exceeds `max_size`.
    min_size: int
    max_size: int
    # Height divided by width of the candidate boxes.
    anchor_ratios: tuple[float, ...]
    epochs: int
    # Stop when the validation result has not improved for this many epochs.
    patience: int
    batch_size: int
    workers: int
    learning_rate: float
    momentum: float
    weight_decay: float
    warmup_steps: int
    max_gradient_norm: float
    # Classes in a smaller share of the images are shown more often. 0 switches this off.
    repeat_threshold: float
    mixed_precision: bool
    seed: int
    # For quick tests only: use just the first images of every split. 0 means all images.
    limit_images: int = 0

    def __post_init__(self) -> None:
        if self.architecture not in ARCHITECTURES:
            raise ValueError(f"architecture must be one of {', '.join(ARCHITECTURES)}")
        for name in ("min_size", "max_size", "epochs", "patience", "batch_size", "learning_rate"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be greater than 0")
        for name in ("workers", "warmup_steps", "repeat_threshold", "limit_images"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must not be negative")
        if self.min_size > self.max_size:
            raise ValueError("min_size must not be greater than max_size")
        if not self.anchor_ratios or min(self.anchor_ratios) <= 0:
            raise ValueError("anchor_ratios must contain numbers greater than 0")

    @classmethod
    def from_dict(cls, values: dict) -> "Config":
        unknown = set(values) - {field.name for field in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
        # TOML and JSON have lists, but a setting that never changes should be a tuple.
        settings: dict[str, Any] = {
            name: tuple(value) if isinstance(value, list) else value
            for name, value in values.items()
        }
        return cls(**settings)

    @classmethod
    def load(cls, file: Path) -> "Config":
        return cls.from_dict(tomllib.loads(file.read_text(encoding="utf-8")))

    def to_dict(self) -> dict:
        return {k: list(v) if isinstance(v, tuple) else v for k, v in asdict(self).items()}
