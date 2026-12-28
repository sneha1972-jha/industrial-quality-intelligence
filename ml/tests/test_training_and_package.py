"""One complete, tiny run on the processor: train, continue, evaluate, package, predict."""

import dataclasses
import json
import re
from pathlib import Path

import pytest
import torch
from PIL import Image

from steel_defects.config import Config
from steel_defects.data.splits import SplitFile
from steel_defects.evaluation.report import compare, evaluate, load_trained
from steel_defects.inference.contract import OUTPUT_SCHEMA
from steel_defects.inference.package import create_package
from steel_defects.inference.predictor import InvalidImageError, Predictor
from steel_defects.training import train as module
from steel_defects.training.checkpoint import load_checkpoint, save_checkpoint
from steel_defects.training.train import train

CPU = torch.device("cpu")
Audited = tuple[Path, dict, SplitFile]


@pytest.fixture(scope="module")
def finished(audited: Audited, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Config]:
    from conftest import CONFIG

    run = tmp_path_factory.mktemp("run")
    root, _, splits = audited
    checkpoint = train(CONFIG, splits, root, run, CPU)
    evaluate(checkpoint, splits, root, run / "evaluation", CPU)
    create_package(checkpoint, run / "evaluation" / "metrics.json", "0.0.0-test", run / "package")
    return run, CONFIG


@pytest.fixture
def package(finished: tuple[Path, Config]) -> Path:
    return finished[0] / "package" / "test-0.0.0-test"


def test_training_records_losses_and_quality(finished: tuple[Path, Config]) -> None:
    history = json.loads((finished[0] / "history.json").read_text())

    assert [entry["epoch"] for entry in history] == [1, 2]
    for entry in history:
        assert entry["train_loss"]["total"] > 0
        assert entry["val_loss"]["total"] > 0
        assert 0 <= entry["val_map"] <= 1


def test_an_interrupted_training_gives_the_same_model(
    finished: tuple[Path, Config],
    audited: Audited,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, splits = audited
    run, config = finished
    original = module.train_epoch
    calls = []

    def disconnect(*args: object) -> dict[str, float]:
        calls.append(1)
        if len(calls) == 2:
            raise ConnectionError
        return original(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(module, "train_epoch", disconnect)
    with pytest.raises(ConnectionError):
        train(config, splits, root, tmp_path, CPU)
    train(config, splits, root, tmp_path, CPU)

    expected, continued = load_checkpoint(run / "last.pt"), load_checkpoint(tmp_path / "last.pt")
    assert len(calls) == 3
    for name, value in expected["model"].items():
        assert torch.allclose(value, continued["model"][name], atol=1e-5), name


def test_does_not_continue_with_other_settings_or_splits(
    finished: tuple[Path, Config], audited: Audited
) -> None:
    root, _, splits = audited
    run, config = finished

    with pytest.raises(ValueError, match="settings differ"):
        train(dataclasses.replace(config, learning_rate=0.1), splits, root, run, CPU)
    changed = dataclasses.replace(splits, images={**splits.images, "val": splits.images["val"][1:]})
    with pytest.raises(ValueError, match="splits differ"):
        train(config, changed, root, run, CPU)


def test_stops_early_without_improvement(
    audited: Audited, config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, splits = audited
    scores = iter([0.5, 0.4, 0.3, 0.9])
    monkeypatch.setattr(
        module, "average_precision", lambda *_: {"map": next(scores), "map_50": 0.0}
    )

    train(dataclasses.replace(config, epochs=4, patience=2), splits, root, tmp_path, CPU)

    assert len(json.loads((tmp_path / "history.json").read_text())) == 3
    assert load_checkpoint(tmp_path / "best.pt")["best"] == {"epoch": 1, "map": 0.5}


def test_a_saved_model_gives_the_same_predictions(finished: tuple[Path, Config]) -> None:
    image = [torch.rand(3, 64, 128)]
    first, second = (load_trained(finished[0] / "best.pt", CPU)[0] for _ in range(2))

    with torch.inference_mode():
        one, two = first(image)[0], second(image)[0]
    assert torch.equal(one["boxes"], two["boxes"])
    assert torch.equal(one["scores"], two["scores"])


def test_a_failed_save_keeps_the_old_checkpoint(tmp_path: Path) -> None:
    file = tmp_path / "last.pt"
    save_checkpoint(file, {"epoch": 1})

    with pytest.raises(Exception, match="local object"):
        save_checkpoint(file, {"epoch": lambda: None})

    assert load_checkpoint(file) == {"epoch": 1}


def test_a_checkpoint_cannot_run_code(tmp_path: Path) -> None:
    class Attack:
        def __reduce__(self) -> tuple:
            return (Path.touch, (tmp_path / "attacked",))

    torch.save(Attack(), tmp_path / "bad.pt")

    with pytest.raises(Exception, match="[Ww]eights"):
        load_checkpoint(tmp_path / "bad.pt")
    assert not (tmp_path / "attacked").exists()


def test_evaluation_writes_a_complete_report(finished: tuple[Path, Config]) -> None:
    folder = finished[0] / "evaluation"
    metrics = json.loads((folder / "metrics.json").read_text())

    assert metrics["smoke_test"] is True
    assert len(metrics["per_class"]) == 10
    assert metrics["latency"]["device"] == "CPU"
    text = (folder / "evaluation.md").read_text(encoding="utf-8")
    assert "**Smoke test.**" in text
    for name in ("loss", "validation_map", "per_class_ap", "confusion"):
        assert (folder / f"{name}.png").is_file()
    pictures = re.findall(r"\((\w+\.png)\)", text)
    assert pictures and all((folder / name).is_file() for name in pictures)
    assert "| test | 128 px |" in compare([finished[0]])


def test_the_threshold_comes_from_validation_images_only(
    finished: tuple[Path, Config],
    audited: Audited,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from steel_defects.evaluation import report

    root, _, splits = audited
    seen: list[str] = []

    def choose(records: list, detections: list) -> dict[str, float]:
        seen.extend(record.path for record in records)
        return {"confidence": 0.33, "f1": 0.0}

    monkeypatch.setattr(report, "choose_confidence", choose)
    metrics = evaluate(finished[0] / "best.pt", splits, root, tmp_path, CPU)

    assert metrics["confidence_threshold"] == 0.33
    assert seen and set(seen) <= set(splits.images["val"])


def test_package_describes_the_model(package: Path) -> None:
    description = json.loads((package / "model.json").read_text())

    assert description["version"] == "0.0.0-test"
    assert description["classes"][0] == {
        "id": 1,
        "name": "10_yaozhed",
        "english": "Waist folding",
    }
    assert description["dataset"]["licence"].startswith("CC BY 4.0")
    assert "not a usable model" in (package / "MODEL_CARD.md").read_text(encoding="utf-8")


def test_package_versions(finished: tuple[Path, Config], tmp_path: Path) -> None:
    run, _ = finished
    metrics = run / "evaluation" / "metrics.json"

    with pytest.raises(ValueError, match="not a real model"):
        create_package(run / "best.pt", metrics, "1.0.0", tmp_path)
    with pytest.raises(ValueError, match="must look like"):
        create_package(run / "best.pt", metrics, "../1", tmp_path)
    with pytest.raises(FileExistsError):
        create_package(run / "best.pt", metrics, "0.0.0-test", run / "package")
    other = tmp_path / "metrics.json"
    other.write_text(json.dumps({**json.loads(metrics.read_text()), "best_epoch": 99}))
    with pytest.raises(ValueError, match="another checkpoint"):
        create_package(run / "best.pt", other, "0.0.1-test", tmp_path)


def check_schema(value: object, schema: dict) -> None:
    """Check the parts of JSON Schema that the output format uses."""
    if "const" in schema:
        assert value == schema["const"]
    if "enum" in schema:
        assert value in schema["enum"]
    if schema.get("type") == "object":
        assert isinstance(value, dict)
        assert set(schema["required"]) == set(value) == set(schema["properties"])
        for name, item in value.items():
            check_schema(item, schema["properties"][name])
    if schema.get("type") == "array":
        assert isinstance(value, list)
        assert len(value) >= schema.get("minItems", 0)
        assert len(value) <= schema.get("maxItems", len(value))
        for item in value:
            check_schema(item, schema["items"])
    if schema.get("type") in ("number", "integer"):
        assert isinstance(value, int | float)
        assert schema.get("minimum", value) <= value <= schema.get("maximum", value)


def test_predictions_follow_the_output_contract(package: Path, tmp_path: Path) -> None:
    Image.effect_noise((900, 400), 80).save(tmp_path / "steel.png")

    result = Predictor(package, "cpu").predict(tmp_path / "steel.png", confidence=0)

    check_schema(result, OUTPUT_SCHEMA)
    assert result["image"]["width"] == 900
    assert result["detections"]
    confidences = [item["confidence"] for item in result["detections"]]
    assert confidences == sorted(confidences, reverse=True)
    for item in result["detections"]:
        x1, y1, x2, y2 = item["box"]
        assert 0 <= x1 < x2 <= 900
        assert 0 <= y1 < y2 <= 400
    # Boxes are not limited to the size of the small copy inside the model.
    assert max(item["box"][2] for item in result["detections"]) > 128


def test_refuses_images_that_cannot_be_used(package: Path, tmp_path: Path) -> None:
    predictor = Predictor(package, "cpu")
    (tmp_path / "text.png").write_text("not an image")
    Image.new("L", (31, 100)).save(tmp_path / "small.png")
    Image.new("1", (6000, 5000)).save(tmp_path / "large.png")
    Image.new("L", (100, 100)).save(tmp_path / "other.gif")
    noise = tmp_path / "noise.png"
    Image.effect_noise((200, 200), 50).save(noise)
    (tmp_path / "cut.png").write_bytes(noise.read_bytes()[:2000])

    for name, message in (
        ("text.png", "not a readable"),
        ("small.png", "too small"),
        ("large.png", "too many pixels"),
        ("other.gif", "not a readable"),
        ("cut.png", "not a readable"),
        ("missing.png", "not a readable"),
    ):
        with pytest.raises(InvalidImageError, match=message):
            predictor.predict(tmp_path / name)
    with pytest.raises(ValueError, match="between 0 and 1"):
        predictor.predict(noise, confidence=1.5)


def test_refuses_a_changed_model_file(package: Path, tmp_path: Path) -> None:
    copy = tmp_path / "copy"
    copy.mkdir()
    (copy / "model.json").write_bytes((package / "model.json").read_bytes())
    (copy / "model.pt").write_bytes((package / "model.pt").read_bytes() + b"x")

    with pytest.raises(ValueError, match="damaged or was changed"):
        Predictor(copy, "cpu")
