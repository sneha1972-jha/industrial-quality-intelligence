"""A tiny artificial dataset. The tests need neither the real dataset nor the internet."""

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from steel_defects.classes import CLASSES
from steel_defects.config import Config
from steel_defects.data.annotations import ImageRecord
from steel_defects.data.audit import audit
from steel_defects.data.splits import SplitFile

torch.set_num_threads(2)

CONFIG = Config(
    name="test",
    architecture="fasterrcnn_mobilenet_v3_large_fpn",
    pretrained=False,
    frozen_layers=(),
    min_size=64,
    max_size=128,
    anchor_ratios=(0.5, 1.0, 2.0),
    epochs=2,
    patience=5,
    batch_size=2,
    workers=0,
    learning_rate=0.001,
    momentum=0.9,
    weight_decay=0.0001,
    warmup_steps=1,
    max_gradient_norm=10.0,
    repeat_threshold=0.15,
    mixed_precision=False,
    seed=1,
    limit_images=2,
)


@pytest.fixture
def config() -> Config:
    return dataclasses.replace(CONFIG)


def image_name(coil: int, frame: int = 1, camera: int = 1) -> str:
    return f"img_{camera:02}_{coil}_{frame:05}_jpg.rf.{coil:04x}{frame:04x}{camera:x}.jpg"


def write_dataset(root: Path, coils: int = 30) -> None:
    """Every coil has two images with a different random pattern. One in four is a test image."""
    generator = np.random.default_rng(0)
    categories = [{"id": 0, "name": "defect"}] + [{"id": c.id, "name": c.name} for c in CLASSES]
    contents: dict[str, dict] = {
        folder: {"categories": categories, "images": [], "annotations": []}
        for folder in ("train", "test")
    }
    for coil in range(coils):
        content = contents["test" if coil % 4 == 0 else "train"]
        folder = root / ("test" if coil % 4 == 0 else "train")
        folder.mkdir(parents=True, exist_ok=True)
        for frame in (1, 2):
            name = image_name(1000 + coil, frame)
            blocks = generator.integers(0, 255, (8, 16), np.uint8)
            Image.fromarray(blocks).resize((128, 64), Image.Resampling.NEAREST).save(folder / name)
            image_id = len(content["images"])
            content["images"].append(
                {"id": image_id, "file_name": name, "width": 128, "height": 64}
            )
            content["annotations"].append(
                {
                    "id": len(content["annotations"]),
                    "image_id": image_id,
                    "category_id": coil % 10 + 1,
                    "bbox": [10 + coil, 8, 40, 30],
                }
            )
    for folder_name, content in contents.items():
        (root / folder_name / "_annotations.coco.json").write_text(json.dumps(content))


def edit_annotations(root: Path, folder: str = "train") -> tuple[dict, Path]:
    file = root / folder / "_annotations.coco.json"
    return json.loads(file.read_text()), file


@pytest.fixture
def dataset(tmp_path: Path) -> Path:
    root = tmp_path / "dataset"
    write_dataset(root)
    return root


@pytest.fixture(scope="session")
def audited(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict, SplitFile]:
    """An unchanged dataset with its audit, shared because the audit takes a moment."""
    root = tmp_path_factory.mktemp("shared") / "dataset"
    write_dataset(root)
    report, splits, _ = audit(root, seed=1)
    return root, report, splits


def record(*boxes: tuple[int, tuple[float, float, float, float]]) -> ImageRecord:
    from steel_defects.data.annotations import Annotation

    annotations = [Annotation(str(i), class_id, box) for i, (class_id, box) in enumerate(boxes)]
    return ImageRecord("train/image.jpg", 200, 100, annotations)
