"""The complete analysis workflow with a real database and an invented inference service."""

import io
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image as PillowImage
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.inspection_types import AnalysisStatus
from app.db.models import Analysis, Detection, Inspection
from app.integrations.image_storage import LocalImageStorage
from app.integrations.inference import InferenceClient
from app.services.analyses import AnalysisRunner
from tests.helpers import InlineExecutor, make_image, make_result, stored_files, upload


class FakeService:
    """The inference service. Tests change `answer` to decide what happens."""

    def __init__(self) -> None:
        self.answer: Callable[[], httpx2.Response] = lambda: httpx2.Response(
            200, json=make_result()
        )
        self.images: list[bytes] = []
        self.executor = InlineExecutor()

    def reply(self, body: dict[str, Any]) -> None:
        self.answer = lambda: httpx2.Response(200, json=body)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.images.append(request.content)
        return self.answer()


@pytest.fixture
def service(database_app: FastAPI, engine: Engine, storage_dir: Path) -> FakeService:
    service = FakeService()
    database_app.state.analysis_runner = AnalysisRunner(
        sessionmaker(engine, expire_on_commit=False),
        LocalImageStorage(storage_dir),
        InferenceClient("http://127.0.0.1:8100", 5, httpx2.MockTransport(service.handle)),
        service.executor,
        timeout_seconds=5,
    )
    return service


@pytest.fixture
def address(database_client: TestClient, service: FakeService) -> str:
    """The address of a new inspection of a steel surface."""
    return f"/api/v1/inspections/{upload(database_client).json()['id']}"


def start(client: TestClient, address: str, replaces: str | None = None) -> httpx2.Response:
    body = {"replaces_analysis_id": replaces} if replaces else None
    return client.post(f"{address}/analyses", json=body)


def latest(client: TestClient, address: str) -> dict[str, Any]:
    analysis: dict[str, Any] = client.get(f"{address}/analyses").json()["items"][0]
    return analysis


def test_a_successful_analysis_is_stored_completely(
    database_client: TestClient, service: FakeService, address: str, storage_dir: Path
) -> None:
    before = database_client.get(f"{address}/analyses").json()
    service.executor.waiting = []

    started = start(database_client, address)

    assert before == {"supported": True, "can_start": True, "items": []}
    assert started.status_code == 202
    assert started.json()["status"] == "running"
    assert database_client.get(address).json()["status"] == "processing"
    assert database_client.get(f"{address}/analyses").json()["can_start"] is False

    service.executor.run_all()

    assert database_client.get(address).json()["status"] == "completed"
    analysis = latest(database_client, address)
    assert analysis["id"] == started.json()["id"]
    assert analysis["status"] == "succeeded"
    assert analysis["finished_at"] is not None
    assert analysis["error_code"] is None
    assert analysis["model_kind"] == "mock"
    assert analysis["model_name"] == "test-model"
    assert analysis["model_version"] == "0.0.0-mock"
    assert analysis["model_sha256"] == "0" * 64
    assert analysis["schema_version"] == "1.0"
    assert analysis["confidence_threshold"] == 0.5
    assert (analysis["image_width"], analysis["image_height"]) == (64, 48)
    # Highest confidence first, although the service sent another order.
    first, second = analysis["detections"]
    assert (first["position"], first["class_label"], first["confidence"]) == (1, "Inclusion", 0.9)
    assert (second["position"], second["class_id"], second["class_name"]) == (2, 3, "2_hanfeng")
    assert [second[side] for side in ("x1", "y1", "x2", "y2")] == [1, 2, 60, 9.5]
    # The service got the original bytes, and the stored file is unchanged.
    [file] = stored_files(storage_dir)
    assert service.images == [file.read_bytes()] == [make_image()]


def test_no_detections_is_a_completed_result_without_a_decision(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    service.reply(make_result(detections=[]))

    start(database_client, address)

    assert latest(database_client, address)["detections"] == []
    inspection = database_client.get(address).json()
    assert inspection["status"] == "completed"
    # The AI never accepts a part, not even without detections.
    assert inspection["review_status"] == "not_reviewed"


@pytest.mark.parametrize(
    "fields",
    [
        {"target": "weld"},
        {"target": "casting"},
        {"imaging_method": "radiographic"},
        {"target": "weld", "imaging_method": "radiographic"},
    ],
)
def test_other_inspections_never_reach_the_model(
    database_client: TestClient, service: FakeService, fields: dict[str, str]
) -> None:
    address = f"/api/v1/inspections/{upload(database_client, fields=fields).json()['id']}"

    response = start(database_client, address)

    assert response.status_code == 422
    assert response.json()["code"] == "unsupported_inspection_type"
    assert service.images == []
    assert database_client.get(address).json()["status"] == "pending"
    assert database_client.get(f"{address}/analyses").json() == {
        "supported": False,
        "can_start": False,
        "items": [],
    }


def raise_timeout() -> httpx2.Response:
    raise httpx2.ReadTimeout("too slow")


def raise_unexpected() -> httpx2.Response:
    raise RuntimeError("programming mistake")


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (raise_timeout, "inference_timeout"),
        (lambda: httpx2.Response(503, json={}), "model_unavailable"),
        (lambda: httpx2.Response(200, json={"kind": "mock"}), "invalid_result"),
        (raise_unexpected, "internal_error"),
    ],
)
def test_a_failure_is_recorded_and_can_be_repeated(
    database_client: TestClient,
    service: FakeService,
    address: str,
    answer: Callable[[], httpx2.Response],
    code: str,
) -> None:
    service.answer = answer
    start(database_client, address)

    failed = latest(database_client, address)
    assert (failed["status"], failed["error_code"]) == ("failed", code)
    assert failed["detections"] == []
    assert failed["model_name"] is None
    assert database_client.get(address).json()["status"] == "failed"

    service.reply(make_result())
    assert start(database_client, address).status_code == 202

    assert database_client.get(address).json()["status"] == "completed"
    statuses = [
        item["status"] for item in database_client.get(f"{address}/analyses").json()["items"]
    ]
    assert statuses == ["succeeded", "failed"]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda file: file.unlink(), "image_file_missing"),
        (lambda file: file.write_bytes(make_image(size=(64, 49))), "image_file_changed"),
    ],
)
def test_a_missing_or_changed_file_is_not_analysed(
    database_client: TestClient,
    service: FakeService,
    address: str,
    storage_dir: Path,
    change: Callable[[Path], None],
    code: str,
) -> None:
    [file] = stored_files(storage_dir)
    change(file)

    start(database_client, address)

    assert latest(database_client, address)["error_code"] == code
    assert service.images == []


@pytest.mark.parametrize(
    ("width", "height", "status"),
    [(64, 48, "succeeded"), (48, 64, "succeeded"), (640, 480, "failed")],
)
def test_the_result_must_have_the_size_of_the_image(
    database_client: TestClient,
    service: FakeService,
    address: str,
    width: int,
    height: int,
    status: str,
) -> None:
    """A turned phone photo has swapped sides. Any other size belongs to another image."""
    size = {
        "width": width,
        "height": height,
        "coordinates": "original_image_pixels_origin_top_left",
    }
    service.reply(make_result(image=size, detections=[]))

    start(database_client, address)

    assert latest(database_client, address)["status"] == status


def test_the_original_of_a_turned_photo_stays_unchanged(
    database_client: TestClient, service: FakeService
) -> None:
    exif = PillowImage.Exif()
    exif[0x0112] = 6
    photo = make_image("JPEG", exif=exif)
    created = upload(database_client, photo).json()

    start(database_client, f"/api/v1/inspections/{created['id']}")

    content = database_client.get(f"/api/v1/images/{created['images'][0]['id']}/content").content
    assert service.images == [photo] == [content]
    with PillowImage.open(io.BytesIO(content)) as image:
        assert image.getexif()[0x0112] == 6


def test_a_running_analysis_is_not_started_twice(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    service.executor.waiting = []
    start(database_client, address)

    second = start(database_client, address)

    assert (second.status_code, second.json()["code"]) == (409, "analysis_running")
    service.executor.run_all()
    assert len(service.images) == 1


def test_simultaneous_requests_start_only_one_analysis(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    service.executor.waiting = []
    barrier = threading.Barrier(6)

    def request(_: int) -> int:
        barrier.wait()
        return start(database_client, address).status_code

    with ThreadPoolExecutor(6) as pool:
        codes = sorted(pool.map(request, range(6)))

    assert codes == [202, 409, 409, 409, 409, 409]
    assert len(service.executor.waiting) == 1


def test_the_result_of_a_real_model_is_final(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    service.reply({**make_result(), "kind": "model"})
    start(database_client, address)
    analysis_id = latest(database_client, address)["id"]

    for replaces in (None, analysis_id):
        response = start(database_client, address, replaces)
        assert (response.status_code, response.json()["code"]) == (409, "already_analysed")
    assert database_client.get(f"{address}/analyses").json()["can_start"] is False
    assert len(service.images) == 1


@pytest.mark.parametrize("kind", ["mock", "smoke_test"])
def test_a_test_result_can_be_replaced_once_per_request(
    database_client: TestClient, service: FakeService, address: str, kind: str
) -> None:
    service.reply({**make_result(), "kind": kind})
    start(database_client, address)
    mock_id = latest(database_client, address)["id"]
    assert start(database_client, address).status_code == 409
    service.reply({**make_result(), "kind": "model"})

    assert start(database_client, address, mock_id).status_code == 202
    # The same request again, for example after a broken connection
    assert start(database_client, address, mock_id).status_code == 409

    items = database_client.get(f"{address}/analyses").json()["items"]
    assert [item["model_kind"] for item in items] == ["model", kind]
    assert len(items[1]["detections"]) == 2  # the old result is kept


def test_an_interrupted_analysis_can_be_started_again(
    database_client: TestClient, service: FakeService, address: str, engine: Engine
) -> None:
    service.executor.waiting = []
    start(database_client, address)
    with engine.begin() as connection:
        connection.execute(text("UPDATE analyses SET started_at = now() - interval '1 hour'"))
    late_jobs, service.executor.waiting = service.executor.waiting, []

    assert database_client.get(f"{address}/analyses").json()["can_start"] is True
    assert start(database_client, address).status_code == 202
    for job in late_jobs:
        job()  # the old work wakes up, but must not change anything

    items = database_client.get(f"{address}/analyses").json()["items"]
    assert [item["status"] for item in items] == ["running", "failed"]
    assert items[1]["error_code"] == "interrupted"
    assert service.images == []
    service.executor.run_all()
    assert latest(database_client, address)["status"] == "succeeded"


def test_a_late_result_is_ignored(
    database_client: TestClient, service: FakeService, address: str, engine: Engine
) -> None:
    def answer_after_being_replaced() -> httpx2.Response:
        with Session(engine) as session:
            analysis = session.scalars(select(Analysis)).one()
            analysis.status = AnalysisStatus.FAILED
            analysis.error_code = "interrupted"
            analysis.finished_at = datetime.now(UTC)
            session.commit()
        return httpx2.Response(200, json=make_result())

    service.answer = answer_after_being_replaced
    start(database_client, address)

    assert latest(database_client, address)["error_code"] == "interrupted"
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Detection)) == 0


def test_the_background_worker_of_the_real_app_is_used(
    database_client: TestClient, database_app: FastAPI, engine: Engine
) -> None:
    """Without the fake executor: the request returns at once, and the failure is recorded."""
    runner = database_app.state.analysis_runner
    runner._client = InferenceClient(
        "http://127.0.0.1:8100", 5, httpx2.MockTransport(lambda _: httpx2.Response(503))
    )
    address = f"/api/v1/inspections/{upload(database_client).json()['id']}"

    assert start(database_client, address).status_code == 202
    runner._executor.shutdown(wait=True)

    assert latest(database_client, address)["error_code"] == "model_unavailable"


def test_unknown_inspections_and_fields_are_refused(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    unknown = f"/api/v1/inspections/{uuid4()}"

    assert start(database_client, unknown).json()["code"] == "inspection_not_found"
    assert database_client.get(f"{unknown}/analyses").status_code == 404
    response = database_client.post(f"{address}/analyses", json={"force": True})
    assert response.status_code == 422


def test_other_websites_cannot_start_an_analysis(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    response = database_client.post(f"{address}/analyses", headers={"Origin": "http://evil.test"})

    assert response.status_code == 403
    assert service.images == []


@pytest.mark.parametrize(
    ("constraint", "statement"),
    [
        (
            "uq_analyses_running",
            "INSERT INTO analyses (id, inspection_id, image_id, status) "
            "SELECT gen_random_uuid(), inspection_id, id, 'running' FROM images, "
            "generate_series(1, 2)",
        ),
        (
            "ck_analyses_succeeded",
            "INSERT INTO analyses "
            "(id, inspection_id, image_id, status, finished_at) "
            "SELECT gen_random_uuid(), inspection_id, id, 'succeeded', now() FROM images",
        ),
        (
            "ck_analyses_failed",
            "INSERT INTO analyses (id, inspection_id, image_id, status) "
            "SELECT gen_random_uuid(), inspection_id, id, 'failed' FROM images",
        ),
        (
            "ck_analyses_status",
            "INSERT INTO analyses (id, inspection_id, image_id, status) "
            "SELECT gen_random_uuid(), inspection_id, id, 'unknown' FROM images",
        ),
    ],
)
def test_the_database_itself_refuses_impossible_analyses(
    database_client: TestClient, address: str, engine: Engine, constraint: str, statement: str
) -> None:
    with pytest.raises(IntegrityError, match=constraint), engine.begin() as connection:
        connection.execute(text(statement))


def test_analysis_updates_the_time_of_the_inspection(
    database_client: TestClient, service: FakeService, address: str, engine: Engine
) -> None:
    start(database_client, address)

    with Session(engine) as session:
        inspection = session.scalars(select(Inspection)).one()
        assert inspection.updated_at > inspection.created_at
        assert inspection.updated_at - inspection.created_at < timedelta(minutes=1)
