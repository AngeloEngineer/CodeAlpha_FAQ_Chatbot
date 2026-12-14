"""Tests of the acquisition logic, using local file:// URLs (no network needed)."""

import pytest

from faq_chatbot import data_acquisition as acquisition
from faq_chatbot.provenance import DataIntegrityError

COMMIT = "a" * 40


def _fake_remote(tmp_path, content=None):
    """Build a folder that mimics raw.githubusercontent.com/<repo>/<commit>/<path>."""
    root = tmp_path / "remote" / "sunlab-osu" / "covid-faq" / COMMIT
    for relative_path in acquisition.COUGH_FILES:
        target = root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content or f"content of {relative_path}\n", encoding="utf-8")
    return (tmp_path / "remote").as_uri()


def test_cough_download_records_every_file_with_a_checksum(tmp_path):
    block = acquisition.download_cough(COMMIT, _fake_remote(tmp_path), tmp_path / "raw", previous={})
    assert block["commit"] == COMMIT
    assert len(block["files"]) == len(acquisition.COUGH_FILES)
    assert all(len(record["sha256"]) == 64 for record in block["files"])
    assert (tmp_path / "raw" / "cough" / "FAQ_Bank_eval.csv").is_file()


def test_rerun_keeps_verified_files_and_detects_tampering(tmp_path):
    base, raw_dir = _fake_remote(tmp_path), tmp_path / "raw"
    block = acquisition.download_cough(COMMIT, base, raw_dir, previous={})
    again = acquisition.download_cough(COMMIT, base, raw_dir, previous=block)
    assert again["files"] == block["files"]
    (raw_dir / "cough" / "User_Query_Bank.csv").write_text("tampered", encoding="utf-8")
    with pytest.raises(DataIntegrityError, match="checksum mismatch"):
        acquisition.download_cough(COMMIT, base, raw_dir, previous=block)


def test_asking_for_another_commit_without_force_is_refused(tmp_path):
    base, raw_dir = _fake_remote(tmp_path), tmp_path / "raw"
    block = acquisition.download_cough(COMMIT, base, raw_dir, previous={})
    with pytest.raises(DataIntegrityError, match="commit"):
        acquisition.download_cough("b" * 40, base, raw_dir, previous=block)


def test_git_lfs_pointer_instead_of_real_file_is_rejected(tmp_path):
    base = _fake_remote(tmp_path, content="version https://git-lfs.github.com/spec/v1\n")
    with pytest.raises(DataIntegrityError, match="LFS"):
        acquisition.download_cough(COMMIT, base, tmp_path / "raw", previous={})


def _record(identifier, origin, question):
    return {"id": identifier, "origin": origin, "url": origin + "/faq", "question": question}


def test_select_oos_questions_applies_every_filter():
    records = [
        _record("1", "https://www.dmv.gov", "How do I renew my driver licence online?"),
        _record("2", "https://shop.example.com", "Do you ship to other countries?"),
        _record("3", "https://clinic.example.org", "Is the COVID vaccine safe for children?"),
        _record("4", "https://www.other.gov", "how do i renew my driver licence online?"),
        _record("5", "https://shop.example.com", "Shipping information"),
        _record("6", "https://shop.example.com", "Can I change my delivery address?"),
    ]
    pools, stats = acquisition.select_oos_questions(
        records, n_institutional=5, n_general=5, max_scan=100, max_per_origin=1)
    assert [row["webfaq_id"] for row in pools["institutional"]] == ["1"]
    assert [row["webfaq_id"] for row in pools["general"]] == ["2"]
    assert stats["rejected"] == {
        "health_or_covid_related": 1, "duplicate_question": 1,
        "not_a_clean_english_question": 1, "origin_cap_reached": 1,
    }


def test_select_oos_questions_stops_once_targets_are_reached():
    records = [
        _record("1", "https://www.dmv.gov", "How do I renew my driver licence online?"),
        _record("2", "https://shop.example.com", "Do you ship to other countries?"),
        _record("3", "https://other.example.com", "Can I change my delivery address?"),
    ]
    pools, stats = acquisition.select_oos_questions(
        records, n_institutional=1, n_general=1, max_scan=100, max_per_origin=5)
    assert stats["scanned"] == 2
    assert stats["accepted"] == {"institutional": 1, "general": 1}
