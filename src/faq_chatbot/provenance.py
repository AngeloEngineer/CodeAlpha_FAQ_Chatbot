"""Provenance helpers: checksums, safe downloads and a manifest of what was downloaded.

Goal: anyone can check that the data used in this project is exactly the data
published by its original authors, and can re-download it identically.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

USER_AGENT = "CodeAlpha-FAQ-Chatbot-data-fetch"


class DataIntegrityError(RuntimeError):
    """Raised when downloaded data does not match what the manifest recorded."""


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """SHA-256 of a file, read in chunks so large files do not fill the memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def file_record(path: Path, source_url: str) -> dict:
    """The manifest entry of one downloaded file."""
    path = Path(path)
    return {
        "file": path.name,
        "source_url": source_url,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def verify_files(directory: Path, records: list[dict]) -> list[str]:
    """Compare files on disk with their manifest records. Empty list = all good."""
    problems: list[str] = []
    for record in records:
        path = Path(directory) / record["file"]
        if not path.is_file():
            problems.append(f"{record['file']}: missing")
        elif sha256_file(path) != record["sha256"]:
            problems.append(f"{record['file']}: checksum mismatch (file changed since download)")
    return problems


def read_manifest(path: Path) -> dict:
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def write_manifest(path: Path, manifest: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def looks_like_lfs_pointer(path: Path) -> bool:
    """Git LFS stores a tiny text 'pointer' instead of the real file: detect it."""
    with Path(path).open("rb") as handle:
        return handle.read(60).startswith(b"version https://git-lfs")


def download_file(url: str, dest: Path, timeout: int = 60) -> None:
    """Download to a temporary '.part' file, then rename: no half-written file is ever left."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    temporary = dest.with_name(dest.name + ".part")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response, temporary.open("wb") as out:
        shutil.copyfileobj(response, out)
    temporary.replace(dest)
