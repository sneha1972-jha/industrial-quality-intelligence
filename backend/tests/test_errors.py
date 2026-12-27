import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import ALLOWED_ORIGIN
from tests.helpers import stored_files, upload


@pytest.fixture
def failing_route(app: FastAPI) -> None:
    @app.get("/failing-route")
    async def fail() -> None:
        raise RuntimeError("private internal detail")


@pytest.mark.usefixtures("failing_route")
def test_unexpected_error_does_not_leak_details(client: TestClient) -> None:
    response = client.get("/failing-route")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error", "code": "internal_error"}


@pytest.mark.usefixtures("failing_route")
def test_unexpected_error_is_readable_by_the_frontend(client: TestClient) -> None:
    response = client.get("/failing-route", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


@pytest.mark.usefixtures("failing_route")
def test_unexpected_error_is_logged_with_its_cause(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    client.get("/failing-route")

    errors = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert len(errors) == 1
    assert errors[0].exc_info
    assert str(errors[0].exc_info[1]) == "private internal detail"


def test_unknown_address_uses_the_common_error_format(client: TestClient) -> None:
    response = client.get("/unknown")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found", "code": "not_found"}


def test_stopped_database_is_reported_without_secrets(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = client.get("/health/ready", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 503
    assert response.json() == {
        "detail": "The database is not available",
        "code": "database_unavailable",
    }
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "The database is not available" in caplog.text
    assert "hidden-pw" not in caplog.text


def test_stopped_database_does_not_affect_the_basic_health_check(client: TestClient) -> None:
    assert client.get("/health").status_code == 200


def test_stopped_database_leaves_no_file_behind(client: TestClient, storage_dir: Path) -> None:
    response = upload(client)

    assert response.status_code == 503
    assert storage_dir.exists()  # the file was stored before the database failed
    assert stored_files(storage_dir) == []


def test_unusable_storage_is_reported(client: TestClient, storage_dir: Path) -> None:
    storage_dir.write_text("a file where the folder should be")

    response = upload(client)

    assert response.status_code == 503
    assert response.json()["code"] == "storage_unavailable"
    assert response.json()["detail"] == "The image could not be stored"
