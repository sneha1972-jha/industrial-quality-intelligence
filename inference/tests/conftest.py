"""Small test packages. Their weights are random: they check the program, not the quality."""

import json
import os
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import torch
from fastapi.testclient import TestClient
from PIL import Image
from steel_defects.config import Config
from steel_defects.inference.package import create_package
from steel_defects.models.detector import build_model

from iqip_inference.app import create_app
from iqip_inference.config import Settings

torch.set_num_threads(2)

CONFIG = Config(
    name="test",
    architecture="fasterrcnn_mobilenet_v3_large_fpn",
    pretrained=False,
    frozen_layers=(),
    min_size=64,
    max_size=128,
    anchor_ratios=(0.5, 1.0, 2.0),
    epochs=1,
    patience=1,
    batch_size=1,
    workers=0,
    learning_rate=0.001,
    momentum=0.9,
    weight_decay=0.0001,
    warmup_steps=1,
    max_gradient_norm=10.0,
    repeat_threshold=0.15,
    mixed_precision=False,
    seed=1,
    limit_images=1,
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the developer's own settings before every test."""
    for name in list(os.environ):
        if name.upper().startswith("INFERENCE_"):
            monkeypatch.delenv(name)


@pytest.fixture(scope="session")
def package(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A complete package with random weights, created by the real packaging program."""
    folder = tmp_path_factory.mktemp("package")
    torch.manual_seed(1)
    state = {
        "model": build_model(CONFIG).state_dict(),
        "config": CONFIG.to_dict(),
        "best": {"epoch": 1},
    }
    torch.save(state, folder / "best.pt")
    metrics = {
        "best_epoch": 1,
        "smoke_test": True,
        # Random weights only give very low scores, and the tests need detections.
        "confidence_threshold": 0.0,
        "test_images": 0,
        "map_50_95": None,
        "map_50": None,
        "at_threshold": {"precision": None, "recall": None},
    }
    (folder / "metrics.json").write_text(json.dumps(metrics))
    created: Path = create_package(
        folder / "best.pt", folder / "metrics.json", "0.0.0-test", folder / "output"
    )
    return created


@pytest.fixture
def edited_package(package: Path, tmp_path: Path) -> Callable[..., Path]:
    """Copy the package and replace values in model.json."""

    def edit(**changes: Any) -> Path:
        copy = Path(shutil.copytree(package, tmp_path / "edited"))
        description = json.loads((copy / "model.json").read_text())
        (copy / "model.json").write_text(json.dumps({**description, **changes}))
        return copy

    return edit


def settings(**values: Any) -> Settings:
    # _env_file=None ignores the developer's own .env file.
    return Settings(_env_file=None, **values)


@pytest.fixture
def mock_client() -> Iterator[TestClient]:
    with TestClient(create_app(settings(mode="mock")), base_url="http://localhost") as client:
        yield client


@pytest.fixture
def steel_image(tmp_path: Path) -> Path:
    file = tmp_path / "steel.png"
    Image.effect_noise((640, 320), 80).save(file)
    return file
