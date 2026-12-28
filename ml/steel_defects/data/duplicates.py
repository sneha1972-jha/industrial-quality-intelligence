"""Find images that show the same steel, so that they never end up in different splits."""

import hashlib
import re
from collections.abc import Hashable, Iterable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from PIL import Image

HASH_SIZE = 8
# Small copy of the image that confirms or rejects a match of two hashes.
THUMBNAIL_SIZE = (64, 32)


@dataclass(frozen=True)
class Fingerprint:
    sha256: str
    perceptual_hash: int
    thumbnail: NDArray[np.float32]


def _dct_matrix(size: int) -> NDArray[np.float64]:
    n = np.arange(size)
    return np.cos(np.pi * (2 * n + 1) * n[:, None] / (2 * size))


_DCT = _dct_matrix(32)


def perceptual_hash(image: Image.Image) -> int:
    """64-bit pHash: compares the coarse structure of an image and ignores small differences."""
    pixels = np.asarray(image.convert("L").resize((32, 32), Image.Resampling.BOX), np.float64)
    frequencies = (_DCT @ pixels @ _DCT.T)[:HASH_SIZE, :HASH_SIZE].flatten()
    # The first value is only the average brightness.
    bits = frequencies > np.median(frequencies[1:])
    return int("".join("1" if bit else "0" for bit in bits), 2)


def fingerprint(content: bytes, image: Image.Image) -> Fingerprint:
    small = image.convert("L").resize(THUMBNAIL_SIZE, Image.Resampling.BOX)
    return Fingerprint(
        hashlib.sha256(content).hexdigest(),
        perceptual_hash(image),
        np.asarray(small, np.float32),
    )


class Groups:
    """Joins items into groups (union-find)."""

    def __init__(self, items: Iterable[Hashable]) -> None:
        self._parent = {item: item for item in items}

    def find(self, item: Hashable) -> Hashable:
        while self._parent[item] != item:
            self._parent[item] = self._parent[self._parent[item]]
            item = self._parent[item]
        return item

    def join(self, first: Hashable, second: Hashable) -> None:
        self._parent[self.find(second)] = self.find(first)


def coil_of(path: str) -> str:
    """Return the steel coil an image shows.

    Names look like "img_<camera>_<coil>_<frame>_jpg.rf.<code>.jpg". Several cameras photograph
    a coil side by side, and frames follow each other, so one defect can appear in many images.
    """
    match = re.fullmatch(r"img_\d+_([A-Za-z0-9]+)_\d+_jpg\.rf\.\w+\.jpg", path.rsplit("/", 1)[-1])
    if match is None:
        raise ValueError(f"Unexpected image name: {path}")
    return match[1]


def exact_duplicates(fingerprints: dict[str, Fingerprint]) -> list[list[str]]:
    by_checksum: dict[str, list[str]] = {}
    for path, item in fingerprints.items():
        by_checksum.setdefault(item.sha256, []).append(path)
    return [paths for paths in by_checksum.values() if len(paths) > 1]


def near_duplicates(
    fingerprints: dict[str, Fingerprint], max_distance: int, min_correlation: float
) -> list[tuple[str, str]]:
    """Return pairs with similar hashes whose small copies also look alike.

    Plain steel gives many unrelated images a similar hash, so the hash alone is not enough.
    """
    paths = sorted(fingerprints)
    if not paths:
        return []
    hashes = np.array([fingerprints[path].perceptual_hash for path in paths], np.uint64)
    small = np.stack([fingerprints[path].thumbnail.ravel() for path in paths])
    small = small - small.mean(axis=1, keepdims=True)
    small /= np.maximum(np.linalg.norm(small, axis=1, keepdims=True), 1e-6)
    pairs = []
    for index, path in enumerate(paths[:-1]):
        distances = np.bitwise_count(hashes[index + 1 :] ^ hashes[index])
        correlations = small[index + 1 :] @ small[index]
        for match in np.flatnonzero(
            (distances <= max_distance) & (correlations >= min_correlation)
        ):
            pairs.append((path, paths[index + 1 + int(match)]))
    return pairs


def group_images(paths: list[str], pairs: Iterable[tuple[str, str]]) -> list[list[str]]:
    """Put images of the same coil, and duplicates across coils, into one group."""
    groups = Groups(paths)
    first_of_coil: dict[str, str] = {}
    for path in paths:
        groups.join(first_of_coil.setdefault(coil_of(path), path), path)
    for first, second in pairs:
        groups.join(first, second)
    members: dict[Hashable, list[str]] = {}
    for path in sorted(paths):
        members.setdefault(groups.find(path), []).append(path)
    return sorted(members.values())
