"""Communication with the inference service, without a real network."""

import json
import re
import runpy
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import REPOSITORY_ROOT
from app.integrations.inference import InferenceClient, InferenceError
from app.integrations.inference_contract import InferenceResult
from tests.helpers import make_result

Handler = Callable[[httpx2.Request], httpx2.Response]


def client_for(handler: Handler) -> InferenceClient:
    return InferenceClient("http://127.0.0.1:8100", 5, httpx2.MockTransport(handler))


def answer(status_code: int, body: Any) -> Handler:
    return lambda _request: httpx2.Response(status_code, json=body)


def test_sends_the_original_image_and_reads_the_result() -> None:
    requests: list[httpx2.Request] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=make_result())

    reply = client_for(handle).analyse(b"image bytes", "image/png")

    [request] = requests
    assert (request.method, request.url.path) == ("POST", "/v1/predictions")
    assert request.content == b"image bytes"
    assert request.headers["content-type"] == "image/png"
    assert reply.kind == "mock"
    assert reply.class_labels[3] == "Weld line"
    assert reply.result.detections[0].box == (1, 2, 60, 9.5)


def raising(error: type[httpx2.HTTPError]) -> Handler:
    def handle(request: httpx2.Request) -> httpx2.Response:
        raise error("no connection")

    return handle


@pytest.mark.parametrize(
    ("handler", "code"),
    [
        (raising(httpx2.ConnectError), "inference_unreachable"),
        (raising(httpx2.ConnectTimeout), "inference_unreachable"),
        (raising(httpx2.ReadError), "inference_unreachable"),
        (raising(httpx2.ReadTimeout), "inference_timeout"),
        (answer(503, {"code": "model_unavailable"}), "model_unavailable"),
        (answer(422, {"code": "invalid_image"}), "image_refused"),
        (answer(413, {"code": "image_too_large"}), "image_refused"),
        (answer(500, {"code": "prediction_failed"}), "inference_failed"),
        (answer(302, {}), "inference_failed"),
    ],
)
def test_failures_have_a_clear_code(handler: Handler, code: str) -> None:
    with pytest.raises(InferenceError) as caught:
        client_for(handler).analyse(b"image", "image/png")

    assert caught.value.code == code


def detection(**changes: Any) -> dict[str, Any]:
    values = {"class_id": 3, "class_name": "2_hanfeng", "confidence": 0.9, "box": [1, 2, 30, 40]}
    return {**values, **changes}


@pytest.mark.parametrize(
    "body",
    [
        {},
        [],
        {**make_result(), "kind": "real"},
        {**make_result(), "class_labels": {}},
        make_result(schema_version="2.0"),
        make_result(model={"name": "x", "version": "1", "sha256": "abc"}),
        make_result(model={"name": "x", "sha256": "0" * 64}),
        make_result(image={"width": 64, "height": 48, "coordinates": "relative"}),
        make_result(confidence_threshold=1.5),
        make_result(detections=[detection(box=[1, 2, 65, 40])]),
        make_result(detections=[detection(box=[-1, 2, 30, 40])]),
        make_result(detections=[detection(box=[30, 2, 30, 40])]),
        make_result(detections=[detection(box=[1, 2, 30])]),
        make_result(detections=[detection(confidence=0.4)]),
        make_result(detections=[detection(confidence=93)]),
        make_result(detections=[detection(class_id=4)]),
    ],
)
def test_results_that_break_the_contract_are_refused(body: Any) -> None:
    with pytest.raises(InferenceError) as caught:
        client_for(answer(200, body)).analyse(b"image", "image/png")

    assert caught.value.code == "invalid_result"


def test_text_and_impossible_numbers_are_refused() -> None:
    nan = json.dumps(make_result(detections=[detection(box=[1, 2, float("nan"), 40])]))
    for content in ("<html>", "", nan):
        client = client_for(lambda _, text=content: httpx2.Response(200, text=text))  # type: ignore[misc]
        with pytest.raises(InferenceError, match="invalid_result"):
            client.analyse(b"image", "image/png")


def test_the_documented_example_is_accepted() -> None:
    """Notices when the machine learning part changes the contract."""
    guide = (REPOSITORY_ROOT / "ml" / "docs" / "output-contract.md").read_text(encoding="utf-8")
    [example] = re.findall(r"```json\n(.*?)```", guide, re.DOTALL)

    result = InferenceResult.model_validate_json(example.replace("<64 characters>", "a" * 64))

    classes = runpy.run_path(str(REPOSITORY_ROOT / "ml" / "steel_defects" / "classes.py"))
    names = {c.id: c.name for c in classes["CLASSES"]}
    assert result.detections
    for item in result.detections:
        assert names[item.class_id] == item.class_name


MODEL = {"name": "gc10", "version": "1.0.0", "sha256": "a" * 64}


@pytest.mark.parametrize(
    ("handler", "status_code", "body"),
    [
        (
            answer(200, {"status": "ready", "kind": "model", "model": MODEL}),
            200,
            {
                "status": "ready",
                "model_kind": "model",
                "model_name": "gc10",
                "model_version": "1.0.0",
            },
        ),
        (answer(200, {"status": "unavailable", "reason": "C:/secret"}), 503, "model_unavailable"),
        (answer(200, {"status": "ready"}), 503, "inference_unavailable"),
        (answer(500, {}), 503, "inference_unavailable"),
        (raising(httpx2.ConnectError), 503, "inference_unavailable"),
        (raising(httpx2.ReadTimeout), 503, "inference_unavailable"),
    ],
)
def test_health_names_the_model_or_the_problem(
    app: FastAPI, client: TestClient, handler: Handler, status_code: int, body: Any
) -> None:
    app.state.inference_client = client_for(handler)

    response = client.get("/health/inference")

    assert response.status_code == status_code
    assert (response.json() if status_code == 200 else response.json()["code"]) == body
    # The internal address and folders stay secret.
    assert "8100" not in response.text
    assert "secret" not in response.text
