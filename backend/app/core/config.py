"""Application settings, read from environment variables or the root .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# An absolute path, so settings load the same way from any working directory.
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed configuration. Invalid values stop the app at startup."""

    model_config = SettingsConfigDict(
        env_prefix="IQIP_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # the shared .env also contains frontend variables
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    cors_origins: list[str] = ["http://localhost:5173"]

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


@lru_cache
def get_settings() -> Settings:
    """Return the settings, reading the environment only once."""
    return Settings()
