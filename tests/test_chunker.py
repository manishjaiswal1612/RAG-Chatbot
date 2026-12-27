"""Chunker tests (chunking_embedding_architecture.md §10)."""
import pytest

from scraper import chunker
from scraper.extractor import FactField, SchemeDoc, Section


def make_doc() -> SchemeDoc:
    return SchemeDoc(
        scheme_id="hdfc-flexi-cap-fund",
        source_url="https://www.indmoney.com/mutual-funds/hdfc-flexi-cap-fund-direct-plan-growth-option-3184",
        scheme_name="HDFC Flexi Cap Fund -Direct Plan - Growth Option",
        category="Flexi-cap",
        page_updated="24 Dec 2026",
        sections=[
            Section(heading="Fund Overview", fields=[
                FactField("Expense ratio", "0.74%"),
                FactField("Exit Load", "1.0% — Exit Load of 1% if redeemed in 0-1 Years"),
                FactField("Min Lumpsum/SIP", "₹100/₹100"),
                FactField("Riskometer", "Very High Risk"),
            ]),
            Section(heading="Frequently Asked Questions", fields=[
                FactField("What is the expense ratio of the fund?",
                          "The expense ratio is 0.74%."),
            ]),
            Section(heading="About the Fund",
                    body="HDFC Flexi Cap is a flexi-cap mutual fund launched on 1st January 1995. " * 30),
        ],
        content_hash="abc123",
    )


def test_fact_field_chunks():
    chunks = chunker.chunk_document(make_doc(), fetched_at="2026-12-27T00:00:00+00:00")
    fact = [c for c in chunks if c["chunk_kind"] == "fact_field"]
    assert len(fact) == 5  # 4 overview + 1 FAQ
    er = next(c for c in fact if c["field_label"] == "Expense ratio")
    assert "0.74%" in er["chunk_text"]
    assert "HDFC Flexi Cap Fund" in er["chunk_text"]


def test_section_body_chunks():
    chunks = chunker.chunk_document(make_doc(), fetched_at="2026-12-27T00:00:00+00:00")
    body = [c for c in chunks if c["chunk_kind"] == "section_body"]
    assert body, "expected section_body chunks for long About section"
    for c in body:
        assert "Section: About the Fund" in c["chunk_text"]


def test_metadata_schema():
    required = {"chunk_id", "scheme_id", "scheme_name", "source_url",
                "source_type", "section_heading", "field_label", "chunk_kind",
                "page_updated", "fetched_at", "content_hash", "token_count",
                "chunk_text"}
    for c in chunker.chunk_document(make_doc()):
        assert required <= set(c), f"missing keys: {required - set(c)}"
        assert c["source_type"] == "indmoney_scheme_page"
        assert c["source_url"].startswith("https://www.indmoney.com/")


def test_chunk_ids_deterministic():
    a = chunker.chunk_document(make_doc())
    b = chunker.chunk_document(make_doc())
    assert [c["chunk_id"] for c in a] == [c["chunk_id"] for c in b]


def test_body_split_respects_budget():
    chunks = chunker.chunk_document(make_doc())
    max_chars = 450 * 4
    for c in chunks:
        assert len(c["chunk_text"]) <= max_chars + 200  # prefix + overlap slack
