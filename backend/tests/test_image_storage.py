import io
from pathlib import Path
from uuid import uuid4

import pytest

from app.integrations.image_storage import LocalImageStorage
from tests.helpers import stored_files


def test_original_bytes_are_kept_under_a_generated_key(storage_dir: Path) -> None:
    storage = LocalImageStorage(storage_dir)
    image_id = uuid4()

    key = storage.save(io.BytesIO(b"original bytes"), image_id, "png")

    assert key.endswith(f"/{image_id}.png")
    assert storage.path_for(key).read_bytes() == b"original bytes"
    assert stored_files(storage_dir) == [storage.path_for(key)]


def test_interrupted_save_leaves_no_file(storage_dir: Path) -> None:
    class FailingFile(io.BytesIO):
        def read(self, size: int | None = -1) -> bytes:
            raise OSError("disk error")

    with pytest.raises(OSError, match="disk error"):
        LocalImageStorage(storage_dir).save(FailingFile(), uuid4(), "png")

    assert stored_files(storage_dir) == []


@pytest.mark.parametrize("key", ["../outside.png", "2026/../../outside.png", "/outside.png"])
def test_key_outside_the_storage_folder_is_refused(storage_dir: Path, key: str) -> None:
    with pytest.raises(ValueError, match="outside"):
        LocalImageStorage(storage_dir).path_for(key)


def test_deleting_a_missing_file_is_harmless(storage_dir: Path) -> None:
    LocalImageStorage(storage_dir).delete("2026/12/missing.png")
