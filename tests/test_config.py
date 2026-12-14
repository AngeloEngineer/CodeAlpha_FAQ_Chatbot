"""Test de fumée : la structure du projet est cohérente."""

from faq_chatbot import config


def test_project_root_contains_expected_folders():
    for folder in ("src", "data", "tests"):
        assert (config.PROJECT_ROOT / folder).is_dir(), f"dossier manquant : {folder}"


def test_language_is_english():
    assert config.LANGUAGE == "english"
