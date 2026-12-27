"""The inspection endpoints with a real database and real files."""

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, event, func, select, text
from sqlalchemy.orm import Session

from app.db.models import Image, Inspection
from app.services.inspections import clean_filename
from tests.helpers import make_image, stored_files, upload


def count_rows(engine: Engine) -> tuple[int, int]:
    with Session(engine) as session:
        inspections = session.scalar(select(func.count()).select_from(Inspection))
        images = session.scalar(select(func.count()).select_from(Image))
    return inspections or 0, images or 0


@pytest.mark.parametrize(
    ("image_format", "media_type"), [("PNG", "image/png"), ("JPEG", "image/jpeg")]
)
def test_created_inspection_can_be_read_back(
    database_client: TestClient, storage_dir: Path, image_format: str, media_type: str
) -> None:
    content = make_image(image_format, size=(120, 80))

    created = upload(
        database_client, content, filename="plate 7.img", fields={"batch_reference": "  HEAT-2041 "}
    )

    assert created.status_code == 201
    body = created.json()
    assert body["target"] == "steel_surface"
    assert body["imaging_method"] == "visual"
    assert body["stage"] == "incoming"
    assert body["batch_reference"] == "HEAT-2041"
    assert body["status"] == "pending"
    assert body["created_at"].endswith("Z")  # UTC, whatever the time zone of the server
    [image] = body["images"]
    assert image["original_filename"] == "plate 7.img"
    assert image["media_type"] == media_type
    assert (image["width"], image["height"]) == (120, 80)
    assert image["byte_size"] == len(content)
    assert image["sha256"] == hashlib.sha256(content).hexdigest()

    assert created.headers["location"] == f"/api/v1/inspections/{body['id']}"
    assert database_client.get(created.headers["location"]).json() == body

    [stored] = stored_files(storage_dir)
    assert stored.read_bytes() == content
    assert stored.stem == image["id"]


def test_original_image_is_returned_unchanged(database_client: TestClient) -> None:
    content = make_image("JPEG", comment=b"camera data")
    [image] = upload(database_client, content, filename="Blech Ä.png").json()["images"]

    response = database_client.get(f"/api/v1/images/{image['id']}/content")

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-type"] == "image/jpeg"  # not the claimed image/png
    assert response.headers["content-disposition"].startswith("inline;")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cross-origin-resource-policy"] == "same-site"


def test_responses_do_not_reveal_storage_details(database_client: TestClient) -> None:
    created = upload(database_client)
    listed = database_client.get("/api/v1/inspections")

    for response in (created, listed):
        assert "storage" not in response.text
        assert datetime.now(UTC).strftime("%Y/%m/") not in response.text


@pytest.mark.parametrize(
    ("filename", "displayed"),
    [
        ("../../etc/passwd", "passwd"),
        ("..\\..\\Windows\\system.ini", "system.ini"),
        ("C:\\temp\\part.png", "part.png"),
        ("..", ".."),
        ("a" * 400 + ".png", "a" * 255),
        ("part\u202egnp.exe", "partgnp.exe"),  # an invisible character that reverses text
        ("nul\0byte.png", "nulbyte.png"),
        ("\r\n", "image"),
        ("folder/", "image"),
        (None, "image"),
        ("इस्पात.png", "इस्पात.png"),
    ],
)
def test_filename_is_cleaned_for_display(filename: str | None, displayed: str) -> None:
    assert clean_filename(filename) == displayed


@pytest.mark.parametrize(
    "filename",
    ["../../../escape.png", "/absolute.png", "'; DROP TABLE images; --.png", "CON", "x" * 1000],
)
def test_hostile_filename_never_affects_storage(
    database_client: TestClient, storage_dir: Path, filename: str
) -> None:
    created = upload(database_client, filename=filename)

    assert created.status_code == 201
    [image] = created.json()["images"]
    [stored] = stored_files(storage_dir)
    assert stored.name == f"{image['id']}.png"
    assert stored_files(storage_dir.parent) == [stored]
    assert database_client.get(f"/api/v1/images/{image['id']}/content").status_code == 200


def test_list_is_paginated_newest_first(
    database_app: FastAPI, database_client: TestClient, engine: Engine
) -> None:
    def ignore_index(_session: Session, _transaction: Any, connection: Connection) -> None:
        # The index happens to return tied rows in order, which would hide a missing sort.
        connection.execute(text("SET LOCAL enable_indexscan = off"))
        connection.execute(text("SET LOCAL enable_bitmapscan = off"))

    event.listen(database_app.state.session_factory, "after_begin", ignore_index)
    ids = [upload(database_client).json()["id"] for _ in range(6)]
    # Four share a time, to prove that pages still never repeat or miss one.
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with engine.begin() as connection:
        for minutes, inspection_id in zip([0, 1, 1, 1, 1, 2], ids, strict=True):
            connection.execute(
                text("UPDATE inspections SET created_at = :time WHERE id = :id"),
                {"time": start + timedelta(minutes=minutes), "id": inspection_id},
            )

    pages = [
        database_client.get("/api/v1/inspections", params={"limit": 2, "offset": offset}).json()
        for offset in (0, 2, 4, 6)
    ]

    assert [len(page["items"]) for page in pages] == [2, 2, 2, 0]
    assert all(page["total"] == 6 and page["limit"] == 2 for page in pages)
    listed = [item["id"] for page in pages for item in page["items"]]
    assert listed == [ids[5], *sorted(ids[1:5], reverse=True), ids[0]]
    assert all(len(item["images"]) == 1 for item in pages[0]["items"])


def test_filters_can_be_combined(database_client: TestClient) -> None:
    def create(**fields: str) -> dict[str, Any]:
        inspection: dict[str, Any] = upload(database_client, fields=fields).json()
        return inspection

    first = create(target="weld", stage="final", batch_reference="A")
    create(target="weld", stage="incoming", batch_reference="B")
    create(target="casting", imaging_method="radiographic", stage="final")

    def total(**filters: str) -> int:
        response = database_client.get("/api/v1/inspections", params=filters)
        assert response.status_code == 200
        return int(response.json()["total"])

    assert total() == 3
    assert total(target="weld") == 2
    assert total(stage="final") == 2
    assert total(imaging_method="radiographic") == 1
    assert total(batch_reference="A") == 1
    assert total(batch_reference="a") == 0
    assert total(status="pending") == 3
    assert total(status="completed") == 0
    page = database_client.get(
        "/api/v1/inspections", params={"target": "weld", "stage": "final"}
    ).json()
    assert page["items"] == [first]


def test_empty_batch_reference_means_none(database_client: TestClient) -> None:
    response = upload(database_client, fields={"batch_reference": "   "})

    assert response.json()["batch_reference"] is None


@pytest.mark.parametrize(
    ("address", "code"),
    [
        (f"/api/v1/inspections/{uuid4()}", "inspection_not_found"),
        (f"/api/v1/images/{uuid4()}/content", "image_not_found"),
    ],
    ids=["inspection", "image"],
)
def test_unknown_id_is_not_found(database_client: TestClient, address: str, code: str) -> None:
    response = database_client.get(address)

    assert response.status_code == 404
    assert response.json()["code"] == code


def test_rejected_image_leaves_nothing_behind(
    database_client: TestClient, engine: Engine, storage_dir: Path
) -> None:
    response = upload(database_client, make_image("GIF"), filename="disguised.png")

    assert response.status_code == 415
    assert count_rows(engine) == (0, 0)
    assert stored_files(storage_dir) == []


def test_refused_record_removes_the_stored_file(
    database_client: TestClient,
    engine: Engine,
    storage_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The database refuses an image without a filename.
    monkeypatch.setattr("app.services.inspections.clean_filename", lambda _name: None)

    response = upload(database_client)

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error", "code": "internal_error"}
    assert count_rows(engine) == (0, 0)
    assert storage_dir.exists()  # the file was stored before the database refused
    assert stored_files(storage_dir) == []


def test_file_is_kept_when_the_commit_result_is_unknown(
    database_app: FastAPI, database_client: TestClient, engine: Engine, storage_dir: Path
) -> None:
    """Deleting it could leave a recorded inspection without its image."""

    def cut_connection(session: Session) -> None:
        process = session.scalar(text("SELECT pg_backend_pid()"))
        with engine.connect() as other:
            other.execute(text("SELECT pg_terminate_backend(:process)"), {"process": process})

    event.listen(database_app.state.session_factory, "before_commit", cut_connection)

    response = upload(database_client)

    assert response.status_code == 503
    assert response.json()["code"] == "database_unavailable"
    assert count_rows(engine) == (0, 0)
    assert len(stored_files(storage_dir)) == 1


def test_missing_image_file_is_reported(database_client: TestClient, storage_dir: Path) -> None:
    [image] = upload(database_client).json()["images"]
    [stored] = stored_files(storage_dir)
    stored.unlink()

    response = database_client.get(f"/api/v1/images/{image['id']}/content")

    assert response.status_code == 500
    assert response.json()["code"] == "image_file_missing"
    assert stored.name not in response.text


def test_readiness_with_a_working_database(database_client: TestClient) -> None:
    response = database_client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}
