"""Check all conditions for a real training without starting it."""

import shutil
from collections.abc import Callable
from pathlib import Path

import torch

from steel_defects.classes import CLASSES
from steel_defects.config import Config
from steel_defects.data.annotations import box_problem
from steel_defects.data.dataset import SteelDataset, split_records
from steel_defects.data.duplicates import coil_of
from steel_defects.data.splits import SplitFile
from steel_defects.training.checkpoint import load_checkpoint, save_checkpoint
from steel_defects.training.train import LAST, check_same_run

# Two checkpoints, the package and the temporary copy that exists while saving.
NEEDED_SPACE_GB = 1.5


def check_configuration(config: Config) -> str:
    if config.limit_images or not config.pretrained:
        raise ValueError(f"{config.name} is only a smoke test")
    return f"{config.name}, {config.architecture}, {config.epochs} epochs at most"


def check_gpu() -> str:
    if not torch.cuda.is_available():
        raise ValueError("no GPU. Select Runtime > Change runtime type > T4 GPU")
    memory = torch.cuda.get_device_properties(0).total_memory / 1e9
    return f"{torch.cuda.get_device_name()}, {memory:.1f} GB"


def check_splits(splits: SplitFile) -> str:
    coils = {split: {coil_of(path) for path in paths} for split, paths in splits.images.items()}
    if set(coils) != {"train", "val", "test"} or not all(coils.values()):
        raise ValueError("a split is missing or empty")
    if sum(map(len, coils.values())) != len(set.union(*coils.values())):
        raise ValueError("a steel coil is in more than one split")
    return ", ".join(f"{split} {len(paths):,}" for split, paths in splits.images.items())


def check_boxes(dataset: Path, splits: SplitFile) -> str:
    """Loading the records also compares the class names and IDs with the source."""
    count = 0
    for split in splits.images:
        for record in split_records(dataset, splits, split):
            for item in record.annotations:
                problem = box_problem(item.class_id, item.box, record.width, record.height)
                if problem:
                    raise ValueError(f"box {item.id}: {problem}")
                count += 1
    image, _ = SteelDataset(dataset, split_records(dataset, splits, "train"))[0]
    return f"{count:,} valid boxes, {len(CLASSES)} classes, images {tuple(image.shape)}"


def check_checkpoints(run: Path, config: Config, splits: SplitFile) -> str:
    """Save and load a small file, and look at an interrupted training."""
    probe = run / "readiness.pt"
    save_checkpoint(probe, {"value": torch.arange(3)})
    try:
        if not torch.equal(load_checkpoint(probe)["value"], torch.arange(3)):
            raise ValueError(f"a file saved in {run} was changed")
    finally:
        probe.unlink()
    free = shutil.disk_usage(run).free / 1e9
    if free < NEEDED_SPACE_GB:
        raise ValueError(f"only {free:.1f} GB free, {NEEDED_SPACE_GB} GB are needed")
    if not (run / LAST).is_file():
        return f"new training in {run}, {free:.0f} GB free"
    state = load_checkpoint(run / LAST)
    check_same_run(state, config, splits)
    return f"continues after epoch {len(state['history'])} in {run}, {free:.0f} GB free"


def check(config: Config, splits: SplitFile, dataset: Path, run: Path) -> bool:
    """Print every result and return whether the training can start."""
    checks: tuple[tuple[str, Callable[[], str]], ...] = (
        ("Configuration", lambda: check_configuration(config)),
        ("GPU", check_gpu),
        ("Splits without shared coils", lambda: check_splits(splits)),
        ("Boxes and classes", lambda: check_boxes(dataset, splits)),
        ("Checkpoints", lambda: check_checkpoints(run, config, splits)),
    )
    ready = True
    for name, action in checks:
        try:
            print(f"OK      {name}: {action()}")
        except (OSError, RuntimeError, ValueError) as error:
            print(f"FAILED  {name}: {error}")
            ready = False
    print("Ready for training." if ready else "Not ready. Nothing was trained.")
    return ready
