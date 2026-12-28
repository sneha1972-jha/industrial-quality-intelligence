"""Train the detector. An interrupted training continues with the last complete epoch."""

import json
import math
import random
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import Tensor, nn
from torchvision.models.detection import FasterRCNN

from steel_defects.config import Config
from steel_defects.data.annotations import ImageRecord
from steel_defects.data.dataset import (
    BalancedSampler,
    SteelDataset,
    Target,
    make_loader,
    repeat_factors,
    split_records,
)
from steel_defects.data.splits import SplitFile
from steel_defects.evaluation.metrics import average_precision
from steel_defects.evaluation.predict import predict
from steel_defects.models.detector import build_model
from steel_defects.training.checkpoint import load_checkpoint, save_checkpoint

LAST = "last.pt"
BEST = "best.pt"
HISTORY = "history.json"


def set_seed(seed: int) -> None:
    """Make random choices repeatable. Some CUDA operations still differ slightly between runs."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def to_device(
    images: list[Tensor], targets: list[Target], device: torch.device
) -> tuple[list[Tensor], list[Target]]:
    return (
        [image.to(device, non_blocking=True) for image in images],
        [{key: value.to(device) for key, value in target.items()} for target in targets],
    )


def learning_rate_factor(step: int, warmup: int, total: int) -> float:
    """Rise slowly at the start, then fall along a cosine curve to 1%."""
    if step < warmup:
        return (step + 1) / (warmup + 1)
    progress = min((step - warmup) / max(total - warmup, 1), 1.0)
    return 0.01 + 0.99 * (1 + math.cos(math.pi * progress)) / 2


def add_losses(sums: dict[str, float], losses: dict[str, Tensor]) -> None:
    for name, loss in losses.items():
        sums[name] = sums.get(name, 0.0) + loss.item()


def averages(sums: dict[str, float], batches: int) -> dict[str, float]:
    values = {name: value / batches for name, value in sums.items()}
    return {"total": sum(values.values()), **values}


def train_epoch(
    model: FasterRCNN,
    loader: Iterable[Any],
    optimizer: torch.optim.Optimizer,
    scheduler: torch.optim.lr_scheduler.LRScheduler,
    scaler: torch.amp.GradScaler,
    max_gradient_norm: float,
    device: torch.device,
) -> dict[str, float]:
    model.train()
    sums: dict[str, float] = {}
    batches = 0
    for images, targets in loader:
        images, targets = to_device(images, targets, device)
        with torch.autocast(device.type, enabled=scaler.is_enabled()):
            losses = model(images, targets)
            loss = torch.stack(list(losses.values())).sum()
        if not torch.isfinite(loss):
            raise RuntimeError(f"The loss is {loss.item()}. Try a lower learning rate.")
        optimizer.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()  # type: ignore[no-untyped-call]
        scaler.unscale_(optimizer)
        nn.utils.clip_grad_norm_(model.parameters(), max_gradient_norm)
        scaler.step(optimizer)
        scaler.update()
        scheduler.step()
        add_losses(sums, losses)
        batches += 1
        if batches % 50 == 0:
            print(f"  batch {batches}, loss {averages(sums, batches)['total']:.3f}", flush=True)
    return averages(sums, batches)


@torch.no_grad()
def validation_loss(
    model: FasterRCNN, loader: Iterable[Any], device: torch.device, seed: int
) -> dict[str, float]:
    """TorchVision only returns losses in training mode, so nothing may be updated here."""
    # The loss uses random samples of the candidate boxes. A fixed seed makes epochs comparable.
    torch.manual_seed(seed)
    model.train()
    for module in model.modules():
        if isinstance(module, nn.BatchNorm2d):
            module.eval()
    sums: dict[str, float] = {}
    batches = 0
    for images, targets in loader:
        add_losses(sums, model(*to_device(images, targets, device)))
        batches += 1
    return averages(sums, batches)


def limit(records: list[ImageRecord], count: int) -> list[ImageRecord]:
    return records[:count] if count else records


def check_same_run(state: dict[str, Any], config: Config, splits: SplitFile) -> None:
    """Continuing with other settings or images would give a result nobody can explain."""
    if state["config"] != config.to_dict():
        raise ValueError("The settings differ from the interrupted run. Use another name.")
    if state["images"] != splits.images:
        raise ValueError("The splits differ from the interrupted run. Use another name.")


def train(
    config: Config, splits: SplitFile, dataset: Path, output: Path, device: torch.device
) -> Path:
    """Train until the last epoch or until validation stops improving. Return the best model."""
    set_seed(config.seed)
    train_records = limit(split_records(dataset, splits, "train"), config.limit_images)
    val_records = limit(split_records(dataset, splits, "val"), config.limit_images)
    sampler = BalancedSampler(repeat_factors(train_records, config.repeat_threshold), config.seed)
    train_loader = make_loader(
        SteelDataset(dataset, train_records, training=True),
        config.batch_size,
        config.workers,
        sampler,
    )
    val_loader = make_loader(SteelDataset(dataset, val_records), config.batch_size, config.workers)

    resume = (output / LAST).is_file()
    model = build_model(config, download_weights=config.pretrained and not resume).to(device)
    optimizer = torch.optim.SGD(
        [parameter for parameter in model.parameters() if parameter.requires_grad],
        lr=config.learning_rate,
        momentum=config.momentum,
        weight_decay=config.weight_decay,
    )
    total_steps = config.epochs * math.ceil(sum(sampler.factors.tolist()) / config.batch_size)
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda step: learning_rate_factor(step, config.warmup_steps, total_steps)
    )
    # Mixed precision saves graphics memory. It is not useful on a CPU.
    scaler = torch.amp.GradScaler(
        device.type, enabled=config.mixed_precision and device.type == "cuda"
    )

    history: list[dict[str, Any]] = []
    best = {"epoch": 0, "map": -1.0}
    if resume:
        state = load_checkpoint(output / LAST, device)
        check_same_run(state, config, splits)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        history, best = state["history"], state["best"]
        print(f"Continuing after epoch {len(history)}")

    for epoch in range(len(history) + 1, config.epochs + 1):
        if epoch - 1 - best["epoch"] >= config.patience:
            print(f"Stopped early: no improvement since epoch {best['epoch']}")
            break
        start = time.monotonic()
        # Every epoch has its own seed, so a continued training repeats the same choices.
        set_seed(config.seed + epoch)
        sampler.epoch = epoch
        train_losses = train_epoch(
            model, train_loader, optimizer, scheduler, scaler, config.max_gradient_norm, device
        )
        val_losses = validation_loss(model, val_loader, device, config.seed)
        result = average_precision(val_records, predict(model, val_loader, device))
        history.append(
            {
                "epoch": epoch,
                "train_loss": train_losses,
                "val_loss": val_losses,
                "val_map": result["map"],
                "val_map_50": result["map_50"],
                "learning_rate": optimizer.param_groups[0]["lr"],
                "seconds": round(time.monotonic() - start, 1),
            }
        )
        improved = result["map"] > best["map"]
        if improved:
            best = {"epoch": epoch, "map": result["map"]}
            save_checkpoint(
                output / BEST,
                {"model": model.state_dict(), "config": config.to_dict(), "best": best},
            )
        save_checkpoint(
            output / LAST,
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "scaler": scaler.state_dict(),
                "config": config.to_dict(),
                "images": splits.images,
                "history": history,
                "best": best,
            },
        )
        (output / HISTORY).write_text(json.dumps(history, indent=1) + "\n", encoding="utf-8")
        print(
            f"Epoch {epoch}/{config.epochs}: train loss {train_losses['total']:.3f}, "
            f"validation loss {val_losses['total']:.3f}, mAP {result['map']:.3f}, "
            f"mAP@0.50 {result['map_50']:.3f}{' (best)' if improved else ''}, "
            f"{history[-1]['seconds']:.0f} s",
            flush=True,
        )
    return output / BEST
