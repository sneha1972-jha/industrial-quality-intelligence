"""Access to the test database, with protection against using any other one."""

import os

import pytest
from alembic.config import Config
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url

from app.core.config import REPOSITORY_ROOT, Settings

# Nothing listens on port 1, so connecting to it fails like a stopped server.
UNREACHABLE_DATABASE_URL = SecretStr("postgresql+psycopg://iqip_app:hidden-pw@127.0.0.1:1/iqip")


class DatabaseTestSettings(BaseSettings):
    """The only setting that tests read from the environment or a personal .env file."""

    model_config = SettingsConfigDict(
        env_prefix="IQIP_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    test_database_url: SecretStr | None = None


def require_test_database(url: SecretStr) -> SecretStr:
    """Refuse any database whose name does not end in _test, because tests erase it."""
    checked = Settings(_env_file=None, database_url=url).database_url
    name = make_url(checked.get_secret_value()).database or ""
    if not name.endswith("_test"):
        raise ValueError(f"Refusing to run tests on {name!r}: its name must end in _test")
    return checked


def find_test_database() -> SecretStr:
    url = DatabaseTestSettings().test_database_url
    if url is None:
        reason = "IQIP_TEST_DATABASE_URL is not set, so database tests cannot run"
        if os.environ.get("CI"):
            pytest.fail(reason)  # CI must never skip them silently
        pytest.skip(reason)
    return require_test_database(url)


def alembic_config(url: SecretStr) -> Config:
    config = Config(REPOSITORY_ROOT / "backend" / "alembic.ini")
    config.attributes["database_url"] = url
    return config
