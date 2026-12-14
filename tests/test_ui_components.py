"""Pure HTML component and source-safety tests."""

from __future__ import annotations

from pathlib import Path

from faq_chatbot.chatbot import Response
from faq_chatbot.ui.components import (
    html_header,
    html_info_card,
    html_process_card,
    html_response_card,
    html_spec_card,
    html_spec_row,
    html_status_bar,
    html_user_card,
    status_badge,
)


ROOT = Path(__file__).resolve().parents[1]


def make_response(
    status: str = "answer",
    *,
    message: str = "A safe answer.",
    answer: str | None = "A safe answer.",
    url: str | None = "https://example.test/page",
) -> Response:
    return Response(
        status=status,
        message=message,
        matched_question="How does this work?",
        answer=answer,
        score=0.82,
        source="Example Source",
        url=url,
        truncated=False,
        alternatives=(),
    )


def test_html_builders_return_single_line_strings():
    rendered = (
        html_header("01", "CHAT", "FAQ", "Ask a question."),
        html_status_bar("answer", "Retrieved."),
        html_user_card("My question?", 3),
        html_response_card(make_response(), 3),
        html_info_card("Notice", "A short note."),
        html_spec_row("SOURCE", "Example"),
        html_spec_card("01", "DATA", (("TYPE", "FAQ"),)),
        html_process_card("01", "terminal", "CLEAN", "Clean text."),
    )

    assert all("\n" not in value for value in rendered)


def test_response_text_is_escaped_and_line_breaks_become_br():
    response = make_response(answer="<script>alert(1)</script>\nSecond line")

    rendered = html_response_card(response, 1)

    assert "<script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;<br>Second line" in rendered
    assert "\n" not in rendered


def test_only_http_and_https_urls_become_links():
    safe = html_spec_row("PAGE", "https://example.test/?a=1&b=2", url="https://example.test/?a=1&b=2")
    unsafe = html_spec_row("PAGE", "javascript:alert(1)", url="javascript:alert(1)")
    http = html_spec_row("PAGE", "http://example.test", url="http://example.test")

    assert 'href="https://example.test/?a=1&amp;b=2"' in safe
    assert 'target="_blank" rel="noopener noreferrer"' in safe
    assert "href=" not in unsafe
    assert 'href="http://example.test"' in http


def test_response_statuses_map_to_the_expected_pills():
    assert status_badge("answer")[:2] == ("ANSWER", "bp-pill-violet")
    assert status_badge("uncertain")[:2] == ("CHECK MATCH", "bp-pill-yellow")
    assert status_badge("no_match")[:2] == ("NO MATCH", "bp-pill-cream")
    assert status_badge("greeting")[:2] == ("READY", "bp-pill-cream")


def test_response_card_uses_the_out_index():
    rendered = html_response_card(make_response(), 3)

    assert "[OUT · 03]" in rendered


def test_ui_source_files_contain_no_emoji_characters():
    source_files = [
        *sorted((ROOT / "src" / "faq_chatbot" / "ui").glob("*.py")),
        ROOT / "app" / "streamlit_app.py",
        ROOT / ".streamlit" / "config.toml",
    ]
    forbidden_ranges = ((0x1F300, 0x1FAFF), (0x2600, 0x27BF), (0xFE0F, 0xFE0F))

    for source_file in source_files:
        text = source_file.read_text(encoding="utf-8")
        assert not any(
            start <= ord(character) <= end
            for character in text
            for start, end in forbidden_ranges
        ), source_file