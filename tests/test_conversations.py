"""Tests for pure conversation title and store behavior."""

from __future__ import annotations

from faq_chatbot.conversations import ConversationStore, title_from_question


def test_title_from_question_removes_markup_and_collapses_whitespace():
    assert title_from_question("  [How] *does* <this> _work_?  ") == "How does this work?"


def test_title_from_question_truncates_with_ellipsis():
    title = title_from_question("A question that is much longer than the title limit", 18)

    assert title == "A question that i…"
    assert len(title) == 18


def test_title_from_question_uses_untitled_when_empty_after_cleaning():
    assert title_from_question("[]()*_`#<>") == "Untitled"
    assert title_from_question("   ") == "Untitled"


def test_new_conversation_reuses_an_empty_active_conversation():
    store = ConversationStore()

    original = store.active
    created = store.new_conversation()

    assert created is original
    assert len(store.conversations) == 1


def test_store_limit_removes_oldest_and_keeps_active():
    store = ConversationStore(max_conversations=5)
    first_id = store.active.id

    for number in range(5):
        store.record_exchange(f"Question {number}", f"Response {number}")
        store.new_conversation()

    ids = {conversation.id for conversation in store.conversations}
    assert len(ids) == 5
    assert first_id not in ids
    assert store.active.id in ids


def test_activate_restores_the_selected_history():
    store = ConversationStore()
    first = store.active
    store.record_exchange("First question", "First response")
    second = store.new_conversation()
    store.record_exchange("Second question", "Second response")

    activated = store.activate(first.id)

    assert activated is first
    assert store.active.history[0]["question"] == "First question"
    assert second.history[0]["question"] == "Second question"


def test_title_is_set_from_the_first_exchange_only():
    store = ConversationStore()
    store.record_exchange("First question", "First response")
    title = store.active.title
    store.record_exchange("A different later question", "Another response")

    assert store.active.title == title


def test_clear_active_preserves_history_list_identity():
    store = ConversationStore()
    store.record_exchange("Question", "Response")
    history = store.active.history

    store.clear_active()

    assert store.active.history is history
    assert history == []


def test_clear_all_keeps_only_an_empty_active_conversation():
    store = ConversationStore()
    store.record_exchange("Question", "Response")
    store.new_conversation()

    store.clear_all()

    assert store.conversations == [store.active]
    assert store.active.history == []
    assert store.recent() == []


def test_recent_sorts_nonempty_conversations_by_latest_activity():
    store = ConversationStore()
    first = store.active
    store.record_exchange("First", "Response")
    second = store.new_conversation()
    store.record_exchange("Second", "Response")
    store.activate(first.id)

    assert [conversation.id for conversation in store.recent()] == [first.id, second.id]
    assert all(conversation.history for conversation in store.recent())