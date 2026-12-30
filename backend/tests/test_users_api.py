"""Accounts managed by administrators, and the command line."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app import manage
from app.core.config import Settings
from app.core.permissions import Role
from app.db.models import AuditEvent, User
from app.services.accounts import Account
from tests.conftest import new_client
from tests.helpers import sign_in

NEW_USER = {"username": "rita", "full_name": "Rita Example", "roles": ["quality_reviewer"]}


@pytest.fixture
def admin(visitor: TestClient, engine: Engine) -> Account:
    return sign_in(visitor, engine, Role.ADMINISTRATOR, username="admin")


def create(client: TestClient, **changes: Any) -> Response:
    return client.post("/api/v1/users", json={**NEW_USER, **changes})


def change(client: TestClient, user_id: object, **changes: Any) -> Response:
    return client.patch(f"/api/v1/users/{user_id}", json=changes)


def test_a_new_account_gets_a_temporary_password(
    visitor: TestClient, database_app: FastAPI, admin: Account
) -> None:
    created = create(visitor, username=" Rita ")

    assert created.status_code == 201
    body = created.json()
    assert body["user"]["username"] == "rita"
    assert body["user"]["roles"] == ["quality_reviewer"]
    assert body["user"]["temporary_password_expires_at"] is not None
    page = visitor.get("/api/v1/users").json()
    assert [user["username"] for user in page["items"]] == ["admin", "rita"]
    assert page["total"] == 2
    assert "password_hash" not in str(page)
    assert body["temporary_password"] not in str(page)

    login = {"username": "rita", "password": body["temporary_password"]}
    assert new_client(database_app).post("/api/v1/auth/login", json=login).status_code == 200


def test_user_names_are_unique(visitor: TestClient, admin: Account) -> None:
    create(visitor)

    response = create(visitor, username="RITA")

    assert (response.status_code, response.json()["code"]) == (409, "username_taken")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("username", "ab"),
        ("username", "has space"),
        ("username", "x" * 51),
        ("username", "ünal"),
        ("full_name", " "),
        ("full_name", "a\nb"),
        ("roles", []),
        ("roles", ["owner"]),
        ("password", "chosen by the administrator"),
    ],
)
def test_invalid_accounts_are_refused(
    visitor: TestClient, admin: Account, field: str, value: Any
) -> None:
    response = create(visitor, **{field: value})

    assert response.status_code == 422
    assert response.json()["errors"][0]["field"].startswith(field)


@pytest.mark.parametrize("changes", [{"roles": ["inspector"]}, {"is_active": False}])
def test_changed_rights_end_the_sessions_at_once(
    visitor: TestClient,
    database_app: FastAPI,
    engine: Engine,
    admin: Account,
    changes: dict[str, Any],
) -> None:
    rita = new_client(database_app)
    account = sign_in(rita, engine, Role.QUALITY_MANAGER, username="rita")
    assert rita.get("/api/v1/auth/me").status_code == 200

    response = change(visitor, account.user_id, **changes)

    assert response.status_code == 200
    assert {name: response.json()[name] for name in changes} == changes
    assert rita.get("/api/v1/auth/me").status_code == 401


def test_a_new_name_keeps_the_session(
    visitor: TestClient, database_app: FastAPI, engine: Engine, admin: Account
) -> None:
    rita = new_client(database_app)
    account = sign_in(rita, engine, Role.INSPECTOR, username="rita")

    change(visitor, account.user_id, full_name="Rita Newname")

    assert rita.get("/api/v1/auth/me").json()["full_name"] == "Rita Newname"


@pytest.mark.parametrize("changes", [{"is_active": False}, {"roles": ["inspector"]}])
def test_the_last_administrator_must_remain(
    visitor: TestClient, admin: Account, changes: dict[str, Any]
) -> None:
    response = change(visitor, admin.user_id, **changes)

    assert (response.status_code, response.json()["code"]) == (409, "last_administrator")
    assert visitor.get("/api/v1/users").json()["items"][0]["roles"] == ["administrator"]


def test_two_administrators_cannot_remove_each_other_at_the_same_time(
    visitor: TestClient, database_app: FastAPI, engine: Engine, admin: Account
) -> None:
    second = new_client(database_app)
    other = sign_in(second, engine, Role.ADMINISTRATOR, username="other")

    with ThreadPoolExecutor(2) as pool:
        jobs = [
            pool.submit(change, visitor, other.user_id, is_active=False),
            pool.submit(change, second, admin.user_id, is_active=False),
        ]
        codes = sorted(job.result().status_code for job in jobs)

    # The slower one is refused, either as the last one or because its session has ended.
    assert codes[0] == 200
    assert codes[1] in (401, 409)
    with Session(engine) as session:
        assert len(session.scalars(select(User).where(User.is_active)).all()) == 1


def test_a_password_reset_replaces_the_password_and_the_sessions(
    visitor: TestClient, database_app: FastAPI, engine: Engine, admin: Account
) -> None:
    rita = new_client(database_app)
    account = sign_in(rita, engine, Role.INSPECTOR, username="rita")

    response = visitor.post(f"/api/v1/users/{account.user_id}/password-reset")

    assert response.status_code == 200
    assert rita.get("/api/v1/auth/me").status_code == 401
    login = {"username": "rita", "password": response.json()["temporary_password"]}
    assert rita.post("/api/v1/auth/login", json=login).json()["must_change_password"] is True


def test_sessions_can_be_revoked(
    visitor: TestClient, database_app: FastAPI, engine: Engine, admin: Account
) -> None:
    rita = new_client(database_app)
    account = sign_in(rita, engine, Role.INSPECTOR, username="rita")
    address = f"/api/v1/users/{account.user_id}/session-revocation"

    assert visitor.post(address).json() == {"revoked": 1}
    assert visitor.post(address).json() == {"revoked": 0}
    assert rita.get("/api/v1/auth/me").status_code == 401


def test_unknown_users_are_reported(visitor: TestClient, admin: Account) -> None:
    address = f"/api/v1/users/{uuid4()}"

    assert visitor.patch(address, json={"is_active": False}).json()["code"] == "user_not_found"
    assert visitor.post(f"{address}/password-reset").status_code == 404
    assert visitor.post(f"{address}/session-revocation").status_code == 404
    assert visitor.delete(address).status_code == 405  # accounts are never deleted


# --- The command line ---


@pytest.fixture
def answers(
    engine: Engine, database_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> dict[str, list[str]]:
    """What the person types: visible answers and invisible passwords."""
    settings: Settings = database_app.state.settings
    typed: dict[str, list[str]] = {"visible": [], "secret": []}
    monkeypatch.setattr(manage, "get_settings", lambda: settings)
    monkeypatch.setattr("builtins.input", lambda _question: typed["visible"].pop(0))
    monkeypatch.setattr(manage, "getpass", lambda _question: typed["secret"].pop(0))
    return typed


def test_the_first_administrator_is_created_on_the_command_line(
    visitor: TestClient,
    engine: Engine,
    answers: dict[str, list[str]],
    capsys: pytest.CaptureFixture[str],
) -> None:
    password = "a private phrase"
    answers["visible"] = ["Boss", "The Boss", ""]
    answers["secret"] = [password, password]

    manage.main(["create-admin"])

    assert password not in capsys.readouterr().out
    login = visitor.post("/api/v1/auth/login", json={"username": "boss", "password": password})
    assert login.json()["roles"] == ["administrator"]
    assert login.json()["must_change_password"] is False
    with Session(engine) as session:
        event = session.scalars(select(AuditEvent).order_by(AuditEvent.id)).first()
        assert event is not None
        assert (event.action, event.actor_username) == ("user_created", None)

    # The same person can replace a forgotten password without another administrator.
    answers["visible"] = ["boss"]
    answers["secret"] = ["a newer private phrase"] * 2
    manage.main(["reset-password"])
    assert visitor.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(
    ("visible", "secret", "message"),
    [
        (["x"], [], "3 to 50"),
        (["boss", ""], [], "full name"),
        (["boss", "The Boss", "n"], ["short"], "at least 12"),
        (["boss", "The Boss", "n"], ["a private phrase", "another phrase"], "different"),
    ],
)
def test_the_command_line_refuses_mistakes(
    engine: Engine,
    answers: dict[str, list[str]],
    visible: list[str],
    secret: list[str],
    message: str,
) -> None:
    answers.update(visible=visible, secret=secret)

    with pytest.raises(SystemExit, match=message):
        manage.main(["create-admin"])

    with Session(engine) as session:
        assert session.scalars(select(User)).all() == []


def test_the_command_line_needs_an_existing_name(
    engine: Engine, answers: dict[str, list[str]]
) -> None:
    answers["visible"] = ["nobody"]

    with pytest.raises(SystemExit, match="does not exist"):
        manage.main(["reset-password"])
