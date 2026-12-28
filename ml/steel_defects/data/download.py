"""Download GC10-DET (Roboflow version 5) and verify every file.

Roboflow only serves downloads to signed-in users. This public copy of the same version needs no
account. The fixed revision and the checksum of the file list guarantee that everybody gets
exactly the same data. See docs/dataset.md for the licence.
"""

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPOSITORY = "lzhzj/gc10-det"
REVISION = "f02fd37e11b3989e313638e2a8bb49571688b34b"
SITE = "https://huggingface.co"
ATTEMPTS = 6
SOURCE_FOLDERS = ("train", "test")
ANNOTATION_FILE = "_annotations.coco.json"
# SHA-256 of the sorted "path checksum" list of all files.
FILE_LIST_SHA256 = "8fc8a6d67da60b08c62406aae56100ee13e8563057750f9b0676d2d3913e2683"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob_id(data: bytes) -> str:
    """The checksum Git uses for files that are stored without Git LFS."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def limit_seconds(error: urllib.error.HTTPError) -> int:
    """How long to wait after too many requests. The site allows 3,000 files in 5 minutes."""
    match = re.search(r"\bt=(\d+)", error.headers.get("RateLimit") or "")
    seconds = error.headers.get("Retry-After") or (match[1] if match else "")
    return min(int(seconds), 300) + 1 if seconds.isdigit() else 60


def fetch(url: str) -> tuple[bytes, str | None]:
    """Return the content and the address of the next page, trying again after a failure."""
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                link = response.headers.get("Link") or ""
                next_page = link.split(">")[0].lstrip("<") if 'rel="next"' in link else None
                return response.read(), next_page
        except urllib.error.HTTPError as error:
            # Colab computers share their address with others, so the limit can be used up.
            if attempt == ATTEMPTS - 1 or (error.code < 500 and error.code != 429):
                raise
            time.sleep(limit_seconds(error) if error.code == 429 else 2**attempt)
        except OSError:
            if attempt == ATTEMPTS - 1:
                raise
            time.sleep(2**attempt)
    raise AssertionError("unreachable")


def list_files() -> dict[str, str]:
    """Return the path and expected checksum of every dataset file."""
    files = {}
    for folder in SOURCE_FOLDERS:
        url: str | None = f"{SITE}/api/datasets/{REPOSITORY}/tree/{REVISION}/{folder}?limit=1000"
        while url:
            content, url = fetch(url)
            for item in json.loads(content):
                files[item["path"]] = item["lfs"]["oid"] if "lfs" in item else item["oid"]
    return files


def file_list_checksum(files: dict[str, str]) -> str:
    return sha256("\n".join(f"{path} {files[path]}" for path in sorted(files)).encode())


def matches(data: bytes, checksum: str) -> bool:
    return checksum == (sha256(data) if len(checksum) == 64 else git_blob_id(data))


def download_file(target: Path, path: str, checksum: str) -> None:
    file = target / path
    if file.is_file() and matches(file.read_bytes(), checksum):
        return
    data, _ = fetch(f"{SITE}/datasets/{REPOSITORY}/resolve/{REVISION}/{path}")
    if not matches(data, checksum):
        raise ValueError(f"{path} does not have the expected checksum")
    file.parent.mkdir(parents=True, exist_ok=True)
    # A name that appears only when the file is complete makes an interrupted download safe.
    partial = file.with_name(file.name + ".part")
    partial.write_bytes(data)
    partial.replace(file)


def download_dataset(target: Path, workers: int = 8) -> None:
    """Download missing files. Running it again continues an interrupted download."""
    files = list_files()
    checksum = file_list_checksum(files)
    if checksum != FILE_LIST_SHA256:
        raise ValueError(f"The published dataset has changed (file list {checksum})")
    with ThreadPoolExecutor(workers) as pool:
        jobs = [pool.submit(download_file, target, path, files[path]) for path in files]
        for done, job in enumerate(jobs, start=1):
            try:
                job.result()
            except BaseException:
                # Without this, all remaining files would be tried before the error appears.
                pool.shutdown(wait=False, cancel_futures=True)
                raise
            if done % 200 == 0 or done == len(jobs):
                print(f"{done} of {len(jobs)} files verified", flush=True)
