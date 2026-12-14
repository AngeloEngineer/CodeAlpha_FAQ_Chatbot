"""WCAG contrast checks for every documented theme text/background pairing."""

from __future__ import annotations

from faq_chatbot.ui.theme import COLOR_PAIRS


def relative_luminance(color: str) -> float:
    """Calculate WCAG relative luminance from a six-digit hexadecimal color."""
    channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [
        channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(text_color: str, background_color: str) -> float:
    """Return the WCAG contrast ratio for a foreground/background pair."""
    text_luminance = relative_luminance(text_color)
    background_luminance = relative_luminance(background_color)
    lighter, darker = sorted((text_luminance, background_luminance), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def test_all_theme_text_pairs_meet_wcag_aa():
    failures = {
        role: contrast_ratio(text_color, background_color)
        for text_color, background_color, role in COLOR_PAIRS.values()
        if contrast_ratio(text_color, background_color) < 4.5
    }

    assert not failures, f"Text/background contrast below 4.5:1: {failures}"