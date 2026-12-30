"""Every endpoint must check the login and the permission in the backend."""

from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.core.config import Settings
from app.core.permissions import ROLE_PERMISSIONS, Permission, Role
from app.main import create_app
from tests.conftest import ALLOWED_ORIGIN, build_app, new_client
from tests.database import UNREACHABLE_DATABASE_URL
from tests.helpers import OWN_ORIGIN, SESSION_COOKIE, sign_in, stored_files, upload

ID = "00000000-0000-0000-0000-000000000000"

# The complete list of what each role may do. A change here is a deliberate decision.
READERS = {Role.INSPECTOR, Role.QUALITY_REVIEWER, Role.QUALITY_MANAGER}
ALLOWED = {
    ("GET", "/api/v1/inspections"): READERS,
    ("GET", "/api/v1/inspections/{inspection_id}"): READERS,
    ("GET", "/api/v1/images/{image_id}/content"): READERS,
    ("GET", "/api/v1/inspections/{inspection_id}/analyses"): READERS,
    ("GET", "/api/v1/inspections/{inspection_id}/reviews"): READERS,
    ("POST", "/api/v1/inspections"): {Role.INSPECTOR},
    ("POST", "/api/v1/inspections/{inspection_id}/analyses"): {
        Role.INSPECTOR,
        Role.QUALITY_REVIEWER,
    },
    ("POST", "/api/v1/inspections/{inspection_id}/reviews"): {Role.QUALITY_REVIEWER},
    ("POST", "/api/v1/inspections/{inspection_id}/reports"): {
        Role.QUALITY_REVIEWER,
        Role.QUALITY_MANAGER,
    },
    ("POST", "/api/v1/inspections/{inspection_id}/reports/exports"): {
        Role.QUALITY_REVIEWER,
        Role.QUALITY_MANAGER,
    },
    ("GET", "/api/v1/users"): {Role.ADMINISTRATOR},
    ("POST", "/api/v1/users"): {Role.ADMINISTRATOR},
    ("PATCH", "/api/v1/users/{user_id}"): {Role.ADMINISTRATOR},
    ("POST", "/api/v1/users/{user_id}/password-reset"): {Role.ADMINISTRATOR},
    ("POST", "/api/v1/users/{user_id}/session-revocation"): {Role.ADMINISTRATOR},
    ("GET", "/api/v1/audit-events"): {Role.ADMINISTRATOR},
}
FOR_EVERY_ACCOUNT = {
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/auth/me"),
    ("POST", "/api/v1/auth/password"),
    ("GET", "/health/inference"),
}
PUBLIC = {("POST", "/api/v1/auth/login"), ("GET", "/health"), ("GET", "/health/ready")}


def fill(path: str) -> str:
    for name in ("inspection_id", "image_id", "user_id"):
        path = path.replace(f"{{{name}}}", ID)
    return path


def documented_endpoints(app: FastAPI) -> set[tuple[str, str]]:
    return {
        (method.upper(), path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
    }


def test_this_file_knows_every_endpoint(visitor: TestClient, database_app: FastAPI) -> None:
    known = set(ALLOWED) | FOR_EVERY_ACCOUNT | PUBLIC

    assert documented_endpoints(database_app) == known
    hidden = [r for r in database_app.routes if isinstance(r, APIRoute) and not r.include_in_schema]
    assert hidden == []


@pytest.mark.parametrize(("method", "path"), sorted(set(ALLOWED) | FOR_EVERY_ACCOUNT))
def test_strangers_are_refused(visitor: TestClient, method: str, path: str) -> None:
    without_cookie = visitor.request(method, fill(path))
    visitor.cookies.set(SESSION_COOKIE, "invented")
    with_invented_cookie = visitor.request(method, fill(path))

    for response in (without_cookie, with_invented_cookie):
        assert (response.status_code, response.json()["code"]) == (401, "not_authenticated")


@pytest.mark.parametrize("role", list(Role))
def test_each_role_can_do_exactly_what_the_table_says(
    visitor: TestClient, engine: Engine, role: Role
) -> None:
    sign_in(visitor, engine, role)

    for (method, path), roles in ALLOWED.items():
        response = visitor.request(method, fill(path))
        is_denied = response.json().get("code") == "permission_denied"
        assert is_denied == (role not in roles), (method, path)
        assert (response.status_code == 403) == is_denied, (method, path)


def test_an_account_without_a_role_can_do_nothing(visitor: TestClient, engine: Engine) -> None:
    sign_in(visitor, engine)

    for method, path in ALLOWED:
        assert visitor.request(method, fill(path)).status_code == 403
    assert visitor.get("/api/v1/auth/me").json()["permissions"] == []


def test_every_permission_belongs_to_a_role() -> None:
    assert set(ROLE_PERMISSIONS) == set(Role)
    assert frozenset().union(*ROLE_PERMISSIONS.values()) == set(Permission)


def test_a_refused_upload_stores_nothing(
    visitor: TestClient, engine: Engine, storage_dir: object
) -> None:
    sign_in(visitor, engine, Role.QUALITY_MANAGER)

    assert upload(visitor).status_code == 403
    assert stored_files(storage_dir) == []  # type: ignore[arg-type]


def test_a_new_endpoint_is_private_by_default() -> None:
    app = create_app(Settings(_env_file=None, database_url=UNREACHABLE_DATABASE_URL))

    @app.get("/api/v1/forgotten")
    def forgotten() -> str:
        return "unprotected"

    with new_client(app) as client:
        assert client.get("/api/v1/forgotten").status_code == 401


# --- Requests from other websites ---


def test_a_session_only_works_with_a_known_origin(visitor: TestClient, engine: Engine) -> None:
    sign_in(visitor, engine, Role.INSPECTOR)

    foreign = upload(visitor, headers={"Origin": "http://evil.test"})
    del visitor.headers["Origin"]
    missing = upload(visitor)
    reading = visitor.get("/api/v1/inspections")

    assert (foreign.status_code, foreign.json()["code"]) == (403, "origin_not_allowed")
    assert (missing.status_code, missing.json()["code"]) == (403, "origin_required")
    assert reading.status_code == 200


def test_only_the_frontend_may_send_the_cookie(visitor: TestClient) -> None:
    def ask(origin: str) -> dict[str, str]:
        headers = {"Origin": origin, "Access-Control-Request-Method": "PATCH"}
        return dict(visitor.options(f"/api/v1/users/{uuid4()}", headers=headers).headers)

    allowed = ask(ALLOWED_ORIGIN)
    assert allowed["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert allowed["access-control-allow-credentials"] == "true"
    assert "access-control-allow-origin" not in ask("http://evil.test")


def test_every_answer_has_security_headers(visitor: TestClient) -> None:
    private = visitor.get("/api/v1/inspections")
    public = visitor.get("/health")

    for response in (private, public):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert "strict-transport-security" not in response.headers
    assert private.headers["cache-control"] == "no-store"


def test_production_requires_https(tmp_path: object) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            environment="production",
            database_url=UNREACHABLE_DATABASE_URL,
            cors_origins=["https://iqip.example.com"],
        )
    )

    assert app.state.settings.session_cookie == "__Host-iqip_session"
    with TestClient(app, base_url=OWN_ORIGIN) as client:
        assert "strict-transport-security" in client.get("/health").headers
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
    with pytest.raises(ValueError, match="must use https"):
        Settings(
            _env_file=None,
            environment="production",
            database_url=UNREACHABLE_DATABASE_URL,
            cors_origins=["http://iqip.example.com"],
        )


def test_the_documentation_page_still_works_in_development(tmp_path: object) -> None:
    with new_client(build_app(UNREACHABLE_DATABASE_URL, tmp_path)) as client:  # type: ignore[arg-type]
        response = client.get("/docs")

    assert response.status_code == 200
    assert "content-security-policy" not in response.headers
