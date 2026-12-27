"""Test images and requests."""

import io
import struct
import zlib
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image


def make_image(
    image_format: str = "PNG", size: tuple[int, int] = (64, 48), **options: Any
) -> bytes:
    """Create a small real image with some detail in it."""
    image = Image.linear_gradient("L").resize(size).convert("RGB")
    buffer = io.BytesIO()
    image.save(buffer, image_format, **options)
    return buffer.getvalue()


def make_png_claiming_size(width: int, height: int) -> bytes:
    """Create a tiny PNG whose header claims to be much larger."""
    png = make_image("PNG")
    header = b"IHDR" + struct.pack(">II", width, height) + png[24:29]
    return png[:12] + header + struct.pack(">I", zlib.crc32(header)) + png[33:]


def upload(
    client: TestClient,
    content: bytes | None = None,
    filename: str = "part.png",
    content_type: str = "image/png",
    headers: dict[str, str] | None = None,
    fields: dict[str, str] | None = None,
) -> Response:
    form = {"target": "steel_surface", "imaging_method": "visual", "stage": "incoming"}
    return client.post(
        "/api/v1/inspections",
        data=form | (fields or {}),
        files={"image": (filename, make_image() if content is None else content, content_type)},
        headers=headers,
    )


def stored_files(storage_dir: Path) -> list[Path]:
    return [path for path in storage_dir.rglob("*") if path.is_file()]
