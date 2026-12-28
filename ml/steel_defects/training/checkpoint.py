"""Save and restore the complete state of a training."""

import os
from pathlib import Path
from typing import Any

import torch


def save_checkpoint(file: Path, state: dict[str, Any]) -> None:
    """Replace the old file only when the new one is complete, so a crash never destroys it."""
    file.parent.mkdir(parents=True, exist_ok=True)
    partial = file.with_name(file.name + ".part")
    torch.save(state, partial)
    os.replace(partial, file)


def load_checkpoint(file: Path, device: torch.device | str = "cpu") -> dict[str, Any]:
    """`weights_only` refuses files that would run code while they are opened."""
    state: dict[str, Any] = torch.load(file, map_location=device, weights_only=True)
    return state
