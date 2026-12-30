"""Application settings, read from environment variables or the root .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

# An absolute path, so settings load the same way from any working directory.
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]

# The API and its database stay on this computer until a deployment with HTTPS exists.
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class Settings(BaseSettings):
    """Typed configuration. Invalid values stop the app at startup."""

    model_config = SettingsConfigDict(
        env_prefix="IQIP_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # the shared .env also contains frontend variables
        hide_input_in_errors=True,  # otherwise an error could print the password
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = ["http://localhost:5173"]
    database_url: SecretStr
    image_storage_dir: Path = Path("data/images")
    inference_url: str = "http://127.0.0.1:8100"
    # A busy two-core processor needed up to 104 seconds for one image.
    inference_timeout_seconds: float = Field(default=300, ge=1, le=600)
    # A login ends after this time without any request, and always after the longer time.
    session_idle_minutes: int = Field(default=60, ge=5, le=480)
    session_hours: int = Field(default=12, ge=1, le=24)

    @property
    def uses_https(self) -> bool:
        return self.environment == "production"

    @property
    def session_cookie(self) -> str:
        # Browsers accept a __Host- cookie only over HTTPS and only from this exact host.
        return "__Host-iqip_session" if self.uses_https else "iqip_session"

    @model_validator(mode="after")
    def check_production_origins(self) -> Self:
        for origin in self.cors_origins:
            url = AnyHttpUrl(origin)
            if self.uses_https and url.scheme != "https" and url.host not in LOCAL_HOSTS:
                raise ValueError(f"CORS origin {origin!r} must use https in production")
        return self

    @field_validator("cors_origins")
    @classmethod
    def check_origins(cls, origins: list[str]) -> list[str]:
        """Reject origins that are unsafe or could never match a browser's Origin header."""
        for origin in origins:
            if "*" in origin or "@" in origin:
                raise ValueError(f"CORS origin {origin!r} must name one exact website")
            # AnyHttpUrl normalizes the address the way a browser does and ends it with "/".
            if str(AnyHttpUrl(origin)) != f"{origin}/":
                raise ValueError(
                    f"CORS origin {origin!r} must look like 'https://example.com': lowercase, "
                    "with no path, trailing slash or default port"
                )
        return origins

    @field_validator("database_url")
    @classmethod
    def check_database_url(cls, value: SecretStr) -> SecretStr:
        """Accept only the dedicated role on a local server. Never repeat the value in errors."""
        try:
            url = make_url(value.get_secret_value())
        except (ArgumentError, ValueError):
            raise ValueError("is not a valid database URL") from None
        if url.drivername != "postgresql+psycopg":
            raise ValueError("must start with postgresql+psycopg://")
        # Options such as ?host= could silently replace the values checked below.
        if url.query:
            raise ValueError("must not contain options after '?'")
        if url.host not in LOCAL_HOSTS:
            raise ValueError("must point to a PostgreSQL server on this computer")
        if not url.username or url.username == "postgres":
            raise ValueError("must use the dedicated iqip_app role, not an administrator")
        if not url.database:
            raise ValueError("must include a database name")
        return value

    @field_validator("inference_url")
    @classmethod
    def check_inference_url(cls, value: str) -> str:
        """Images must not leave this computer, and the service has no login."""
        url = AnyHttpUrl(value)
        if url.scheme != "http" or url.host not in {"localhost", "127.0.0.1"}:
            raise ValueError("must look like http://127.0.0.1:8100, on this computer")
        if url.username or url.password or url.query or url.path != "/":
            raise ValueError("must contain only the host name and port")
        return str(url).rstrip("/")

    @field_validator("image_storage_dir")
    @classmethod
    def resolve_storage_dir(cls, path: Path) -> Path:
        """Treat a relative path as relative to the repository, not the working directory."""
        return (REPOSITORY_ROOT / path).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return the settings, reading the environment only once."""
    return Settings()
