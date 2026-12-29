"""Settings of the inference service.

They come from environment variables or from inference/.env. The service never reads the .env file
in the repository root, because that file contains the database password.
"""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_FOLDER = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INFERENCE_",
        env_file=SERVICE_FOLDER / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # "model" is the default, so that invented results only appear if somebody asks for them.
    mode: Literal["model", "mock"] = "model"
    model_package_dir: Path | None = None
    device: Literal["cpu", "cuda", "auto"] = "cpu"
    port: int = Field(default=8100, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    def package_folder(self) -> Path | None:
        """A relative folder starts at the inference folder, not at the working directory."""
        if self.model_package_dir is None:
            return None
        return (SERVICE_FOLDER / self.model_package_dir).resolve()
