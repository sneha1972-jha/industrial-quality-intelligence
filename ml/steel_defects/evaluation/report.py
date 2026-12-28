"""Evaluate a trained model once and write metrics, charts, example pictures and a report."""

import json
import platform
from pathlib import Path
from typing import Any

import torch
from PIL import Image
from torchvision.models.detection import FasterRCNN

from steel_defects import plots
from steel_defects.classes import CLASS_BY_ID, CLASSES
from steel_defects.config import Config
from steel_defects.data.annotations import ImageRecord
from steel_defects.data.dataset import SteelDataset, make_loader, split_records
from steel_defects.data.splits import SplitFile
from steel_defects.evaluation.metrics import (
    average_precision,
    choose_confidence,
    confusion_matrix,
    match,
    precision_recall,
    recall_by_group,
)
from steel_defects.evaluation.predict import Detections, measure_latency, predict
from steel_defects.models.detector import build_model
from steel_defects.training.checkpoint import load_checkpoint
from steel_defects.training.train import HISTORY, limit

METRICS = "metrics.json"


def load_trained(checkpoint: Path, device: torch.device) -> tuple[FasterRCNN, Config, int]:
    """Rebuild the model of a checkpoint. Also return its settings and best epoch."""
    state = load_checkpoint(checkpoint)
    config = Config.from_dict(state["config"])
    model = build_model(config)
    model.load_state_dict(state["model"])
    return model.to(device).eval(), config, state["best"]["epoch"]


def mistakes(record: ImageRecord, found: Detections) -> int:
    """Number of wrong detections plus missed defects."""
    matches = match(record.annotations, found)
    correct = sum(index is not None for index in matches)
    return len(matches) - correct + len(record.annotations) - correct


def write_examples(
    root: Path,
    records: list[ImageRecord],
    detections: list[Detections],
    confidence: float,
    folder: Path,
) -> None:
    """Show truth and prediction side by side for successful and failed images."""
    found = [item.above(confidence) for item in detections]
    errors = [mistakes(record, item) for record, item in zip(records, found, strict=True)]
    order = sorted(range(len(records)), key=lambda index: errors[index])
    correct = [index for index in order if errors[index] == 0 and records[index].annotations]
    failed = [index for index in reversed(order) if errors[index] > 0]
    for name, title, indices in (
        ("examples_successful", "All defects found, nothing wrong", correct),
        ("examples_failed", "Images with the most mistakes", failed),
    ):
        pictures = []
        for index in (
            indices[:: max(len(indices) // 4, 1)][:4] if indices is correct else failed[:4]
        ):
            record, item = records[index], found[index]
            truth = [(a.box, plots.class_text(a.class_id)) for a in record.annotations]
            predicted = [
                ((b[0], b[1], b[2], b[3]), plots.class_text(int(class_id), float(score)))
                for b, score, class_id in zip(
                    item.boxes.tolist(), item.scores, item.class_ids, strict=True
                )
            ]
            with Image.open(root / record.path) as image:
                name_text = record.path.split("_jpg.rf")[0]
                pictures += [
                    (plots.draw_boxes(image, truth, plots.ORANGE), f"Truth: {name_text}"),
                    (plots.draw_boxes(image, predicted, plots.BLUE), "Prediction"),
                ]
        plots.picture_grid(folder / f"{name}.png", title, pictures)


def evaluate(
    checkpoint: Path, splits: SplitFile, dataset: Path, output: Path, device: torch.device
) -> dict[str, Any]:
    model, config, epoch = load_trained(checkpoint, device)

    # First choose the confidence threshold on validation images. The test images are only
    # used afterwards, and nothing is adjusted to them.
    val_records = limit(split_records(dataset, splits, "val"), config.limit_images)
    val_loader = make_loader(SteelDataset(dataset, val_records), config.batch_size, config.workers)
    val_detections = predict(model, val_loader, device)
    choice = choose_confidence(val_records, val_detections)
    confidence = choice["confidence"]

    records = limit(split_records(dataset, splits, "test"), config.limit_images)
    test_data = SteelDataset(dataset, records)
    detections = predict(model, make_loader(test_data, config.batch_size, config.workers), device)
    counts = precision_recall(records, detections, confidence)
    precision = average_precision(records, detections)
    metrics = {
        # A run on a few images only proves that the program works.
        "smoke_test": config.limit_images > 0,
        "best_epoch": epoch,
        "dataset_revision": splits.dataset_revision,
        "test_images": len(records),
        "test_boxes": sum(len(record.annotations) for record in records),
        "map_50_95": precision["map"],
        "map_50": precision["map_50"],
        "confidence_threshold": confidence,
        "validation_f1_at_threshold": choice["f1"],
        "validation_map_50_95": average_precision(val_records, val_detections)["map"],
        "at_threshold": counts["overall"],
        "per_class": {
            c.name: {**precision["per_class"][c.id], **counts["per_class"][c.id]} for c in CLASSES
        },
        "recall_by_difficulty": recall_by_group(records, detections, confidence),
        "confusion_matrix": confusion_matrix(records, detections, confidence),
        "latency": measure_latency(
            model, test_data, device, runs=3 if config.limit_images else 50, warmup=1
        ),
        "parameters": sum(parameter.numel() for parameter in model.parameters()),
        "weights_mb": round(
            sum(t.numel() * t.element_size() for t in model.state_dict().values()) / 1e6, 1
        ),
        "software": {"python": platform.python_version(), "torch": torch.__version__},
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / METRICS).write_text(json.dumps(metrics, indent=1) + "\n", encoding="utf-8")

    history = json.loads((checkpoint.parent / HISTORY).read_text(encoding="utf-8"))
    write_charts(metrics, history, output)
    write_examples(dataset, records, detections, confidence, output)
    (output / "evaluation.md").write_text(markdown(metrics, config, output), encoding="utf-8")
    return metrics


def write_charts(metrics: dict[str, Any], history: list[dict[str, Any]], folder: Path) -> None:
    epochs = [entry["epoch"] for entry in history]
    plots.lines(
        folder / "loss.png",
        "Training and validation loss",
        epochs,
        {
            "Training": [entry["train_loss"]["total"] for entry in history],
            "Validation": [entry["val_loss"]["total"] for entry in history],
        },
        "Loss",
    )
    plots.lines(
        folder / "validation_map.png",
        "Validation quality",
        epochs,
        {
            "mAP@0.50": [entry["val_map_50"] for entry in history],
            "mAP@0.50:0.95": [entry["val_map"] for entry in history],
        },
        "Average precision",
    )
    per_class = [metrics["per_class"][c.name] for c in CLASSES]
    plots.class_bars(
        folder / "per_class_ap.png",
        "Average precision per class on the test images",
        {
            "AP@0.50": [c["ap_50"] for c in per_class],
            "AP@0.50:0.95": [c["ap"] for c in per_class],
        },
        decimals=2,
    )
    plots.confusion_heatmap(
        folder / "confusion.png",
        metrics["confusion_matrix"],
        f"Confusion at confidence {metrics['confidence_threshold']:.2f} (number of boxes)",
    )


def number(value: float | None) -> str:
    return "–" if value is None else f"{value:.3f}"


def markdown(metrics: dict[str, Any], config: Config, folder: Path) -> str:
    counts = metrics["at_threshold"]
    lines = ["# Evaluation report", ""]
    if metrics["smoke_test"]:
        lines += [
            "> **Smoke test.** This run used only a few images to check the program. "
            "Its numbers say nothing about the quality of a model.",
            "",
        ]
    lines += [
        f"Model `{config.name}` ({config.architecture}, long side up to {config.max_size} px), "
        f"best epoch {metrics['best_epoch']}. {metrics['test_images']} test images with "
        f"{metrics['test_boxes']} defects.",
        "",
        "| Measure | Test result |",
        "| --- | --- |",
        f"| mAP@0.50:0.95 | {number(metrics['map_50_95'])} |",
        f"| mAP@0.50 | {number(metrics['map_50'])} |",
        f"| Precision | {number(counts['precision'])} |",
        f"| Recall | {number(counts['recall'])} |",
        f"| F1 | {number(counts['f1'])} |",
        f"| Correct / wrong / missed | {counts['true_positives']} / {counts['false_positives']} / "
        f"{counts['false_negatives']} |",
        f"| Time per image | {metrics['latency']['median_ms']} ms median, "
        f"{metrics['latency']['p95_ms']} ms 95% ({metrics['latency']['device']}) |",
        f"| Model size | {metrics['parameters'] / 1e6:.1f} million values, "
        f"{metrics['weights_mb']} MB |",
        "",
        f"Precision, recall and all counts use a confidence of at least "
        f"{metrics['confidence_threshold']:.2f} and an overlap (IoU) of at least 0.50. "
        "The confidence was chosen on the validation images only.",
        "",
        "## Classes",
        "",
        "| Class | AP@0.50:0.95 | AP@0.50 | Precision | Recall | Correct | Wrong | Missed |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name, c in metrics["per_class"].items():
        english = next(d.english for d in CLASS_BY_ID.values() if d.name == name)
        lines.append(
            f"| {english} (`{name}`) | {number(c['ap'])} | {number(c['ap_50'])} | "
            f"{number(c['precision'])} | {number(c['recall'])} | {c['true_positives']} | "
            f"{c['false_positives']} | {c['false_negatives']} |"
        )
    lines += [
        "",
        "## Difficult defects",
        "",
        "| Group | Defects | Found | Recall |",
        "| --- | --- | --- | --- |",
    ]
    lines += [
        f"| {group} | {values['defects']} | {values['found']} | {number(values['recall'])} |"
        for group, values in metrics["recall_by_difficulty"].items()
    ]
    lines += ["", "A defect can belong to several groups.", ""]
    for file, title in (
        ("loss", "Losses"),
        ("validation_map", "Validation quality"),
        ("per_class_ap", "Quality per class"),
        ("confusion", "Confusion"),
        ("examples_successful", "Successful images"),
        ("examples_failed", "Failed images"),
    ):
        # There is no picture of successful images if the model made a mistake in every image.
        found = (folder / f"{file}.png").is_file()
        lines += [f"## {title}", "", f"![{title}]({file}.png)" if found else "None.", ""]
    return "\n".join(lines)


def compare(files: list[Path]) -> str:
    """Compare finished runs, for example two image resolutions, by validation results only."""
    lines = [
        "| Run | Long side | Best epoch | Validation mAP@0.50:0.95 | Validation mAP@0.50 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for file in files:
        state = load_checkpoint(file / "last.pt")
        best = state["history"][state["best"]["epoch"] - 1]
        lines.append(
            f"| {state['config']['name']} | {state['config']['max_size']} px | {best['epoch']} | "
            f"{best['val_map']:.3f} | {best['val_map_50']:.3f} |"
        )
    return "\n".join(lines) + "\n"
