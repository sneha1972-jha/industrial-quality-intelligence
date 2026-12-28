"""Inspect the complete dataset, write a report and create the splits.

Nothing is removed silently: every excluded image or box is listed with its reason.
"""

import io
import json
from collections import Counter, defaultdict
from dataclasses import asdict
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

from steel_defects import plots
from steel_defects.classes import CLASSES
from steel_defects.data.annotations import (
    Annotation,
    ImageRecord,
    apply_decisions,
    box_problem,
    load_records,
)
from steel_defects.data.download import REVISION
from steel_defects.data.duplicates import (
    Fingerprint,
    coil_of,
    exact_duplicates,
    fingerprint,
    group_images,
    near_duplicates,
)
from steel_defects.data.splits import Exclusion, SplitFile, check_no_leakage, split_groups
from steel_defects.evaluation.metrics import iou_matrix

# Limits for the report. They mark something for a person to look at and exclude nothing.
SMALL_SIDE = 8
HUGE_SHARE = 0.9
SAME_BOX_IOU = 0.8
# Two images count as near-duplicates when at most this many of the 64 hash bits differ and
# their small copies are at least this similar. In GC10-DET, the matched pairs from different coils
# are different steel in the same position. They stay together anyway, to be on the safe side.
MAX_HASH_DISTANCE = 6
MIN_CORRELATION = 0.95
# Height divided by width. Weld lines are about 23 times as wide as they are high.
WIDE_ANCHOR_RATIOS = (0.04, 0.2, 0.5, 1.0, 2.0, 5.0)


def read_image(file: Path, record: ImageRecord) -> tuple[Fingerprint | None, dict[str, Any]]:
    """Decode the whole file. Return its fingerprint and facts, or the problem."""
    if not file.is_file():
        return None, {"problem": "missing file"}
    content = file.read_bytes()
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.load()
            if image.size != (record.width, record.height):
                return None, {"problem": f"size is {image.size}, not as annotated"}
            facts = {"mode": image.mode, "brightness": float(np.asarray(image.convert("L")).mean())}
            return fingerprint(content, image), facts
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as error:
        return None, {"problem": f"cannot be read: {error}"}


def check_boxes(record: ImageRecord) -> tuple[list[Exclusion], list[str], list[dict[str, Any]]]:
    """Return unusable boxes, boxes to clip at the image edge, and boxes that look suspicious."""
    excluded, clipped, suspicious = [], [], []
    usable: list[Annotation] = []
    for item in record.annotations:
        problem = box_problem(item.class_id, item.box, record.width, record.height)
        if problem == "partly outside the image":
            clipped.append(item.id)
        elif problem:
            excluded.append(Exclusion(item.id, problem))
            continue
        usable.append(item)
        x1, y1, x2, y2 = item.box
        if min(x2 - x1, y2 - y1) < SMALL_SIDE:
            suspicious.append({"kind": "very small box", "image": record.path, "items": [item.id]})
        if (x2 - x1) * (y2 - y1) > HUGE_SHARE * record.width * record.height:
            suspicious.append(
                {"kind": "covers the image", "image": record.path, "items": [item.id]}
            )
    for first, second in combinations(usable, 2):
        overlap = iou_matrix(np.array([first.box]), np.array([second.box]))[0, 0]
        if overlap >= SAME_BOX_IOU:
            same = first.class_id == second.class_id
            suspicious.append(
                {
                    "kind": "same defect marked twice" if same else "two classes for one area",
                    "image": record.path,
                    "items": [first.id, second.id],
                }
            )
            # An identical copy adds nothing and would count as a missed defect.
            if same and first.box == second.box:
                excluded.append(Exclusion(second.id, f"exact copy of {first.id}"))
    unique = {item.item: item for item in excluded}
    return list(unique.values()), clipped, suspicious


def class_set(record: ImageRecord) -> set[int]:
    return {item.class_id for item in record.annotations}


def box_shapes(records: list[ImageRecord]) -> list[tuple[int, float, float]]:
    return [
        (item.class_id, item.box[2] - item.box[0], item.box[3] - item.box[1])
        for record in records
        for item in record.annotations
    ]


def anchor_fit(
    shapes: list[tuple[int, float, float]], scale: float, ratios: tuple[float, ...]
) -> dict[int, float]:
    """Mean best overlap between each class's boxes and the detector's candidate box shapes."""
    sizes = np.array([32, 64, 128, 256, 512])[:, None]
    root = np.sqrt(np.array(ratios))[None, :]
    widths, heights = (sizes / root).ravel(), (sizes * root).ravel()
    best = defaultdict(list)
    for class_id, width, height in shapes:
        width, height = width * scale, height * scale
        shared = np.minimum(widths, width) * np.minimum(heights, height)
        best[class_id].append((shared / (widths * heights + width * height - shared)).max())
    return {class_id: float(np.mean(values)) for class_id, values in sorted(best.items())}


def percentiles(values: list[float]) -> dict[str, float]:
    points = (0, 5, 25, 50, 75, 95, 100)
    return {f"p{p}": round(float(np.percentile(values, p)), 2) for p in points}


def audit(dataset: Path, seed: int) -> tuple[dict[str, Any], SplitFile, list[ImageRecord]]:
    records = load_records(dataset)
    fingerprints: dict[str, Fingerprint] = {}
    modes: Counter[str] = Counter()
    brightness = []
    excluded_images = []
    for number, record in enumerate(records, start=1):
        found, facts = read_image(dataset / record.path, record)
        if found is None:
            excluded_images.append(Exclusion(record.path, facts["problem"]))
        else:
            fingerprints[record.path] = found
            modes[facts["mode"]] += 1
            brightness.append(facts["brightness"])
        if number % 500 == 0:
            print(f"{number} of {len(records)} images checked", flush=True)
    excluded_boxes: list[Exclusion] = []
    clipped: list[str] = []
    suspicious: list[dict[str, Any]] = []
    readable = []
    for record in records:
        if record.path not in fingerprints:
            continue
        bad, cut, strange = check_boxes(record)
        # From here on, only boxes that can be used count.
        readable.append(apply_decisions(record, {item.item for item in bad}, set(cut)))
        excluded_boxes += bad
        clipped += cut
        suspicious += strange
    by_path = {record.path: record for record in readable}

    exact = exact_duplicates(fingerprints)
    near = near_duplicates(fingerprints, MAX_HASH_DISTANCE, MIN_CORRELATION)
    # Of identical files only one is used, so that no picture counts twice.
    for copies in exact:
        for path in copies[1:]:
            excluded_images.append(Exclusion(path, f"identical file to {copies[0]}"))
    # Without a box it is unknown whether the steel is free of defects or was never annotated.
    unannotated = [record.path for record in readable if not record.annotations]
    excluded_images += [
        Exclusion(path, "no usable annotation, and the source does not say that it is defect-free")
        for path in unannotated
    ]
    different_classes = [
        [first, second]
        for first, second in near
        if class_set(by_path[first]) != class_set(by_path[second])
    ]

    paths = [record.path for record in readable]
    groups = group_images(paths, near + [(c[0], other) for c in exact for other in c[1:]])
    unusable = {item.item for item in excluded_images}
    usable_groups = [kept for group in groups if (kept := [p for p in group if p not in unusable])]
    images = split_groups(usable_groups, {p: class_set(by_path[p]) for p in paths}, seed)
    check_no_leakage(images, groups)
    splits = SplitFile(REVISION, seed, images, excluded_images, excluded_boxes, clipped)

    shapes = box_shapes(readable)
    short_sides = [min(width, height) for _, width, height in shapes]
    split_of = {path: split for split, members in images.items() for path in members}
    boxes_by_class = Counter(class_id for class_id, _, _ in shapes)
    images_by_class = Counter(c for record in readable for c in class_set(record))
    # Only training images, because the settings of the model are chosen with these numbers.
    training_shapes = box_shapes([by_path[path] for path in images["train"]])
    report = {
        "dataset_revision": REVISION,
        "images": len(records),
        "annotations": sum(len(record.annotations) for record in records),
        "image_sizes": dict(Counter(f"{r.width}x{r.height}" for r in records)),
        "colour_modes": dict(modes),
        "brightness": percentiles(brightness),
        "unreadable_images": len(records) - len(readable),
        "unannotated_images": unannotated,
        "coils": len({coil_of(path) for path in paths}),
        "groups": len(groups),
        "largest_group": max(map(len, groups)),
        "exact_duplicates": exact,
        "near_duplicate_pairs": len(near),
        "near_duplicate_pairs_in_different_coils": sum(coil_of(a) != coil_of(b) for a, b in near),
        "near_duplicates_with_different_classes": different_classes,
        "publisher_split": publisher_leakage(paths),
        "classes": {
            c.id: {
                "name": c.name,
                "english": c.english,
                "images": images_by_class[c.id],
                "boxes": boxes_by_class[c.id],
                "boxes_per_split": {
                    split: sum(
                        a.class_id == c.id for path in members for a in by_path[path].annotations
                    )
                    for split, members in images.items()
                },
                "images_per_split": {
                    split: sum(c.id in class_set(by_path[path]) for path in members)
                    for split, members in images.items()
                },
            }
            for c in CLASSES
        },
        "imbalance": round(max(boxes_by_class.values()) / min(boxes_by_class.values()), 1),
        "box_short_side_px": percentiles(short_sides),
        "box_aspect_ratio": percentiles([max(w, h) / min(w, h) for _, w, h in shapes]),
        "short_side_under_16_px": {
            str(size): sum(side * size / 2048 < 16 for side in short_sides)
            for size in (1024, 1333, 2048)
        },
        "anchor_fit": {
            "TorchVision default": anchor_fit(training_shapes, 1333 / 2048, (0.5, 1.0, 2.0)),
            "Used for training": anchor_fit(training_shapes, 1333 / 2048, WIDE_ANCHOR_RATIOS),
        },
        "suspicious": suspicious,
        "excluded_images": [asdict(item) for item in excluded_images],
        "excluded_annotations": [asdict(item) for item in excluded_boxes],
        "clipped_annotations": clipped,
        "splits": {split: len(members) for split, members in images.items()},
        "coils_per_split": {
            split: len({coil_of(p) for p in split_of if split_of[p] == split}) for split in images
        },
    }
    return report, splits, readable


def publisher_leakage(paths: list[str]) -> dict[str, int]:
    """Count how many of the publisher's test images show a coil that is also in its train set."""
    train = {coil_of(path) for path in paths if path.startswith("train/")}
    test = [path for path in paths if path.startswith("test/")]
    return {"test_images": len(test), "same_coil_in_train": sum(coil_of(p) in train for p in test)}


def write_previews(
    report: dict[str, Any], records: list[ImageRecord], dataset: Path, folder: Path
) -> None:
    """Draw examples of every class and of everything a person should look at."""
    by_path = {record.path: record for record in records}

    def picture(path: str) -> tuple[Image.Image, str]:
        record = by_path[path]
        with Image.open(dataset / path) as image:
            boxes = [(a.box, plots.class_text(a.class_id)) for a in record.annotations]
            name = path.split("_jpg.rf")[0]
            return plots.draw_boxes(image, boxes, plots.ORANGE), name

    for defect in CLASSES:
        found = [r.path for r in records if defect.id in class_set(r)]
        # Evenly spaced images show more variety than the first ones.
        chosen = found[:: max(len(found) // 6, 1)][:6]
        plots.picture_grid(
            folder / f"class_{defect.id:02}_{defect.name}.png",
            f"{defect.english} ({defect.name})",
            [picture(path) for path in chosen],
        )
    kinds: dict[str, list[str]] = {"no annotation": report["unannotated_images"]}
    for item in report["suspicious"]:
        kinds.setdefault(item["kind"], []).append(item["image"])
    kinds["near-duplicates with different classes"] = [
        path for pair in report["near_duplicates_with_different_classes"][:3] for path in pair
    ]
    for kind, paths in kinds.items():
        unique = list(dict.fromkeys(paths))[:6]
        plots.picture_grid(
            folder / f"check_{kind.replace(' ', '_')}.png", kind, [picture(p) for p in unique]
        )


def write_charts(report: dict[str, Any], records: list[ImageRecord], folder: Path) -> None:
    classes = [report["classes"][c.id] for c in CLASSES]
    plots.class_bars(
        folder / "audit_classes.png",
        "Images and boxes per class",
        {"Images": [c["images"] for c in classes], "Boxes": [c["boxes"] for c in classes]},
    )
    plots.histogram(
        folder / "audit_box_sizes.png",
        "Short side of all boxes. Dashed: under 25 px, a box is under 16 px in 1333 px training",
        [min(w, h) for _, w, h in box_shapes(records)],
        "Short side in pixels of the original image (logarithmic)",
        25,
    )


def markdown(report: dict[str, Any]) -> str:
    """Summarise the audit for people."""
    publisher = report["publisher_split"]

    def counted(values: dict[str, int]) -> str:
        return ", ".join(f"{name} ({count:,})" for name, count in values.items())

    lines = [
        "# GC10-DET audit",
        "",
        "Created by `python -m steel_defects audit`. Do not edit by hand.",
        "",
        "| Check | Result |",
        "| --- | --- |",
        f"| Images | {report['images']:,} |",
        f"| Boxes | {report['annotations']:,} |",
        f"| Image sizes | {counted(report['image_sizes'])} |",
        f"| Colour modes | {counted(report['colour_modes'])} |",
        f"| Missing or unreadable images | {report['unreadable_images']} |",
        f"| Images without annotation | {len(report['unannotated_images'])} |",
        f"| Sets of identical files | {len(report['exact_duplicates'])} |",
        f"| Near-duplicate pairs | {report['near_duplicate_pairs']:,}, of which "
        f"{report['near_duplicate_pairs_in_different_coils']} from different coils |",
        f"| Near-duplicates annotated with different classes | "
        f"{len(report['near_duplicates_with_different_classes'])} pairs |",
        f"| Steel coils | {report['coils']} |",
        f"| Groups that must stay together | {report['groups']}, "
        f"the largest with {report['largest_group']} images |",
        f"| Boxes clipped at the image edge | {len(report['clipped_annotations'])} |",
        f"| Excluded boxes | {len(report['excluded_annotations'])} |",
        f"| Class imbalance (most to least boxes) | {report['imbalance']} : 1 |",
        "",
        f"In the publisher's own division, {publisher['same_coil_in_train']} of "
        f"{publisher['test_images']} test images show a coil that is also in its training images. "
        "It is therefore not used.",
        "",
        "## Classes and splits",
        "",
        "| ID | Source name | Translation | Images | Boxes | Train / val / test | Test share |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for class_id, c in report["classes"].items():
        per_split = c["boxes_per_split"]
        lines.append(
            f"| {class_id} | `{c['name']}` | {c['english']} | {c['images']} | {c['boxes']} | "
            f"{per_split['train']} / {per_split['val']} / {per_split['test']} | "
            f"{per_split['test'] / max(sum(per_split.values()), 1):.0%} |"
        )
    total = sum(report["splits"].values())
    shares = ", ".join(f"{k} {v:,} ({v / total:.1%})" for k, v in report["splits"].items())
    lines += [
        "",
        f"Images: {shares}. No coil and no duplicate group is in more than one split.",
        "",
        "![Classes](audit_classes.png)",
        "",
        "## Box sizes",
        "",
        "| Measure | Minimum | 5% | 25% | Median | 75% | 95% | Maximum |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, key in (
        ("Short side (px)", "box_short_side_px"),
        ("Long side / short side", "box_aspect_ratio"),
    ):
        lines.append(f"| {name} | {' | '.join(f'{v:g}' for v in report[key].values())} |")
    small = report["short_side_under_16_px"]
    lines += [
        "",
        "Boxes with a short side under 16 px after resizing the long image side: "
        + ", ".join(f"{count} at {size} px" for size, count in small.items())
        + ".",
        "",
        "![Box sizes](audit_box_sizes.png)",
        "",
        "## Candidate box shapes",
        "",
        "Mean best overlap (IoU) between the training boxes and the detector's candidate box "
        "shapes, at 1333 px.",
        "",
        "| Class | " + " | ".join(report["anchor_fit"]) + " |",
        "| --- | --- | --- |",
    ]
    for c in CLASSES:
        values = [f"{fit.get(c.id, 0):.2f}" for fit in report["anchor_fit"].values()]
        lines.append(f"| {c.english} | {' | '.join(values)} |")
    kinds = Counter(item["kind"] for item in report["suspicious"])
    lines += ["", "## For a person to check", "", "| Finding | Count |", "| --- | --- |"]
    lines += [f"| {kind} | {count} |" for kind, count in kinds.most_common()]
    lines += ["", "These boxes are still used. `audit.json` lists each one.", "", "## Excluded", ""]
    excluded = report["excluded_images"] + report["excluded_annotations"]
    lines += [f"- `{item['item']}`: {item['reason']}" for item in excluded] or ["Nothing."]
    return "\n".join(lines) + "\n"


def run_audit(dataset: Path, split_file: Path, reports: Path, previews: Path, seed: int) -> None:
    report, splits, records = audit(dataset, seed)
    splits.save(split_file)
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "audit.json").write_text(
        json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    (reports / "audit.md").write_text(markdown(report), encoding="utf-8", newline="\n")
    write_charts(report, records, reports)
    write_previews(report, records, dataset, previews)
    print(f"Splits: {split_file}\nReport: {reports / 'audit.md'}\nPreviews: {previews}")
