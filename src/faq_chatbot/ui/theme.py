"""Theme tokens, SVG icons, and CSS for the FAQ chatbot interface."""

from __future__ import annotations

import streamlit as st


SVG_ICONS = {
    "terminal": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>'
    ),
    "layers": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/>'
        '<polyline points="2 12 12 17 22 12"/></svg>'
    ),
    "activity": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'
    ),
    "shield": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    ),
    "file_text": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/>'
        '<line x1="16" y1="17" x2="8" y2="17"/></svg>'
    ),
}

COLOR_PAIRS = {
    "body_on_canvas": ("#111827", "#E6DDED", "body text on canvas"),
    "body_on_surface": ("#111827", "#FFFFFF", "body text on cards and fields"),
    "body_on_cream": ("#111827", "#EBE8B9", "body text on cream cards"),
    "eyebrow_on_canvas": ("#111827", "#E6DDED", "section eyebrow on canvas"),
    "violet_text_on_surface": ("#9000FF", "#FFFFFF", "accent text and links on white"),
    "violet_text_on_cream": ("#9000FF", "#EBE8B9", "accent labels on cream"),
    "violet_icon_on_icon_surface": ("#9000FF", "#F8F5FC", "icon on icon-box surface"),
    "white_text_on_violet": ("#FFFFFF", "#9000FF", "selected tab and violet badge"),
    "black_text_on_yellow": ("#111827", "#FFD900", "primary button and yellow badge"),
    "muted_text_on_canvas": ("#475569", "#E6DDED", "subtitle text on canvas"),
    "muted_text_on_surface": ("#475569", "#FFFFFF", "status text and placeholders on white"),
    "muted_text_on_disabled": ("#475569", "#EDE9F2", "disabled control text"),
    "inactive_tab_text": ("#111827", "#FFFFFF", "inactive tab text"),
}


def get_svg_icon(name: str) -> str:
    """Return a configured line-art icon, falling back to the terminal icon."""
    return SVG_ICONS.get(name, SVG_ICONS["terminal"])


def inject_theme_css() -> None:
    """Inject the neo-brutalist visual system and responsive layout rules."""
    css = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap');

    :root {
        --bg-canvas: #E6DDED;
        --bg-surface: #FFFFFF;
        --bg-cream: #EBE8B9;
        --accent-violet: #9000FF;
        --accent-yellow: #FFD900;
        --ink-black: #111827;
        --slate-muted: #475569;
    }

    .stApp {
        background-color: var(--bg-canvas) !important;
        color: var(--ink-black) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
        max-width: 100%;
        overflow-x: hidden;
    }

    h1, h2, h3, .bp-heading {
        font-family: 'Inter', sans-serif !important;
        font-weight: 800 !important;
        color: var(--ink-black) !important;
        letter-spacing: -0.02em !important;
    }

    .section-eyebrow { display: flex; align-items: center; gap: 0.65rem; margin-bottom: 0.35rem; }
    .module-index-badge {
        background-color: var(--accent-violet); color: #FFFFFF;
        font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; font-weight: 700;
        padding: 3px 8px; border: 1.5px solid var(--ink-black); display: inline-block;
    }
    .module-eyebrow-text {
        font-family: 'JetBrains Mono', monospace; font-size: 0.78rem; font-weight: 700;
        color: var(--ink-black); text-transform: uppercase; letter-spacing: 0.06em;
    }

    .bp-card, .bp-card-active, .bp-card-cream {
        padding: 1.15rem 1.25rem; margin: 0.85rem 0; color: var(--ink-black);
        overflow-wrap: anywhere; min-width: 0;
    }
    .bp-card { background-color: var(--bg-surface); border: 2px solid var(--ink-black); box-shadow: 4px 4px 0px var(--ink-black); }
    .bp-card-active { background-color: var(--bg-surface); border: 2.5px solid var(--accent-violet); box-shadow: 4px 4px 0px var(--accent-violet); }
    .bp-card-cream { background-color: var(--bg-cream); border: 2px solid var(--ink-black); box-shadow: 4px 4px 0px var(--ink-black); padding: 1rem 1.2rem; }
    .bp-card a, .bp-card-active a, .bp-card-cream a { color: var(--accent-violet); text-decoration: underline; overflow-wrap: anywhere; }
    .bp-card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; gap: 0.5rem; flex-wrap: wrap; }
    .bp-index-text { font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; font-weight: 700; color: var(--accent-violet); }

    .bp-pill-violet, .bp-pill-yellow, .bp-pill-cream {
        font-family: 'JetBrains Mono', monospace; font-size: 0.68rem; font-weight: 700;
        padding: 2px 8px; border: 1.5px solid var(--ink-black); text-transform: uppercase;
    }
    .bp-pill-violet { background-color: var(--accent-violet); color: #FFFFFF; }
    .bp-pill-yellow { background-color: var(--accent-yellow); color: var(--ink-black); }
    .bp-pill-cream { background-color: var(--bg-cream); color: var(--ink-black); }
    .bp-status-dot { width: 10px; height: 10px; flex: 0 0 10px; border: 1.5px solid var(--ink-black); }
    .bp-status-dot-violet { background: var(--accent-violet); }
    .bp-status-dot-yellow { background: var(--accent-yellow); }
    .bp-status-dot-cream { background: var(--bg-cream); }

    .bp-icon-box {
        display: inline-flex; align-items: center; justify-content: center; width: 34px; height: 34px;
        border: 1.5px solid var(--accent-violet); color: var(--accent-violet);
        background-color: #F8F5FC; margin-bottom: 0.55rem;
    }
    .bp-card-title { font-weight: 700; color: var(--ink-black); overflow-wrap: anywhere; }
    .bp-answer { color: var(--ink-black); line-height: 1.55; overflow-wrap: anywhere; }
    .bp-spec-row { border-top: 1px dashed #CBD5E1; padding: 0.55rem 0; display: flex; flex-direction: column; gap: 0.15rem; }
    .bp-spec-label { font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; font-weight: 700; color: var(--accent-violet); text-transform: uppercase; }
    .bp-spec-value { font-size: 0.95rem; color: var(--ink-black); overflow-wrap: anywhere; min-width: 0; }

    .status-bar-container {
        display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap;
        background-color: var(--bg-surface); border: 2px solid var(--ink-black);
        box-shadow: 4px 4px 0px var(--ink-black); padding: 0.75rem 1rem; margin-bottom: 1.1rem;
        min-width: 0; overflow-wrap: anywhere;
    }
    .bp-status-message { font-size: 0.9rem; color: var(--slate-muted); flex: 1 1 12rem; overflow-wrap: anywhere; }

    .stForm { border: 0 !important; padding: 0 !important; }
    .stTextInput input, .stTextArea textarea, .stSelectbox [data-baseweb="select"], .stNumberInput input {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
            border: 2px solid var(--ink-black) !important;
            border-radius: 0 !important;
            font-family: 'Inter', sans-serif !important;
        }
    .stTextInput input::placeholder, .stTextArea textarea::placeholder {
            color: var(--slate-muted) !important;
            opacity: 1 !important;
        }
    .stTextInput input:focus, .stTextArea textarea:focus, .stNumberInput input:focus,
    .stSelectbox [data-baseweb="select"]:focus-within {
            border-color: var(--accent-violet) !important;
            box-shadow: 3px 3px 0 var(--accent-violet) !important;
            outline: none !important;
        }
    .stTextInput label, .stTextArea label, .stSelectbox label, .stNumberInput label,
    .stCheckbox label, .stRadio label {
            color: var(--ink-black) !important;
        }
    .stCaption, [data-testid="stCaptionContainer"], [data-testid="stMetricLabel"] {
            color: var(--slate-muted) !important;
        }
    [data-testid="stMetricValue"] { color: var(--ink-black) !important; }

    .stButton > button, .stFormSubmitButton > button,
    button[kind="primary"], button[kind="secondary"],
    button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-secondary"],
    button[data-testid="stBaseButton-primaryFormSubmit"], button[data-testid="stBaseButton-secondaryFormSubmit"] {
            min-height: 42px;
            min-width: 0;
            width: 100%;
            white-space: normal !important;
            overflow-wrap: anywhere;
            border-radius: 0 !important;
            border: 2px solid var(--ink-black) !important;
            box-shadow: 3px 3px 0 var(--ink-black) !important;
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 0.82rem !important;
            font-weight: 700 !important;
            cursor: pointer;
        }
    .stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"],
    button[kind="primary"], button[data-testid="stBaseButton-primary"],
    button[data-testid="stBaseButton-primaryFormSubmit"] {
            background-color: var(--accent-yellow) !important;
            color: var(--ink-black) !important;
        }
    .stButton > button[kind="secondary"], .stFormSubmitButton > button[kind="secondary"],
    button[kind="secondary"], button[data-testid="stBaseButton-secondary"],
    button[data-testid="stBaseButton-secondaryFormSubmit"] {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
        }
    .stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover,
    button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover,
    button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
            background-color: var(--accent-yellow) !important;
            color: var(--ink-black) !important;
        }
    .stButton > button[kind="secondary"]:hover, .stFormSubmitButton > button[kind="secondary"]:hover,
    button[kind="secondary"]:hover, button[data-testid="stBaseButton-secondary"]:hover,
    button[data-testid="stBaseButton-secondaryFormSubmit"]:hover {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
        }
    .stButton > button[kind="primary"]:focus-visible, .stFormSubmitButton > button[kind="primary"]:focus-visible,
    .stButton > button[kind="secondary"]:focus-visible, .stFormSubmitButton > button[kind="secondary"]:focus-visible,
    button[data-testid^="stBaseButton-"]:focus-visible {
            outline: 3px solid var(--accent-violet) !important;
            outline-offset: 2px !important;
        }
    .stButton > button[kind="primary"]:focus-visible, .stFormSubmitButton > button[kind="primary"]:focus-visible,
    button[data-testid="stBaseButton-primary"]:focus-visible,
    button[data-testid="stBaseButton-primaryFormSubmit"]:focus-visible {
            background-color: var(--accent-yellow) !important;
            color: var(--ink-black) !important;
        }
    .stButton > button[kind="secondary"]:focus-visible, .stFormSubmitButton > button[kind="secondary"]:focus-visible,
    button[data-testid="stBaseButton-secondary"]:focus-visible,
    button[data-testid="stBaseButton-secondaryFormSubmit"]:focus-visible {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
        }
    .stButton > button[kind="primary"]:active, .stFormSubmitButton > button[kind="primary"]:active,
    button[kind="primary"]:active, button[data-testid="stBaseButton-primary"]:active,
    button[data-testid="stBaseButton-primaryFormSubmit"]:active {
            background-color: var(--accent-yellow) !important;
            color: var(--ink-black) !important;
            box-shadow: 1px 1px 0 var(--ink-black) !important;
        }
    .stButton > button[kind="secondary"]:active, .stFormSubmitButton > button[kind="secondary"]:active,
    button[kind="secondary"]:active, button[data-testid="stBaseButton-secondary"]:active,
    button[data-testid="stBaseButton-secondaryFormSubmit"]:active {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
            box-shadow: 1px 1px 0 var(--ink-black) !important;
        }
    .stButton > button[kind="primary"]:disabled, .stFormSubmitButton > button[kind="primary"]:disabled,
    .stButton > button[kind="secondary"]:disabled, .stFormSubmitButton > button[kind="secondary"]:disabled,
    button[data-testid^="stBaseButton-"]:disabled {
            background-color: #EDE9F2 !important;
            color: var(--slate-muted) !important;
            border-color: var(--ink-black) !important;
            box-shadow: 3px 3px 0 var(--ink-black) !important;
            cursor: not-allowed !important;
            transform: none !important;
        }

    .stTabs button[data-baseweb="tab"] {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
            border: 2px solid var(--ink-black) !important;
            border-radius: 0 !important;
            box-shadow: 2px 2px 0 var(--ink-black) !important;
            padding: 0.4rem 0.9rem;
            font-family: 'JetBrains Mono', monospace !important;
            font-weight: 700 !important;
            font-size: 0.8rem !important;
        }
    .stTabs button[data-baseweb="tab"][aria-selected="true"] {
            background-color: var(--accent-violet) !important;
            color: #FFFFFF !important;
        }
    .stTabs button[data-baseweb="tab"]:hover,
    .stTabs button[data-baseweb="tab"][aria-selected="false"] {
            background-color: #FFFFFF !important;
            color: var(--ink-black) !important;
        }
    .stTabs button[data-baseweb="tab"][aria-selected="true"]:hover {
            background-color: var(--accent-violet) !important;
            color: #FFFFFF !important;
        }
    .stTabs button[data-baseweb="tab"]:focus-visible {
            outline: 3px solid var(--accent-violet) !important;
            outline-offset: 2px !important;
        }
    .stTabs [data-baseweb="tab-list"] {
            gap: 0.5rem;
            border-bottom: 2px solid var(--ink-black);
            padding-bottom: 0.4rem;
            flex-wrap: wrap;
        }

    [data-testid="stSidebar"] {
        background-color: var(--bg-canvas) !important;
        border-right: 2px solid var(--ink-black) !important;
        box-shadow: 4px 0 0 var(--ink-black) !important;
        max-width: 100vw;
        overflow-x: hidden;
    }
    [data-testid="stSidebar"] [class*="st-key-conversation_"] button {
        width: 100% !important;
        min-height: 44px;
        padding: 0.55rem 0.65rem !important;
        text-align: left !important;
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        background-color: #FFFFFF !important;
        color: var(--ink-black) !important;
        border: 2px solid var(--ink-black) !important;
    }
    [data-testid="stSidebar"] [class*="st-key-conversation_"] button:hover {
        background-color: var(--accent-yellow) !important;
        color: var(--ink-black) !important;
    }
    [data-testid="stSidebar"] [class*="st-key-conversation_active_"] button,
    [data-testid="stSidebar"] [class*="st-key-conversation_active_"] button:hover {
        background-color: var(--accent-violet) !important;
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] [class*="st-key-conversation_"] button:focus-visible {
        outline: 3px solid var(--accent-violet) !important;
        outline-offset: 2px !important;
    }
    [data-testid="stSidebar"] [class*="st-key-conversation_"] button p {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    @media (max-width: 600px) {
        .stApp, .block-container { max-width: 100% !important; overflow-x: hidden; }
        .block-container { width: 100% !important; padding-left: 0.75rem !important; padding-right: 0.75rem !important; padding-top: 1rem !important; }
        .stTabs button[data-baseweb="tab"] { padding-left: 0.35rem; padding-right: 0.35rem; font-size: 0.68rem !important; }
        [data-testid="stSidebar"] { max-width: 100vw; overflow-x: hidden; }
        .bp-card, .bp-card-active, .bp-card-cream { padding-left: 0.8rem; padding-right: 0.8rem; }
    }
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)