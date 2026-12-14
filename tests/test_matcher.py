"""Tests for TF-IDF FAQ matching."""

import pytest

from faq_chatbot.data_loader import FAQItem
from faq_chatbot.matcher import MatcherError, TfidfMatcher


@pytest.fixture
def faq_items():
    return [
        FAQItem(10, "How do I reset my account password?", "A", "S", "U", "Question"),
        FAQItem(20, "What are the symptoms of seasonal allergies?", "A", "S", "U", "Question"),
        FAQItem(30, "How can I bake sourdough bread at home?", "A", "S", "U", "Question"),
        FAQItem(40, "Where can I renew my driver's license?", "A", "S", "U", "Question"),
        FAQItem(50, "How do I plant tomatoes in a garden?", "A", "S", "U", "Question"),
        FAQItem(60, "What is the best way to train a puppy?", "A", "S", "U", "Question"),
    ]


def test_exact_question_ranks_first_with_near_perfect_score(faq_items):
    matcher = TfidfMatcher(faq_items)

    results = matcher.search(faq_items[0].question, k=1)

    assert results[0].item_index == faq_items[0].index
    assert results[0].score == pytest.approx(1.0, abs=1e-6)


def test_keyword_rephrasing_ranks_the_relevant_item_first(faq_items):
    matcher = TfidfMatcher(faq_items)

    results = matcher.search("reset account password", k=3)

    assert results[0].item_index == faq_items[0].index


def test_unknown_query_words_return_zero_scores(faq_items):
    matcher = TfidfMatcher(faq_items)

    results = matcher.search("xylophonic quasar", k=2)

    assert len(results) == 2
    assert all(result.score == 0.0 for result in results)


def test_k_larger_than_item_count_returns_all_items(faq_items):
    matcher = TfidfMatcher(faq_items)

    results = matcher.search("password", k=100)

    assert len(results) == len(faq_items)


def test_empty_query_returns_no_results(faq_items):
    matcher = TfidfMatcher(faq_items)

    assert matcher.search("") == []
    assert matcher.search("   ") == []


def test_empty_item_list_raises_matcher_error():
    with pytest.raises(MatcherError, match="without FAQ items"):
        TfidfMatcher([])


def test_equal_scores_keep_original_item_order(faq_items):
    matcher = TfidfMatcher(faq_items)

    results = matcher.search("unknownterm", k=len(faq_items))

    assert [result.item_index for result in results] == [
        item.index for item in faq_items
    ]
