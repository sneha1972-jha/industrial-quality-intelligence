"""The HTTP interface."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from iqip_inference import app as app_module
from iqip_inference.app import MAX_IMAGE_BYTES, create_app
from iqip_inference.config import Settings
from iqip_inference.engines import Engine, EngineKind, MockEngine, load_engine
from tests.conftest import settings


def test_mock_service_answers_with_a_clear_label(
    mock_client: TestClient, steel_image: Path
) -> None:
    health = mock_client.get("/health")
    response = mock_client.post("/v1/predictions", content=steel_image.read_bytes())

    assert health.json() == {
        "status": "ready",
        "kind": "mock",
        "model": {"name": "mock-no-real-model", "version": "0.0.0-mock", "sha256": "0" * 64},
    }
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "mock"
    assert body["class_labels"]["3"] == "Weld line"
    assert body["result"]["model"] == health.json()["model"]
    assert body["result"]["image"]["width"] == 640


def test_packaged_model_is_loaded_once_and_reused(
    package: Path, steel_image: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    loaded = []

    def count_and_load(values: Settings) -> Engine:
        loaded.append(values)
        return load_engine(values)

    monkeypatch.setattr(app_module, "load_engine", count_and_load)

    with TestClient(
        create_app(settings(model_package_dir=package)), base_url="http://localhost"
    ) as client:
        first, second = (
            client.post("/v1/predictions", content=steel_image.read_bytes()) for _ in range(2)
        )

    assert first.status_code == 200
    assert first.json() == second.json()
    assert first.json()["kind"] == "smoke_test"
    assert first.json()["result"]["detections"]
    assert len(loaded) == 1


def test_without_a_model_the_service_explains_the_problem(steel_image: Path) -> None:
    with TestClient(create_app(settings()), base_url="http://localhost") as client:
        health = client.get("/health").json()
        response = client.post("/v1/predictions", content=steel_image.read_bytes())

    assert health["status"] == "unavailable"
    assert "INFERENCE_MODEL_PACKAGE_DIR" in health["reason"]
    assert response.status_code == 503
    assert response.json()["code"] == "model_unavailable"


@pytest.mark.parametrize("content", [b"", b"not an image", b"\x89PNG\r\n\x1a\nbroken"])
def test_invalid_images_are_refused(mock_client: TestClient, content: bytes) -> None:
    response = mock_client.post("/v1/predictions", content=content)

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_image"


def test_too_large_images_are_refused(mock_client: TestClient) -> None:
    response = mock_client.post("/v1/predictions", content=b"x" * (MAX_IMAGE_BYTES + 1))

    assert response.status_code == 413
    assert response.json()["code"] == "image_too_large"


class BrokenEngine(MockEngine):
    kind = EngineKind.MOCK

    def predict(self, file: Path) -> dict[str, Any]:
        raise RuntimeError(f"secret detail about {file}")


@pytest.fixture
def broken_app(monkeypatch: pytest.MonkeyPatch) -> Iterator[FastAPI]:
    monkeypatch.setattr(app_module, "load_engine", lambda _: BrokenEngine())
    yield create_app(settings(mode="mock"))


def test_an_unexpected_failure_hides_details(broken_app: FastAPI, steel_image: Path) -> None:
    with TestClient(broken_app, base_url="http://localhost") as client:
        response = client.post("/v1/predictions", content=steel_image.read_bytes())

        assert response.status_code == 500
        assert response.json() == {"code": "prediction_failed", "detail": "The prediction failed"}
        # One failed image does not stop the service.
        assert client.get("/health").json()["status"] == "ready"


def test_only_the_backend_on_this_computer_is_served(mock_client: TestClient) -> None:
    browser = mock_client.post(
        "/v1/predictions", content=b"x", headers={"Origin": "http://localhost:5173"}
    )
    stranger = mock_client.get("/health", headers={"Host": "evil.test"})

    assert (browser.status_code, browser.json()["code"]) == (403, "browser_not_allowed")
    assert stranger.status_code == 400
