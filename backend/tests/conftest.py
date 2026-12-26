"""Shared test fixtures."""

import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

ALLOWED_ORIGIN = "http://frontend.test"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the developer's own IQIP_ variables before every test."""
    for name in list(os.environ):
        if name.upper().startswith("IQIP_"):
            monkeypatch.delenv(name)


@pytest.fixture
def app() -> FastAPI:
    # _env_file=None ignores the developer's own .env file.
    settings = Settings(_env_file=None, environment="test", cors_origins=[ALLOWED_ORIGIN])
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)
