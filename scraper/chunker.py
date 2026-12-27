"""Chunker: SchemeDoc -> list of chunk dicts (chunking_embedding_architecture.md §4).

Two chunk kinds:
- fact_field : one chunk per labeled fact ("Scheme: Label = value")
- section_body: prose sections, split at sentence boundaries within budget

Every chunk carries the full §5 metadata schema and a deterministic ID.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

from . import config
from .extractor import SchemeDoc, Section

TOKEN_BUDGET_CHARS = config.CHUNK_TOKEN_BUDGET * config.CHARS_PER_TOKEN
OVERLAP_CHARS = int(TOKEN_BUDGET_CHARS * config.CHUNK_OVERLAP_RATIO)

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _chunk_id(source_url: str, section: str, field_label: str | None,
              index: int) -> str:
    raw = f"{source_url}|{section}|{field_label or ''}|{index}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _base_meta(doc: SchemeDoc, fetched_at: str) -> dict:
    return {
        "scheme_id": doc.scheme_id,
        "scheme_name": doc.scheme_name,
        "source_url": doc.source_url,
        "source_type": "indmoney_scheme_page",
        "page_updated": doc.page_updated,
        "fetched_at": fetched_at,
        "content_hash": doc.content_hash,
    }


def _fact_chunks(doc: SchemeDoc, fetched_at: str) -> list[dict]:
    chunks = []
    for sec in doc.sections:
        for i, f in enumerate(sec.fields):
            text = (f"{doc.scheme_name}: {f.label} = {f.value}"
                    f" (source: {sec.heading})")
            chunks.append({
                **_base_meta(doc, fetched_at),
                "chunk_id": _chunk_id(doc.source_url, sec.heading, f.label, i),
                "chunk_kind": "fact_field",
                "section_heading": sec.heading,
                "field_label": f.label,
                "chunk_text": text,
                "token_count": max(1, len(text) // config.CHARS_PER_TOKEN),
            })
    return chunks


def _split_body(body: str) -> list[str]:
    """Sentence-boundary split honoring the char budget + overlap."""
    sentences = [s for s in _SENTENCE_RE.split(body.strip()) if s.strip()]
    pieces, cur = [], ""
    for sent in sentences:
        if len(cur) + len(sent) + 1 > TOKEN_BUDGET_CHARS and cur:
            pieces.append(cur.strip())
            # overlap: keep trailing sentences up to OVERLAP_CHARS
            tail, buf = [], ""
            for s in reversed(_SENTENCE_RE.split(cur)):
                if len(buf) + len(s) > OVERLAP_CHARS:
                    break
                buf = s + " " + buf
                tail.insert(0, s)
            cur = " ".join(tail)
        cur = (cur + " " + sent).strip()
    if cur.strip():
        pieces.append(cur.strip())
    return pieces or []


def _body_chunks(doc: SchemeDoc, fetched_at: str) -> list[dict]:
    chunks = []
    for sec in doc.sections:
        body = sec.body.strip()
        if not body:
            continue
        prefix = f"[{doc.scheme_name} | Section: {sec.heading}] "
        for i, piece in enumerate(_split_body(body)):
            text = prefix + piece
            chunks.append({
                **_base_meta(doc, fetched_at),
                "chunk_id": _chunk_id(doc.source_url, sec.heading, None, i),
                "chunk_kind": "section_body",
                "section_heading": sec.heading,
                "field_label": None,
                "chunk_text": text,
                "token_count": max(1, len(text) // config.CHARS_PER_TOKEN),
            })
    return chunks


def chunk_document(doc: SchemeDoc, fetched_at: str | None = None) -> list[dict]:
    fetched_at = fetched_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    return _fact_chunks(doc, fetched_at) + _body_chunks(doc, fetched_at)
