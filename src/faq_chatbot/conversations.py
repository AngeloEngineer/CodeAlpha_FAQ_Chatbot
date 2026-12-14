"""Session-scoped conversation storage without Streamlit dependencies."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from faq_chatbot import config


def title_from_question(text: str, max_chars: int = 38) -> str:
    """Create a compact, Markdown-safe conversation title from a question."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1.")
    cleaned = re.sub(r"[\[\]()*_`#<>]", "", text)
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return "Untitled"
    if len(cleaned) > max_chars:
        cleaned = f"{cleaned[:max_chars - 1].rstrip()}…"
    return cleaned


@dataclass
class Conversation:
    """A conversation and its most recent activity order."""

    id: int
    title: str
    history: list[dict[str, Any]] = field(default_factory=list)
    last_activity: int = 0


class ConversationStore:
    """Manage a bounded set of conversations for the current browser session."""

    def __init__(
        self,
        max_conversations: int = config.MAX_SAVED_CONVERSATIONS,
    ) -> None:
        if max_conversations < 1:
            raise ValueError("max_conversations must be at least 1.")
        self.max_conversations = max_conversations
        self._conversations: dict[int, Conversation] = {}
        self._next_id = 1
        self._activity_clock = 0
        self._active_id = self._create_conversation().id

    @property
    def conversations(self) -> list[Conversation]:
        """Return the stored conversations in creation order."""
        return list(self._conversations.values())

    @property
    def active(self) -> Conversation:
        """Return the currently active conversation."""
        return self._conversations[self._active_id]

    def _create_conversation(self) -> Conversation:
        conversation = Conversation(
            id=self._next_id,
            title="Untitled",
        )
        self._next_id += 1
        self._activity_clock += 1
        conversation.last_activity = self._activity_clock
        self._conversations[conversation.id] = conversation
        return conversation

    def _touch(self, conversation: Conversation) -> None:
        self._activity_clock += 1
        conversation.last_activity = self._activity_clock

    def _enforce_limit(self) -> None:
        while len(self._conversations) > self.max_conversations:
            oldest = min(
                (
                    conversation
                    for conversation in self._conversations.values()
                    if conversation.id != self._active_id
                ),
                key=lambda conversation: conversation.last_activity,
            )
            del self._conversations[oldest.id]

    def new_conversation(self) -> Conversation:
        """Reuse an empty active conversation or create a fresh one."""
        if not self.active.history:
            self.active.title = "Untitled"
            self._touch(self.active)
            return self.active

        conversation = self._create_conversation()
        self._active_id = conversation.id
        self._enforce_limit()
        return conversation

    def activate(self, conversation_id: int) -> Conversation:
        """Make an existing conversation active and update its recency."""
        try:
            conversation = self._conversations[conversation_id]
        except KeyError as exc:
            raise KeyError(f"Unknown conversation id: {conversation_id}") from exc
        self._active_id = conversation_id
        self._touch(conversation)
        return conversation

    def record_exchange(self, question: str, response: object) -> dict[str, Any]:
        """Append an exchange and set the title from only the first question."""
        conversation = self.active
        if not conversation.history:
            conversation.title = title_from_question(question)
        exchange: dict[str, Any] = {"question": question, "response": response}
        conversation.history.append(exchange)
        self._touch(conversation)
        return exchange

    def clear_active(self) -> None:
        """Clear the active history in place, preserving external references."""
        conversation = self.active
        conversation.history.clear()
        conversation.title = "Untitled"
        self._touch(conversation)

    def clear_all(self) -> None:
        """Remove all saved exchanges while keeping one empty active conversation."""
        active = self.active
        active.history.clear()
        active.title = "Untitled"
        self._conversations = {active.id: active}
        self._touch(active)

    def recent(self) -> list[Conversation]:
        """Return non-empty conversations from most to least recently active."""
        return sorted(
            (conversation for conversation in self._conversations.values() if conversation.history),
            key=lambda conversation: conversation.last_activity,
            reverse=True,
        )