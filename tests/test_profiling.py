"""Smoke tests of the data profiler (needs pandas: pip install -r requirements-data.txt)."""

import pytest

pytest.importorskip("pandas")

from faq_chatbot import profiling  # noqa: E402


def test_describe_frame_reports_shape_missing_values_and_categories(tmp_path):
    path = tmp_path / "toy.csv"
    path.write_text("question,answer,label\nQ1,A1,1\nQ2,,0\nQ2,,0\n", encoding="utf-8")
    frame, encoding = profiling.read_table(path)
    report = "\n".join(profiling.describe_frame("toy.csv", frame, encoding))
    assert "rows: 3 | columns: 3" in report
    assert "fully duplicated rows: 1" in report
    assert "VALUES of 'label'" in report
    assert "'answer'" in report and "(66.7%)" in report


def test_profile_directory_handles_empty_folder_and_broken_file(tmp_path):
    report = "\n".join(profiling.profile_directory(tmp_path))
    assert "no manifest found" in report
    (tmp_path / "broken.csv").write_bytes(b"")  # empty file: pandas raises EmptyDataError
    report = "\n".join(profiling.profile_directory(tmp_path))
    assert "[ERROR]" in report and "broken.csv" in report
