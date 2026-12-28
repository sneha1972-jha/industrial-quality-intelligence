"""Create the model package: everything that is needed to use a trained model later."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import torch

from steel_defects.classes import CLASSES
from steel_defects.config import Config
from steel_defects.data.download import REPOSITORY, REVISION
from steel_defects.evaluation.report import number
from steel_defects.inference.contract import OUTPUT_SCHEMA, SCHEMA_VERSION
from steel_defects.training.checkpoint import load_checkpoint, save_checkpoint

WEIGHTS = "model.pt"
DESCRIPTION = "model.json"

DATASET = {
    "name": "GC10-DET, Roboflow version 5 (2023-12-03)",
    "source": "https://universe.roboflow.com/"
    "nanjing-university-of-information-science-and-technology/gc10-det-zukta",
    "download": f"https://huggingface.co/datasets/{REPOSITORY}/tree/{REVISION}",
    "licence": "CC BY 4.0, as stated by the Roboflow publisher",
    "citation": "Lv, X.; Duan, F.; Jiang, J.-J.; Fu, X.; Gan, L. Deep Metallic Surface Defect "
    "Detection: The New Benchmark and Detection Network. Sensors 2020, 20, 1562. "
    "https://doi.org/10.3390/s20061562",
}
INPUT_REQUIREMENTS: dict[str, Any] = {
    "formats": ["JPEG", "PNG"],
    "content": "One grayscale line-scan image of a flat steel surface, 2048 x 1000 pixels in "
    "training. Other sizes work technically, but their quality was not measured.",
    "min_side_px": 32,
    "max_pixels": 25_000_000,
}


def file_sha256(file: Path) -> str:
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def create_package(checkpoint: Path, metrics_file: Path, version: str, output: Path) -> Path:
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9a-z.]+)?", version):
        raise ValueError("The version must look like 1.0.0 or 1.0.0-test")
    state = load_checkpoint(checkpoint)
    config = Config.from_dict(state["config"])
    metrics = json.loads(metrics_file.read_text(encoding="utf-8"))
    if metrics["best_epoch"] != state["best"]["epoch"]:
        raise ValueError("The metrics belong to another checkpoint. Run the evaluation again.")
    if metrics["smoke_test"] and "-" not in version:
        raise ValueError("A smoke test is not a real model. Use a version such as 0.0.0-smoke.")
    folder = output / f"{config.name}-{version}"
    if folder.exists():
        raise FileExistsError(f"{folder} already exists. A published version never changes.")
    folder.mkdir(parents=True)
    # Only the weights: the optimizer state is not needed to use the model.
    save_checkpoint(folder / WEIGHTS, dict(state["model"]))
    description: dict[str, Any] = {
        "name": config.name,
        "version": version,
        "architecture": config.architecture,
        "smoke_test": metrics["smoke_test"],
        "weights": {"file": WEIGHTS, "sha256": file_sha256(folder / WEIGHTS)},
        "classes": [{"id": c.id, "name": c.name, "english": c.english} for c in CLASSES],
        "input": INPUT_REQUIREMENTS,
        "preprocessing": {
            "colour": "convert to grayscale, repeat for three channels, values from 0 to 1",
            "resize": f"keep proportions; short side {config.min_size} px, but long side at most "
            f"{config.max_size} px (inside the model)",
            "normalisation": "mean 0.485, 0.456, 0.406 and deviation 0.229, 0.224, 0.225 "
            "(inside the model)",
        },
        "output_schema_version": SCHEMA_VERSION,
        "output_schema": OUTPUT_SCHEMA,
        "confidence_threshold": metrics["confidence_threshold"],
        "training_config": config.to_dict(),
        "metrics": metrics,
        "dataset": DATASET,
        "software": {"torch": torch.__version__},
    }
    (folder / DESCRIPTION).write_text(json.dumps(description, indent=1) + "\n", encoding="utf-8")
    (folder / "MODEL_CARD.md").write_text(model_card(description), encoding="utf-8")
    return folder


def model_card(model: dict[str, Any]) -> str:
    metrics = model["metrics"]
    lines = [f"# Model card: {model['name']} {model['version']}", ""]
    if model["smoke_test"]:
        lines += ["> **Smoke test, not a usable model.** It only checks the program.", ""]
    lines += [
        "| Property | Value |",
        "| --- | --- |",
        f"| Task | Find and classify {len(model['classes'])} kinds of steel surface defects |",
        f"| Architecture | {model['architecture']} |",
        f"| Weights SHA-256 | `{model['weights']['sha256']}` |",
        f"| Test images | {metrics['test_images']} |",
        f"| mAP@0.50:0.95 / mAP@0.50 | {number(metrics['map_50_95'])} / "
        f"{number(metrics['map_50'])} |",
        f"| Precision / recall | {number(metrics['at_threshold']['precision'])} / "
        f"{number(metrics['at_threshold']['recall'])} at confidence "
        f"{model['confidence_threshold']:.2f} |",
        "",
        "`model.json` contains the results of every class, the input requirements, the "
        "preprocessing and the output format.",
        "",
        "## Intended use",
        "",
        "Research and development with images like those in GC10-DET. A person must review every "
        "result.",
        "",
        "## Limitations",
        "",
        "- GC10-DET is a public benchmark from one production line. Good results on it do not "
        "prove that the model works in another factory, with another camera or on other steel.",
        "- Before any real use, test the model with your own labelled production images.",
        "- Every image in the dataset has at least one defect. The rate of false alarms on "
        "defect-free steel is therefore unknown.",
        "- Rare classes have few test images, so their results are uncertain.",
        "- The confidence is a score for sorting. It is not the probability of being right.",
        "- The model knows only these defects. It does not report unknown ones.",
        "",
        "## Data and licence",
        "",
        f"- Dataset: {DATASET['name']}, {DATASET['source']}",
        f"- Licence: {DATASET['licence']}",
        f"- Citation: {DATASET['citation']}",
        "- Pretrained start: TorchVision COCO_V1 weights, when `pretrained` is true.",
        "",
    ]
    return "\n".join(lines)
