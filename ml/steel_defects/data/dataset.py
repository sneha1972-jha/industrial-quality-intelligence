"""PyTorch dataset, augmentation and balanced sampling."""

import math
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import torch
from PIL import Image
from torch import Tensor
from torch.utils.data import DataLoader, Dataset, Sampler
from torchvision.transforms.functional import pil_to_tensor

from steel_defects.data.annotations import (
    Annotation,
    ImageRecord,
    apply_decisions,
    load_records,
)
from steel_defects.data.splits import SplitFile

Target = dict[str, Tensor]
Sample = tuple[Tensor, Target]


def load_image(image: Image.Image) -> Tensor:
    """Convert to three equal grayscale channels with values from 0 to 1.

    The pretrained backbone expects three channels. The detector itself resizes and normalises.
    """
    pixels: Tensor = pil_to_tensor(image.convert("L"))
    return pixels.float().div(255).expand(3, -1, -1).clone()


def make_target(annotations: list[Annotation], image_id: int) -> Target:
    # The reshape gives images without defects the shape (0, 4) that TorchVision needs.
    boxes = torch.tensor([item.box for item in annotations], dtype=torch.float32).reshape(-1, 4)
    return {
        "boxes": boxes,
        "labels": torch.tensor([item.class_id for item in annotations], dtype=torch.int64),
        "image_id": torch.tensor(image_id),
    }


def augment(image: Tensor, target: Target) -> Sample:
    """Mirror the image and vary its lighting a little.

    Rotation, cropping, stretching and blurring are left out on purpose: they change the shape,
    direction or texture that distinguishes the defects.
    """
    height, width = image.shape[-2:]
    boxes = target["boxes"].clone()
    if torch.rand(()) < 0.5:
        image = image.flip(-1)
        boxes[:, [0, 2]] = width - boxes[:, [2, 0]]
    if torch.rand(()) < 0.5:
        image = image.flip(-2)
        boxes[:, [1, 3]] = height - boxes[:, [3, 1]]
    contrast, brightness = torch.empty(2).uniform_(-1, 1) * torch.tensor([0.15, 0.10])
    mean = image.mean()
    image = ((image - mean) * (1 + contrast) + mean + brightness).clamp(0, 1)
    return image, {**target, "boxes": boxes}


class SteelDataset(Dataset[Sample]):
    def __init__(self, root: Path, records: list[ImageRecord], training: bool = False) -> None:
        self.root = root
        self.records = records
        self.training = training

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, index: int) -> Sample:
        record = self.records[index]
        with Image.open(self.root / record.path) as file:
            image = load_image(file)
        if image.shape[-2:] != (record.height, record.width):
            raise ValueError(f"{record.path} does not have the size given in the annotations")
        target = make_target(record.annotations, index)
        return augment(image, target) if self.training else (image, target)


def split_records(root: Path, splits: SplitFile, split: str) -> list[ImageRecord]:
    """Return the images of one split with the audit's decisions applied to their boxes."""
    wanted = set(splits.images[split])
    excluded = {item.item for item in splits.excluded_annotations}
    clipped = set(splits.clipped_annotations)
    records = [record for record in load_records(root) if record.path in wanted]
    if len(records) != len(wanted):
        raise ValueError(f"{len(wanted) - len(records)} images of the {split} split are missing")
    return [apply_decisions(record, excluded, clipped) for record in records]


def repeat_factors(records: list[ImageRecord], threshold: float) -> list[float]:
    """How often each image is shown per epoch, so that rare defects are seen more often.

    This is the method of the LVIS paper: classes in less than `threshold` of all images are
    repeated, by the square root of what is missing. An image follows its rarest class.
    """
    images = Counter(c for record in records for c in {a.class_id for a in record.annotations})
    factor = {
        class_id: max(1.0, math.sqrt(threshold * len(records) / count))
        for class_id, count in images.items()
    }
    return [max((factor[a.class_id] for a in r.annotations), default=1.0) for r in records]


class BalancedSampler(Sampler[int]):
    """Shuffles the images and repeats the rare ones. The order depends only on seed and epoch."""

    def __init__(self, factors: list[float], seed: int) -> None:
        self.factors = torch.tensor(factors, dtype=torch.float64)
        self.seed = seed
        self.epoch = 0

    def _indices(self) -> list[int]:
        generator = torch.Generator().manual_seed(self.seed + self.epoch)
        whole = self.factors.floor()
        # A factor of 1.3 means: once always, and a second time in 30% of the epochs.
        extra = torch.rand(len(self.factors), generator=generator) < self.factors - whole
        indices = torch.repeat_interleave((whole + extra).long())
        return indices[torch.randperm(len(indices), generator=generator)].tolist()

    def __iter__(self) -> Iterator[int]:
        return iter(self._indices())

    def __len__(self) -> int:
        return len(self._indices())


def collate(samples: list[Sample]) -> tuple[list[Tensor], list[Target]]:
    """Keep images in a list, because TorchVision detectors accept different sizes."""
    images, targets = zip(*samples, strict=True)
    return list(images), list(targets)


def make_loader(
    dataset: SteelDataset, batch_size: int, workers: int, sampler: Sampler[int] | None = None
) -> DataLoader[Sample]:
    return DataLoader(
        dataset,
        batch_size=batch_size,
        sampler=sampler,
        num_workers=workers,
        collate_fn=collate,
        pin_memory=torch.cuda.is_available(),
    )
