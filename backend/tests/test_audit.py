"""The audit log and the reports, which it records."""

from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from app.core.audit_actions import AuditAction
from app.core.permissions import Role
from tests import database
from tests.conftest import new_client
from tests.helpers import sign_in, upload
from tests.test_analyses_api import address, service
from tests.test_reviews_api import analysis, review, verdicts

__all__ = ["address", "analysis", "service"]  # fixtures used below


def events(client: TestClient, query: str = "") -> list[dict[str, Any]]:
    """Oldest first, which is easier to compare."""
    items: list[dict[str, Any]] = client.get(f"/api/v1/audit-events?{query}").json()["items"]
    return items[::-1]


def test_the_work_on_an_inspection_is_recorded(
    database_client: TestClient, address: str, analysis: dict[str, Any]
) -> None:
    findings = verdicts(analysis, "confirmed", "confirmed")
    saved = review(database_client, address, analysis_id=analysis["id"], findings=findings).json()
    report = database_client.post(f"{address}/reports").json()
    database_client.post(f"{address}/reports/exports", json={"reference": report["reference"]})

    log = events(database_client)

    assert [event["action"] for event in log] == [
        "inspection_created",
        "image_uploaded",
        "analysis_started",
        "analysis_finished",
        "review_submitted",
        "report_generated",
        "report_exported",
    ]
    assert {event["subject_id"] for event in log} == {address.rsplit("/", 1)[-1]}
    # The model finishes the analysis, not the person who started it.
    assert [event["actor_username"] for event in log].count(None) == 1
    assert log[3]["actor_username"] is None
    assert log[3]["details"]["model_version"] == "0.0.0-mock"
    assert log[4]["details"] == {"review_id": saved["id"], "decision": "accepted"}
    assert log[5]["details"] == log[6]["details"] == {"reference": report["reference"]}


def test_a_repeated_review_is_recorded_once(database_client: TestClient, address: str) -> None:
    for _ in range(2):
        review(database_client, address, request_id="00000000-0000-4000-8000-000000000001")

    assert len(events(database_client, "action=review_submitted")) == 1


def test_a_refused_action_is_not_recorded_as_done(
    database_client: TestClient, address: str
) -> None:
    review(database_client, address, analysis_id=str(uuid4()))

    assert events(database_client, "action=review_submitted") == []


def test_reading_the_review_history_is_recorded_once_per_visit(
    database_client: TestClient, database_app: FastAPI, engine: Engine, address: str
) -> None:
    other = new_client(database_app)
    sign_in(other, engine, Role.QUALITY_MANAGER, username="manager")

    for client in (database_client, database_client, other):
        client.get(f"{address}/reviews")

    log = events(database_client, "action=review_history_viewed")
    assert [event["actor_username"] for event in log] == ["test.person", "manager"]


def test_account_changes_are_recorded_without_passwords(
    visitor: TestClient, engine: Engine
) -> None:
    admin = sign_in(visitor, engine, Role.ADMINISTRATOR, username="admin")
    body = {"username": "rita", "full_name": "Rita", "roles": ["inspector"]}
    created = visitor.post("/api/v1/users", json=body).json()
    user_address = f"/api/v1/users/{created['user']['id']}"
    visitor.patch(user_address, json={"roles": ["quality_manager"], "is_active": False})
    visitor.patch(user_address, json={"is_active": False})  # changes nothing
    reset = visitor.post(f"{user_address}/password-reset").json()
    visitor.post(f"{user_address}/session-revocation")

    log = events(visitor)

    assert [event["action"] for event in log] == [
        "user_created",
        "user_changed",
        "password_reset",
        "sessions_revoked",
    ]
    assert {event["actor_username"] for event in log} == {admin.username}
    assert log[1]["details"] == {
        "username": "rita",
        "roles": {"from": ["inspector"], "to": ["quality_manager"]},
        "is_active": {"from": True, "to": False},
    }
    for secret in (created["temporary_password"], reset["temporary_password"]):
        assert secret not in str(log)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET actor_username = 'somebody'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
    ],
)
def test_the_database_protects_the_log(
    database_client: TestClient, engine: Engine, statement: str
) -> None:
    upload(database_client)

    with pytest.raises(DBAPIError, match="cannot be changed or deleted"):
        with engine.begin() as connection:
            connection.execute(text(statement))

    assert len(events(database_client)) == 2


def test_the_log_can_be_read_in_pages_and_filtered(database_client: TestClient) -> None:
    for _ in range(2):
        upload(database_client)

    first = database_client.get("/api/v1/audit-events?limit=3").json()
    second = database_client.get(
        f"/api/v1/audit-events?limit=3&before={first['next_before']}"
    ).json()

    assert (len(first["items"]), len(second["items"])) == (3, 1)
    assert second["next_before"] is None
    assert min(event["id"] for event in first["items"]) > second["items"][0]["id"]
    assert len(events(database_client, "action=image_uploaded&username=Test.Person")) == 2
    assert events(database_client, "username=somebody") == []
    assert database_client.get("/api/v1/audit-events?action=x").status_code == 422


def test_the_database_knows_every_action(engine: Engine) -> None:
    """Alembic does not compare CHECK constraints, so this keeps them equal to the enum."""
    insert = text("INSERT INTO audit_events (action, details) VALUES (:action, '{}')")
    with engine.begin() as connection:
        connection.execute(insert, [{"action": action.value} for action in AuditAction])
    with pytest.raises(DBAPIError, match="ck_audit_events_action"):
        with engine.begin() as connection:
            connection.execute(insert, {"action": "unknown"})


# --- Reports ---


def test_a_report_contains_everything_and_its_creator(
    database_client: TestClient, address: str, analysis: dict[str, Any]
) -> None:
    findings = verdicts(analysis, "confirmed", "flagged")
    review(database_client, address, analysis_id=analysis["id"], findings=findings)

    response = database_client.post(f"{address}/reports")

    assert response.status_code == 201
    report = response.json()
    assert report["created_by"] == "Test Person"
    assert report["inspection"] == database_client.get(address).json()
    assert report["analyses"] == database_client.get(f"{address}/analyses").json()
    assert report["reviews"] == database_client.get(f"{address}/reviews").json()
    inspection_id = report["inspection"]["id"]
    expected = f"IQIP-{inspection_id[:8]}-{analysis['id'][:8]}-R1".upper()
    assert report["reference"] == expected


def test_a_report_without_a_result_says_so(database_client: TestClient, address: str) -> None:
    assert database_client.post(f"{address}/reports").json()["reference"].endswith("-NO-AI-R0")


def test_only_an_own_report_can_be_exported(
    database_client: TestClient, database_app: FastAPI, engine: Engine, address: str
) -> None:
    reference = database_client.post(f"{address}/reports").json()["reference"]
    other = new_client(database_app)
    sign_in(other, engine, Role.QUALITY_MANAGER, username="manager")

    def export(client: TestClient, value: str) -> tuple[int, str | None]:
        response = client.post(f"{address}/reports/exports", json={"reference": value})
        return response.status_code, response.json().get("code")

    assert export(other, reference) == (409, "report_not_created")
    assert export(database_client, "IQIP-INVENTED") == (409, "report_not_created")
    assert export(database_client, reference) == (201, None)


# --- Old data ---


@pytest.fixture
def before_accounts(engine: Engine, database_url: SecretStr) -> Iterator[Engine]:
    """The database as it was before this migration."""
    config = database.alembic_config(database_url)
    command.downgrade(config, "0002")
    yield engine
    command.upgrade(config, "head")


def test_existing_inspections_and_reviews_survive_the_migration(
    before_accounts: Engine, database_url: SecretStr, visitor: TestClient
) -> None:
    inspection_id, review_id = str(uuid4()), str(uuid4())
    with before_accounts.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO inspections (id, target, imaging_method, stage, status, "
                "review_status) VALUES (:id, 'weld', 'visual', 'final', 'pending', 'accepted')"
            ),
            {"id": inspection_id},
        )
        connection.execute(
            text(
                "INSERT INTO reviews (id, request_id, inspection_id, reviewer, decision) "
                "VALUES (:id, :id, :inspection, 'Typed Name', 'accepted')"
            ),
            {"id": review_id, "inspection": inspection_id},
        )

    config = database.alembic_config(database_url)
    command.upgrade(config, "head")

    sign_in(visitor, before_accounts, Role.QUALITY_REVIEWER)
    inspection = visitor.get(f"/api/v1/inspections/{inspection_id}").json()
    assert (inspection["review_status"], inspection["created_by"]) == ("accepted", None)
    [old] = visitor.get(f"/api/v1/inspections/{inspection_id}/reviews").json()["items"]
    assert (old["id"], old["reviewer"]) == (review_id, "Typed Name")
    # Nobody can prove who typed the name, so it must not look verified.
    assert old["reviewer_username"] is None

    # Going back also keeps them. Only accounts and the log are lost.
    command.downgrade(config, "0002")
    with before_accounts.connect() as connection:
        assert connection.scalar(text("SELECT reviewer FROM reviews")) == "Typed Name"
