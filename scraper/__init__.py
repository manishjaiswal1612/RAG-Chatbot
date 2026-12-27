"""Scraping service for the Mutual Fund FAQ Assistant.

Runs the ingestion pipeline described in rag_architecture.md §2.3–2.4:
fetch (Playwright) -> extract -> chunk -> embed -> index (Qdrant),
with per-page content-hash diffing so daily re-runs are cheap.

Entry point: `python -m scraper.runner`
"""
