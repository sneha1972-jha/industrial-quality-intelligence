"""Safe steps for the Colab notebook: every failed step stops the notebook with its reason.

Colab continues after a failed "!command", so the next cell then fails with a misleading error.
This module only uses Python's standard library, because it runs inside the notebook itself.
"""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from steel_defects.classes import CLASSES
from steel_defects.config import Config
from steel_defects.data.annotations import load_records
from steel_defects.data.splits import SplitFile

ML_FOLDER = Path(__file__).resolve().parents[1]
COMMITTED_SPLITS = ML_FOLDER / "splits" / "gc10-det-v5.json"
COMMITTED_AUDIT = ML_FOLDER / "reports" / "audit.json"

SPLIT_FILE = "splits.json"
PREVIEWS = "audit-previews"
AUDIT_FILES = ("audit.md", "audit.json", "audit_classes.png", "audit_box_sizes.png", SPLIT_FILE)


class WorkflowError(RuntimeError):
    """A step failed. The message explains it to the person running the notebook."""


def command_environment() -> dict[str, str]:
    """Colab tells Matplotlib to draw inside the notebook, which other programs cannot do."""
    return {**os.environ, "MPLBACKEND": "Agg", "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}


def run_captured(step: str, command: list[str]) -> str:
    """Run a command, return its output, and show the complete output if it fails."""
    result = subprocess.run(
        command,
        cwd=ML_FOLDER,
        env=command_environment(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise WorkflowError(
            f"{step} failed with exit code {result.returncode}.\n"
            f"Command: {' '.join(command)}\n"
            f"--- Output ---\n{result.stdout or '(empty)'}\n"
            f"--- Errors ---\n{result.stderr or '(empty)'}"
        )
    return result.stdout + result.stderr


def run_live(step: str, command: list[str]) -> None:
    """Run a long command and show its output, including errors, while it works."""
    with subprocess.Popen(
        command,
        cwd=ML_FOLDER,
        env=command_environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    ) as process:
        assert process.stdout is not None
        try:
            for line in process.stdout:
                print(line, end="", flush=True)
        except KeyboardInterrupt:
            # The stop button of the notebook must also stop the program.
            process.terminate()
            raise
    if process.returncode != 0:
        raise WorkflowError(
            f"{step} failed with exit code {process.returncode}. The reason is in the output above."
        )


def steel_defects(*arguments: str | Path) -> list[str]:
    return [sys.executable, "-m", "steel_defects", *map(str, arguments)]


def check_dataset(dataset: Path) -> None:
    """Make sure that both annotation files and all their images exist."""
    try:
        records = load_records(dataset)
    except (FileNotFoundError, ValueError) as error:
        raise WorkflowError(f"The dataset in {dataset} cannot be used: {error}") from error
    missing = [record.path for record in records if not (dataset / record.path).is_file()]
    if missing:
        raise WorkflowError(
            f"The dataset is incomplete: {len(missing)} of {len(records)} images are missing, "
            f"for example {missing[0]}. Run the dataset cell again; finished files are kept."
        )
    print(f"Dataset: {dataset}, all {len(records):,} images are present")


def download(dataset: Path) -> None:
    dataset.mkdir(parents=True, exist_ok=True)
    run_live("The dataset download", steel_defects("--dataset", dataset, "download"))
    check_dataset(dataset)


def missing_audit_files(folder: Path) -> list[str]:
    missing = [name for name in AUDIT_FILES if not _has_content(folder / name)]
    previews = [f"{PREVIEWS}/class_{c.id:02}_{c.name}.png" for c in CLASSES]
    return missing + [name for name in previews if not _has_content(folder / name)]


def _has_content(file: Path) -> bool:
    return file.is_file() and file.stat().st_size > 0


@dataclass(frozen=True)
class Audit:
    """The result of a successful audit. Training is only possible with one."""

    dataset: Path
    folder: Path
    report: dict[str, Any]


def summarise(report: dict[str, Any]) -> dict[str, Any]:
    """The numbers that must be the same for everybody who uses this dataset."""
    classes = report["classes"].values()
    summary = {
        "Dataset revision": report["dataset_revision"],
        "Images": report["images"],
        "Annotations": report["annotations"],
        "Unreadable images": report["unreadable_images"],
        "Excluded images": len(report["excluded_images"]),
        "Excluded boxes": len(report["excluded_annotations"]),
        "Coils": report["coils"],
        "Groups": report["groups"],
    }
    for split, title in (("train", "Training"), ("val", "Validation"), ("test", "Test")):
        summary[f"{title} images"] = report["splits"][split]
        summary[f"{title} boxes"] = sum(c["boxes_per_split"][split] for c in classes)
    for c in classes:
        summary[f"Boxes of {c['name']}"] = c["boxes"]
    return summary


def compare_audit(folder: Path, committed_audit: Path, committed_splits: Path) -> dict[str, Any]:
    """Compare the calculated audit with the one in the repository and explain differences."""
    report: dict[str, Any] = json.loads((folder / "audit.json").read_text(encoding="utf-8"))
    actual = summarise(report)
    expected = summarise(json.loads(committed_audit.read_text(encoding="utf-8")))
    problems = []
    print(f"{'Check':<26}{'Calculated':>12}{'Repository':>12}")
    for name in {**expected, **actual}:
        same = actual.get(name) == expected.get(name)
        values = [str(source.get(name))[:10] for source in (actual, expected)]
        print(f"{name:<26}{values[0]:>12}{values[1]:>12}{'' if same else '  DIFFERENT'}")
        if not same:
            problems.append(f"{name}: calculated {actual.get(name)}, expected {expected.get(name)}")

    calculated, committed = SplitFile.load(folder / SPLIT_FILE), SplitFile.load(committed_splits)
    if calculated != committed:
        for split, paths in committed.images.items():
            moved = set(calculated.images.get(split, [])) ^ set(paths)
            if moved:
                problems.append(f"{len(moved)} images of the {split} split differ")
        problems.append("The calculated splits are not the splits in the repository")
    if problems:
        raise WorkflowError(
            "The audit does not match the repository. Do not train with this data.\n- "
            + "\n- ".join(problems)
        )
    print("The audit and all splits match the repository.")
    return report


def print_warnings(report: dict[str, Any]) -> None:
    """Show what a person should know. None of this stops the training."""
    print("\nFor your information:")
    for item in report["excluded_images"] + report["excluded_annotations"]:
        print(f"- Excluded: {item['item']}: {item['reason']}")
    for item in report["suspicious"]:
        print(f"- To check: {item['kind']}: {item['image']}")
    print(f"- The most common class has {report['imbalance']} times as many boxes as the rarest")


def run_audit(
    dataset: Path,
    folder: Path,
    committed_audit: Path = COMMITTED_AUDIT,
    committed_splits: Path = COMMITTED_SPLITS,
) -> Audit:
    """Audit the dataset, check the result, and only then replace an earlier result."""
    check_dataset(dataset)
    # An interrupted or failed audit leaves only this temporary folder behind.
    partial = folder.with_name(folder.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    output = run_captured(
        "The data audit",
        steel_defects(
            *("--dataset", dataset, "--splits", partial / SPLIT_FILE, "--runs", partial),
            *("audit", "--reports", partial),
        ),
    )
    missing = missing_audit_files(partial)
    if missing:
        raise WorkflowError(
            "The data audit ended without an error, but these files are missing: "
            f"{', '.join(missing)}\n--- Output ---\n{output}"
        )
    report = compare_audit(partial, committed_audit, committed_splits)
    if folder.exists():
        shutil.rmtree(folder)
    partial.replace(folder)
    print_warnings(report)
    print(f"\nReports: {folder}")
    return Audit(dataset, folder, report)


def check_ready(audit: Audit | None, config: Path, runs: Path, drive: Path | None) -> None:
    """Check everything that the training needs. Call this directly before the training."""
    if audit is None:
        raise WorkflowError("The data audit has not succeeded. Run the audit cell again.")
    missing = missing_audit_files(audit.folder)
    if missing:
        raise WorkflowError(f"Audit files have disappeared: {', '.join(missing)}")
    if SplitFile.load(audit.folder / SPLIT_FILE) != SplitFile.load(COMMITTED_SPLITS):
        raise WorkflowError("The splits of the audit and the repository differ")
    if drive is not None and not drive.is_dir():
        raise WorkflowError(f"Google Drive is not available at {drive}. Run the Drive cell again.")
    run_live(
        "The readiness check",
        steel_defects("--dataset", audit.dataset, "--runs", runs, "check", config),
    )


def check_training_finished(config_file: Path, runs: Path) -> None:
    """The test images may only be used after the best model was chosen."""
    config = Config.load(config_file)
    file = runs / config.name / "history.json"
    if not file.is_file():
        raise WorkflowError(f"{config.name} has not been trained")
    history = json.loads(file.read_text(encoding="utf-8"))
    best = max(history, key=lambda entry: entry["val_map"])["epoch"]
    if len(history) < config.epochs and len(history) - best < config.patience:
        raise WorkflowError(
            f"The training of {config.name} is not finished: {len(history)} of up to "
            f"{config.epochs} epochs. Run the training cell again to continue."
        )
    print(f"{config.name}: finished after {len(history)} epochs, best epoch {best}")
