"""Tests for the pure evaluation metrics."""

from faq_chatbot.data_loader import EvalQuery
from faq_chatbot.evaluation import (
    ANSWER_CHARS,
    QueryResult,
    evaluate_answerable,
    failure_breakdown,
    hit_at_k,
    index_text,
    reciprocal_rank,
    split_ids,
    threshold_table,
)
from faq_chatbot.data_loader import FAQItem
import pytest


def test_index_text_modes_and_answer_truncation():
    item = FAQItem(
        1,
        "Question?",
        "x" * (ANSWER_CHARS + 10),
        "Source",
        "https://example.com",
        "Question",
    )

    assert index_text(item, "question") == "Question?"
    assert index_text(item, "question_answer") == "Question? " + "x" * ANSWER_CHARS


def test_index_text_rejects_unknown_mode():
    item = FAQItem(1, "Question?", "Answer.", "Source", "URL", "Question")

    with pytest.raises(ValueError, match="Unknown index mode"):
        index_text(item, "answer")


def test_split_ids_is_deterministic_and_independent_of_input_order():
    dev_first, test_first = split_ids([4, 1, 3, 2, 5], seed=17)
    dev_second, test_second = split_ids([5, 2, 3, 1, 4], seed=17)

    assert (dev_first, test_first) == (dev_second, test_second)


def test_split_ids_returns_disjoint_halves_with_expected_sizes():
    ids = [8, 3, 2, 5, 1]
    dev, test = split_ids(ids)

    assert set(dev).isdisjoint(test)
    assert set(dev) | set(test) == set(ids)
    assert len(dev) == (len(set(ids)) + 1) // 2
    assert len(test) == len(set(ids)) - len(dev)


def test_hit_at_k():
    assert hit_at_k([3, 5, 8], {5}, 2)
    assert not hit_at_k([3, 5, 8], {5}, 1)
    assert not hit_at_k([3, 5, 8], {5}, 0)


def test_reciprocal_rank():
    assert reciprocal_rank([5, 4, 3], {5}) == 1.0
    assert reciprocal_rank([5, 4, 3], {3}) == 1 / 3
    assert reciprocal_rank([5, 4, 3], {8}) == 0.0
    assert reciprocal_rank([5, 4, 3], {3}, cutoff=2) == 0.0


def test_threshold_table_metrics_and_reject_group():
    results = [
        QueryResult(1, "q1", (11,), 0.9, True, True, 1.0),
        QueryResult(2, "q2", (22,), 0.6, False, False, 0.0),
        QueryResult(3, "q3", (33,), 0.2, True, True, 1.0),
        QueryResult(4, "q4", (44,), 0.1, False, False, 0.0),
    ]

    row = threshold_table(
        results,
        {"reject": [0.8, 0.4, 0.3, 0.1]},
        [0.5],
    )[0]

    assert row == {
        "threshold": 0.5,
        "answered": 0.5,
        "precision_when_answered": 0.5,
        "reject": 0.25,
    }


def test_evaluate_answerable_uses_fake_matcher_and_skips_unanswerable():
    class FakeMatcher:
        def __init__(self):
            self.calls = []

        def search(self, query, k=5):
            self.calls.append((query, k))
            return [
                type("FakeMatch", (), {"item_index": 7, "score": 0.8})(),
                type("FakeMatch", (), {"item_index": 9, "score": 0.4})(),
            ]

    matcher = FakeMatcher()
    queries = [
        EvalQuery(1, "answerable", {}, frozenset({7})),
        EvalQuery(2, "not answerable", {}, frozenset()),
    ]

    results = evaluate_answerable(matcher, queries, k=3)

    assert matcher.calls == [("answerable", 3)]
    assert len(results) == 1
    assert results[0].query_index == 1
    assert results[0].text == "answerable"
    assert results[0].ranked_ids == (7, 9)
    assert results[0].top_score == 0.8
    assert results[0].top1_correct is True
    assert results[0].hit5 is True
    assert results[0].rr == 1.0


def test_failure_breakdown_counts_categories_and_hit_rates():
    queries = [
        EvalQuery(1, "duplicate query", {}, frozenset({1})),
        EvalQuery(2, "judged query", {4: 2.0}, frozenset({2})),
        EvalQuery(3, "unjudged query", {}, frozenset({6})),
        EvalQuery(4, "successful query", {}, frozenset({6})),
    ]
    items = [
        FAQItem(1, "How do I reset my password?", "", "", "", ""),
        FAQItem(2, "A different positive FAQ?", "", "", "", ""),
        FAQItem(3, "How do I reset my password", "", "", "", ""),
        FAQItem(4, "A judged but irrelevant FAQ?", "", "", "", ""),
        FAQItem(5, "An unjudged FAQ?", "", "", "", ""),
        FAQItem(6, "A correct FAQ?", "", "", "", ""),
    ]
    results = [
        QueryResult(1, "duplicate query", (3,), 0.9, False, False, 0.0),
        QueryResult(2, "judged query", (4,), 0.8, False, False, 0.0),
        QueryResult(3, "unjudged query", (5,), 0.7, False, False, 0.0),
        QueryResult(4, "successful query", (6,), 0.6, True, True, 1.0),
    ]

    breakdown = failure_breakdown(results, queries, items)

    assert breakdown["n_queries"] == 4
    assert breakdown["n_misses"] == 3
    assert breakdown["counts"] == {
        "duplicate_of_positive": 1,
        "judged_not_relevant": 1,
        "unjudged": 1,
    }
    assert breakdown["hit1_strict"] == 0.25
    assert breakdown["hit1_lenient"] == 0.5
    assert breakdown["hit1_upper_bound"] == 0.75
    assert breakdown["unjudged_examples"] == [
        ("unjudged query", "An unjudged FAQ?", 0.7)
    ]
