"""Tests for English text preprocessing."""

from faq_chatbot.preprocessing import (
    expand_contractions,
    preprocess,
    preprocess_to_text,
)


def test_preprocess_removes_stop_words_and_lemmatizes():
    assert preprocess("How is COVID-19 spread in public places?") == [
        "covid-19",
        "spread",
        "public",
        "place",
    ]


def test_negation_stop_word_is_preserved():
    assert "not" in preprocess("Can I not travel?")


def test_negative_contraction_expands_without_stray_tokens():
    tokens = preprocess("I can't travel")
    assert "not" in tokens
    assert "ca" not in tokens
    assert "n't" not in tokens


def test_pos_tagging_lemmatizes_verbs():
    assert "spread" in preprocess(
        "How is the virus spreading?", fix_progressive=True
    )
    assert "spreading" in preprocess("How is the virus spreading?", use_pos=False)


def test_progressive_fix_is_disabled_by_default_for_noun_phrases():
    assert "tracing" in preprocess("What is contact tracing?")


def test_empty_and_punctuation_only_inputs():
    assert preprocess("") == []
    assert preprocess("?!...") == []


def test_preprocess_to_text():
    assert (
        preprocess_to_text("How is COVID-19 spread in public places?")
        == "covid-19 spread public place"
    )


def test_expand_contractions_handles_apostrophes_and_special_cases():
    assert expand_contractions("can't won't don't") == "can not will not do not"
    assert expand_contractions("don’t") == "do not"
