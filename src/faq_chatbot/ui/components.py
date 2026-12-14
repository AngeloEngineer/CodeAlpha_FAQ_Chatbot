"""Single-line HTML builders and Streamlit renderers for chatbot UI elements."""

from __future__ import annotations

import html
from collections.abc import Sequence

import streamlit as st

from faq_chatbot.chatbot import Response
from faq_chatbot import config
from faq_chatbot.conversations import ConversationStore
from faq_chatbot.ui.theme import get_svg_icon


STATUS_BADGES = {
    "answer": ("ANSWER", "bp-pill-violet", "violet"),
    "uncertain": ("CHECK MATCH", "bp-pill-yellow", "yellow"),
    "no_match": ("NO MATCH", "bp-pill-cream", "cream"),
    "empty": ("READY", "bp-pill-cream", "cream"),
    "greeting": ("READY", "bp-pill-cream", "cream"),
    "thanks": ("READY", "bp-pill-cream", "cream"),
}


def _escape_inline(value: object) -> str:
    text = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return html.escape(text, quote=True)


def _escape_multiline(value: object) -> str:
    text = html.escape(str(value), quote=True)
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


def _safe_http_url(value: str | None) -> str | None:
    if value is None or not value.startswith(("http://", "https://")):
        return None
    if any(ord(character) < 32 for character in value):
        return None
    return value


def status_badge(status: str) -> tuple[str, str, str]:
    """Return the visible label, pill class, and dot color for a response status."""
    return STATUS_BADGES.get(status, STATUS_BADGES["empty"])


def html_header(index: str, eyebrow: str, title: str, subtitle: str) -> str:
    """Build a one-line architectural section header."""
    return (
        '<div style="margin-bottom: 1rem;"><div class="section-eyebrow">'
        f'<span class="module-index-badge">[{_escape_inline(index)}]</span>'
        f'<span class="module-eyebrow-text">{_escape_inline(eyebrow)}</span></div>'
        f'<div class="bp-heading" style="font-size: 2rem; font-weight: 800; line-height: 1.15;">{_escape_inline(title)}</div>'
        f'<div style="font-size: 0.92rem; color: #475569; margin-top: 0.3rem;">{_escape_inline(subtitle)}</div></div>'
    )


def html_status_bar(status: str, message: str) -> str:
    """Build the system status bar with a status-specific badge and indicator."""
    label, pill_class, dot_color = status_badge(status)
    return (
        '<div class="status-bar-container"><span class="module-index-badge">[SYS]</span>'
        f'<span class="bp-status-dot bp-status-dot-{dot_color}" aria-hidden="true"></span>'
        f'<span class="{pill_class}">{label}</span>'
        f'<span class="bp-status-message">{_escape_inline(message)}</span></div>'
    )


def html_user_card(question: str, index: int) -> str:
    """Build a one-line user-question card."""
    return (
        '<div class="bp-card"><div class="bp-card-header">'
        f'<span class="bp-index-text">[IN · {index:02d}]</span>'
        f'<span class="bp-pill-cream">QUESTION</span></div>'
        f'<div class="bp-card-title">{_escape_inline(question)}</div></div>'
    )


def html_spec_row(label: str, value: str, *, url: str | None = None) -> str:
    """Build one labeled metadata row, linking only to HTTP(S) URLs."""
    safe_url = _safe_http_url(url)
    if safe_url:
        rendered_value = (
            f'<a href="{_escape_inline(safe_url)}" target="_blank" '
            f'rel="noopener noreferrer">{_escape_inline(value)}</a>'
        )
    else:
        rendered_value = _escape_inline(value)
    return (
        '<div class="bp-spec-row">'
        f'<span class="bp-spec-label">{_escape_inline(label)}</span>'
        f'<span class="bp-spec-value">{rendered_value}</span></div>'
    )


def html_response_card(response: Response, index: int) -> str:
    """Build the response card for a matched or unmatched FAQ result."""
    label, pill_class, _dot_color = status_badge(response.status)
    card_class = "bp-card-active" if response.status in {"answer", "uncertain"} else "bp-card-cream"
    icon_name = "file_text" if response.status in {"answer", "uncertain"} else "shield"
    pieces = [
        f'<div class="{card_class}"><div class="bp-card-header">',
        f'<span class="bp-index-text">[OUT · {index:02d}]</span>',
        f'<span class="{pill_class}">{label}</span></div>',
        f'<span class="bp-icon-box" aria-hidden="true">{get_svg_icon(icon_name)}</span>',
    ]

    if response.status in {"answer", "uncertain"}:
        pieces.append(f'<div class="bp-card-title">{_escape_inline(response.matched_question or "FAQ answer")}</div>')
        pieces.append(f'<div class="bp-answer">{_escape_multiline(response.answer or "")}</div>')
        pieces.append('<div class="bp-spec-list">')
        pieces.append(html_spec_row("SOURCE", response.source or "Not specified"))
        if response.url:
            pieces.append(html_spec_row("PAGE", response.url, url=response.url))
        else:
            pieces.append(html_spec_row("PAGE", "Not provided"))
        score = f"{response.score:.2f}" if response.score is not None else "Unavailable"
        pieces.append(html_spec_row("MATCH SCORE", score))
        pieces.append('</div>')
        if response.truncated:
            pieces.append('<span class="bp-pill-cream">SHORTENED</span>')
        if response.status == "uncertain":
            lead = response.message.splitlines()[0] if response.message else "Please review this possible match."
            pieces.append(
                '<div class="bp-card-cream"><div>'
                f'{_escape_inline(lead)}</div><strong>Did you mean:</strong></div>'
            )
    else:
        pieces.append(f'<div class="bp-answer">{_escape_multiline(response.message)}</div>')

    pieces.append('</div>')
    return "".join(pieces)


def html_info_card(title: str, message: str, *, cream: bool = True) -> str:
    """Build a one-line informational card."""
    card_class = "bp-card-cream" if cream else "bp-card"
    return (
        f'<div class="{card_class}"><div class="bp-card-title">{_escape_inline(title)}</div>'
        f'<div class="bp-answer">{_escape_multiline(message)}</div></div>'
    )


def html_spec_card(
    index: str,
    title: str,
    rows: Sequence[tuple[str, str]],
) -> str:
    """Build a technical data card from labeled specification rows."""
    content = [
        '<div class="bp-card"><div class="bp-card-header">',
        f'<span class="bp-index-text">[{_escape_inline(index)}]</span>',
        f'<span class="bp-card-title">{_escape_inline(title)}</span></div>',
    ]
    content.extend(html_spec_row(label, value) for label, value in rows)
    content.append('</div>')
    return "".join(content)


def html_process_card(index: str, icon: str, title: str, description: str) -> str:
    """Build a numbered how-it-works card."""
    return (
        '<div class="bp-card"><div class="bp-card-header">'
        f'<span class="bp-index-text">[{_escape_inline(index)}]</span>'
        f'<span class="bp-card-title">{_escape_inline(title)}</span></div>'
        f'<span class="bp-icon-box" aria-hidden="true">{get_svg_icon(icon)}</span>'
        f'<div class="bp-answer">{_escape_multiline(description)}</div></div>'
    )


def _render(html_content: str) -> None:
    st.markdown(html_content, unsafe_allow_html=True)


def render_header(index: str, eyebrow: str, title: str, subtitle: str) -> None:
    _render(html_header(index, eyebrow, title, subtitle))


def render_status_bar(status: str, message: str) -> None:
    _render(html_status_bar(status, message))


def render_user_card(question: str, index: int) -> None:
    _render(html_user_card(question, index))


def render_response_card(response: Response, index: int) -> None:
    _render(html_response_card(response, index))


def render_info_card(title: str, message: str, *, cream: bool = True) -> None:
    _render(html_info_card(title, message, cream=cream))


def render_spec_card(index: str, title: str, rows: Sequence[tuple[str, str]]) -> None:
    _render(html_spec_card(index, title, rows))


def render_process_card(index: str, icon: str, title: str, description: str) -> None:
    _render(html_process_card(index, icon, title, description))


def render_sidebar(store: ConversationStore) -> None:
    """Render recent session conversations and their navigation actions."""
    render_header(
        "HIST",
        "SESSION HISTORY",
        "CONVERSATIONS",
        f"Recent conversations (up to {config.MAX_SAVED_CONVERSATIONS})",
    )
    st.button(
        "NEW CHAT",
        key="new_chat",
        type="primary",
        on_click=store.new_conversation,
        width="stretch",
    )

    conversations = store.recent()
    if not conversations:
        render_info_card("CONVERSATIONS", "No conversations yet. Ask a question to start.")
    else:
        for rank, conversation in enumerate(conversations, 1):
            is_active = conversation.id == store.active.id
            key = (
                f"conversation_active_{conversation.id}"
                if is_active
                else f"conversation_{conversation.id}"
            )
            st.button(
                f"[{rank:02d}] {conversation.title}",
                key=key,
                help=conversation.title,
                type="primary" if is_active else "secondary",
                on_click=store.activate,
                args=(conversation.id,),
                width="stretch",
            )

    st.button(
        "CLEAR ALL HISTORY",
        key="clear_all_history",
        type="secondary",
        on_click=store.clear_all,
        width="stretch",
    )
    st.caption("Kept for this session only. Reloading the page clears it.")