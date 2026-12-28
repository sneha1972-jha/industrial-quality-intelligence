import io
import time
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path

import pytest

from steel_defects.data import download
from steel_defects.data.download import download_file, git_blob_id, matches, sha256


def test_recognises_both_kinds_of_checksum() -> None:
    # The value that "git hash-object" gives for a file with the text "hello" and a line break.
    assert git_blob_id(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"
    assert matches(b"hello\n", "ce013625030ba8dba906f756967f9e9ca394464a")
    assert matches(b"hello\n", sha256(b"hello\n"))
    assert not matches(b"changed", sha256(b"hello\n"))


def test_does_not_keep_a_file_with_a_wrong_checksum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(download, "fetch", lambda url: (b"changed", None))

    with pytest.raises(ValueError, match="expected checksum"):
        download_file(tmp_path, "train/a.jpg", sha256(b"original"))

    assert not list(tmp_path.rglob("*.*"))


def test_replaces_a_damaged_file_and_keeps_a_good_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    requests = []

    def fetch(url: str) -> tuple[bytes, None]:
        requests.append(url)
        return b"original", None

    monkeypatch.setattr(download, "fetch", fetch)
    (tmp_path / "a.jpg").write_bytes(b"damaged")
    for _ in range(2):
        download_file(tmp_path, "a.jpg", sha256(b"original"))

    assert (tmp_path / "a.jpg").read_bytes() == b"original"
    assert len(requests) == 1


def test_refuses_a_changed_file_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(download, "list_files", lambda: {"train/a.jpg": "0" * 64})

    with pytest.raises(ValueError, match="has changed"):
        download.download_dataset(tmp_path)


def http_error(code: int, **headers: str) -> urllib.error.HTTPError:
    message = Message()
    for name, value in headers.items():
        message[name] = value
    return urllib.error.HTTPError("https://example.com", code, "error", message, io.BytesIO())


def test_waits_when_the_site_limits_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = [http_error(429, RateLimit='"resolvers";r=0;t=127'), http_error(503), None]
    waited: list[float] = []

    class Response(io.BytesIO):
        headers = Message()

    def urlopen(url: str, timeout: float) -> Response:
        if error := answers.pop(0):
            raise error
        return Response(b"content")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(time, "sleep", waited.append)

    assert download.fetch("https://example.com") == (b"content", None)
    assert waited == [128, 2]


def test_does_not_repeat_a_request_that_can_never_succeed(monkeypatch: pytest.MonkeyPatch) -> None:
    requests = []

    def urlopen(url: str, timeout: float) -> None:
        requests.append(url)
        raise http_error(404)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    with pytest.raises(urllib.error.HTTPError):
        download.fetch("https://example.com")
    assert len(requests) == 1
