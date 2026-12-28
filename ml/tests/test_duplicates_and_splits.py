from pathlib import Path

import numpy as np
import pytest
from conftest import image_name
from PIL import Image, ImageEnhance

from steel_defects.data.duplicates import (
    coil_of,
    exact_duplicates,
    fingerprint,
    group_images,
    near_duplicates,
)
from steel_defects.data.splits import Exclusion, SplitFile, check_no_leakage, split_groups


def pattern(seed: int) -> Image.Image:
    blocks = np.random.default_rng(seed).integers(0, 255, (8, 16), np.uint8)
    return Image.fromarray(blocks).resize((256, 128), Image.Resampling.BICUBIC)


def test_finds_exact_and_near_duplicates_only() -> None:
    original = pattern(1)
    prints = {
        "a": fingerprint(b"1", original),
        "b": fingerprint(b"1", original),
        "brighter": fingerprint(b"2", ImageEnhance.Brightness(original).enhance(1.1)),
        "other": fingerprint(b"3", pattern(2)),
    }

    assert exact_duplicates(prints) == [["a", "b"]]
    pairs = near_duplicates(prints, max_distance=6, min_correlation=0.95)
    assert set(pairs) == {("a", "b"), ("a", "brighter"), ("b", "brighter")}


def test_reads_the_coil_from_the_name() -> None:
    assert coil_of("train/img_02_425507000_00931_jpg.rf.2ce782b0.jpg") == "425507000"
    assert coil_of("img_03_SIS001540_00771_jpg.rf.2ca5852c.jpg") == "SIS001540"
    with pytest.raises(ValueError, match="Unexpected image name"):
        coil_of("train/photo.jpg")


def test_groups_coils_and_duplicates_across_coils() -> None:
    a1, a2 = image_name(1, 1), image_name(1, 2, camera=4)
    b, c = image_name(2), image_name(3)

    assert group_images([a1, a2, b, c], []) == sorted([sorted([a1, a2]), [b], [c]])
    # A duplicate joins everything that belongs to both coils.
    assert group_images([a1, a2, b, c], [(a2, b)]) == sorted([sorted([a1, a2, b]), [c]])


def make_groups() -> tuple[list[list[str]], dict[str, set[int]]]:
    groups = [[f"{g}-{i}" for i in range(1 + g % 7)] for g in range(120)]
    # Class 2 is rare: only every tenth group has it.
    classes = {
        path: {1, 2} if g % 10 == 0 else {1} for g, group in enumerate(groups) for path in group
    }
    return groups, classes


def test_splits_keep_groups_whole_and_reach_the_target_shares() -> None:
    groups, classes = make_groups()

    images = split_groups(groups, classes, seed=1, attempts=50)

    check_no_leakage(images, groups)
    assert sorted(sum(images.values(), [])) == sorted(classes)
    rare = [path for path in classes if 2 in classes[path]]
    for split, share in (("train", 0.70), ("val", 0.15), ("test", 0.15)):
        assert len(images[split]) / len(classes) == pytest.approx(share, abs=0.03)
        assert len(set(rare) & set(images[split])) / len(rare) == pytest.approx(share, abs=0.08)


def test_the_same_seed_gives_the_same_splits() -> None:
    groups, classes = make_groups()

    first = split_groups(groups, classes, seed=1, attempts=5)
    assert split_groups(groups, classes, seed=1, attempts=5) == first
    assert split_groups(groups, classes, seed=2, attempts=5) != first


def test_leakage_is_an_error() -> None:
    with pytest.raises(ValueError, match="is divided between"):
        check_no_leakage({"train": ["a"], "val": [], "test": ["b"]}, [["a", "b"]])
    with pytest.raises(ValueError, match="appears twice"):
        check_no_leakage({"train": ["a"], "test": ["a"]}, [["a"]])


def test_split_file_can_be_saved_and_loaded(tmp_path: Path) -> None:
    splits = SplitFile(
        "revision", 1, {"train": ["a"]}, [Exclusion("b", "why")], [Exclusion("c", "bad")], ["d"]
    )
    splits.save(tmp_path / "splits.json")

    assert SplitFile.load(tmp_path / "splits.json") == splits
