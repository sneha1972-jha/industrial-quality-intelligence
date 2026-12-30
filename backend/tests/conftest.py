"""Shared test fixtures."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from app.core.config import Settings
from app.db.session import create_database_engine
from app.main import create_app
from tests.database import UNREACHABLE_DATABASE_URL, alembic_config, find_test_database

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


@pytest.fixture
def storage_dir(tmp_path: Path) -> Path:
    return tmp_path / "images"


# --- An app whose database is unreachable, for tests that need no database ---


@pytest.fixture
def app(storage_dir: Path) -> FastAPI:
    return build_app(UNREACHABLE_DATABASE_URL, storage_dir)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, base_url="http://localhost") as client:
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
        connection.execute(
            text("TRUNCATE review_findings, reviews, detections, analyses, images, inspections")
        )
    engine.dispose()


@pytest.fixture
def database_app(engine: Engine, database_url: SecretStr, storage_dir: Path) -> FastAPI:
    return build_app(database_url, storage_dir)


@pytest.fixture
def database_client(database_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(database_app, base_url="http://localhost") as client:
        yield client
