"""Tests for chatbot response handling and command-line behavior."""

from __future__ import annotations

from contextlib import redirect_stdout
from io import StringIO

import pytest

from faq_chatbot.chatbot import ChatbotEngine, main
from faq_chatbot.data_loader import FAQItem
from faq_chatbot.matcher import Match


class FakeMatcher:
    def __init__(self, matches: list[Match]) -> None:
        self.matches = matches
        self.last_query: str | None = None
        self.last_k: int | None = None

    def search(self, query: str, k: int = 5) -> list[Match]:
        self.last_query = query
        self.last_k = k
        return self.matches[:k]


def make_item(index: int, question: str, answer: str = "FAQ answer.") -> FAQItem:
    return FAQItem(
        index=index,
        question=question,
        answer=answer,
        source="Health Service",
        url="https://example.test/faq",
        type="FAQ",
    )


def make_engine(
    matches: list[Match], items: list[FAQItem] | None = None, **kwargs: object
) -> ChatbotEngine:
    faq_items = items or [
        make_item(10, "How can I get help?"),
        make_item(20, "Where can I get assistance?"),
        make_item(30, "How can I find support?"),
    ]
    return ChatbotEngine(FakeMatcher(matches), faq_items, **kwargs)


def test_empty_greeting_and_thanks_statuses():
    engine = make_engine([])

    assert engine.respond("  ").status == "empty"
    assert engine.respond("Good morning!").status == "greeting"
    assert engine.respond("Thanks a lot.").status == "thanks"


def test_no_match_has_no_alternatives():
    response = make_engine([Match(10, 0.59)]).respond("unrelated question")

    assert response.status == "no_match"
    assert response.alternatives == ()
    assert "FAQ" in response.message


def test_reject_threshold_is_inclusive_and_confident_threshold_is_inclusive():
    at_reject = make_engine([Match(10, 0.60)]).respond("question")
    at_confident = make_engine([Match(10, 0.70)]).respond("question")

    assert at_reject.status == "uncertain"
    assert at_confident.status == "answer"


def test_uncertain_alternatives_deduplicate_normalized_questions():
    items = [
        make_item(10, "How can I get help?"),
        make_item(20, "HOW can I get help!"),
        make_item(30, "Where can I get assistance?"),
        make_item(40, "Where can I get assistance."),
    ]
    engine = make_engine(
        [Match(10, 0.65), Match(20, 0.64), Match(30, 0.63), Match(40, 0.62)],
        items,
    )

    response = engine.respond("question")

    assert response.status == "uncertain"
    assert response.alternatives == (("Where can I get assistance?", 30),)
    assert response.message.startswith("I'm not completely sure, but this may help:")


def test_answer_is_truncated_at_a_word_boundary():
    answer = "one two three four five six"
    engine = make_engine(
        [Match(10, 0.8)],
        [make_item(10, "Question?", answer)],
        max_answer_chars=10,
    )

    response = engine.respond("question")

    assert response.truncated is True
    assert response.answer == "one two…"
    assert len(response.answer) <= 11


def test_reject_threshold_cannot_exceed_confident_threshold():
    with pytest.raises(ValueError):
        make_engine([], reject_threshold=0.8, confident_threshold=0.7)


def test_main_ask_uses_injected_engine_and_returns_zero():
    engine = make_engine([Match(10, 0.8)])
    output = StringIO()

    with redirect_stdout(output):
        result = main(["--ask", "How can I get help?"], engine=engine)

    assert result == 0
    assert "FAQ answer." in output.getvalue()
    assert "How can I get help?" in output.getvalue()