"""Sentence-transformer embeddings for FAQ similarity search."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from typing import Callable, Protocol, Sequence

import numpy as np

from faq_chatbot import config
from faq_chatbot.data_loader import FAQItem
from faq_chatbot.matcher import Match, MatcherError


class _Encoder(Protocol):
    def encode(self, sentences: list[str], **kwargs: object) -> object: ...


def _load_sentence_transformer(model_name: str) -> _Encoder:
    """Load SentenceTransformer only when no model was injected."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def _normalize_rows(vectors: np.ndarray) -> np.ndarray:
    """Normalize vectors to unit length while leaving zero vectors unchanged."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.divide(vectors, norms, out=np.zeros_like(vectors), where=norms != 0)


class EmbeddingMatcher:
    """Rank FAQ items by cosine similarity between sentence embeddings."""

    def __init__(
        self,
        items: Sequence[FAQItem],
        *,
        text_of: Callable[[FAQItem], str] = lambda item: item.question,
        model_name: str = "all-MiniLM-L6-v2",
        model: _Encoder | None = None,
        cache_dir: Path = config.CACHE_DIR,
    ) -> None:
        if not items:
            raise MatcherError("Cannot build a matcher without FAQ items.")

        self._items = list(items)
        self._model = model if model is not None else _load_sentence_transformer(model_name)
        texts = [text_of(item) for item in self._items]
        cache_key = hashlib.sha256(
            (model_name + "\n" + "\n".join(texts)).encode("utf-8")
        ).hexdigest()
        self._cache_path = Path(cache_dir) / f"{cache_key}.npy"
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)

        vectors = self._load_cached_vectors(len(texts))
        if vectors is None:
            vectors = self._encode_documents(texts, model is None)
            vectors = _normalize_rows(vectors)
            self._save_cached_vectors(vectors)
        else:
            vectors = _normalize_rows(vectors)
        self._document_vectors = vectors

    @property
    def n_items(self) -> int:
        """Return the number of indexed FAQ documents."""
        return len(self._items)

    def _load_cached_vectors(self, n_texts: int) -> np.ndarray | None:
        """Load a cache only when it contains a two-dimensional array of the right size."""
        if not self._cache_path.is_file():
            return None
        try:
            vectors = np.load(self._cache_path, allow_pickle=False)
            if vectors.ndim == 2 and vectors.shape[0] == n_texts:
                return np.asarray(vectors, dtype=np.float32)
        except (OSError, ValueError, EOFError):
            pass
        return None

    def _encode_documents(self, texts: list[str], use_model_defaults: bool) -> np.ndarray:
        """Encode all documents and validate the resulting matrix."""
        if use_model_defaults:
            encoded = self._model.encode(
                texts,
                batch_size=64,
                show_progress_bar=True,
            )
        else:
            encoded = self._model.encode(texts)
        vectors = np.asarray(encoded, dtype=np.float32)
        if vectors.ndim != 2 or vectors.shape[0] != len(texts):
            raise MatcherError("The embedding model returned an invalid document matrix.")
        return vectors

    def _save_cached_vectors(self, vectors: np.ndarray) -> None:
        """Write embeddings to cache atomically in the cache directory."""
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=self._cache_path.parent,
                prefix=f"{self._cache_path.stem}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
                np.save(temporary, vectors, allow_pickle=False)
            os.replace(temporary_path, self._cache_path)
        finally:
            if temporary_path is not None and os.path.exists(temporary_path):
                os.unlink(temporary_path)

    def search(self, query: str, k: int = 5) -> list[Match]:
        """Return the highest-scoring FAQ items, preserving input order for ties."""
        if not query or not query.strip() or k <= 0:
            return []

        encoded = np.asarray(self._model.encode([query]), dtype=np.float32)
        if encoded.ndim != 2 or encoded.shape[0] != 1:
            raise MatcherError("The embedding model returned an invalid query vector.")
        query_vector = _normalize_rows(encoded)[0]
        if query_vector.shape[0] != self._document_vectors.shape[1]:
            raise MatcherError("The query and document embedding dimensions do not match.")

        scores = self._document_vectors @ query_vector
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
