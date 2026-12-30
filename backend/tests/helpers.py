"""Test images and requests."""

import io
import struct
import zlib
from collections.abc import Callable
from concurrent.futures import Executor, Future
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from httpx2 import Response
from PIL import Image
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.permissions import Role
from app.db.models import User, UserRole
from app.services.accounts import Account, SessionLimits, open_session

SESSION_COOKIE = "iqip_session"
OWN_ORIGIN = "http://localhost"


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


def make_result(**changes: Any) -> dict[str, Any]:
    """An invented answer of the inference service for the image of `upload`."""
    result = {
        "schema_version": "1.0",
        "model": {"name": "test-model", "version": "0.0.0-mock", "sha256": "0" * 64},
        "image": {
            "width": 64,
            "height": 48,
            "coordinates": "original_image_pixels_origin_top_left",
        },
        "confidence_threshold": 0.5,
        "detections": [
            {"class_id": 3, "class_name": "2_hanfeng", "confidence": 0.7, "box": [1, 2, 60, 9.5]},
            {"class_id": 8, "class_name": "7_yiwu", "confidence": 0.9, "box": [0, 0, 64, 48]},
        ],
    }
    return {
        "kind": "mock",
        "class_labels": {"3": "Weld line", "8": "Inclusion"},
        "result": {**result, **changes},
    }


class InlineExecutor(Executor):
    """Runs background work immediately, or keeps it until `run_all`."""

    def __init__(self) -> None:
        self.waiting: list[Callable[[], Any]] | None = None

    def submit(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Future[Any]:
        if self.waiting is None:
            fn(*args, **kwargs)
        else:
            self.waiting.append(lambda: fn(*args, **kwargs))
        return Future()

    def run_all(self) -> None:
        jobs, self.waiting = self.waiting or [], None
        for job in jobs:
            job()


def stored_files(storage_dir: Path) -> list[Path]:
    return [path for path in storage_dir.rglob("*") if path.is_file()]


def sign_in(
    client: TestClient, engine: Engine, *roles: Role, username: str = "test.person"
) -> Account:
    """Create an account with a session directly, without the slow password check."""
    with Session(engine, expire_on_commit=False) as session:
        user = User(
            id=uuid4(),
            username=username,
            full_name=username.replace(".", " ").title(),
            password_hash="no password matches this",
            is_active=True,
            role_entries=[UserRole(role=role) for role in roles],
        )
        session.add(user)
        session.flush()
        limits = SessionLimits(idle=timedelta(hours=1), total=timedelta(hours=1))
        account, token = open_session(session, user, limits, None)
        session.commit()
    client.cookies.set(SESSION_COOKIE, token)
    return account
