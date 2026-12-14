"""User-facing FAQ chatbot responses and command-line interface."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Protocol, Sequence

from faq_chatbot import config
from faq_chatbot.data_loader import FAQItem, load_faq_items
from faq_chatbot.embedding_matcher import EmbeddingMatcher
from faq_chatbot.hybrid_matcher import FusionMatcher
from faq_chatbot.matcher import Match, TfidfMatcher
from faq_chatbot.oos_filters import normalize_question


class _SearchMatcher(Protocol):
    def search(self, query: str, k: int = 5) -> list[Match]: ...


@dataclass(frozen=True)
class Response:
    """A chatbot status, display message, and optional FAQ match details."""

    status: str
    message: str
    matched_question: str | None
    answer: str | None
    score: float | None
    source: str | None
    url: str | None
    truncated: bool
    alternatives: tuple[tuple[str, int], ...]


class ChatbotEngine:
    """Turn user messages into answers from a searchable FAQ collection."""

    def __init__(
        self,
        matcher: _SearchMatcher,
        items: Sequence[FAQItem],
        *,
        reject_threshold: float = config.REJECT_THRESHOLD,
        confident_threshold: float = config.CONFIDENT_THRESHOLD,
        n_alternatives: int = config.N_ALTERNATIVES,
        max_answer_chars: int = config.MAX_ANSWER_CHARS,
    ) -> None:
        if reject_threshold > confident_threshold:
            raise ValueError("reject_threshold must not exceed confident_threshold.")
        self._matcher = matcher
        self._items = {item.index: item for item in items}
        self._reject_threshold = reject_threshold
        self._confident_threshold = confident_threshold
        self._n_alternatives = n_alternatives
        self._max_answer_chars = max_answer_chars

    def respond(self, message: str) -> Response:
        """Return a conversational response for a message."""
        if not message or not message.strip():
            return self._simple_response(
                "empty", "Please ask a question about the FAQ."
            )

        normalized = normalize_question(message)
        if normalized in {
            "hi", "hello", "hey", "good morning", "good afternoon", "good evening"
        }:
            return self._simple_response("greeting", "Hello! What would you like to know?")
        if normalized in {"thanks", "thank you", "thanks a lot"}:
            return self._simple_response("thanks", "You're welcome!")

        matches = self._matcher.search(message, k=self._n_alternatives + 5)
        if not matches:
            return self._no_match_response()

        best = matches[0]
        item = self._items.get(best.item_index)
        if item is None or best.score < self._reject_threshold:
            return self._no_match_response()

        alternatives: list[tuple[str, int]] = []
        seen_questions = {normalize_question(item.question)}
        if best.score < self._confident_threshold:
            for match in matches[1:]:
                candidate = self._items.get(match.item_index)
                if candidate is None:
                    continue
                candidate_question = normalize_question(candidate.question)
                if candidate_question in seen_questions:
                    continue
                seen_questions.add(candidate_question)
                alternatives.append((candidate.question, candidate.index))
                if len(alternatives) >= self._n_alternatives:
                    break

        answer, truncated = self._truncate_answer(item.answer)
        status = "answer" if best.score >= self._confident_threshold else "uncertain"
        response_message = answer
        if status == "uncertain":
            response_message = f"I'm not completely sure, but this may help:\n{answer}"

        return Response(
            status=status,
            message=response_message,
            matched_question=item.question,
            answer=answer,
            score=best.score,
            source=item.source,
            url=item.url,
            truncated=truncated,
            alternatives=tuple(alternatives),
        )

    def _truncate_answer(self, answer: str) -> tuple[str, bool]:
        if len(answer) <= self._max_answer_chars:
            return answer, False

        excerpt = answer[: self._max_answer_chars]
        last_space = excerpt.rfind(" ")
        if last_space > 0:
            excerpt = excerpt[:last_space].rstrip()
        return f"{excerpt}…", True

    @staticmethod
    def _simple_response(status: str, message: str) -> Response:
        return Response(
            status=status,
            message=message,
            matched_question=None,
            answer=None,
            score=None,
            source=None,
            url=None,
            truncated=False,
            alternatives=(),
        )

    @staticmethod
    def _no_match_response() -> Response:
        return Response(
            status="no_match",
            message=(
                "I'm sorry, but that question doesn't appear to be covered by this FAQ. "
                "Please try rephrasing it."
            ),
            matched_question=None,
            answer=None,
            score=None,
            source=None,
            url=None,
            truncated=False,
            alternatives=(),
        )


def build_default_engine() -> ChatbotEngine:
    """Load the COUGH FAQ and build the configured hybrid search engine."""
    items = load_faq_items()
    tfidf = TfidfMatcher(items)
    embedding = EmbeddingMatcher(items)
    matcher = FusionMatcher(
        tfidf,
        embedding,
        weight_tfidf=config.FUSION_WEIGHT_TFIDF,
    )
    return ChatbotEngine(matcher, items)


def format_response(response: Response) -> str:
    """Format a response and its available match details for terminal output."""
    lines = [response.message]
    if response.matched_question is not None:
        lines.append(f"Question: {response.matched_question}")
    if response.score is not None:
        lines.append(f"Score: {response.score:.3f}")
    if response.source:
        lines.append(f"Source: {response.source}")
    if response.url:
        lines.append(f"URL: {response.url}")
    if response.alternatives:
        lines.append("Alternatives:")
        lines.extend(
            f"{number}. {question}"
            for number, (question, _item_index) in enumerate(response.alternatives, 1)
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None, engine: ChatbotEngine | None = None) -> int:
    """Run one-shot or interactive FAQ chat from the command line."""
    parser = argparse.ArgumentParser(description="Ask the COUGH FAQ chatbot.")
    parser.add_argument("--ask", help="ask one question and exit")
    args = parser.parse_args(argv)
    chatbot = engine if engine is not None else build_default_engine()

    if args.ask is not None:
        print(format_response(chatbot.respond(args.ask)))
        return 0

    while True:
        try:
            user_message = input("You: ")
        except EOFError:
            return 0
        if not user_message.strip() or user_message.strip().lower() == "quit":
            return 0
        print(f"Bot: {format_response(chatbot.respond(user_message))}")


if __name__ == "__main__":
    raise SystemExit(main())