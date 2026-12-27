"""Stores image files on the local disk, outside PostgreSQL."""

import logging
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

logger = logging.getLogger(__name__)


class LocalImageStorage:
    """Saves and finds images by a storage key such as "2026/12/<uuid>.png"."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def save(self, file: BinaryIO, image_id: UUID, extension: str) -> str:
        """Copy the original bytes unchanged and return the storage key.

        The file appears under its final name only when it is complete.
        """
        key = f"{datetime.now(UTC):%Y/%m}/{image_id}.{extension}"
        destination = self.path_for(key)
        temporary = destination.with_suffix(".partial")
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            file.seek(0)
            with temporary.open("xb") as target:
                shutil.copyfileobj(file, target)
                target.flush()
                os.fsync(target.fileno())  # survive a power cut once the database refers to it
            temporary.replace(destination)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        return key

    def path_for(self, key: str) -> Path:
        """Return the file's location. Refuses a key that leads outside the storage folder."""
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root):
            raise ValueError("Storage key leads outside the image folder")
        return path

    def delete(self, key: str) -> None:
        """Remove a file that no database record uses. A failure is only logged."""
        try:
            self.path_for(key).unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove unused image %s", key)
