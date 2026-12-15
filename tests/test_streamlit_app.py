"""Streamlit AppTest coverage for conversation actions."""

from __future__ import annotations

from pathlib import Path

import pytest
import nltk
import streamlit as st
from streamlit.testing.v1 import AppTest

from faq_chatbot import chatbot
from faq_chatbot.chatbot import Response


ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "app" / "streamlit_app.py"


class FakeEngine:
    def respond(self, message: str) -> Response:
        if message.lower() == "hello":
            return self._response("greeting", "Hello from the test engine.")
        if message.lower() == "uncertain":
            return Response(
                status="uncertain",
                message="I'm not completely sure, but this may help:\nA possible answer.",
                matched_question="Possible FAQ question?",
                answer="A possible answer.",
                score=0.65,
                source="Test Clinic",
                url="https://example.test/possible",
                truncated=False,
                alternatives=(("Alternative question one?", 2), ("Alternative question two?", 3)),
            )
        if message.lower() == "unmatched":
            return self._response("no_match", "No matching FAQ was found.")
        return Response(
            status="answer",
            message="A test answer.",
            matched_question="How does this work?",
            answer="A test answer.",
            score=0.91,
            source="Test Clinic",
            url="https://example.test/answer",
            truncated=False,
            alternatives=(),
        )

    @staticmethod
    def _response(status: str, message: str) -> Response:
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


@pytest.fixture(autouse=True)
def clear_resource_cache():
    st.cache_resource.clear()
    yield
    st.cache_resource.clear()


def run_app(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    monkeypatch.setattr(chatbot, "build_default_engine", FakeEngine)
    return AppTest.from_file(str(APP_PATH)).run()


def submit_question(app: AppTest, question: str) -> AppTest:
    app.text_input(key="question_input").set_value(question)
    return app.button(key="send_button").click().run()


def test_app_starts_without_exception(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)

    assert not app.exception
    assert "Ask the FAQ" in " ".join(element.value for element in app.markdown)


def test_missing_nltk_resources_download_to_searchable_directory(monkeypatch: pytest.MonkeyPatch):
    find_calls: dict[str, int] = {}
    downloads: list[tuple[str, str]] = []

    def find_resource(resource_path: str) -> str:
        find_calls[resource_path] = find_calls.get(resource_path, 0) + 1
        if find_calls[resource_path] == 1:
            raise LookupError(resource_path)
        return resource_path

    def download_resource(package: str, *, download_dir: str, quiet: bool) -> bool:
        downloads.append((package, download_dir))
        return True

    monkeypatch.setattr(nltk.data, "find", find_resource)
    monkeypatch.setattr(nltk, "download", download_resource)

    app = run_app(monkeypatch)

    expected_directory = str(Path.home() / "nltk_data")
    assert not app.exception
    assert len(downloads) == 4
    assert all(directory == expected_directory for _, directory in downloads)
    assert expected_directory in nltk.data.path


def test_submitted_question_shows_answer_and_source(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    app.text_input(key="question_input").set_value("How does this work?")
    app.button(key="send_button").click().run()

    rendered = " ".join(element.value for element in app.markdown)
    assert not app.exception
    assert "A test answer." in rendered
    assert "Test Clinic" in rendered


def test_empty_submission_does_not_add_to_history(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    app.text_input(key="question_input").set_value("   ")
    app.button(key="send_button").click().run()

    assert app.session_state["history"] == []


def test_uncertain_response_renders_alternative_buttons(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    app.text_input(key="question_input").set_value("uncertain")
    app.button(key="send_button").click().run()

    button_keys = {button.key for button in app.button}
    assert "alternative_1_0" in button_keys
    assert "alternative_1_1" in button_keys


def test_greeting_and_no_match_responses_are_rendered(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    app.text_input(key="question_input").set_value("hello")
    app.button(key="send_button").click().run()
    assert "Hello from the test engine." in " ".join(element.value for element in app.markdown)

    app.text_input(key="question_input").set_value("unmatched")
    app.button(key="send_button").click().run()
    assert "No matching FAQ was found." in " ".join(element.value for element in app.markdown)


def test_clear_conversation_removes_previous_exchange(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    app.text_input(key="question_input").set_value("How does this work?")
    app.button(key="send_button").click().run()
    assert "A test answer." in " ".join(element.value for element in app.markdown)

    app.button(key="clear_conversation").click().run()

    rendered = " ".join(element.value for element in app.markdown)
    assert "A test answer." not in rendered
    assert "Ask a question to start" in rendered


def test_sidebar_lists_conversation_and_new_chat_keeps_previous(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    submit_question(app, "First conversation question")
    app.button(key="new_chat").click().run()

    button_keys = {button.key for button in app.button}
    button_labels = {button.label for button in app.button}
    assert "conversation_1" in button_keys
    assert any(label.startswith("[01] First conversation question") for label in button_labels)
    assert app.session_state["history"] == []


def test_sidebar_activation_restores_the_selected_history(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    submit_question(app, "First conversation question")
    app.button(key="new_chat").click().run()
    submit_question(app, "Second conversation question")

    app.button(key="conversation_1").click().run()

    assert len(app.session_state["history"]) == 1
    assert app.session_state["history"][0]["question"] == "First conversation question"
    assert "A test answer." in " ".join(element.value for element in app.markdown)


def test_sidebar_keeps_only_the_five_most_recent_conversations(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)

    for number in range(6):
        submit_question(app, f"Conversation question {number}")
        if number < 5:
            app.button(key="new_chat").click().run()

    store = app.session_state["conversation_store"]
    listed_titles = [button.label for button in app.button if button.key.startswith("conversation")]
    assert len(store.conversations) == 5
    assert not any("Conversation question 0" in title for title in listed_titles)
    assert any("Conversation question 5" in title for title in listed_titles)


def test_clear_all_history_removes_sidebar_conversations(monkeypatch: pytest.MonkeyPatch):
    app = run_app(monkeypatch)
    submit_question(app, "A conversation to clear")
    app.button(key="clear_all_history").click().run()

    conversation_buttons = [
        button for button in app.button if button.key.startswith("conversation")
    ]
    assert conversation_buttons == []
    assert app.session_state["conversation_store"].recent() == []