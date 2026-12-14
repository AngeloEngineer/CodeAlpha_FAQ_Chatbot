"""Tests for sentence embedding FAQ matching with an injected model."""

import builtins
import importlib

import numpy as np
import pytest

from faq_chatbot import embedding_matcher
from faq_chatbot.data_loader import FAQItem
from faq_chatbot.matcher import MatcherError


class FakeModel:
    def __init__(self):
        self.calls = []
        self.vectors = {
            "account password": [1.0, 0.0],
            "tomato garden": [0.0, 1.0],
            "bank account": [0.8, 0.6],
            "equal query": [1.0, 0.0],
            "changed text": [0.0, 1.0],
        }

    def encode(self, texts):
        self.calls.append(list(texts))
        return np.array([self.vectors[text] for text in texts], dtype=np.float32)


@pytest.fixture
def items():
    return [
        FAQItem(10, "account password", "", "", "", ""),
        FAQItem(20, "tomato garden", "", "", "", ""),
    ]


def test_exact_embedding_ranks_first_with_unit_similarity(items, tmp_path):
    matcher = embedding_matcher.EmbeddingMatcher(
        items, model=FakeModel(), cache_dir=tmp_path
    )

    results = matcher.search("account password", k=1)

    assert results[0].item_index == 10
    assert results[0].score == pytest.approx(1.0)


def test_empty_query_returns_no_matches(items, tmp_path):
    matcher = embedding_matcher.EmbeddingMatcher(
        items, model=FakeModel(), cache_dir=tmp_path
    )

    assert matcher.search("") == []
    assert matcher.search("   ") == []


def test_k_larger_than_item_count_returns_all_items(items, tmp_path):
    matcher = embedding_matcher.EmbeddingMatcher(
        items, model=FakeModel(), cache_dir=tmp_path
    )

    assert len(matcher.search("account password", k=20)) == len(items)


def test_empty_items_raise_matcher_error(tmp_path):
    with pytest.raises(MatcherError):
        embedding_matcher.EmbeddingMatcher([], model=FakeModel(), cache_dir=tmp_path)


def test_equal_scores_keep_original_item_order(tmp_path):
    tied_items = [
        FAQItem(20, "account password", "", "", "", ""),
        FAQItem(10, "account password", "", "", "", ""),
    ]
    matcher = embedding_matcher.EmbeddingMatcher(
        tied_items, model=FakeModel(), cache_dir=tmp_path
    )

    results = matcher.search("equal query", k=2)

    assert [result.item_index for result in results] == [20, 10]
    assert results[0].score == pytest.approx(results[1].score)


def test_cache_reuses_vectors_and_changes_when_text_changes(items, tmp_path):
    model = FakeModel()
    embedding_matcher.EmbeddingMatcher(items, model=model, cache_dir=tmp_path)
    cache_files = list(tmp_path.glob("*.npy"))

    assert len(cache_files) == 1
    assert model.calls == [["account password", "tomato garden"]]

    embedding_matcher.EmbeddingMatcher(items, model=model, cache_dir=tmp_path)
    assert model.calls == [["account password", "tomato garden"]]

    changed_items = [
        FAQItem(10, "changed text", "", "", "", ""),
        items[1],
    ]
    embedding_matcher.EmbeddingMatcher(
        changed_items, model=model, cache_dir=tmp_path
    )
    assert len(list(tmp_path.glob("*.npy"))) == 2
    assert model.calls[-1] == ["changed text", "tomato garden"]


def test_injected_model_does_not_import_sentence_transformers(items, tmp_path, monkeypatch):
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "sentence_transformers" or name.startswith("sentence_transformers."):
            raise AssertionError("sentence_transformers should not be imported")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    module = importlib.reload(embedding_matcher)
    matcher = module.EmbeddingMatcher(
        items, model=FakeModel(), cache_dir=tmp_path
    )

    assert matcher.n_items == 2


def test_default_model_encodes_documents_in_progress_batches(items, tmp_path, monkeypatch):
    class BatchModel:
        def __init__(self):
            self.kwargs = None

        def encode(self, texts, **kwargs):
            self.kwargs = kwargs
            return np.array([[1.0, 0.0] for _ in texts], dtype=np.float32)

    model = BatchModel()
    monkeypatch.setattr(
        embedding_matcher,
        "_load_sentence_transformer",
        lambda model_name: model,
    )

    embedding_matcher.EmbeddingMatcher(items, cache_dir=tmp_path)

    assert model.kwargs == {"batch_size": 64, "show_progress_bar": True}
