"""Shared test fixtures."""

import os
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from app.api.v1.security import get_account
from app.core.config import Settings
from app.core.permissions import Role
from app.db.models import Base
from app.db.session import create_database_engine
from app.main import create_app
from app.services.accounts import Account
from tests.database import UNREACHABLE_DATABASE_URL, alembic_config, find_test_database
from tests.helpers import OWN_ORIGIN, SESSION_COOKIE, sign_in

ALLOWED_ORIGIN = "http://frontend.test"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the developer's own IQIP_ variables before every test."""
    for name in list(os.environ):
        if name.upper().startswith("IQIP_"):
            monkeypatch.delenv(name)


def build_app(database_url: SecretStr, storage_dir: Path) -> FastAPI:
    # _env_file=None ignores the developer's own .env file.
    settings = Settings(
        _env_file=None,
        environment="test",
        cors_origins=[ALLOWED_ORIGIN],
        database_url=database_url,
        image_storage_dir=storage_dir,
    )
    return create_app(settings)


def new_client(app: FastAPI) -> TestClient:
    # Like a browser, name the origin in every request.
    return TestClient(app, base_url=OWN_ORIGIN, headers={"Origin": OWN_ORIGIN})


@pytest.fixture
def storage_dir(tmp_path: Path) -> Path:
    return tmp_path / "images"


@pytest.fixture
def everything() -> Account:
    """A person who may do everything, for tests that are not about accounts."""
    return Account(
        user_id=UUID(int=1),
        session_id=UUID(int=2),
        username="test.person",
        full_name="Test Person",
        roles=frozenset(Role),
        must_change_password=False,
        ip_address=None,
    )


# --- An app whose database is unreachable, for tests that need no database ---


@pytest.fixture
def app(storage_dir: Path, everything: Account) -> FastAPI:
    app = build_app(UNREACHABLE_DATABASE_URL, storage_dir)
    app.dependency_overrides[get_account] = lambda: everything
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with new_client(app) as client:
        client.cookies.set(SESSION_COOKIE, "accepted by the replaced check above")
        yield client


# --- An app connected to the real test database ---


@pytest.fixture(scope="session")
def database_url() -> SecretStr:
    """Rebuild the test database once per run, using the real migrations."""
    url = find_test_database()
    command.downgrade(alembic_config(url), "base")
    command.upgrade(alembic_config(url), "head")
    return url


@pytest.fixture
def engine(database_url: SecretStr) -> Iterator[Engine]:
    """A connection to the test database, which is emptied after every test."""
    engine = create_database_engine(database_url)
    yield engine
    with engine.begin() as connection:
        # Only the owner of the table can switch its protection off.
        connection.execute(text("ALTER TABLE audit_events DISABLE TRIGGER USER"))
        # Children first. For a few rows, this is much faster than TRUNCATE.
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
        connection.execute(text("ALTER TABLE audit_events ENABLE TRIGGER USER"))
    engine.dispose()


@pytest.fixture
def database_app(engine: Engine, database_url: SecretStr, storage_dir: Path) -> FastAPI:
    return build_app(database_url, storage_dir)


@pytest.fixture
def visitor(database_app: FastAPI) -> Iterator[TestClient]:
    """Somebody who is not logged in."""
    with new_client(database_app) as client:
        yield client


@pytest.fixture
def database_client(visitor: TestClient, engine: Engine) -> TestClient:
    """A person with every role, for tests that are not about accounts."""
    sign_in(visitor, engine, *Role)
    return visitor
