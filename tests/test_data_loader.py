"""Tests for loading the project's FAQ and evaluation datasets."""

import csv

import pytest

from faq_chatbot import config
from faq_chatbot.data_loader import (
    FAQDataError,
    FAQItem,
    load_eval_queries,
    load_faq_items,
    load_oos_questions,
)


FAQ_COLUMNS = ["index", "url", "question", "original answer", "answer", "source", "type"]
ANNOTATION_COLUMNS = [
    "Query_index",
    "Query",
    "FAQ_index",
    "Raw_score",
    "Average",
    "Label (mean score > 3 as positive)",
]


def _write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def test_load_faq_items_trims_fields_and_skips_empty_question_or_answer(tmp_path):
    path = tmp_path / "FAQ_Bank_eval.csv"
    _write_csv(
        path,
        FAQ_COLUMNS,
        [
            {
                "index": "1",
                "url": " https://example.com/1 ",
                "question": " What is this? ",
                "original answer": "Not this one",
                "answer": " The actual answer. ",
                "source": " Example ",
                "type": " Question ",
            },
            {
                "index": "2",
                "question": " ",
                "answer": "Answer",
                "source": "Example",
                "url": "https://example.com/2",
                "type": "Question",
            },
            {
                "index": "3",
                "question": "Question?",
                "answer": "",
                "source": "Example",
                "url": "https://example.com/3",
                "type": "Question",
            },
        ],
    )

    assert load_faq_items(path) == [
        FAQItem(
            index=1,
            question="What is this?",
            answer="The actual answer.",
            source="Example",
            url="https://example.com/1",
            type="Question",
        )
    ]


def test_load_faq_items_reports_missing_required_columns(tmp_path):
    path = tmp_path / "incomplete.csv"
    _write_csv(path, ["index", "question"], [{"index": "1", "question": "Question?"}])

    with pytest.raises(FAQDataError, match="answer.*source.*type.*url"):
        load_faq_items(path)


def test_eval_queries_use_raw_score_mean_and_retain_unanswerable_queries(tmp_path):
    path = tmp_path / "annotations.csv"
    _write_csv(
        path,
        ANNOTATION_COLUMNS,
        [
            {
                "Query_index": "10",
                "Query": "  A question?  ",
                "FAQ_index": "1",
                "Raw_score": "[4, 4, 4]",
                "Average": "1.5",
                "Label (mean score > 3 as positive)": "negative",
            },
            {
                "Query_index": "10",
                "Query": "A question?",
                "FAQ_index": "2",
                "Raw_score": "[2, 4]",
                "Average": "3.0",
                "Label (mean score > 3 as positive)": "positive",
            },
            {
                "Query_index": "20",
                "Query": "No matching FAQ?",
                "FAQ_index": "999",
                "Raw_score": "[5, 5, 5]",
                "Average": "5.0",
                "Label (mean score > 3 as positive)": "positive",
            },
        ],
    )
    items = [
        FAQItem(1, "FAQ one?", "Answer one.", "Source", "https://example.com/1", "Question"),
        FAQItem(2, "FAQ two?", "Answer two.", "Source", "https://example.com/2", "Question"),
    ]

    queries = load_eval_queries(path, items)

    assert len(queries) == 2
    assert queries[0].query_index == 10
    assert queries[0].text == "A question?"
    assert queries[0].scores == {1: 1.5, 2: 3.0}
    assert queries[0].positives == frozenset({1})
    assert queries[0].answerable is True
    assert queries[1].query_index == 20
    assert queries[1].scores == {}
    assert queries[1].positives == frozenset()
    assert queries[1].answerable is False


def test_load_oos_questions_reads_jsonl_and_trims_text(tmp_path):
    path = tmp_path / "questions.jsonl"
    path.write_text(
        '{"webfaq_id":"id-1","question":" Question? ","origin":" Site ",'
        '"url":" https://example.com ","pool":" general "}\n',
        encoding="utf-8",
    )

    questions = load_oos_questions(path)

    assert len(questions) == 1
    assert questions[0].webfaq_id == "id-1"
    assert questions[0].question == "Question?"
    assert questions[0].origin == "Site"
    assert questions[0].url == "https://example.com"
    assert questions[0].pool == "general"


@pytest.mark.skipif(
    not (config.RAW_DIR / "cough" / "FAQ_Bank_eval.csv").is_file(),
    reason="COUGH data is not available",
)
def test_real_datasets_meet_expected_sizes():
    items = load_faq_items()
    queries = load_eval_queries(
        config.RAW_DIR / "cough" / "Annotated_Relevance_Set.csv", items
    )
    oos_questions = load_oos_questions()

    assert len(items) >= 7100
    assert 1195 <= sum(query.answerable for query in queries) <= 1201
    assert len(oos_questions) >= 1000
