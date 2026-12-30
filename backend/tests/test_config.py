import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import REPOSITORY_ROOT, Settings
from tests.database import UNREACHABLE_DATABASE_URL


@pytest.fixture(autouse=True)
def valid_database_url(clean_environment: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IQIP_DATABASE_URL", UNREACHABLE_DATABASE_URL.get_secret_value())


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


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("IQIP_DATABASE_URL")

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("not a url s3cret", "not a valid database URL"),
        ("postgresql+psycopg://iqip_app:s3cret@localhost:port/iqip", "not a valid database URL"),
        ("sqlite:///s3cret.db", "must start with"),
        ("postgresql://iqip_app:s3cret@localhost/iqip", "must start with"),
        ("postgresql+psycopg://iqip_app:s3cret@db.example.com/iqip", "on this computer"),
        ("postgresql+psycopg://iqip_app:s3cret@/iqip", "on this computer"),
        ("postgresql+psycopg://iqip_app:s3cret@localhost/iqip?host=evil.test", "options"),
        ("postgresql+psycopg://postgres:s3cret@localhost/iqip", "not an administrator"),
        ("postgresql+psycopg://iqip_app:s3cret@localhost", "database name"),
    ],
)
def test_unsafe_database_url_is_rejected_without_showing_it(
    url: str, reason: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("IQIP_DATABASE_URL", url)

    with pytest.raises(ValidationError, match=reason) as caught:
        Settings(_env_file=None)

    assert "s3cret" not in str(caught.value)


def test_password_is_hidden_when_settings_are_printed() -> None:
    assert "hidden-pw" not in repr(Settings(_env_file=None))


def test_relative_storage_folder_starts_at_the_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(Path(REPOSITORY_ROOT.anchor))

    assert Settings(_env_file=None).image_storage_dir == REPOSITORY_ROOT / "data" / "images"


@pytest.mark.parametrize(
    "url",
    [
        "https://inference.example.com",
        "http://192.168.1.5:8100",
        "http://127.0.0.1.evil.test:8100",
        "http://user:pw@127.0.0.1:8100",
        "http://127.0.0.1:8100/path",
        "http://127.0.0.1:8100?x=1",
        "file:///etc/passwd",
        "",
    ],
)
def test_inference_service_must_be_on_this_computer(
    url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("IQIP_INFERENCE_URL", url)

    with pytest.raises(ValidationError, match="inference_url"):
        Settings(_env_file=None)


def test_inference_service_address_is_normalized() -> None:
    settings = Settings(_env_file=None, inference_url="http://localhost:9000/")

    assert settings.inference_url == "http://localhost:9000"
