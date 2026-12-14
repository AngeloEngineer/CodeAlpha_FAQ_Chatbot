"""Tests of the range-based sampler, against a tiny local HTTP server that supports Range."""

import json
import re
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from faq_chatbot import data_acquisition as acquisition
from faq_chatbot.provenance import DataIntegrityError
from faq_chatbot.webfaq_sampler import RangedJsonlSampler, complete_records


def _as_jsonl(rows):
    return ("\n".join(json.dumps(row) for row in rows) + "\n").encode("utf-8")


def _simple_rows(n):
    return [{"id": str(i), "origin": f"https://site{i % 7}.example.com",
             "question": f"Can I change my delivery address number {i}?", "answer": "x" * 40}
            for i in range(n)]


def _mixed_rows(n):
    rows = []
    for i in range(n):
        kind = i % 3
        if kind == 0:
            origin, question = f"https://agency{i}.gov", f"How do I update my mailing address number {i}?"
        elif kind == 1:
            origin, question = f"https://shop{i}.example.com", f"Can I change my delivery address number {i}?"
        else:
            origin, question = f"https://clinic{i}.example.org", f"Is the COVID vaccine safe number {i}?"
        rows.append({"id": str(i), "origin": origin, "url": origin + "/faq", "question": question, "answer": "x" * 40})
    return rows


@contextmanager
def serve(payload, *, fail_first=0, honour_range=True, fail_beyond=None):
    """Local HTTP server. fail_first: first N requests get HTTP 503. fail_beyond: any range
    starting after this byte always gets HTTP 503. honour_range=False: ignores Range headers."""
    state = {"calls": 0}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["calls"] += 1
            if state["calls"] <= fail_first:
                self.send_error(503)
                return
            match = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
            if not honour_range or not match:
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            start, end = int(match.group(1)), min(int(match.group(2)), len(payload) - 1)
            if fail_beyond is not None and start > fail_beyond:
                self.send_error(503)
                return
            body = payload[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(payload)}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/eng.jsonl", state
    finally:
        server.shutdown()
        server.server_close()


def _no_sleep(_seconds):
    pass


def test_complete_records_drops_the_cut_lines():
    assert list(complete_records(b'ut"}\n{"a": 1}\n{"b": 2}\n{"c": 3', starts_mid_line=True)) == [{"a": 1}, {"b": 2}]
    assert list(complete_records(b'{"a": 1}\n{"b"', starts_mid_line=False)) == [{"a": 1}]


def test_sampler_yields_valid_records_spread_over_the_whole_file():
    with serve(_as_jsonl(_simple_rows(400))) as (url, _state):
        sampler = RangedJsonlSampler(url, chunk_bytes=2000, n_chunks=20, seed=1, sleep=_no_sleep)
        records = list(sampler)
    ids = [int(record["id"]) for record in records]
    assert records and all("question" in record for record in records)
    assert min(ids) < 100 and max(ids) > 300        # not just the beginning of the file
    assert sampler.stats["chunks_failed"] == 0


def test_offsets_are_evenly_spread_and_shuffled():
    sampler = RangedJsonlSampler("http://unused.invalid/x", chunk_bytes=2_000, n_chunks=20, seed=1)
    offsets = sampler.plan_offsets(100_000)
    slice_width = (100_000 - 2_000) / 20
    assert all(i * slice_width <= offset < (i + 1) * slice_width for i, offset in enumerate(sorted(offsets)))
    assert offsets != sorted(offsets)  # shuffled: stopping early must not favour the start of the file


def test_the_seed_changes_the_position_inside_each_slice():
    plan = lambda seed: RangedJsonlSampler("http://unused.invalid/x", chunk_bytes=2_000, n_chunks=20, seed=seed).plan_offsets(100_000)
    assert sorted(plan(1)) != sorted(plan(2))
    assert plan(1) == plan(1)


def test_same_seed_gives_same_sample_and_another_seed_a_different_one():
    with serve(_as_jsonl(_simple_rows(400))) as (url, _state):
        def sample(seed):
            sampler = RangedJsonlSampler(url, chunk_bytes=2000, n_chunks=10, seed=seed, sleep=_no_sleep)
            return [record["id"] for record in sampler]
        assert sample(5) == sample(5)
        assert sample(5) != sample(6)


def test_transient_server_errors_are_retried():
    with serve(_as_jsonl(_simple_rows(200)), fail_first=2) as (url, state):
        sampler = RangedJsonlSampler(url, chunk_bytes=2000, n_chunks=5, seed=1, retries=5, sleep=_no_sleep)
        assert list(sampler)
    assert state["calls"] > 2


def test_server_ignoring_range_is_rejected_instead_of_downloading_everything():
    with serve(_as_jsonl(_simple_rows(200)), honour_range=False) as (url, _state):
        with pytest.raises(DataIntegrityError, match="ignored the Range header"):
            list(RangedJsonlSampler(url, chunk_bytes=2000, n_chunks=5, sleep=_no_sleep))


def test_chunks_that_keep_failing_are_skipped_not_fatal():
    payload = _as_jsonl(_simple_rows(400))
    with serve(payload, fail_beyond=len(payload) // 2) as (url, _state):
        sampler = RangedJsonlSampler(url, chunk_bytes=2000, n_chunks=20, seed=1, retries=2, sleep=_no_sleep)
        records = list(sampler)
    assert sampler.stats["chunks_failed"] >= 1
    assert records


def test_sample_webfaq_end_to_end_keeps_only_valid_out_of_scope_questions(tmp_path):
    with serve(_as_jsonl(_mixed_rows(600))) as (url, _state):
        kwargs = dict(n_institutional=10, n_general=10, max_scan=5000, max_per_origin=5,
                      seed=3, revision="x" * 40, chunk_mb=0.002, n_chunks=40, timeout=5, url=url)
        block = acquisition.sample_webfaq(tmp_path, previous={}, **kwargs)
    rows = [json.loads(line) for line in (tmp_path / "webfaq_oos_sample.jsonl").read_text().splitlines()]
    assert sum(row["pool"] == "institutional" for row in rows) == 10
    assert sum(row["pool"] == "general" for row in rows) == 10
    assert not any("COVID" in row["question"] for row in rows)
    assert block["hf_revision"] == "x" * 40 and len(block["files"][0]["sha256"]) == 64
    assert acquisition.sample_webfaq(tmp_path, previous=block, **kwargs) == block  # re-run keeps the verified file


def test_sample_webfaq_reports_field_names_when_nothing_is_usable(tmp_path):
    payload = _as_jsonl([{"q": f"Can I change my address number {i}?"} for i in range(200)])
    with serve(payload) as (url, _state):
        with pytest.raises(DataIntegrityError, match="Field names of the first record"):
            acquisition.sample_webfaq(tmp_path, previous={}, n_institutional=5, n_general=5,
                                      max_scan=1000, max_per_origin=5, seed=1, chunk_mb=0.002,
                                      n_chunks=5, timeout=5, url=url)