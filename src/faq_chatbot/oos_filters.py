"""Filters that decide which WebFAQ questions may serve as OUT-OF-SCOPE test questions.

An out-of-scope question must be a clean English question that our knowledge
base (COVID-19 FAQs, see docs/DATA_PROVENANCE.md) cannot answer. These filters
are deliberately conservative: wrongly discarding a candidate costs nothing,
wrongly keeping one would corrupt the evaluation.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

# Anything that touches the COUGH domain (COVID-19 and health) is excluded.
HEALTH_PATTERN = re.compile(
    r"\b(covid\w*|coronavirus\w*|sars\S*|pandemic\w*|epidemic\w*|outbreak\w*|quarantin\w*|"
    r"isolat\w*|lockdown\w*|social[- ]distanc\w*|masks?|face[- ]cover\w*|vaccin\w*|booster\w*|"
    r"ppe|virus\w*|infect\w*|symptom\w*|ventilator\w*|hospital\w*|contagio\w*|immun\w*)\b",
    re.IGNORECASE,
)

# Common English function words, used as a cheap "is this English?" check.
ENGLISH_FUNCTION_WORDS = frozenset({
    "the", "is", "are", "do", "does", "did", "can", "could", "how", "what", "why", "when",
    "where", "who", "which", "i", "my", "you", "your", "to", "of", "for", "with", "this",
    "that", "it", "be", "have", "will", "would", "should", "if", "or", "and",
})

# Domains of public institutions (government, public health, universities).
INSTITUTIONAL_ROOTS = (
    "gov", "gov.uk", "gov.scot", "gov.wales", "nhs.uk", "gc.ca", "canada.ca", "gov.au",
    "govt.nz", "gov.ie", "gov.ng", "gov.gh", "go.ke", "gov.za", "gov.in", "edu", "ac.uk", "mil",
)


def is_health_related(text: str) -> bool:
    return bool(HEALTH_PATTERN.search(text))


def is_clean_question(text: str, min_words: int = 4, max_words: int = 25) -> bool:
    """A usable test question: ends with '?', reasonable length, no URL, mostly English."""
    text = text.strip()
    if not text.endswith("?"):
        return False
    if not (min_words <= len(text.split()) <= max_words):
        return False
    lowered = text.lower()
    if "http" in lowered or "www." in lowered:
        return False
    if sum(1 for char in text if ord(char) > 127) / len(text) > 0.05:
        return False
    tokens = re.findall(r"[a-z']+", lowered)
    return sum(1 for token in tokens if token in ENGLISH_FUNCTION_WORDS) >= 2


def host_of(origin_or_url: str) -> str:
    """Lowercase host name of a URL, with or without scheme ('' if none)."""
    value = origin_or_url.strip()
    parsed = urlparse(value if "//" in value else "//" + value)
    return (parsed.hostname or "").lower()


def is_institutional_host(host: str) -> bool:
    return any(host == root or host.endswith("." + root) for root in INSTITUTIONAL_ROOTS)


def normalize_question(text: str) -> str:
    """Lowercase, no punctuation, single spaces: used to detect duplicate questions."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())
