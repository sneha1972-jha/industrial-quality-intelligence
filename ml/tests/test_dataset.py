from pathlib import Path

import pytest
import torch
from conftest import record
from torch import Tensor

from steel_defects.data.dataset import (
    BalancedSampler,
    SteelDataset,
    augment,
    collate,
    make_target,
    repeat_factors,
    split_records,
)
from steel_defects.data.splits import SplitFile


def test_images_and_boxes_have_the_format_torchvision_needs(
    audited: tuple[Path, dict, SplitFile],
) -> None:
    root, _, splits = audited
    data = SteelDataset(root, split_records(root, splits, "train"))

    image, target = data[0]

    assert image.shape == (3, 64, 128)
    assert image.dtype == torch.float32
    assert 0 <= image.min() and image.max() <= 1 and image.max() > 0.5
    assert torch.equal(image[0], image[1]) and torch.equal(image[0], image[2])
    assert target["boxes"].shape == (1, 4)
    assert target["labels"].dtype == torch.int64
    assert target["labels"][0] == data.records[0].annotations[0].class_id


def test_an_image_without_defects_has_empty_boxes() -> None:
    target = make_target([], 0)

    assert target["boxes"].shape == (0, 4)
    assert target["labels"].shape == (0,)
    _, flipped = augment(torch.rand(3, 10, 20), target)
    assert flipped["boxes"].shape == (0, 4)


def test_boxes_follow_the_defect_when_the_image_is_mirrored() -> None:
    image = torch.zeros(3, 20, 40)
    image[:, 3:8, 5:15] = 1
    target = make_target(record((1, (5, 3, 15, 8))).annotations, 0)
    seen = set()
    for seed in range(20):
        torch.manual_seed(seed)
        changed, result = augment(image, target)
        x1, y1, x2, y2 = (int(value) for value in result["boxes"][0])
        inside: Tensor = changed[:, y1:y2, x1:x2]
        assert inside.shape == (3, 5, 10)
        assert inside.min() > changed[:, 10, 20].max()
        seen.add((x1, y1))
    assert seen == {(5, 3), (25, 3), (5, 12), (25, 12)}
    # The original must stay unchanged for the next epoch.
    assert target["boxes"].tolist() == [[5, 3, 15, 8]]


def test_rare_classes_are_shown_more_often() -> None:
    records = [record((1, (0, 0, 9, 9))) for _ in range(99)] + [record((2, (0, 0, 9, 9)))]

    factors = repeat_factors(records, threshold=0.04)

    assert factors[:99] == [1.0] * 99
    assert factors[99] == pytest.approx(2.0)
    assert repeat_factors(records, threshold=0) == [1.0] * 100
    assert repeat_factors([record()], threshold=0.1) == [1.0]


def test_the_order_depends_only_on_seed_and_epoch() -> None:
    first, second = (
        BalancedSampler([1.0, 1.0, 2.5, 1.0], 1),
        BalancedSampler([1.0, 1.0, 2.5, 1.0], 1),
    )
    first.epoch = second.epoch = 3

    assert list(first) == list(second)
    assert len(first) == len(list(first))
    assert set(first) == {0, 1, 2, 3}
    assert list(first).count(2) in (2, 3)
    orders = set()
    for epoch in range(6):
        first.epoch = epoch
        orders.add(tuple(first))
    assert len(orders) > 1


def test_refuses_images_that_are_missing_or_have_another_size(
    audited: tuple[Path, dict, SplitFile],
) -> None:
    root, _, splits = audited
    wrong = SplitFile("r", 1, {"train": ["train/unknown.jpg"]}, [], [], [])
    with pytest.raises(ValueError, match="1 images of the train split are missing"):
        split_records(root, wrong, "train")

    records = split_records(root, splits, "train")
    records[0].width = 999
    with pytest.raises(ValueError, match="size given"):
        SteelDataset(root, records)[0]


def test_batches_keep_images_of_different_sizes() -> None:
    samples = [
        (torch.rand(3, 10, 10), make_target([], 0)),
        (torch.rand(3, 20, 10), make_target([], 1)),
    ]

    images, targets = collate(samples)

    assert [image.shape[1] for image in images] == [10, 20]
    assert len(targets) == 2
