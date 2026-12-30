"""Login, sessions, passwords and the limits for guessing."""

import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, func, select, text, update
from sqlalchemy.orm import Session

from app.core import passwords
from app.core.permissions import Role
from app.db.models import AuditEvent, LoginAttempt, User, UserSession
from app.services import login_limits
from app.services.audit import SYSTEM
from app.services.users import create_user
from tests.conftest import new_client
from tests.helpers import SESSION_COOKIE, sign_in, upload

PASSWORD = "correct horse battery"
NEW_PASSWORD = "another good phrase"


@pytest.fixture
def user(engine: Engine) -> User:
    with Session(engine, expire_on_commit=False) as session:
        roles = frozenset({Role.INSPECTOR})
        return create_user(session, SYSTEM, "ines", "Ines Example", roles, PASSWORD)[0]


@pytest.fixture
def other_browser(database_app: FastAPI, visitor: TestClient) -> Iterator[TestClient]:
    # Without "with", because the visitor already started the app.
    client = new_client(database_app)
    yield client
    client.close()


def log_in(client: TestClient, username: str = "ines", password: str = PASSWORD) -> Response:
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


def me(client: TestClient) -> Response:
    return client.get("/api/v1/auth/me")


def change_sessions(engine: Engine, **values: Any) -> None:
    with engine.begin() as connection:
        connection.execute(update(UserSession).values(**values))


def test_login_opens_a_protected_session(visitor: TestClient, engine: Engine, user: User) -> None:
    response = log_in(visitor, " Ines ")

    assert response.status_code == 200
    assert response.json() == {
        "username": "ines",
        "full_name": "Ines Example",
        "roles": ["inspector"],
        "permissions": [
            "analysis:start",
            "inspection:create",
            "inspection:read",
            "review:read",
        ],
        "must_change_password": False,
    }
    cookie = response.headers["set-cookie"].lower()
    for rule in ("httponly", "samesite=strict", "path=/", "max-age=43200"):
        assert rule in cookie
    assert "domain" not in cookie
    assert me(visitor).json() == response.json()

    # The database never contains the token or the password.
    token = visitor.cookies[SESSION_COOKIE]
    with Session(engine) as session:
        stored = session.scalars(select(UserSession)).one()
        assert token not in (stored.token_sha256, str(stored.id))
        password_hash = session.scalars(select(User.password_hash)).one()
        assert password_hash.startswith("$argon2id$")
        assert PASSWORD not in password_hash


def test_every_reason_for_a_refusal_looks_the_same(
    visitor: TestClient, engine: Engine, user: User
) -> None:
    wrong = log_in(visitor, password="wrong password")
    unknown = log_in(visitor, "nobody")
    with engine.begin() as connection:
        connection.execute(update(User).values(is_active=False))
    inactive = log_in(visitor)

    assert wrong.status_code == 401
    assert wrong.json()["code"] == "invalid_credentials"
    assert wrong.json() == unknown.json() == inactive.json()
    assert "set-cookie" not in wrong.headers


def test_unknown_names_cost_the_same_calculation(monkeypatch: pytest.MonkeyPatch) -> None:
    checked: list[str] = []

    class FakeHasher:
        def verify(self, password_hash: str, password: str) -> bool:
            checked.append(password_hash)
            return True

    monkeypatch.setattr(passwords, "_hasher", FakeHasher())

    # Even a matching password does not help without an account.
    assert passwords.verify_password(None, "anything") is False
    assert len(checked) == 1


def test_logout_ends_the_session_on_the_server(visitor: TestClient, user: User) -> None:
    log_in(visitor)
    stolen = visitor.cookies[SESSION_COOKIE]

    response = visitor.post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert SESSION_COOKIE not in visitor.cookies
    visitor.cookies.set(SESSION_COOKIE, stolen)
    assert me(visitor).json()["code"] == "not_authenticated"


def test_logout_leaves_other_people_and_browsers_alone(
    visitor: TestClient, other_browser: TestClient, user: User
) -> None:
    log_in(visitor)
    log_in(other_browser)

    visitor.post("/api/v1/auth/logout")

    assert me(other_browser).status_code == 200


@pytest.mark.parametrize(
    "values",
    [
        {"expires_at": datetime.now(UTC) - timedelta(seconds=1)},
        {"last_used_at": datetime.now(UTC) - timedelta(minutes=61)},
    ],
    ids=["total time", "idle time"],
)
def test_sessions_expire(
    visitor: TestClient, engine: Engine, user: User, values: dict[str, Any]
) -> None:
    log_in(visitor)
    change_sessions(engine, **values)

    assert me(visitor).status_code == 401


def test_using_a_session_keeps_it_alive(visitor: TestClient, engine: Engine, user: User) -> None:
    log_in(visitor)
    earlier = datetime.now(UTC) - timedelta(minutes=50)
    change_sessions(engine, last_used_at=earlier)

    assert me(visitor).status_code == 200

    with Session(engine) as session:
        assert session.scalars(select(UserSession.last_used_at)).one() > earlier


def test_an_invented_cookie_is_refused(visitor: TestClient, user: User) -> None:
    visitor.cookies.set(SESSION_COOKIE, "invented")

    assert me(visitor).status_code == 401


def test_each_session_shows_only_its_own_account(
    visitor: TestClient, other_browser: TestClient, engine: Engine
) -> None:
    sign_in(visitor, engine, Role.INSPECTOR, username="first.person")
    sign_in(other_browser, engine, Role.QUALITY_REVIEWER, username="second.person")

    assert me(visitor).json()["username"] == "first.person"
    assert me(other_browser).json()["username"] == "second.person"
    assert upload(visitor).json()["created_by"] == "First Person"


# --- Guessing ---


def test_guessing_the_password_of_an_account_is_stopped(
    visitor: TestClient, engine: Engine, user: User
) -> None:
    for _ in range(login_limits.MAX_FAILURES_PER_ACCOUNT):
        assert log_in(visitor, password="wrong password").status_code == 401

    # Now, not even the right password helps.
    refused = log_in(visitor)
    assert (refused.status_code, refused.json()["code"]) == (429, "too_many_attempts")
    assert 1 <= int(refused.headers["retry-after"]) <= 15 * 60

    # Refused attempts do not extend the waiting time.
    with engine.begin() as connection:
        count = connection.scalar(select(func.count()).select_from(LoginAttempt))
        assert count == 2 * login_limits.MAX_FAILURES_PER_ACCOUNT
        connection.execute(
            update(LoginAttempt).values(created_at=datetime.now(UTC) - login_limits.WINDOW)
        )
    assert log_in(visitor).status_code == 200


def test_trying_many_accounts_from_one_address_is_stopped(
    visitor: TestClient, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(login_limits, "MAX_FAILURES_PER_ADDRESS", 3)
    for number in range(3):
        assert log_in(visitor, f"guess-{number}").status_code == 401

    assert log_in(visitor).status_code == 429


def test_simultaneous_guesses_do_not_slip_through(
    visitor: TestClient, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(login_limits, "MAX_FAILURES_PER_ACCOUNT", 2)
    barrier = threading.Barrier(6)

    def guess() -> int:
        barrier.wait()
        return log_in(visitor, password="wrong password").status_code

    with ThreadPoolExecutor(6) as pool:
        answers = [future.result() for future in [pool.submit(guess) for _ in range(6)]]

    assert answers.count(401) <= 2
    assert set(answers) <= {401, 429}


def test_a_successful_login_forgets_earlier_mistakes(visitor: TestClient, user: User) -> None:
    for _ in range(2):
        for _ in range(login_limits.MAX_FAILURES_PER_ACCOUNT - 1):
            log_in(visitor, password="wrong password")
        assert log_in(visitor).status_code == 200


# --- The own password ---


def change(client: TestClient, current: str = PASSWORD, new: str = NEW_PASSWORD) -> Response:
    body = {"current_password": current, "new_password": new}
    return client.post("/api/v1/auth/password", json=body)


def test_a_new_password_ends_all_other_sessions(
    visitor: TestClient, other_browser: TestClient, user: User
) -> None:
    log_in(visitor)
    log_in(other_browser)
    old_token = visitor.cookies[SESSION_COOKIE]

    assert change(visitor).status_code == 200

    assert visitor.cookies[SESSION_COOKIE] != old_token
    assert me(visitor).status_code == 200
    assert me(other_browser).status_code == 401
    assert log_in(other_browser).status_code == 401
    assert log_in(other_browser, password=NEW_PASSWORD).status_code == 200


@pytest.mark.parametrize(
    ("current", "new", "code"),
    [
        ("wrong password", NEW_PASSWORD, "wrong_password"),
        (PASSWORD, PASSWORD, "password_not_allowed"),
        (PASSWORD, "too short", "password_not_allowed"),
        (PASSWORD, "x" * 129, "password_not_allowed"),
        (PASSWORD, "abababababab", "password_not_allowed"),
        (PASSWORD, "my name is INES", "password_not_allowed"),
    ],
)
def test_unsuitable_passwords_are_refused_and_never_repeated(
    visitor: TestClient, user: User, current: str, new: str, code: str
) -> None:
    log_in(visitor)

    response = change(visitor, current, new)

    assert (response.status_code, response.json()["code"]) == (422, code)
    assert new not in response.text
    assert me(visitor).status_code == 200


def test_the_current_password_cannot_be_guessed_with_a_stolen_session(
    visitor: TestClient, user: User
) -> None:
    log_in(visitor)
    for _ in range(login_limits.MAX_FAILURES_PER_ACCOUNT):
        change(visitor, "wrong password")

    assert change(visitor).status_code == 429


def test_a_temporary_password_only_allows_choosing_a_new_one(
    visitor: TestClient, engine: Engine
) -> None:
    with Session(engine, expire_on_commit=False) as session:
        roles = frozenset(Role)
        _, temporary = create_user(session, SYSTEM, "ines", "Ines Example", roles)

    assert log_in(visitor, password=temporary).json()["must_change_password"] is True
    for path in ("inspections", "users", "audit-events"):
        refused = visitor.get(f"/api/v1/{path}")
        assert (refused.status_code, refused.json()["code"]) == (403, "password_change_required")

    assert change(visitor, temporary).json()["must_change_password"] is False
    assert visitor.get("/api/v1/inspections").status_code == 200


def test_a_temporary_password_expires(visitor: TestClient, engine: Engine) -> None:
    with Session(engine, expire_on_commit=False) as session:
        roles = frozenset({Role.INSPECTOR})
        _, temporary = create_user(session, SYSTEM, "ines", "Ines Example", roles)
        session.execute(update(User).values(temporary_password_expires_at=datetime.now(UTC)))
        session.commit()

    response = log_in(visitor, password=temporary)

    assert (response.status_code, response.json()["code"]) == (403, "temporary_password_expired")
    assert me(visitor).status_code == 401


def test_the_log_never_contains_what_was_typed(
    visitor: TestClient, engine: Engine, user: User
) -> None:
    log_in(visitor, "password-typed-as-name", "secret one")
    log_in(visitor, password="secret two")
    log_in(visitor)

    with Session(engine) as session:
        events = session.execute(
            select(AuditEvent.action, AuditEvent.actor_username)
            .where(AuditEvent.action != "user_created")
            .order_by(AuditEvent.id)
        ).all()
        everything = str(session.execute(text("SELECT audit_events::text FROM audit_events")).all())
        attempts = str(session.execute(text("SELECT a::text FROM login_attempts a")).all())
    assert [tuple(event) for event in events] == [
        ("login_failed", None),
        ("login_failed", "ines"),
        ("login", "ines"),
    ]
    for secret in ("password-typed-as-name", "secret one", "secret two", PASSWORD):
        assert secret not in everything + attempts
