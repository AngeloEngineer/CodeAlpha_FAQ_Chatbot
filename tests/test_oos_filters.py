"""Tests of the filters that select out-of-scope test questions."""

from faq_chatbot.oos_filters import (
    host_of, is_clean_question, is_health_related, is_institutional_host, normalize_question,
)


def test_health_and_covid_vocabulary_is_detected():
    assert is_health_related("Is the COVID-19 vaccine safe for children?")
    assert is_health_related("How long should I self-isolate?")
    assert is_health_related("What is SARS-CoV-2?")
    assert not is_health_related("How do I renew my driver licence online?")


def test_clean_question_accepts_normal_english_questions():
    assert is_clean_question("How do I reset my password?")
    assert is_clean_question("Do you ship to other countries?")


def test_clean_question_rejects_bad_candidates():
    assert not is_clean_question("Reset password")                       # no question mark
    assert not is_clean_question("Why?")                                 # too short
    assert not is_clean_question("See https://example.com for how to reset it?")  # URL
    assert not is_clean_question("Comment puis-je réinitialiser mon mot de passe ?")  # not English
    assert not is_clean_question("¿Cómo puedo renovar mi pasaporte para viajar?")    # not English


def test_host_of_handles_urls_with_and_without_scheme():
    assert host_of("https://www.cdc.gov/faq?x=1") == "www.cdc.gov"
    assert host_of("service.gov.uk") == "service.gov.uk"
    assert host_of("") == ""


def test_institutional_hosts_need_a_real_domain_match():
    assert is_institutional_host("www.cdc.gov")
    assert is_institutional_host("gov.uk")
    assert is_institutional_host("www.canada.ca")
    assert is_institutional_host("www.ox.ac.uk")
    assert not is_institutional_host("example.com")
    assert not is_institutional_host("notgov.com")
    assert not is_institutional_host("gov.uk.example.com")


def test_normalize_question_ignores_case_punctuation_and_spaces():
    assert normalize_question("How do I  renew?") == normalize_question("how do i renew")