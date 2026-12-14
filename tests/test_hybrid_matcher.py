"""Tests for hybrid matcher behavior with lightweight fake matchers."""

import pytest

from faq_chatbot.hybrid_matcher import CascadeMatcher, FusionMatcher
from faq_chatbot.matcher import Match


class FakeMatcher:
    def __init__(self, scores, n_items=4):
        self.scores = scores
        self.n_items = n_items

    def search(self, query, k=5):
        return [
            Match(item_index=item_id, score=score)
            for item_id, score in list(self.scores.items())[:k]
        ]


def test_fusion_weight_endpoints_match_the_individual_scores():
    tfidf = FakeMatcher({1: 0.9, 2: 0.2})
    embedding = FakeMatcher({2: 0.8, 3: 0.6})

    tfidf_only = FusionMatcher(
        tfidf, embedding, weight_tfidf=1.0
    ).search("query", k=3)
    embedding_only = FusionMatcher(
        tfidf, embedding, weight_tfidf=0.0
    ).search("query", k=3)

    assert [(match.item_index, match.score) for match in tfidf_only] == [
        (1, 0.9),
        (2, 0.2),
        (3, 0.0),
    ]
    assert [(match.item_index, match.score) for match in embedding_only] == [
        (2, 0.8),
        (3, 0.6),
        (1, 0.0),
    ]


def test_fusion_uses_zero_for_a_matcher_missing_a_candidate():
    tfidf = FakeMatcher({1: 1.0})
    embedding = FakeMatcher({2: 0.5})

    results = FusionMatcher(
        tfidf, embedding, weight_tfidf=0.25
    ).search("query", k=2)

    assert {match.item_index: match.score for match in results} == {
        1: 0.25,
        2: 0.375,
    }


@pytest.mark.parametrize("weight", [-0.01, 1.01])
def test_fusion_rejects_invalid_weights(weight):
    with pytest.raises(ValueError):
        FusionMatcher(FakeMatcher({}), FakeMatcher({}), weight_tfidf=weight)


def test_cascade_selects_tfidf_at_or_above_threshold_and_embedding_below():
    tfidf = FakeMatcher({1: 0.7})
    embedding = FakeMatcher({2: 0.9})
    cascade = CascadeMatcher(tfidf, embedding, tfidf_threshold=0.7)

    assert cascade.search("query", k=1) == [Match(1, 0.7)]

    low_tfidf = FakeMatcher({1: 0.69})
    fallback = CascadeMatcher(low_tfidf, embedding, tfidf_threshold=0.7)
    assert fallback.search("query", k=1) == [Match(2, 0.9)]


def test_hybrid_matchers_sort_equal_scores_by_item_index():
    tfidf = FakeMatcher({4: 0.5, 2: 0.5})
    embedding = FakeMatcher({4: 0.5, 2: 0.5})

    results = FusionMatcher(tfidf, embedding).search("query", k=2)

    assert results == [Match(2, 0.5), Match(4, 0.5)]
