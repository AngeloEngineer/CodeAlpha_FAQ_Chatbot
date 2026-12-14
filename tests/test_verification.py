"""Tests of the cross-checks, on a tiny synthetic copy of the real COUGH/WebFAQ file layout."""

import re

import pytest

pd = pytest.importorskip("pandas")

from faq_chatbot import verification  # noqa: E402
from faq_chatbot.provenance import write_manifest  # noqa: E402

LABEL = verification.LABEL
FAQ_COLUMNS = ["index", "url", "question", "original answer", "answer", "answer wLink", "source", "language", "type"]


def _faq_rows(questions, kinds, answers=None):
    rows = []
    for i, (question, kind) in enumerate(zip(questions, kinds)):
        answer = answers[i] if answers else f"Answer {i}."
        rows.append([i, f"https://example.gov/faq{i % 2}", question, answer, answer, answer, "SrcA" if i < 4 else "SrcB", "en", kind])
    return pd.DataFrame(rows, columns=FAQ_COLUMNS)


@pytest.fixture()
def raw_dir(tmp_path):
    folder = tmp_path / "cough"
    folder.mkdir()
    eval_ = _faq_rows(
        ["How does the virus spread between people?", "Where can I get tested for COVID-19?",
         "Can I get unemployment benefits during the pandemic?", "Can I get unemployment benefits during the pandemic?",
         "?", ""],
        ["Question"] * 4 + ["Query string"] * 2,
        answers=["A0.", "A1.", "x" * 3500, "A3.", "A4.", ""],
    )
    full = _faq_rows([f"Cooking pasta takes about {i} minutes" for i in range(10)], ["Question"] * 10)
    eval_.to_csv(folder / "FAQ_Bank_eval.csv", index=False)
    full.to_csv(folder / "FAQ_Bank.csv", index=False)
    pd.DataFrame({"index": [0, 1, 2, 3], "query": [
        "How is the virus transmitted between people?", "Where do I get a COVID test?",
        "Do I qualify for unemployment pay?", "A query that only the bank has"]}).to_csv(folder / "User_Query_Bank.csv", index=False)
    annotated = [
        (0, "How is the virus transmitted between people?", 0, "[4, 4, 4]", 4.0, "positive"),
        (0, "How is the virus transmitted between people?", 1, "[2, 2, 2]", 2.0, "negative"),
        (0, "How is the virus transmitted between people?", 5, "[4, 4, 4]", 4.0, "negative"),   # label contradicts Average
        (1, "Where do I get a COVID test?", 1, "[5, 4, 3]", 4.0, "positive"),
        (1, "Where do I get a COVID test?", 2, "[1, 1, 1]", 1.0, "negative"),
        (1, "Where do I get a COVID test?", 3, "[1, 1, 1]", 2.0, "negative"),                    # Average contradicts Raw_score
        (2, "Do I qualify for unemployment pay?", 2, "[3, 3, 3]", 3.0, "negative"),
        (2, "Do I qualify for unemployment pay?", 3, "[2, 3, 3]", 2.6667, "negative"),           # query without any positive
        (3, "Can masks be reused?", 4, "[4, 4, 3]", 3.6667, "positive"),                         # query absent from the bank
    ]
    pd.DataFrame(annotated, columns=["Query_index", "Query", "FAQ_index", "Raw_score", "Average", LABEL]).to_csv(
        folder / "Annotated_Relevance_Set.csv", index=False)
    pd.DataFrame([
        {"webfaq_id": "a", "origin": "https://agency.gov", "url": "https://agency.gov/faq",
         "question": "How does the virus spread between people?", "pool": "institutional"},
        {"webfaq_id": "b", "origin": "https://agency.gov", "url": "https://agency.gov/faq",
         "question": "How do I renew my passport?", "pool": "institutional"},
        {"webfaq_id": "c", "origin": "https://shop.example.com", "url": "https://shop.example.com/faq",
         "question": "Can I change my delivery address?", "pool": "general"},
    ]).to_json(tmp_path / "webfaq_oos_sample.jsonl", orient="records", lines=True)
    write_manifest(tmp_path / "MANIFEST.json", {"sources": {"webfaq": {"sampling": {
        "selection": {"scanned": 500, "accepted": {"institutional": 2, "general": 1},
                      "targets": {"institutional": 10, "general": 10},
                      "rejected": {"origin_cap_reached": 3}, "distinct_origins": 2},
        "download": {"chunks_requested": 5}}}}})
    return tmp_path


def _report(raw_dir):
    return "\n".join(verification.run_checks(raw_dir))


def test_queries_overlap_is_counted_exactly(raw_dir):
    report = _report(raw_dir)
    assert "in both = 3" in report and "only in annotation file = 1" in report and "only in query bank = 1" in report
    assert "same index in both files: 4 | of which same text: 3" in report


def test_faq_index_diagnosis_prefers_the_table_it_really_points_to(raw_dir):
    report = _report(raw_dir)
    overlap = lambda name: float(re.search(rf"join with {re.escape(name)}: mean word overlap query/question = ([0-9.]+)", report).group(1))
    assert overlap("FAQ_Bank_eval.csv") > overlap("FAQ_Bank.csv") + 0.2


def test_label_checks_find_the_planted_inconsistencies(raw_dir):
    report = _report(raw_dir)
    assert "queries with NO positive candidate: 1 of 4" in report
    assert "label disagrees with 'Average > 3': 1" in report
    assert "mean(Raw_score) differs from 'Average': 1" in report


def test_quality_checks_count_blank_short_duplicate_and_long_items(raw_dir):
    report = _report(raw_dir)
    assert "blank question: 1 | question shorter than 10 characters: 2" in report
    assert "blank answer: 1 | answer longer than 3,000 characters: 1" in report
    assert "question text appears more than once: 2" in report


def test_webfaq_check_reports_sampling_stats_and_overlap_with_cough(raw_dir):
    report = _report(raw_dir)
    assert "records scanned: 500" in report
    assert "identical to a COUGH question or query: 1" in report
    assert "word overlap >= 0.5 to some COUGH question: 1" in report


def test_main_prints_every_section_and_saves_the_report(raw_dir, tmp_path):
    output = tmp_path / "out" / "verification.txt"
    assert verification.main(["--raw-dir", str(raw_dir), "--output", str(output)]) == 0
    saved = output.read_text(encoding="utf-8")
    assert all(f"{number}. " in saved for number in range(1, 6))