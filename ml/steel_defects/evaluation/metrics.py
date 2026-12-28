"""Detection quality: average precision, precision, recall and confusion between classes."""

import contextlib
import io
from collections.abc import Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pycocotools.coco import COCO
from pycocotools.cocoeval import COCOeval

from steel_defects.classes import CLASSES, NUM_LABELS
from steel_defects.data.annotations import Annotation, ImageRecord
from steel_defects.evaluation.predict import Detections

# A detection counts as correct when it overlaps the defect at least this much.
MATCH_IOU = 0.5


def _mean(values: NDArray[np.float64]) -> float | None:
    """COCO marks values that cannot be calculated, such as a class without defects, with -1."""
    valid = values[values > -1]
    return float(valid.mean()) if valid.size else None


def average_precision(
    records: Sequence[ImageRecord], detections: Sequence[Detections]
) -> dict[str, Any]:
    """Calculate mAP with the official COCO tool.

    `map` is the mean over IoU 0.50 to 0.95, `map_50` uses IoU 0.50 only. Classes without any
    defect in these images are None and do not count in the mean.
    """
    if len(records) != len(detections):
        raise ValueError("Every image needs exactly one set of detections")
    truth: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    for image_id, (record, found) in enumerate(zip(records, detections, strict=True), start=1):
        for item in record.annotations:
            x1, y1, x2, y2 = item.box
            truth.append(
                {
                    "id": len(truth) + 1,
                    "image_id": image_id,
                    "category_id": item.class_id,
                    "bbox": [x1, y1, x2 - x1, y2 - y1],
                    "area": (x2 - x1) * (y2 - y1),
                    "iscrowd": 0,
                }
            )
        for box, score, class_id in zip(
            found.boxes.tolist(), found.scores.tolist(), found.class_ids.tolist(), strict=True
        ):
            x1, y1, x2, y2 = box
            results.append(
                {
                    "image_id": image_id,
                    "category_id": class_id,
                    "bbox": [x1, y1, x2 - x1, y2 - y1],
                    "score": score,
                }
            )
    present = {item["category_id"] for item in truth}
    if not results or not truth:
        # The COCO tool cannot handle an empty list.
        zero = {c.id: 0.0 if c.id in present else None for c in CLASSES}
        return {
            "map": 0.0,
            "map_50": 0.0,
            "per_class": {i: {"ap": value, "ap_50": value} for i, value in zero.items()},
        }
    coco = COCO()
    coco.dataset = {
        "info": {},
        "images": [{"id": i + 1} for i in range(len(records))],
        "categories": [{"id": c.id, "name": c.name} for c in CLASSES],
        "annotations": truth,
    }
    with contextlib.redirect_stdout(io.StringIO()):
        coco.createIndex()
        evaluation = COCOeval(coco, coco.loadRes(results), "bbox")
        evaluation.evaluate()
        evaluation.accumulate()
    # Axes: IoU threshold, recall, class, object size (0 = all), detections per image (-1 = 100).
    precision = evaluation.eval["precision"][:, :, :, 0, -1]
    return {
        "map": _mean(precision) or 0.0,
        "map_50": _mean(precision[0]) or 0.0,
        "per_class": {
            c.id: {"ap": _mean(precision[:, :, i]), "ap_50": _mean(precision[0, :, i])}
            for i, c in enumerate(CLASSES)
        },
    }


def iou_matrix(first: NDArray[np.float64], second: NDArray[np.float64]) -> NDArray[np.float64]:
    """Overlap of every box in `first` with every box in `second`, from 0 to 1."""
    first, second = first.reshape(-1, 4), second.reshape(-1, 4)
    top_left = np.maximum(first[:, None, :2], second[None, :, :2])
    bottom_right = np.minimum(first[:, None, 2:], second[None, :, 2:])
    shared = np.clip(bottom_right - top_left, 0, None).prod(axis=2)
    areas = [(boxes[:, 2:] - boxes[:, :2]).prod(axis=1) for boxes in (first, second)]
    union = areas[0][:, None] + areas[1][None, :] - shared
    overlaps: NDArray[np.float64] = np.divide(
        shared, union, out=np.zeros_like(shared), where=union > 0
    )
    return overlaps


def match(
    annotations: Sequence[Annotation], found: Detections, same_class: bool = True
) -> list[int | None]:
    """Return the index of the matching annotation for every detection.

    The best score chooses first. Each defect can be found only once, so a second detection of
    the same defect is a false positive.
    """
    boxes = np.array([item.box for item in annotations], np.float64)
    overlaps = iou_matrix(found.boxes, boxes)
    if same_class and annotations:
        overlaps[found.class_ids[:, None] != np.array([a.class_id for a in annotations])] = 0
    matches: list[int | None] = []
    for row in overlaps:
        index = int(row.argmax()) if row.size else -1
        if index >= 0 and row[index] >= MATCH_IOU:
            matches.append(index)
            overlaps[:, index] = 0
        else:
            matches.append(None)
    return matches


def _rates(correct: int, false_positives: int, missed: int) -> dict[str, Any]:
    found, defects = correct + false_positives, correct + missed
    return {
        "true_positives": correct,
        "false_positives": false_positives,
        "false_negatives": missed,
        # None instead of 0 when nothing was found or there was nothing to find.
        "precision": correct / found if found else None,
        "recall": correct / defects if defects else None,
        "f1": 2 * correct / (found + defects) if found + defects else None,
    }


def precision_recall(
    records: Sequence[ImageRecord], detections: Sequence[Detections], confidence: float
) -> dict[str, Any]:
    """Count correct, wrong and missed detections at one confidence threshold."""
    counts = np.zeros((NUM_LABELS, 3), int)
    for record, everything in zip(records, detections, strict=True):
        found = everything.above(confidence)
        matches = match(record.annotations, found)
        for class_id, index in zip(found.class_ids, matches, strict=True):
            counts[class_id, 0 if index is not None else 1] += 1
        for index, item in enumerate(record.annotations):
            counts[item.class_id, 2] += index not in matches
    return {
        "overall": _rates(*counts.sum(axis=0).tolist()),
        "per_class": {c.id: _rates(*counts[c.id].tolist()) for c in CLASSES},
    }


def choose_confidence(
    records: Sequence[ImageRecord], detections: Sequence[Detections]
) -> dict[str, float]:
    """Find the threshold with the best F1 score. Use validation images only, never test images.

    One threshold for all classes: rare classes have too few validation images for their own.
    """
    best = {"confidence": 0.5, "f1": -1.0}
    for step in range(5, 100, 5):
        confidence = step / 100
        f1 = precision_recall(records, detections, confidence)["overall"]["f1"] or 0.0
        if f1 > best["f1"]:
            best = {"confidence": confidence, "f1": f1}
    return best


def confusion_matrix(
    records: Sequence[ImageRecord], detections: Sequence[Detections], confidence: float
) -> list[list[int]]:
    """Rows are the true classes, columns the detected ones.

    Row 0 holds detections without a defect, column 0 the missed defects.
    """
    matrix = np.zeros((NUM_LABELS, NUM_LABELS), int)
    for record, everything in zip(records, detections, strict=True):
        found = everything.above(confidence)
        matches = match(record.annotations, found, same_class=False)
        for class_id, index in zip(found.class_ids, matches, strict=True):
            matrix[record.annotations[index].class_id if index is not None else 0, class_id] += 1
        for index, item in enumerate(record.annotations):
            matrix[item.class_id, 0] += index not in matches
    return matrix.tolist()


def box_groups(item: Annotation, width: int, height: int) -> list[str]:
    """Name the difficult groups a defect belongs to. A defect can be in several."""
    x1, y1, x2, y2 = item.box
    short, long = sorted((x2 - x1, y2 - y1))
    groups = []
    if short < 32:
        groups.append("small (short side under 32 px)")
    if long / short >= 5:
        groups.append("long and thin (5:1 or more)")
    if short * long >= 0.25 * width * height:
        groups.append("very large (a quarter of the image or more)")
    return groups or ["other"]


def recall_by_group(
    records: Sequence[ImageRecord], detections: Sequence[Detections], confidence: float
) -> dict[str, dict[str, Any]]:
    """Show how many defects are found in every group of difficult boxes."""
    totals: dict[str, list[int]] = {}
    for record, everything in zip(records, detections, strict=True):
        matches = match(record.annotations, everything.above(confidence))
        for index, item in enumerate(record.annotations):
            for group in box_groups(item, record.width, record.height):
                count = totals.setdefault(group, [0, 0])
                count[0] += index in matches
                count[1] += 1
    return {
        group: {"defects": total, "found": found, "recall": found / total}
        for group, (found, total) in sorted(totals.items())
    }
