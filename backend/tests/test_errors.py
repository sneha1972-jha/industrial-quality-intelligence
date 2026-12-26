import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.conftest import ALLOWED_ORIGIN


@pytest.fixture(autouse=True)
def failing_route(app: FastAPI) -> None:
    @app.get("/failing-route")
    async def fail() -> None:
        raise RuntimeError("private internal detail")


def test_unexpected_error_does_not_leak_details(client: TestClient) -> None:
    response = client.get("/failing-route")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


def test_unexpected_error_is_readable_by_the_frontend(client: TestClient) -> None:
    response = client.get("/failing-route", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def test_unexpected_error_is_logged_with_its_cause(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    client.get("/failing-route")

    errors = [record for record in caplog.records if record.levelno == logging.ERROR]
    assert len(errors) == 1
    assert errors[0].exc_info is not None
    assert str(errors[0].exc_info[1]) == "private internal detail"
