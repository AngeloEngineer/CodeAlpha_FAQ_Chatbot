"""Hybrid search strategies combining TF-IDF and embedding matchers."""

from __future__ import annotations

from typing import Protocol

from faq_chatbot.matcher import Match


class _Matcher(Protocol):
    n_items: int

    def search(self, query: str, k: int = 5) -> list[Match]: ...


class FusionMatcher:
    """Combine TF-IDF and embedding scores over the union of their candidates."""

    def __init__(
        self,
        tfidf: _Matcher,
        embedding: _Matcher,
        *,
        weight_tfidf: float = 0.5,
        pool: int = 50,
    ) -> None:
        if not 0 <= weight_tfidf <= 1:
            raise ValueError("weight_tfidf must be between 0 and 1.")
        self._tfidf = tfidf
        self._embedding = embedding
        self._weight_tfidf = weight_tfidf
        self._pool = pool

    @property
    def n_items(self) -> int:
        """Return the number of indexed items."""
        return max(self._tfidf.n_items, self._embedding.n_items)

    def search(self, query: str, k: int = 5) -> list[Match]:
        """Return candidates ordered by weighted score, then item identifier."""
        if k <= 0:
            return []
        tfidf_matches = self._tfidf.search(query, self._pool)
        embedding_matches = self._embedding.search(query, self._pool)
        tfidf_scores = {match.item_index: match.score for match in tfidf_matches}
        embedding_scores = {
            match.item_index: match.score for match in embedding_matches
        }
        candidate_ids = tfidf_scores.keys() | embedding_scores.keys()
        weight = self._weight_tfidf
        results = [
            Match(
                item_index=item_id,
                score=weight * tfidf_scores.get(item_id, 0.0)
                + (1.0 - weight) * embedding_scores.get(item_id, 0.0),
            )
            for item_id in candidate_ids
        ]
        results.sort(key=lambda match: (-match.score, match.item_index))
        return results[:k]


class CascadeMatcher:
    """Use TF-IDF results above a confidence threshold, embeddings otherwise."""

    def __init__(
        self,
        tfidf: _Matcher,
        embedding: _Matcher,
        *,
        tfidf_threshold: float = 0.7,
    ) -> None:
        if not 0 <= tfidf_threshold <= 1:
            raise ValueError("tfidf_threshold must be between 0 and 1.")
        self._tfidf = tfidf
        self._embedding = embedding
        self._tfidf_threshold = tfidf_threshold

    @property
    def n_items(self) -> int:
        """Return the number of indexed items."""
        return max(self._tfidf.n_items, self._embedding.n_items)

    def search(self, query: str, k: int = 5) -> list[Match]:
        """Return TF-IDF results when confident, otherwise embedding results."""
        tfidf_matches = self._tfidf.search(query, k)
        if tfidf_matches and tfidf_matches[0].score >= self._tfidf_threshold:
            return tfidf_matches
        return self._embedding.search(query, k)
