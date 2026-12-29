"""The notebook must stop with a clear reason whenever a step fails."""

import json
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest
from conftest import write_dataset

from steel_defects import workflow
from steel_defects.data.splits import SplitFile
from steel_defects.workflow import (
    Audit,
    WorkflowError,
    check_dataset,
    check_ready,
    check_training_finished,
    compare_audit,
    missing_audit_files,
    run_audit,
    run_captured,
    run_live,
)

ML = Path(__file__).parents[1]
NOTEBOOK = json.loads((ML / "notebooks" / "steel_defect_training.ipynb").read_text("utf-8"))


def python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


@pytest.fixture(scope="module")
def reference(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """A dataset and its audit, created by the real command."""
    root = tmp_path_factory.mktemp("workflow")
    write_dataset(root / "dataset")
    run_captured(
        "Audit",
        workflow.steel_defects(
            *("--dataset", root / "dataset", "--splits", root / "audit" / "splits.json"),
            *("--runs", root / "audit", "audit", "--reports", root / "audit"),
        ),
    )
    return root / "dataset", root / "audit"


@pytest.fixture
def audit_folder(reference: tuple[Path, Path], tmp_path: Path) -> Path:
    return Path(shutil.copytree(reference[1], tmp_path / "audit"))


def test_audit_creates_every_file_and_can_be_repeated(
    reference: tuple[Path, Path],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset, committed = reference
    # Colab sets this for its own charts. Without matplotlib-inline it stops Matplotlib.
    monkeypatch.setenv("MPLBACKEND", "module://matplotlib_inline.backend_inline")
    folder = tmp_path / "new" / "audit"
    # What an interrupted and an earlier audit leave behind.
    (tmp_path / "new" / "audit.partial").mkdir(parents=True)
    folder.mkdir()
    (folder / "old.txt").write_text("old")

    audit = run_audit(dataset, folder, committed / "audit.json", committed / "splits.json")

    assert missing_audit_files(folder) == []
    assert sorted(path.name for path in folder.parent.iterdir()) == ["audit"]
    assert not (folder / "old.txt").exists()
    assert (folder / "audit.md").read_bytes() == (committed / "audit.md").read_bytes()
    assert audit.report["images"] == 60
    assert "match the repository" in capsys.readouterr().out


def test_a_missing_dataset_is_explained(tmp_path: Path) -> None:
    with pytest.raises(WorkflowError, match="Download the dataset first"):
        run_audit(tmp_path / "nothing", tmp_path / "audit")

    assert not list(tmp_path.iterdir())


def test_an_incomplete_dataset_is_explained(dataset: Path) -> None:
    next((dataset / "train").glob("*.jpg")).unlink()

    with pytest.raises(WorkflowError, match=r"1 of 60 images are missing, for example train/img"):
        check_dataset(dataset)


def test_a_failed_command_shows_its_complete_output() -> None:
    code = "import sys; print('normal text'); print('the reason', file=sys.stderr); sys.exit(3)"

    with pytest.raises(WorkflowError) as error:
        run_captured("The step", python(code))

    for text in ("The step failed with exit code 3", "normal text", "the reason"):
        assert text in str(error.value)


def test_a_long_command_shows_output_and_errors(capsys: pytest.CaptureFixture[str]) -> None:
    run_live("The step", python("print('epoch 1')"))
    with pytest.raises(WorkflowError, match="exit code 1"):
        run_live("The step", python("raise ValueError('the reason')"))

    output = capsys.readouterr().out
    assert "epoch 1" in output
    assert "ValueError: the reason" in output


@pytest.mark.parametrize(
    ("code", "message"),
    [("raise SystemExit('broken')", "broken"), ("print('done')", "files are missing: audit.md")],
)
def test_a_failed_or_empty_audit_keeps_the_earlier_result(
    reference: tuple[Path, Path],
    audit_folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    code: str,
    message: str,
) -> None:
    monkeypatch.setattr(workflow, "steel_defects", lambda *_: python(code))

    with pytest.raises(WorkflowError, match=message):
        run_audit(reference[0], audit_folder)

    assert missing_audit_files(audit_folder) == []


def test_missing_and_empty_report_files_are_found(audit_folder: Path) -> None:
    assert missing_audit_files(audit_folder) == []
    (audit_folder / "audit.md").unlink()
    (audit_folder / "audit_classes.png").write_bytes(b"")
    (audit_folder / "audit-previews" / "class_03_2_hanfeng.png").unlink()

    assert missing_audit_files(audit_folder) == [
        "audit.md",
        "audit_classes.png",
        "audit-previews/class_03_2_hanfeng.png",
    ]


def test_other_numbers_or_splits_are_an_error(
    reference: tuple[Path, Path], audit_folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    committed = reference[1]
    report = json.loads((audit_folder / "audit.json").read_text())
    report["annotations"] -= 1
    (audit_folder / "audit.json").write_text(json.dumps(report))
    splits = SplitFile.load(audit_folder / "splits.json")
    splits.images["train"].append(splits.images["test"].pop())
    splits.save(audit_folder / "splits.json")

    with pytest.raises(WorkflowError) as error:
        compare_audit(audit_folder, committed / "audit.json", committed / "splits.json")

    assert "Annotations: calculated 59, expected 60" in str(error.value)
    assert "1 images of the test split differ" in str(error.value)
    assert "DIFFERENT" in capsys.readouterr().out


def no_command(step: str, command: list[str]) -> None:
    raise AssertionError(f"{step} must not start")


def test_training_needs_a_successful_matching_audit(
    reference: tuple[Path, Path],
    audit_folder: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workflow, "run_live", no_command)
    config = ML / "configs" / "gc10_resnet50.toml"
    audit = Audit(reference[0], audit_folder, {})

    with pytest.raises(WorkflowError, match="has not succeeded"):
        check_ready(None, config, tmp_path, None)
    # These are the splits of the test dataset, not the ones in the repository.
    with pytest.raises(WorkflowError, match="splits of the audit and the repository differ"):
        check_ready(audit, config, tmp_path, None)
    monkeypatch.setattr(workflow, "COMMITTED_SPLITS", reference[1] / "splits.json")
    with pytest.raises(WorkflowError, match="Google Drive is not available"):
        check_ready(audit, config, tmp_path, tmp_path / "drive")
    (audit_folder / "audit.json").unlink()
    with pytest.raises(WorkflowError, match="disappeared: audit.json"):
        check_ready(audit, config, tmp_path, None)


def test_evaluation_needs_a_finished_training(tmp_path: Path) -> None:
    config = ML / "configs" / "gc10_resnet50.toml"
    history = tmp_path / "gc10-resnet50-1333" / "history.json"

    def write(scores: list[float]) -> None:
        history.parent.mkdir(exist_ok=True)
        history.write_text(
            json.dumps([{"epoch": i, "val_map": s} for i, s in enumerate(scores, start=1)])
        )

    with pytest.raises(WorkflowError, match="has not been trained"):
        check_training_finished(config, tmp_path)
    write([0.1, 0.2, 0.3])
    with pytest.raises(WorkflowError, match="not finished: 3 of up to 24"):
        check_training_finished(config, tmp_path)
    write([0.1, 0.3] + [0.2] * 6)
    check_training_finished(config, tmp_path)
    write([epoch / 100 for epoch in range(24)])
    check_training_finished(config, tmp_path)


def cell_with(text: str) -> str:
    """Return the only code cell of the real notebook that contains this text."""
    cells = ["".join(c["source"]) for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]
    (found,) = [cell for cell in cells if text in cell]
    return found


def test_the_notebook_does_not_train_after_a_failed_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(workflow, "run_live", no_command)
    names: dict[str, Any] = {
        "workflow": workflow,
        "ML": ML,
        "DATASET": tmp_path / "nothing",
        "AUDIT_FOLDER": tmp_path / "audit",
        "RUNS": tmp_path / "runs",
        "DRIVE": None,
        "CONFIGS": ["gc10_resnet50"],
        "START_TRAINING": True,
        # An earlier success must not count.
        "AUDIT": Audit(tmp_path, tmp_path, {}),
    }

    with pytest.raises(WorkflowError, match="cannot be used"):
        exec(cell_with("workflow.run_audit("), names)
    assert names["AUDIT"] is None
    # Even if somebody runs the training cell by hand.
    with pytest.raises(WorkflowError, match="has not succeeded"):
        exec(cell_with('"train", file'), names)


@pytest.mark.parametrize("names", [{}, {"AUDIT": None}], ids=["restarted", "failed audit"])
def test_the_report_cell_names_the_missing_audit(
    names: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not a confusing error about a missing audit.md or an unknown name."""
    notebook_tools = types.ModuleType("IPython.display")
    for name in ("Image", "Markdown", "display"):
        setattr(notebook_tools, name, None)
    monkeypatch.setitem(sys.modules, "IPython", types.ModuleType("IPython"))
    monkeypatch.setitem(sys.modules, "IPython.display", notebook_tools)

    with pytest.raises(RuntimeError, match="data audit has not succeeded"):
        exec(cell_with("def show_report"), dict(names))


def test_successful_checks_do_not_start_the_training(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workflow, "run_live", no_command)
    monkeypatch.setattr(workflow, "check_ready", lambda *_: None)
    names: dict[str, Any] = {
        **{"workflow": workflow, "ML": ML, "RUNS": ML, "DRIVE": None, "AUDIT": None},
        **{"CONFIGS": ["gc10_resnet50"], "START_TRAINING": False},
    }

    with pytest.raises(RuntimeError, match="nothing was trained"):
        exec(cell_with('"train", file'), names)


def test_charts_ignore_the_drawing_method_of_a_notebook() -> None:
    """Without the helper, which already sets a safe value for its commands."""
    subprocess.run(
        python("import steel_defects.plots"),
        cwd=ML,
        env={**os.environ, "MPLBACKEND": "module://matplotlib_inline.backend_inline"},
        check=True,
    )


def test_the_notebook_never_ignores_a_failed_command() -> None:
    for cell in NOTEBOOK["cells"]:
        if cell["cell_type"] == "code":
            assert not [line for line in cell["source"] if line.lstrip().startswith(("!", "%"))]


def test_the_notebook_is_safe_by_default() -> None:
    settings: dict[str, Any] = {}
    exec(cell_with("USE_DRIVE = True"), settings)

    assert settings["START_TRAINING"] is False
    # A feature branch would keep Colab on old code after the merge.
    assert settings["BRANCH"] == "main"
    assert settings["USE_DRIVE"] is True
    assert settings["ALLOW_SMOKE_TEST"] is False
    assert settings["RUN_FULL_RESOLUTION"] is False
