"""Validation of the model package, and both kinds of engine."""

import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from PIL import Image
from steel_defects.classes import CLASSES
from steel_defects.inference.contract import OUTPUT_SCHEMA
from steel_defects.inference.predictor import InvalidImageError

from iqip_inference.config import SERVICE_FOLDER
from iqip_inference.engines import (
    EngineKind,
    MockEngine,
    ModelUnavailableError,
    PackageEngine,
    load_engine,
)
from tests.conftest import settings

ENGLISH = {c.id: c.english for c in CLASSES}


def check_result(result: dict[str, Any]) -> None:
    Draft202012Validator(OUTPUT_SCHEMA).validate(result)
    width, height = result["image"]["width"], result["image"]["height"]
    for item in result["detections"]:
        x1, y1, x2, y2 = item["box"]
        assert 0 <= x1 < x2 <= width
        assert 0 <= y1 < y2 <= height
        assert item["confidence"] >= result["confidence_threshold"]


def test_package_is_loaded_and_predicts_with_its_identity(package: Path, steel_image: Path) -> None:
    engine = load_engine(settings(model_package_dir=package))

    result = engine.predict(steel_image)

    check_result(result)
    assert result["detections"]
    # The package says itself that it is not a real model.
    assert engine.kind is EngineKind.SMOKE_TEST
    assert engine.class_labels == ENGLISH
    assert result["model"] == {
        "name": "test",
        "version": "0.0.0-test",
        "sha256": hashlib.sha256((package / "model.pt").read_bytes()).hexdigest(),
    }


def test_a_released_package_counts_as_the_real_model(edited_package: Callable[..., Path]) -> None:
    engine = PackageEngine(edited_package(smoke_test=False, version="1.0.0"), "cpu")

    assert engine.kind is EngineKind.MODEL


def test_a_missing_package_is_explained(tmp_path: Path) -> None:
    with pytest.raises(ModelUnavailableError, match="INFERENCE_MODEL_PACKAGE_DIR"):
        load_engine(settings())
    with pytest.raises(ModelUnavailableError, match="Missing: model.pt, model.json, MODEL_CARD.md"):
        load_engine(settings(model_package_dir=tmp_path / "nothing"))


@pytest.mark.parametrize("name", ["model.pt", "model.json", "MODEL_CARD.md"])
def test_an_incomplete_package_is_refused(package: Path, tmp_path: Path, name: str) -> None:
    copy = Path(shutil.copytree(package, tmp_path / "copy"))
    (copy / name).unlink()

    with pytest.raises(ModelUnavailableError, match=f"Missing: {name}"):
        PackageEngine(copy, "cpu")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"weights": {"file": "model.pt", "sha256": "0" * 64}}, "damaged or was changed"),
        ({"weights": {"file": "../other.pt", "sha256": "0" * 64}}, "must be in model.pt"),
        ({"output_schema_version": "2.0"}, "another version"),
        ({"classes": [{"id": 1, "name": "scratch", "english": "Scratch"}]}, "classes"),
        ({"confidence_threshold": 7}, "between 0 and 1"),
        ({"confidence_threshold": None}, "between 0 and 1"),
        ({"smoke_test": "no"}, "smoke_test"),
        ({"training_config": {}}, "cannot be used"),
        ({"weights": None}, "cannot be used"),
    ],
)
def test_an_unusable_package_is_refused(
    edited_package: Callable[..., Path], changes: dict[str, Any], message: str
) -> None:
    with pytest.raises(ModelUnavailableError, match=message):
        PackageEngine(edited_package(**changes), "cpu")


def test_a_damaged_description_or_weights_file_is_refused(package: Path, tmp_path: Path) -> None:
    copy = Path(shutil.copytree(package, tmp_path / "copy"))
    # The checksum matches, but the content is not a model.
    (copy / "model.pt").write_bytes(b"not a model")
    description = json.loads((copy / "model.json").read_text())
    description["weights"]["sha256"] = hashlib.sha256(b"not a model").hexdigest()
    (copy / "model.json").write_text(json.dumps(description))
    with pytest.raises(ModelUnavailableError, match="cannot be used"):
        PackageEngine(copy, "cpu")

    (copy / "model.json").write_text("{")
    with pytest.raises(ModelUnavailableError, match="cannot be used"):
        PackageEngine(copy, "cpu")


def test_mock_results_are_labelled_valid_and_repeatable(tmp_path: Path) -> None:
    engine = load_engine(settings(mode="mock"))
    counts = set()
    for shade in range(60):
        file = tmp_path / f"{shade}.png"
        Image.new("L", (300, 100), shade).save(file)
        result = engine.predict(file)
        check_result(result)
        assert result == engine.predict(file)
        counts.add(len(result["detections"]))

    assert engine.kind is EngineKind.MOCK
    assert engine.identity["version"].endswith("-mock")
    assert engine.identity["sha256"] == "0" * 64
    assert engine.class_labels == ENGLISH
    # Images without, with one and with several detections all occur.
    assert counts == {0, 1, 2, 3, 4}


@pytest.mark.parametrize("engine_name", ["mock", "package"])
def test_the_result_uses_the_upright_size(engine_name: str, package: Path, tmp_path: Path) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # the camera was turned by 90 degrees
    file = tmp_path / "phone.jpg"
    Image.effect_noise((320, 160), 80).save(file, exif=exif)
    engine = MockEngine() if engine_name == "mock" else PackageEngine(package, "cpu")

    result = engine.predict(file)

    check_result(result)
    assert (result["image"]["width"], result["image"]["height"]) == (160, 320)


def test_mock_refuses_the_same_images_as_the_model(tmp_path: Path) -> None:
    (tmp_path / "text.png").write_text("not an image")

    with pytest.raises(InvalidImageError):
        MockEngine().predict(tmp_path / "text.png")


def test_a_real_model_is_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    assert settings().mode == "model"

    monkeypatch.setenv("INFERENCE_MODEL_PACKAGE_DIR", "../data/models/a")
    expected = (SERVICE_FOLDER.parent / "data" / "models" / "a").resolve()
    assert settings().package_folder() == expected
