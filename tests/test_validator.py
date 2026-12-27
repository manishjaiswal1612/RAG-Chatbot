"""Validator tests — citation allowlist, sentence cap, advice lint."""
import pytest

from chatbot import validator

URL = "https://www.indmoney.com/mutual-funds/hdfc-flexi-cap-fund-direct-plan-growth-option-3184"
HITS = [{
    "score": 0.9, "chunk_text": "...", "source_url": URL,
    "scheme_name": "HDFC Flexi Cap Fund", "field_label": "Expense ratio",
    "section_heading": "Fund Overview", "page_updated": "24 Dec 2026",
    "fetched_at": "2026-12-27T00:00:00+00:00",
}]


def _allowed(monkeypatch):
    monkeypatch.setattr(validator.retrieval, "allowed_source_urls",
                        lambda: {URL})


def test_valid_answer(monkeypatch):
    _allowed(monkeypatch)
    r = validator.validate_and_format(
        {"answerable": True, "answer": "Expense ratio is 0.74%.",
         "source_url": URL, "source_date": "24 Dec 2026"}, HITS)
    assert r["citation_url"] == URL
    assert "Last updated from sources" in r["footer"]
    assert not r["declined"]


def test_bad_citation_replaced(monkeypatch):
    _allowed(monkeypatch)
    r = validator.validate_and_format(
        {"answerable": True, "answer": "Expense ratio is 0.74%.",
         "source_url": "https://evil.example.com/x", "source_date": ""}, HITS)
    # falls back to top hit's allowlisted URL
    assert r["citation_url"] == URL


def test_sentence_cap(monkeypatch):
    _allowed(monkeypatch)
    long = "One. Two. Three. Four. Five."
    r = validator.validate_and_format(
        {"answerable": True, "answer": long, "source_url": URL,
         "source_date": ""}, HITS)
    assert r["answer"].count(".") <= 3


def test_advice_lint_declines(monkeypatch):
    _allowed(monkeypatch)
    r = validator.validate_and_format(
        {"answerable": True, "answer": "You should invest in this fund.",
         "source_url": URL, "source_date": ""}, HITS)
    assert r["declined"]


def test_llm_decline(monkeypatch):
    _allowed(monkeypatch)
    r = validator.validate_and_format(
        {"answerable": False, "answer": "", "source_url": "", "source_date": ""},
        HITS)
    assert r["declined"]
