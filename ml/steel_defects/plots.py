"""Charts and pictures with boxes."""

import os
from collections.abc import Sequence
from pathlib import Path

# Notebooks name a drawing method in this variable that can stop Matplotlib from loading here.
os.environ["MPLBACKEND"] = "Agg"

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator
from PIL import Image, ImageDraw

from steel_defects.classes import CLASS_BY_ID, CLASSES
from steel_defects.data.annotations import Box

# Tested to be distinguishable for colour-blind readers.
BLUE, ORANGE = "#257de0", "#f47230"
INK, SECONDARY, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUES = LinearSegmentedColormap.from_list("blues", ["#ffffff", "#cce3fd", "#338ced", "#0e3d7e"])
CLASS_LABELS = [f"{c.english} ({c.name})" for c in CLASSES]

# One labelled box: position, text and whether it is the truth or a prediction.
DrawnBox = tuple[Box, str]


def _style(axes: Axes, title: str) -> None:
    axes.set_title(title, loc="left", color=INK, fontsize=12, pad=14)
    axes.tick_params(colors=SECONDARY, length=0)
    axes.spines[["top", "right"]].set_visible(False)
    axes.spines[["left", "bottom"]].set_color(AXIS)
    axes.set_axisbelow(True)


def _save(file: Path) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(file, dpi=130, bbox_inches="tight", facecolor="white")
    plt.close()


def class_bars(
    file: Path,
    title: str,
    series: dict[str, Sequence[float | None]],
    decimals: int = 0,
) -> None:
    """Horizontal bars per class. A missing value is shown as "no data" instead of zero."""
    figure, axes = plt.subplots(figsize=(8, 5.5 if len(series) > 1 else 4.2))
    height = 0.72 / len(series)
    rows = np.arange(len(CLASSES))
    for index, ((name, values), color) in enumerate(
        zip(series.items(), (BLUE, ORANGE), strict=False)
    ):
        offsets = rows + (index - (len(series) - 1) / 2) * height
        axes.barh(offsets, [value or 0 for value in values], height * 0.88, color=color, label=name)
        for y, value in zip(offsets, values, strict=True):
            text = "no data" if value is None else f"{value:,.{decimals}f}"
            axes.annotate(
                text, (value or 0, y), (4, 0), textcoords="offset points", va="center",
                fontsize=8, color=SECONDARY,
            )  # fmt: skip
    axes.set_yticks(rows, CLASS_LABELS)
    axes.invert_yaxis()
    axes.xaxis.grid(True, color=GRID, linewidth=0.8)
    if decimals:
        axes.set_xlim(0, 1.08)
    _style(axes, title)
    if len(series) > 1:
        axes.legend(
            frameon=False,
            labelcolor=SECONDARY,
            loc="upper left",
            bbox_to_anchor=(0, -0.06),
            ncols=2,
        )
    figure.tight_layout()
    _save(file)


def histogram(file: Path, title: str, values: Sequence[float], label: str, limit: float) -> None:
    """Distribution on a logarithmic axis, with a line at an important limit."""
    figure, axes = plt.subplots(figsize=(8, 3.6))
    bins = np.geomspace(max(min(values), 1), max(values) + 1, 40)
    axes.hist(values, bins=bins.tolist(), color=BLUE, edgecolor="white", linewidth=1)
    axes.set_xscale("log")
    axes.xaxis.set_major_formatter(lambda value, _: f"{value:,.0f}")
    axes.axvline(limit, color=INK, linewidth=1, linestyle="--")
    axes.annotate(f"{limit:g}", (limit, 1), (4, -8), xycoords=("data", "axes fraction"),
                  textcoords="offset points", fontsize=9, color=INK)  # fmt: skip
    axes.set_xlabel(label, color=SECONDARY)
    axes.set_ylabel("Boxes", color=SECONDARY)
    axes.yaxis.grid(True, color=GRID, linewidth=0.8)
    _style(axes, title)
    figure.tight_layout()
    _save(file)


def lines(
    file: Path, title: str, epochs: Sequence[int], series: dict[str, Sequence[float]], label: str
) -> None:
    figure, axes = plt.subplots(figsize=(8, 4))
    for (name, values), color in zip(series.items(), (BLUE, ORANGE), strict=False):
        axes.plot(epochs, values, color=color, linewidth=2, marker="o", markersize=5, label=name)
    axes.set_xlabel("Epoch", color=SECONDARY)
    axes.set_ylabel(label, color=SECONDARY)
    axes.xaxis.set_major_locator(MaxNLocator(integer=True))
    axes.set_ylim(bottom=0)
    axes.yaxis.grid(True, color=GRID, linewidth=0.8)
    _style(axes, title)
    axes.legend(frameon=False, labelcolor=SECONDARY)
    figure.tight_layout()
    _save(file)


def confusion_heatmap(file: Path, matrix: Sequence[Sequence[int]], title: str) -> None:
    """The colour shows the share of each row, the number shows the count."""
    counts = np.array(matrix)
    shares = counts / np.maximum(counts.sum(axis=1, keepdims=True), 1)
    names = [c.english for c in CLASSES]
    figure, axes = plt.subplots(figsize=(9, 7.5))
    axes.imshow(shares, cmap=BLUES, vmin=0, vmax=1)
    for row, column in np.ndindex(counts.shape):
        if counts[row, column]:
            axes.text(column, row, str(counts[row, column]), ha="center", va="center", fontsize=8,
                      color="white" if shares[row, column] > 0.45 else INK)  # fmt: skip
    axes.set_xticks(range(len(counts)), ["Missed", *names], rotation=45, ha="right")
    axes.set_yticks(range(len(counts)), ["No defect", *names])
    axes.set_xlabel("Detected as", color=SECONDARY)
    axes.set_ylabel("True class", color=SECONDARY)
    _style(axes, title)
    figure.tight_layout()
    _save(file)


def draw_boxes(image: Image.Image, boxes: Sequence[DrawnBox], color: str) -> Image.Image:
    picture = image.convert("RGB")
    draw = ImageDraw.Draw(picture)
    for (x1, y1, x2, y2), text in boxes:
        draw.rectangle((x1, y1, max(x2 - 1, x1), max(y2 - 1, y1)), outline=color, width=6)
        top = y1 - 40 if y1 >= 40 else min(y1 + 6, picture.height - 40)
        area = draw.textbbox((x1 + 6, top), text, font_size=32)
        shift = max(area[2] + 6 - picture.width, 0)
        draw.rectangle((area[0] - 6 - shift, area[1] - 4, area[2] + 6 - shift, area[3] + 4), color)
        draw.text((x1 + 6 - shift, top), text, fill="white", font_size=32)
    return picture


def class_text(class_id: int, score: float | None = None) -> str:
    return CLASS_BY_ID[class_id].english + ("" if score is None else f" {score:.2f}")


def picture_grid(file: Path, title: str, pictures: Sequence[tuple[Image.Image, str]]) -> None:
    """Save pictures in two columns, each with a caption."""
    if not pictures:
        return
    rows = (len(pictures) + 1) // 2
    figure, grid = plt.subplots(rows, 2, figsize=(14, 3.9 * rows), squeeze=False)
    for axes in grid.flat:
        axes.axis("off")
    for axes, (picture, caption) in zip(grid.flat, pictures, strict=False):
        axes.imshow(picture.resize((1024, 1024 * picture.height // picture.width)))
        axes.set_title(caption, fontsize=10, color=INK, loc="left")
    figure.suptitle(title, x=0.01, ha="left", fontsize=13, color=INK)
    figure.tight_layout()
    _save(file)
