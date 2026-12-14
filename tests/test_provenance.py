"""Tests of the provenance helpers (checksums, manifest, safe download)."""

import hashlib

from faq_chatbot.provenance import (
    download_file, file_record, looks_like_lfs_pointer, read_manifest,
    sha256_file, verify_files, write_manifest,
)


def test_sha256_matches_known_value(tmp_path):
    path = tmp_path / "a.txt"
    path.write_bytes(b"abc")
    assert sha256_file(path) == hashlib.sha256(b"abc").hexdigest()
    assert sha256_file(path).startswith("ba7816bf")  # published SHA-256 of "abc"


def test_verify_files_detects_modified_and_missing_files(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("hello", encoding="utf-8")
    record = file_record(path, "https://example.org/data.csv")
    assert verify_files(tmp_path, [record]) == []
    path.write_text("hello!", encoding="utf-8")
    assert "checksum mismatch" in verify_files(tmp_path, [record])[0]
    path.unlink()
    assert "missing" in verify_files(tmp_path, [record])[0]


def test_manifest_round_trip_and_absent_manifest(tmp_path):
    assert read_manifest(tmp_path / "nope.json") == {}
    write_manifest(tmp_path / "m.json", {"b": 1, "a": {"x": "é"}})
    assert read_manifest(tmp_path / "m.json") == {"b": 1, "a": {"x": "é"}}


def test_git_lfs_pointer_is_detected(tmp_path):
    pointer = tmp_path / "pointer.csv"
    pointer.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 10\n")
    real = tmp_path / "real.csv"
    real.write_text("a,b\n1,2\n")
    assert looks_like_lfs_pointer(pointer)
    assert not looks_like_lfs_pointer(real)


def test_download_file_copies_content_and_leaves_no_partial_file(tmp_path):
    source = tmp_path / "src.txt"
    source.write_text("payload")
    destination = tmp_path / "out" / "copy.txt"
    download_file(source.as_uri(), destination)  # file:// URL: no network needed
    assert destination.read_text() == "payload"
    assert not list(destination.parent.glob("*.part"))