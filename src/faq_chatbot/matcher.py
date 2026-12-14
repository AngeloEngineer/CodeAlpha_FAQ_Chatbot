"""TF-IDF matching for FAQ items."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from faq_chatbot.data_loader import FAQItem
from faq_chatbot.preprocessing import preprocess


class MatcherError(RuntimeError):
    """Raised when FAQ items cannot be used to build a matcher."""


@dataclass(frozen=True)
class Match:
    """An FAQ item index and its similarity score."""

    item_index: int
    score: float


class TfidfMatcher:
    """Rank FAQ items by TF-IDF cosine similarity to a query."""

    def __init__(
        self,
        items: Sequence[FAQItem],
        *,
        text_of: Callable[[FAQItem], str] = lambda item: item.question,
    ) -> None:
        if not items:
            raise MatcherError("Cannot build a matcher without FAQ items.")

        self._items = list(items)
        documents = [text_of(item) for item in self._items]
        self._vectorizer = TfidfVectorizer(
            tokenizer=preprocess,
            lowercase=False,
            token_pattern=None,
        )
        try:
            self._document_vectors = self._vectorizer.fit_transform(documents)
        except ValueError as exc:
            raise MatcherError("Cannot build a matcher with an empty vocabulary.") from exc

    @property
    def n_items(self) -> int:
        """Return the number of indexed FAQ documents."""
        return len(self._items)

    def search(self, query: str, k: int = 5) -> list[Match]:
        """Return the top matching FAQs, preserving input order for ties."""
        if not query or not query.strip() or k <= 0:
            return []

        query_vector = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vector, self._document_vectors).ravel()
        ranked_positions = sorted(
            range(self.n_items),
            key=lambda position: -float(scores[position]),
        )
        return [
            Match(
                item_index=self._items[position].index,
                score=float(scores[position]),
            )
            for position in ranked_positions[: min(k, self.n_items)]
        ]
