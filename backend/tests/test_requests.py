"""Invalid, oversized and untrusted requests. None of these need a database."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.request_checks import MAX_REQUEST_BYTES, MAX_UPLOAD_BYTES
from tests.conftest import ALLOWED_ORIGIN
from tests.helpers import SESSION_COOKIE, make_image, stored_files, upload

MEGABYTE = 1024 * 1024


@pytest.mark.parametrize(
    ("content", "status_code", "code"),
    [
        (make_image("GIF"), 415, "unsupported_image_type"),
        (b"plain text", 415, "unsupported_image_type"),
        (make_image("PNG")[:100], 422, "invalid_image"),
        (make_image("PNG", size=(10, 10)), 422, "image_dimensions_not_allowed"),
    ],
    ids=["gif", "text", "damaged", "tiny"],
)
def test_unacceptable_image_is_rejected(
    client: TestClient, storage_dir: Path, content: bytes, status_code: int, code: str
) -> None:
    response = upload(client, content)

    assert (response.status_code, response.json()["code"]) == (status_code, code)
    assert stored_files(storage_dir) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("target", "concrete"),
        ("imaging_method", ""),
        ("stage", "INCOMING"),
        ("batch_reference", "x" * 101),
        ("batch_reference", "bad\0value"),
    ],
)
def test_invalid_field_is_named_without_repeating_it(
    client: TestClient, field: str, value: str
) -> None:
    response = upload(client, fields={field: value})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert [error["field"] for error in body["errors"]] == [field]
    if value:
        assert value not in response.text


def test_missing_fields_are_all_named(client: TestClient) -> None:
    response = client.post("/api/v1/inspections", data={"stage": "final"})

    assert response.status_code == 422
    fields = {error["field"] for error in response.json()["errors"]}
    assert fields == {"target", "imaging_method", "image"}


def test_second_image_is_refused(client: TestClient) -> None:
    files = [("image", ("part.png", make_image(), "image/png"))] * 2

    response = client.post("/api/v1/inspections", files=files)

    assert response.status_code == 400
    assert response.json()["code"] == "bad_request"


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=101",
        "offset=-1",
        "offset=1000001",
        "target=concrete",
        "status=x",
        "batch_reference=%00",
    ],
)
def test_invalid_list_query_is_rejected(client: TestClient, query: str) -> None:
    response = client.get(f"/api/v1/inspections?{query}")

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


@pytest.mark.parametrize("address", ["/api/v1/inspections/42", "/api/v1/images/42/content"])
def test_malformed_id_is_rejected(client: TestClient, address: str) -> None:
    assert client.get(address).status_code == 422


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
def test_inspections_cannot_be_changed_or_deleted(client: TestClient, method: str) -> None:
    response = client.request(method, "/api/v1/inspections/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 405
    assert response.json()["code"] == "method_not_allowed"


def test_image_one_byte_too_large_is_rejected(client: TestClient, storage_dir: Path) -> None:
    response = upload(client, make_image("JPEG").ljust(MAX_UPLOAD_BYTES + 1, b"\0"))

    assert response.status_code == 413
    assert response.json()["code"] == "upload_too_large"
    assert stored_files(storage_dir) == []


def send_endless_upload(app: FastAPI, headers: dict[str, str]) -> tuple[int, dict[str, Any], int]:
    """Send megabytes until the app answers. Returns status, body and bytes it accepted."""
    start = (
        b'--line\r\nContent-Disposition: form-data; name="image"; filename="big.png"\r\n'
        b"Content-Type: image/png\r\n\r\n"
    )
    accepted = 0
    sent: list[Any] = []

    async def receive() -> dict[str, Any]:
        nonlocal accepted
        chunk = start if accepted == 0 else b"x" * MEGABYTE
        accepted += len(chunk)
        assert accepted < 100 * MEGABYTE, "the app did not stop reading"
        return {"type": "http.request", "body": chunk, "more_body": True}

    async def send(message: Any) -> None:
        sent.append(message)

    all_headers = {
        "host": "localhost",
        "origin": ALLOWED_ORIGIN,
        "content-type": "multipart/form-data; boundary=line",
        "cookie": f"{SESSION_COOKIE}=x",
        **headers,
    }
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/inspections",
        "raw_path": b"/api/v1/inspections",
        "root_path": "",
        "query_string": b"",
        "headers": [(name.encode(), value.encode()) for name, value in all_headers.items()],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 8000),
    }
    asyncio.run(app(scope, receive, send))

    start_message = next(message for message in sent if message["type"] == "http.response.start")
    assert (b"access-control-allow-origin", ALLOWED_ORIGIN.encode()) in start_message["headers"]
    body = b"".join(message.get("body", b"") for message in sent)
    return start_message["status"], json.loads(body), accepted


def test_upload_of_unknown_size_is_stopped_at_the_limit(app: FastAPI) -> None:
    status_code, body, accepted = send_endless_upload(app, {"transfer-encoding": "chunked"})

    assert (status_code, body["code"]) == (413, "upload_too_large")
    assert MAX_REQUEST_BYTES < accepted <= MAX_REQUEST_BYTES + MEGABYTE


def test_upload_announcing_a_large_size_is_refused_unread(app: FastAPI) -> None:
    status_code, body, accepted = send_endless_upload(
        app, {"content-length": str(MAX_REQUEST_BYTES + 1)}
    )

    assert (status_code, body["code"]) == (413, "upload_too_large")
    assert accepted == 0


@pytest.mark.parametrize("origin", ["http://evil.test", "null", "http://localhost:9999"])
def test_upload_from_an_unknown_website_is_refused(
    client: TestClient, storage_dir: Path, origin: str
) -> None:
    response = upload(client, headers={"Origin": origin})

    assert response.status_code == 403
    assert response.json()["code"] == "origin_not_allowed"
    assert stored_files(storage_dir) == []


# The second one is the API's own address, used by its /docs page.
@pytest.mark.parametrize("origin", [ALLOWED_ORIGIN, "http://localhost"])
def test_upload_from_a_trusted_website_reaches_validation(client: TestClient, origin: str) -> None:
    response = upload(client, b"not an image", headers={"Origin": origin})

    assert response.json()["code"] == "unsupported_image_type"


@pytest.mark.parametrize("host", ["evil.test", "localhost.evil.test", "192.168.1.5:8000", "[", ""])
def test_unknown_host_is_refused(client: TestClient, host: str) -> None:
    response = client.get("/health", headers={"Host": host})

    assert response.status_code == 400
    assert response.json()["code"] == "host_not_allowed"


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "[::1]:8000", "LOCALHOST"])
def test_local_host_is_accepted(client: TestClient, host: str) -> None:
    assert client.get("/health", headers={"Host": host}).status_code == 200
