"""Run the detector over a set of images and measure its speed."""

import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray
from torchvision.models.detection import FasterRCNN

from steel_defects.data.dataset import SteelDataset


@dataclass(frozen=True)
class Detections:
    """The detections in one image, in pixels of the original image, best score first."""

    boxes: NDArray[np.float64]
    scores: NDArray[np.float64]
    class_ids: NDArray[np.int64]

    def above(self, confidence: float) -> "Detections":
        keep = self.scores >= confidence
        return Detections(self.boxes[keep], self.scores[keep], self.class_ids[keep])


def to_detections(output: dict[str, torch.Tensor]) -> Detections:
    order = output["scores"].argsort(descending=True, stable=True).cpu()
    return Detections(
        output["boxes"].cpu()[order].double().numpy(),
        output["scores"].cpu()[order].double().numpy(),
        output["labels"].cpu()[order].numpy(),
    )


@torch.inference_mode()
def predict(model: FasterRCNN, loader: Iterable[Any], device: torch.device) -> list[Detections]:
    """TorchVision converts the boxes back to the original image size by itself."""
    model.eval()
    results = []
    for images, _ in loader:
        results += [to_detections(o) for o in model([image.to(device) for image in images])]
    return results


@torch.inference_mode()
def measure_latency(
    model: FasterRCNN, dataset: SteelDataset, device: torch.device, runs: int = 50, warmup: int = 5
) -> dict[str, Any]:
    """Time single images from tensor to boxes. Reading the file is not included."""
    model.eval()
    times = []
    for run in range(warmup + runs):
        image, _ = dataset[run % len(dataset)]
        if device.type == "cuda":
            torch.cuda.synchronize()
        start = time.perf_counter()
        output = model([image.to(device)])[0]
        output["boxes"].cpu()
        # The first runs are slower because memory is still being prepared.
        if run >= warmup:
            times.append((time.perf_counter() - start) * 1000)
    name = torch.cuda.get_device_name() if device.type == "cuda" else "CPU"
    return {
        "device": name,
        "runs": runs,
        "median_ms": round(float(np.median(times)), 1),
        "p95_ms": round(float(np.percentile(times, 95)), 1),
    }
