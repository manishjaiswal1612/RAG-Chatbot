"""Stage 1 — retrieval: embed query -> Zilliz Cloud (Milvus) search -> gate.

Dense retrieval with metadata pre-filtering (source_type allowlist +
scheme_id when the query names a scheme). BM25/hybrid fusion is a
documented v2 option; at ~200 chunks dense search suffices.
"""
from __future__ import annotations

import re
import sqlite3

from pymilvus import MilvusClient

from . import config, schemes

_client = None

OUTPUT_FIELDS = ["scheme_id", "scheme_name", "source_url", "source_type",
                 "chunk_kind", "field_label", "section_heading",
                 "page_updated", "fetched_at", "content_hash", "token_count",
                 "text"]


def _get_client() -> MilvusClient:
    global _client
    if _client is None:
        if not config.ZILLIZ_URI or not config.ZILLIZ_TOKEN:
            raise RuntimeError(
                "Zilliz Cloud not configured: set ZILLIZ_URI and ZILLIZ_TOKEN")
        _client = MilvusClient(uri=config.ZILLIZ_URI, token=config.ZILLIZ_TOKEN)
        # Serverless collections unload when idle; load is idempotent.
        _client.load_collection(config.ZILLIZ_COLLECTION)
    return _client


def _embed(text: str) -> list[float]:
    from scraper.embedder import embed  # reuse scraper's embedding client
    return embed([text])[0]


def allowed_source_urls() -> set[str]:
    if not config.REGISTRY_DB.exists():
        return set()
    conn = sqlite3.connect(config.REGISTRY_DB)
    try:
        rows = conn.execute(
            "SELECT url FROM sources_registry WHERE allowed = 1"
        ).fetchall()
        return {r[0] for r in rows}
    finally:
        conn.close()


def _scheme_filter(query: str, history: list[dict]) -> str | None:
    """Resolve which scheme the query refers to (explicit or from history)."""
    sid = schemes.match_scheme(query)
    if sid:
        return sid
    # Follow-ups: check recent turns for a scheme hint (either role — the
    # assistant's answer names the scheme, but a user may restate it).
    for turn in reversed(history[-8:]):
        sid = schemes.match_scheme(turn.get("content", ""))
        if sid:
            return sid
    return None


def _filter_expr(scheme_id: str | None) -> str:
    expr = 'source_type == "amc_scheme_page"'
    if scheme_id:
        expr += f' and scheme_id == "{scheme_id}"'
    return expr


_PRONOUN_RE = re.compile(
    r"(?i)\b(it|its|this fund|that fund|the fund|this scheme|that scheme"
    r"|the scheme|same fund|above fund|previous fund)\b"
)


def _rewrite_query(query: str, history: list[dict]) -> str:
    """Resolve anaphora for follow-ups: 'what about its exit load?' needs
    the scheme from conversation context to retrieve correctly."""
    if not _PRONOUN_RE.search(query):
        return query
    sid = _scheme_filter("", history)  # history-only lookup
    if not sid:
        return query
    # Find the scheme's display name from registry for a natural rewrite.
    if config.REGISTRY_DB.exists():
        conn = sqlite3.connect(config.REGISTRY_DB)
        try:
            row = conn.execute(
                "SELECT scheme_name FROM sources_registry WHERE scheme_id = ?",
                (sid,)).fetchone()
            name = row[0] if row and row[0] else sid
        finally:
            conn.close()
        return f"{name}: {query}"
    return query


def corpus_stats() -> dict:
    """Live corpus counts from Zilliz for the coverage endpoint."""
    rows = _get_client().query(
        collection_name=config.ZILLIZ_COLLECTION,
        filter='source_type == "amc_scheme_page"',
        output_fields=["fetched_at"],
        limit=10000,
    )
    fetched = [r.get("fetched_at") for r in rows if r.get("fetched_at")]
    return {
        "indexed_chunks": len(rows),
        "last_updated": max(fetched) if fetched else None,
    }


def retrieve(query: str, history: list[dict] | None = None) -> list[dict]:
    """Return scored chunks above the relevance threshold (may be empty)."""
    history = history or []
    embed_text = _rewrite_query(query, history)
    vector = _embed(embed_text)
    res = _get_client().search(
        collection_name=config.ZILLIZ_COLLECTION,
        data=[vector],
        limit=config.RETRIEVAL_TOP_K,
        filter=_filter_expr(_scheme_filter(query, history)),
        output_fields=OUTPUT_FIELDS,
    )
    hits = []
    for h in res[0]:
        # IP metric on normalized vectors == cosine similarity (higher=better).
        score = float(h.get("distance", h.get("score", 0.0)))
        if score < config.RELEVANCE_THRESHOLD:
            continue
        e = h.get("entity", {}) or {}
        hits.append({
            "score": round(score, 4),
            "chunk_id": h.get("id"),
            "chunk_text": e.get("text", ""),
            "source_url": e.get("source_url", ""),
            "scheme_name": e.get("scheme_name", ""),
            "field_label": e.get("field_label") or None,
            "section_heading": e.get("section_heading", ""),
            "page_updated": e.get("page_updated") or None,
            "fetched_at": e.get("fetched_at") or None,
        })
    return hits
