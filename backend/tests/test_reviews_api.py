"""Human reviews with a real database."""

from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from tests.helpers import make_result, upload
from tests.test_analyses_api import FakeService, address, latest, service, start

__all__ = ["address", "service"]  # fixtures used below


def review(client: TestClient, address: str, **changes: Any) -> Response:
    body = {
        "request_id": str(uuid4()),
        "analysis_id": None,
        "reviewer": "Test Person",
        "decision": "accepted",
    }
    return client.post(f"{address}/reviews", json={**body, **changes})


@pytest.fixture
def analysis(database_client: TestClient, service: FakeService, address: str) -> dict[str, Any]:
    """A finished analysis with two detections."""
    start(database_client, address)
    return latest(database_client, address)


def verdicts(analysis: dict[str, Any], *values: str) -> list[dict[str, str]]:
    return [
        {"detection_id": item["id"], "verdict": value}
        for item, value in zip(analysis["detections"], values, strict=True)
    ]


def test_a_review_stores_the_decision_and_every_verdict(
    database_client: TestClient, address: str, analysis: dict[str, Any]
) -> None:
    findings = verdicts(analysis, "confirmed", "flagged")

    response = review(
        database_client,
        address,
        analysis_id=analysis["id"],
        reviewer="  Test Person ",
        decision="needs_follow_up",
        notes=" Measure the depth.\r\nThen decide. ",
        findings=findings,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["reviewer"] == "Test Person"
    assert body["notes"] == "Measure the depth.\nThen decide."
    assert body["analysis_id"] == analysis["id"]
    assert sorted(body["findings"], key=str) == sorted(findings, key=str)
    assert database_client.get(f"{address}/reviews").json() == {"items": [body]}
    inspection = database_client.get(address).json()
    assert inspection["review_status"] == "needs_follow_up"
    assert inspection["status"] == "completed"


def test_reviews_are_a_history_and_never_overwritten(
    database_client: TestClient, address: str, analysis: dict[str, Any]
) -> None:
    for decision, verdict in (("rejected", "confirmed"), ("accepted", "rejected")):
        review(
            database_client,
            address,
            analysis_id=analysis["id"],
            decision=decision,
            findings=verdicts(analysis, verdict, verdict),
        )

    items = database_client.get(f"{address}/reviews").json()["items"]
    assert [item["decision"] for item in items] == ["accepted", "rejected"]
    assert {finding["verdict"] for finding in items[1]["findings"]} == {"confirmed"}
    assert database_client.get(address).json()["review_status"] == "accepted"
    for method in ("PUT", "PATCH", "DELETE"):
        assert database_client.request(method, f"{address}/reviews").status_code == 405


def test_a_repeated_request_adds_only_one_review(database_client: TestClient, address: str) -> None:
    request_id = str(uuid4())

    first, second = (review(database_client, address, request_id=request_id) for _ in range(2))

    assert first.status_code == 201
    assert second.json() == first.json()
    assert len(database_client.get(f"{address}/reviews").json()["items"]) == 1
    other = f"/api/v1/inspections/{upload(database_client).json()['id']}"
    stolen = review(database_client, other, request_id=request_id)
    assert (stolen.status_code, stolen.json()["code"]) == (409, "request_id_used")


def test_every_detection_needs_exactly_one_verdict(
    database_client: TestClient, address: str, analysis: dict[str, Any]
) -> None:
    both = verdicts(analysis, "confirmed", "confirmed")
    stranger = {"detection_id": str(uuid4()), "verdict": "confirmed"}

    for findings in ([], both[:1], [both[0], both[0]], [*both, both[0]], [*both, stranger]):
        response = review(database_client, address, analysis_id=analysis["id"], findings=findings)
        assert (response.status_code, response.json()["code"]) == (422, "incomplete_review")
    assert database_client.get(address).json()["review_status"] == "not_reviewed"


def test_a_result_without_detections_still_needs_a_person(
    database_client: TestClient, service: FakeService, address: str
) -> None:
    service.reply(make_result(detections=[]))
    start(database_client, address)

    response = review(database_client, address, analysis_id=latest(database_client, address)["id"])

    assert response.status_code == 201
    assert database_client.get(address).json()["review_status"] == "accepted"


def test_inspections_without_ai_can_be_decided_by_a_person(
    database_client: TestClient, service: FakeService
) -> None:
    created = upload(database_client, fields={"target": "weld"}).json()
    address = f"/api/v1/inspections/{created['id']}"

    response = review(database_client, address, decision="rejected")

    assert response.status_code == 201
    inspection = database_client.get(address).json()
    assert (inspection["review_status"], inspection["status"]) == ("rejected", "pending")


def test_a_review_must_refer_to_the_newest_result(
    database_client: TestClient, service: FakeService, address: str, analysis: dict[str, Any]
) -> None:
    findings = verdicts(analysis, "confirmed", "confirmed")
    seen = {"analysis_id": analysis["id"], "findings": findings}
    assert review(database_client, address).json()["code"] == "review_outdated"
    assert review(database_client, address, **seen).status_code == 201

    service.executor.waiting = []
    start(database_client, address, analysis["id"])

    # The earlier decision no longer counts, but stays in the history.
    assert database_client.get(address).json()["review_status"] == "not_reviewed"
    running = review(database_client, address, **seen)
    assert (running.status_code, running.json()["code"]) == (409, "analysis_running")
    service.executor.run_all()
    assert review(database_client, address, **seen).json()["code"] == "review_outdated"
    assert len(database_client.get(f"{address}/reviews").json()["items"]) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("reviewer", "   "),
        ("reviewer", "x" * 101),
        ("reviewer", "a\nb"),
        ("decision", "pass"),
        ("notes", "x" * 2001),
        ("notes", "bad\0value"),
        ("request_id", "1"),
        ("findings", [{"detection_id": str(uuid4()), "verdict": "maybe"}]),
        ("extra", 1),
    ],
)
def test_invalid_values_are_refused(
    database_client: TestClient, address: str, field: str, value: Any
) -> None:
    response = review(database_client, address, **{field: value})

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"].startswith(field)


def test_inspections_can_be_filtered_by_their_decision(
    database_client: TestClient, address: str
) -> None:
    upload(database_client)
    review(database_client, address, decision="rejected")

    def total(status: str) -> int:
        response = database_client.get(f"/api/v1/inspections?review_status={status}")
        count: int = response.json()["total"]
        return count

    assert [total(s) for s in ("not_reviewed", "accepted", "rejected")] == [1, 0, 1]
    assert database_client.get("/api/v1/inspections?review_status=x").status_code == 422


def test_unknown_inspections_have_no_reviews(database_client: TestClient) -> None:
    unknown = f"/api/v1/inspections/{uuid4()}"

    assert database_client.get(f"{unknown}/reviews").status_code == 404
    assert review(database_client, unknown).status_code == 404
