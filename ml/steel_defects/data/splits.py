"""Divide the images into training, validation and test sets without leakage."""

import json
import random
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

SPLIT_SHARES = {"train": 0.70, "val": 0.15, "test": 0.15}


@dataclass(frozen=True)
class Exclusion:
    # Image path or annotation ID.
    item: str
    reason: str


@dataclass
class SplitFile:
    """Everything needed to rebuild the same three datasets."""

    dataset_revision: str
    seed: int
    images: dict[str, list[str]]
    excluded_images: list[Exclusion]
    excluded_annotations: list[Exclusion]
    clipped_annotations: list[str]

    def save(self, file: Path) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(asdict(self), indent=1) + "\n", encoding="utf-8", newline="\n")

    @classmethod
    def load(cls, file: Path) -> "SplitFile":
        content = json.loads(file.read_text(encoding="utf-8"))
        for key in ("excluded_images", "excluded_annotations"):
            content[key] = [Exclusion(**item) for item in content[key]]
        return cls(**content)


def _deviation(counts: dict[str, Counter[int]], totals: Counter[int]) -> float:
    """How far the splits are from their target shares. Key 0 counts the images.

    Every class weighs the same, so rare classes are spread as carefully as common ones.
    """
    return sum(
        (counts[split][key] / total - share) ** 2
        for split, share in SPLIT_SHARES.items()
        for key, total in totals.items()
    )


def split_groups(
    groups: list[list[str]], classes: dict[str, set[int]], seed: int, attempts: int = 300
) -> dict[str, list[str]]:
    """Assign whole groups to splits, close to 70/15/15 for the images and for every class.

    Each attempt places the groups in a random order, large ones first, where they fit best.
    The best attempt wins.
    """
    contents = []
    for group in groups:
        content = Counter({0: len(group)})
        for path in group:
            content.update(classes[path])
        contents.append(content)
    totals: Counter[int] = sum(contents, Counter())
    generator = random.Random(seed)
    best: tuple[float, list[str]] | None = None
    for _ in range(attempts):
        order = sorted(
            range(len(groups)), key=lambda i: len(groups[i]) * generator.uniform(0.5, 1.5)
        )
        counts: dict[str, Counter[int]] = {split: Counter() for split in SPLIT_SHARES}
        chosen = [""] * len(groups)
        for index in reversed(order):
            content = contents[index]
            # The split that is furthest below its target for what this group contains.
            split = max(
                SPLIT_SHARES,
                key=lambda name: sum(
                    amount
                    * (1 - counts[name][key] / (SPLIT_SHARES[name] * totals[key]))
                    / totals[key]
                    for key, amount in content.items()
                ),
            )
            counts[split].update(content)
            chosen[index] = split
        deviation = _deviation(counts, totals)
        if best is None or deviation < best[0]:
            best = deviation, chosen
    assert best is not None
    return {
        split: sorted(
            path
            for group, name in zip(groups, best[1], strict=True)
            if name == split
            for path in group
        )
        for split in SPLIT_SHARES
    }


def check_no_leakage(images: dict[str, list[str]], groups: list[list[str]]) -> None:
    """Fail if an image or a group appears in more than one split."""
    split_of: dict[str, str] = {}
    for split, paths in images.items():
        for path in paths:
            if path in split_of:
                raise ValueError(f"{path} appears twice")
            split_of[path] = split
    for group in groups:
        splits = {split_of[path] for path in group if path in split_of}
        if len(splits) > 1:
            raise ValueError(f"The group of {group[0]} is divided between {sorted(splits)}")
