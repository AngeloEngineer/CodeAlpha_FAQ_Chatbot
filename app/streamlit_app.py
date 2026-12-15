"""Streamlit entry point for the COUGH FAQ assistant."""

from __future__ import annotations

import logging
from pathlib import Path

import streamlit as st

from faq_chatbot import chatbot, config
from faq_chatbot.conversations import ConversationStore
from faq_chatbot.provenance import DataIntegrityError, download_file, read_manifest, sha256_file
from faq_chatbot.ui.components import (
    html_status_bar,
    render_header,
    render_info_card,
    render_process_card,
    render_response_card,
    render_sidebar,
    render_spec_card,
    render_user_card,
)
from faq_chatbot.ui.theme import inject_theme_css


st.set_page_config(
    page_title="FAQ Assistant",
    layout="centered",
    initial_sidebar_state="auto",
)
inject_theme_css()

defaults = {"history": [], "pending": None}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value
if "conversation_store" not in st.session_state:
    st.session_state.conversation_store = ConversationStore()

conversation_store = st.session_state.conversation_store
st.session_state.history = conversation_store.active.history


@st.cache_resource(show_spinner="Loading the FAQ knowledge base. The first load may take one to two minutes.")
def get_engine():
    """Create and cache the default FAQ search engine."""
    ensure_faq_dataset()
    ensure_nltk_resources()
    return chatbot.build_default_engine()


def ensure_faq_dataset() -> None:
    """Download and verify the one COUGH file required by the live assistant."""
    data_path = config.RAW_DIR / "cough" / "FAQ_Bank_eval.csv"
    manifest = read_manifest(config.MANIFEST_PATH)
    cough = manifest.get("sources", {}).get("cough", {})
    record = next(
        (item for item in cough.get("files", []) if item.get("file") == data_path.name),
        None,
    )
    if record is None or not record.get("source_url") or not record.get("sha256"):
        raise DataIntegrityError(
            "The COUGH FAQ file has no source URL or checksum in the data manifest."
        )

    if not data_path.is_file():
        download_file(record["source_url"], data_path)
    if sha256_file(data_path) != record["sha256"]:
        raise DataIntegrityError(
            f"Checksum mismatch for {data_path.name}; remove the file and retry."
        )


def ensure_nltk_resources() -> None:
    """Download the NLTK resources required for FAQ preprocessing when missing."""
    import nltk

    nltk_data_dir = Path.home() / "nltk_data"
    nltk_data_dir.mkdir(parents=True, exist_ok=True)
    if str(nltk_data_dir) not in nltk.data.path:
        nltk.data.path.insert(0, str(nltk_data_dir))

    resources = (
        ("punkt_tab", "tokenizers/punkt_tab"),
        ("stopwords", "corpora/stopwords"),
        ("wordnet", "corpora/wordnet"),
        ("averaged_perceptron_tagger_eng", "taggers/averaged_perceptron_tagger_eng"),
    )
    for package, resource_path in resources:
        try:
            nltk.data.find(resource_path)
        except LookupError:
            if not nltk.download(package, download_dir=str(nltk_data_dir), quiet=True):
                raise RuntimeError(f"Could not download required NLTK resource: {package}.")
            try:
                nltk.data.find(resource_path)
            except LookupError as exc:
                raise RuntimeError(
                    f"NLTK resource was not available after download: {package}."
                ) from exc


def queue_question(question: str) -> None:
    """Queue an example or alternative question for the next rerun."""
    st.session_state.pending = question


def clear_history() -> None:
    """Clear the persisted conversation before the next render."""
    store = st.session_state.conversation_store
    store.clear_active()
    st.session_state.history = store.active.history
    st.session_state.pending = None


def process_question(engine, question: str) -> None:
    response = engine.respond(question)
    store = st.session_state.conversation_store
    store.record_exchange(question, response)
    st.session_state.history = store.active.history


try:
    engine = get_engine()
except Exception:
    logging.getLogger(__name__).exception("Failed to start the FAQ assistant")
    render_info_card(
        "The assistant could not start",
        "Prepare the language resources, then run: python scripts/bootstrap_nltk.py",
    )
    st.stop()

if st.session_state.pending is not None:
    pending_question = st.session_state.pending
    st.session_state.pending = None
    process_question(engine, pending_question)

chat_tab, data_tab, process_tab = st.tabs(
    ["[01] CHAT", "[02] DATA & LIMITS", "[03] HOW IT WORKS"]
)

with chat_tab:
    render_header(
        "01",
        "FAQ ASSISTANT",
        "Ask the FAQ",
        "Answers are retrieved from a knowledge base of official web pages (COUGH dataset).",
    )
    status_slot = st.empty()

    with st.form("ask_form", clear_on_submit=True):
        question_input = st.text_input(
            "[IN] YOUR QUESTION",
            placeholder="Ask a question about the FAQ",
            key="question_input",
        )
        submitted = st.form_submit_button("SEND", type="primary", key="send_button")

    if submitted and question_input.strip():
        process_question(engine, question_input)

    latest = st.session_state.history[-1]["response"] if st.session_state.history else None
    if latest is None:
        status_slot.markdown(
            html_status_bar("empty", "Ask a question to start"),
            unsafe_allow_html=True,
        )
    else:
        status_messages = {
            "answer": "An answer was retrieved from the FAQ.",
            "uncertain": "Review the suggested match and alternatives.",
            "no_match": "No matching FAQ entry was found.",
            "greeting": "Ready for a question.",
            "thanks": "Ready for a question.",
            "empty": "Ready for a question.",
        }
        status_slot.markdown(
            html_status_bar(latest.status, status_messages.get(latest.status, "Ready.")),
            unsafe_allow_html=True,
        )

    example_columns = st.columns(len(config.EXAMPLE_QUESTIONS))
    for example_index, (column, example) in enumerate(
        zip(example_columns, config.EXAMPLE_QUESTIONS)
    ):
        with column:
            st.button(
                example,
                key=f"example_question_{example_index}",
                on_click=queue_question,
                args=(example,),
                width="stretch",
            )
    st.button(
        "CLEAR CONVERSATION",
        key="clear_conversation",
        on_click=clear_history,
        width="stretch",
    )

    for exchange_index, exchange in reversed(list(enumerate(st.session_state.history, 1))):
        render_user_card(exchange["question"], exchange_index)
        render_response_card(exchange["response"], exchange_index)
        if exchange["response"].status == "uncertain":
            alternatives = exchange["response"].alternatives
            alternative_columns = st.columns(max(1, len(alternatives)))
            for alternative_index, (alternative, _item_index) in enumerate(alternatives):
                with alternative_columns[alternative_index]:
                    st.button(
                        alternative,
                        key=f"alternative_{exchange_index}_{alternative_index}",
                        on_click=queue_question,
                        args=(alternative,),
                        width="stretch",
                    )

    render_info_card(
        "INFORMATIONAL ONLY",
        "Not medical or legal advice. Answers come from 2020 web pages and may apply to one jurisdiction only: check the source page.",
    )

with data_tab:
    render_header(
        "02",
        "REFERENCE DATA",
        "DATA & LIMITS",
        "Coverage and decision thresholds for this FAQ assistant.",
    )
    render_spec_card(
        "01",
        "DATASET PROFILE",
        (
            ("DATASET", "COUGH (COVID-19 FAQ retrieval, Zhang et al., EMNLP 2021)"),
            ("LICENCE", "CC BY-NC-SA 4.0, research and education only"),
            ("COVERAGE", "Official sites, mostly United States, also UK, Canada and WHO"),
            ("SNAPSHOT", "Collected in 2020"),
            ("OUT-OF-SCOPE TESTS", "WebFAQ (CC BY 4.0)"),
        ),
    )
    render_spec_card(
        "02",
        "MATCH THRESHOLDS",
        (
            ("REJECT_THRESHOLD", f"{config.REJECT_THRESHOLD:.2f}"),
            ("CONFIDENT_THRESHOLD", f"{config.CONFIDENT_THRESHOLD:.2f}"),
        ),
    )
    render_info_card(
        "LIMITATIONS",
        "Answers may be dated, depend on jurisdiction, and do not replace professional advice.",
    )

with process_tab:
    render_header(
        "03",
        "RETRIEVAL PIPELINE",
        "HOW IT WORKS",
        "Each question passes through four transparent retrieval steps.",
    )
    render_process_card(
        "01",
        "terminal",
        "CLEAN",
        "The question is split into words, common words removed, and words reduced to their base form.",
    )
    render_process_card(
        "02",
        "layers",
        "SCORE",
        "Every FAQ is scored by keyword matching (TF-IDF) and by meaning (sentence embeddings), combined with the configured TF-IDF weight "
        f"{config.FUSION_WEIGHT_TFIDF:.2f}.",
    )
    render_process_card(
        "03",
        "activity",
        "DECIDE",
        "The best score is compared with reject and confidence thresholds "
        f"{config.REJECT_THRESHOLD:.2f} and {config.CONFIDENT_THRESHOLD:.2f}.",
    )
    render_process_card(
        "04",
        "shield",
        "REPLY",
        "The assistant answers, asks for confirmation with alternatives, or politely declines.",
    )

with st.sidebar:
    render_sidebar(conversation_store)