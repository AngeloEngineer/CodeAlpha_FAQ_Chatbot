"""Text preprocessing helpers for the FAQ chatbot."""

from __future__ import annotations

import re
from functools import lru_cache

import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer


class PreprocessingError(RuntimeError):
    """Raised when a required NLTK resource is unavailable."""


KEEP_WORDS = frozenset({"no", "nor", "not"})
_RESOURCE_ERROR = "NLTK resource missing; run: python scripts/bootstrap_nltk.py"


@lru_cache(maxsize=1)
def _resources() -> tuple[frozenset[str], WordNetLemmatizer]:
    """Load and cache the English stop words and WordNet lemmatizer."""
    try:
        english_stopwords = frozenset(stopwords.words("english"))
        lemmatizer = WordNetLemmatizer()
        lemmatizer.lemmatize("resources", pos="n")
    except LookupError as exc:
        raise PreprocessingError(_RESOURCE_ERROR) from exc
    return english_stopwords, lemmatizer


def expand_contractions(text: str) -> str:
    """Expand common English negative contractions in lowercase text."""
    text = text.replace("’", "'")
    text = re.sub(r"\bcan't\b", "can not", text)
    text = re.sub(r"\bwon't\b", "will not", text)
    return re.sub(r"\b(\w+)n't\b", r"\1 not", text)


def tokenize(text: str) -> list[str]:
    """Lowercase, expand contractions, and tokenize English text with NLTK."""
    try:
        return nltk.word_tokenize(expand_contractions(text.lower()))
    except LookupError as exc:
        raise PreprocessingError(_RESOURCE_ERROR) from exc


def _wordnet_pos(tag: str) -> str:
    """Convert a Penn Treebank part-of-speech tag to a WordNet tag."""
    if tag.startswith("J"):
        return "a"
    if tag.startswith("V"):
        return "v"
    if tag.startswith("R"):
        return "r"
    return "n"


def _is_mis_tagged_progressive(
    index: int, tokens: list[str], tagged_tokens: list[tuple[str, str]]
) -> bool:
    """Recognize an -ing predicate that the tagger labeled as a noun."""
    if not tokens[index].endswith("ing") or not tagged_tokens[index][1].startswith("N"):
        return False

    auxiliaries = {"am", "is", "are", "was", "were", "be", "been", "being"}
    for auxiliary_index in range(max(0, index - 4), index):
        if tokens[auxiliary_index] not in auxiliaries:
            continue
        if any(
            tagged_tokens[subject_index][1].startswith(("NN", "PRP"))
            for subject_index in range(auxiliary_index + 1, index)
        ):
            return True
    return False


def preprocess(
    text: str, *, use_pos: bool = True, fix_progressive: bool = False
) -> list[str]:
    """Tokenize, remove punctuation and stop words, then lemmatize."""
    tokens = tokenize(text)
    stop_words, lemmatizer = _resources()
    tagged_tokens = None
    if use_pos:
        try:
            tagged_tokens = nltk.pos_tag(tokens)
        except LookupError as exc:
            raise PreprocessingError(_RESOURCE_ERROR) from exc

    processed = []
    for index, token in enumerate(tokens):
        if not any(character.isalnum() for character in token):
            continue
        if token in stop_words and token not in KEEP_WORDS:
            continue
        pos = _wordnet_pos(tagged_tokens[index][1]) if tagged_tokens else "n"
        if (
            tagged_tokens
            and tagged_tokens[index][1] == "VBG"
            and index > 0
            and tagged_tokens[index - 1][1].startswith(("J", "N"))
        ):
            pos = "n"
        if (
            use_pos
            and fix_progressive
            and tagged_tokens
            and _is_mis_tagged_progressive(index, tokens, tagged_tokens)
        ):
            pos = "v"
        try:
            processed.append(lemmatizer.lemmatize(token, pos=pos))
        except LookupError as exc:
            raise PreprocessingError(_RESOURCE_ERROR) from exc
    return processed


def preprocess_to_text(text: str, **kwargs: bool) -> str:
    """Return preprocessed tokens joined by single spaces."""
    return " ".join(preprocess(text, **kwargs))
