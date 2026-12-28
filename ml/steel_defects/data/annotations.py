"""Read COCO annotations and check every bounding box."""

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from steel_defects.classes import CLASS_BY_ID, check_categories
from steel_defects.data.download import ANNOTATION_FILE, SOURCE_FOLDERS

# (x1, y1, x2, y2) in pixels of the original image.
Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Annotation:
    # Source folder and COCO ID, such as "train:17", because IDs repeat between the folders.
    id: str
    class_id: int
    box: Box


@dataclass
class ImageRecord:
    # Path inside the dataset folder, such as "train/img_01.jpg".
    path: str
    width: int
    height: int
    annotations: list[Annotation] = field(default_factory=list)


def to_corners(coco_box: list[float]) -> Box:
    """Convert COCO's [x, y, width, height]."""
    x, y, width, height = map(float, coco_box)
    return x, y, x + width, y + height


def box_problem(class_id: int, box: Box, width: int, height: int) -> str | None:
    """Say why a box cannot be used as it is, or return None."""
    x1, y1, x2, y2 = box
    if class_id not in CLASS_BY_ID:
        return "unknown class"
    if not all(map(math.isfinite, box)):
        return "not a number"
    if x2 <= x1 or y2 <= y1:
        return "no area"
    if x2 <= 0 or y2 <= 0 or x1 >= width or y1 >= height:
        return "outside the image"
    if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
        return "partly outside the image"
    return None


def clip_box(box: Box, width: int, height: int) -> Box:
    x1, y1, x2, y2 = box
    return max(x1, 0.0), max(y1, 0.0), min(x2, float(width)), min(y2, float(height))


def apply_decisions(record: ImageRecord, excluded: set[str], clipped: set[str]) -> ImageRecord:
    """Return the image without its excluded boxes and with clipped boxes cut at the edge."""
    kept = [
        Annotation(item.id, item.class_id, clip_box(item.box, record.width, record.height))
        if item.id in clipped
        else item
        for item in record.annotations
        if item.id not in excluded
    ]
    return ImageRecord(record.path, record.width, record.height, kept)


def parse_coco(content: dict, folder: str) -> list[ImageRecord]:
    """Convert one COCO file. Boxes are not repaired or removed here; that is the audit's job."""
    check_categories(content["categories"])
    records = {
        image["id"]: ImageRecord(f"{folder}/{image['file_name']}", image["width"], image["height"])
        for image in content["images"]
    }
    if len(records) != len(content["images"]):
        raise ValueError(f"{folder}: image IDs are not unique")
    for item in content["annotations"]:
        if item["image_id"] not in records:
            raise ValueError(f"{folder}: annotation {item['id']} refers to an unknown image")
        if len(item["bbox"]) != 4:
            raise ValueError(f"{folder}: annotation {item['id']} does not have four numbers")
        records[item["image_id"]].annotations.append(
            Annotation(f"{folder}:{item['id']}", item["category_id"], to_corners(item["bbox"]))
        )
    return list(records.values())


def load_records(dataset: Path) -> list[ImageRecord]:
    """Read all images. The publisher's own train/test division is not used."""
    records = []
    for folder in SOURCE_FOLDERS:
        file = dataset / folder / ANNOTATION_FILE
        if not file.is_file():
            raise FileNotFoundError(f"{file} is missing. Download the dataset first.")
        records += parse_coco(json.loads(file.read_text(encoding="utf-8")), folder)
    return sorted(records, key=lambda record: record.path)
