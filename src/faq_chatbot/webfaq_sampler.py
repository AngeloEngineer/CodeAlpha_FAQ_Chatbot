"""Sample records from a huge remote JSONL file using small HTTP range requests.

Why not stream the whole file? The English WebFAQ data is ONE very large JSONL
file. Reading it sequentially over an unstable connection fails (timeouts,
resets) and a failure means starting again. Small independent range requests:
  - can each be retried, and skipped if they keep failing;
  - are spread over the whole file, which gives a better mix of websites than
    reading its first megabytes;
  - are reproducible (seeded offsets) and stop as soon as we have enough data.
"""

from __future__ import annotations

import json
import random
import re
import time
from http.client import HTTPException
from typing import Callable, Iterator
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from faq_chatbot.provenance import USER_AGENT, DataIntegrityError

FATAL_HTTP_CODES = (400, 401, 403, 404, 416)  # retrying cannot fix these


def fetch_range(url: str, start: int, end: int, *, timeout: float = 30) -> tuple[bytes, int]:
    """Download bytes [start, end] of a remote file. Returns (data, total file size)."""
    request = Request(url, headers={"User-Agent": USER_AGENT, "Range": f"bytes={start}-{end}"})
    with urlopen(request, timeout=timeout) as response:
        if response.status != 206:
            raise DataIntegrityError(
                f"The server ignored the Range header (HTTP {response.status}); "
                "refusing to download the whole file."
            )
        match = re.fullmatch(r"bytes \d+-\d+/(\d+)", response.headers.get("Content-Range", ""))
        if not match:
            raise DataIntegrityError("Missing or invalid Content-Range header.")
        return response.read(), int(match.group(1))


def fetch_range_with_retries(url: str, start: int, end: int, *, timeout: float, retries: int,
                             sleep: Callable[[float], None] = time.sleep,
                             fetch: Callable = fetch_range) -> tuple[bytes, int]:
    """Retry transient failures with exponential back-off; fail fast on fatal HTTP errors."""
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            return fetch(url, start, end, timeout=timeout)
        except HTTPError as exc:
            if exc.code in FATAL_HTTP_CODES:
                raise DataIntegrityError(f"HTTP {exc.code} for {url}") from exc
            last_error = exc
        except (OSError, HTTPException) as exc:  # timeouts, resets, TLS errors, short reads
            last_error = exc
        sleep(min(2 ** attempt, 30))
    raise ConnectionError(f"bytes {start}-{end} failed after {retries} attempts: {last_error}")


def complete_records(data: bytes, *, starts_mid_line: bool) -> Iterator[dict]:
    """Yield only COMPLETE JSON records: a chunk usually starts and ends in the middle of a line."""
    lines = data.decode("utf-8", errors="ignore").split("\n")
    if starts_mid_line:
        lines = lines[1:]
    for line in lines[:-1]:  # the last item is a cut (or empty) line
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict):
            yield record


class RangedJsonlSampler:
    """Iterate over records taken from `n_chunks` seeded, evenly spread chunks of a remote file."""

    def __init__(self, url: str, *, chunk_bytes: int = 2 * 1024 * 1024, n_chunks: int = 100,
                 seed: int = 42, timeout: float = 30, retries: int = 6,
                 sleep: Callable[[float], None] = time.sleep, fetch: Callable = fetch_range):
        self.url, self.chunk_bytes, self.n_chunks, self.seed = url, chunk_bytes, n_chunks, seed
        self.timeout, self.retries, self.sleep, self.fetch = timeout, retries, sleep, fetch
        self.first_record: dict | None = None
        self.stats = {"chunks_requested": 0, "chunks_failed": 0, "bytes_downloaded": 0,
                      "file_bytes": None, "records_parsed": 0, "chunk_bytes": chunk_bytes}

    def plan_offsets(self, file_bytes: int) -> list[int]:
        """One random offset inside each of n equal slices of the file, in shuffled order."""
        rng = random.Random(self.seed)
        span = max(file_bytes - self.chunk_bytes, 0)
        offsets = [int((i + rng.random()) * span / self.n_chunks) for i in range(self.n_chunks)]
        rng.shuffle(offsets)
        return offsets

    def _get(self, start: int, end: int) -> tuple[bytes, int]:
        return fetch_range_with_retries(self.url, start, end, timeout=self.timeout,
                                        retries=self.retries, sleep=self.sleep, fetch=self.fetch)

    def __iter__(self) -> Iterator[dict]:
        _, file_bytes = self._get(0, 0)  # tiny request that reveals the file size
        self.stats["file_bytes"] = file_bytes
        for offset in self.plan_offsets(file_bytes):
            self.stats["chunks_requested"] += 1
            end = min(offset + self.chunk_bytes - 1, file_bytes - 1)
            try:
                data, _ = self._get(offset, end)
            except ConnectionError as exc:
                self.stats["chunks_failed"] += 1
                print(f"[warn]  chunk at byte {offset:,} skipped: {exc}")
                continue
            self.stats["bytes_downloaded"] += len(data)
            for record in complete_records(data, starts_mid_line=offset > 0):
                self.stats["records_parsed"] += 1
                if self.first_record is None:
                    self.first_record = record
                yield record