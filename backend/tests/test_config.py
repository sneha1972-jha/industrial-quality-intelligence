import json
import os
import subprocess
import sys

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_are_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IQIP_ENVIRONMENT", "production")
    monkeypatch.setenv("IQIP_CORS_ORIGINS", '["https://iqip.example.com"]')

    settings = Settings(_env_file=None)

    assert settings.environment == "production"
    assert settings.cors_origins == ["https://iqip.example.com"]


def test_invalid_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IQIP_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.example.com",
        "https://example.com/",
        "https://example.com/app",
        "https://Example.com",
        "https://example.com:443",
        "https://user@example.com",
        "example.com",
        "",
    ],
)
def test_unusable_cors_origin_is_rejected(origin: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IQIP_CORS_ORIGINS", json.dumps([origin]))

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
def test_local_cors_origin_is_accepted(origin: str) -> None:
    assert Settings(_env_file=None, cors_origins=[origin]).cors_origins == [origin]


def test_importing_the_app_does_not_read_settings() -> None:
    """Otherwise a developer's invalid .env would stop the tests from starting."""
    # A new process is needed because this one has already imported the app.
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        env={**os.environ, "IQIP_LOG_LEVEL": "LOUD"},
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
