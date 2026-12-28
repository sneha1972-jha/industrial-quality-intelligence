import dataclasses
from pathlib import Path

import pytest
import torch

from steel_defects.config import Config
from steel_defects.data.splits import SplitFile
from steel_defects.training import readiness
from steel_defects.training.checkpoint import save_checkpoint
from steel_defects.training.readiness import check, check_configuration, check_splits

Audited = tuple[Path, dict, SplitFile]


@pytest.fixture
def real_config(config: Config) -> Config:
    return dataclasses.replace(config, pretrained=True, limit_images=0)


def test_reports_success_and_leaves_no_file(
    audited: Audited,
    real_config: Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, splits = audited
    monkeypatch.setattr(readiness, "check_gpu", lambda: "a graphics card")
    monkeypatch.setattr(readiness, "NEEDED_SPACE_GB", 0)

    assert check(real_config, splits, root, tmp_path)

    output = capsys.readouterr().out
    assert "60 valid boxes, 10 classes" in output
    assert "new training" in output
    assert not list(tmp_path.iterdir())


def test_every_problem_is_shown(
    audited: Audited,
    config: Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, _, splits = audited
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(readiness, "NEEDED_SPACE_GB", 10**9)

    assert not check(config, splits, root, tmp_path)

    output = capsys.readouterr().out
    assert "FAILED  Configuration: test is only a smoke test" in output
    assert "FAILED  GPU: no GPU" in output
    assert "FAILED  Checkpoints: only" in output
    assert "Nothing was trained" in output


def test_an_interrupted_training_is_recognised(
    audited: Audited, real_config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    splits = audited[2]
    monkeypatch.setattr(readiness, "NEEDED_SPACE_GB", 0)
    state = {"config": real_config.to_dict(), "images": splits.images, "history": [{}, {}]}
    save_checkpoint(tmp_path / "last.pt", state)

    result = readiness.check_checkpoints(tmp_path, real_config, splits)
    assert "continues after epoch 2" in result
    other = dataclasses.replace(real_config, learning_rate=1.0)
    with pytest.raises(ValueError, match="settings differ"):
        readiness.check_checkpoints(tmp_path, other, splits)


def test_a_shared_coil_is_found(audited: Audited) -> None:
    splits = audited[2]
    images = {split: list(paths) for split, paths in splits.images.items()}
    images["test"].append(images["train"].pop())

    with pytest.raises(ValueError, match="more than one split"):
        check_splits(dataclasses.replace(splits, images=images))
    with pytest.raises(ValueError, match="missing or empty"):
        check_splits(dataclasses.replace(splits, images={**splits.images, "val": []}))


def test_the_real_configurations_are_not_smoke_tests() -> None:
    folder = Path(__file__).parents[1] / "configs"

    for name in ("gc10_resnet50", "gc10_resnet50_full_resolution"):
        check_configuration(Config.load(folder / f"{name}.toml"))
    with pytest.raises(ValueError, match="smoke test"):
        check_configuration(Config.load(folder / "smoke.toml"))
