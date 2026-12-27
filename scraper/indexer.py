"""Indexer: upsert chunks into Zilliz Cloud (Milvus) + delete stale chunks.

Collection: mf_faq_chunks — FLOAT_VECTOR dim 384 (bge-small-en-v1.5),
IP metric (embeddings are L2-normalized, so inner product == cosine
similarity). Scalar fields mirror the chunking_embedding_architecture.md §5
metadata schema for filtered retrieval.

Requires ZILLIZ_URI + ZILLIZ_TOKEN (API key or "user:password") from the
Zilliz Cloud console (https://cloud.zilliz.com).
"""
from __future__ import annotations

from pymilvus import MilvusClient, DataType

from . import config

_client = None

FIELDS = [
    # name, dtype, params
    ("id", DataType.VARCHAR, {"max_length": 64, "is_primary": True, "auto_id": False}),
    ("vector", DataType.FLOAT_VECTOR, {"dim": config.EMBEDDING_DIM}),
    ("scheme_id", DataType.VARCHAR, {"max_length": 128}),
    ("scheme_name", DataType.VARCHAR, {"max_length": 256}),
    ("source_url", DataType.VARCHAR, {"max_length": 2048}),
    ("source_type", DataType.VARCHAR, {"max_length": 64}),
    ("chunk_kind", DataType.VARCHAR, {"max_length": 32}),
    ("field_label", DataType.VARCHAR, {"max_length": 256}),
    ("section_heading", DataType.VARCHAR, {"max_length": 256}),
    ("page_updated", DataType.VARCHAR, {"max_length": 64}),
    ("fetched_at", DataType.VARCHAR, {"max_length": 64}),
    ("content_hash", DataType.VARCHAR, {"max_length": 128}),
    ("token_count", DataType.INT64, {}),
    ("text", DataType.VARCHAR, {"max_length": 65535}),
]

FILTER_FIELDS = ["scheme_id", "source_url", "source_type", "chunk_kind"]


def _get_client() -> MilvusClient:
    global _client
    if _client is None:
        if not config.ZILLIZ_URI or not config.ZILLIZ_TOKEN:
            raise RuntimeError(
                "Zilliz Cloud not configured: set ZILLIZ_URI and ZILLIZ_TOKEN "
                "(cluster URI + API key / user:password from cloud.zilliz.com)")
        _client = MilvusClient(uri=config.ZILLIZ_URI, token=config.ZILLIZ_TOKEN)
    return _client


def ensure_collection() -> None:
    """Create collection + indexes if missing; validate connectivity."""
    client = _get_client()
    if client.has_collection(config.ZILLIZ_COLLECTION):
        _ensure_indexes(client)
        client.load_collection(config.ZILLIZ_COLLECTION)
        return
    schema = client.create_schema(auto_id=False, enable_dynamic_field=False)
    for name, dtype, params in FIELDS:
        schema.add_field(name, dtype, **params)
    client.create_collection(
        collection_name=config.ZILLIZ_COLLECTION,
        schema=schema,
    )
    _ensure_indexes(client)
    client.load_collection(config.ZILLIZ_COLLECTION)


def _ensure_indexes(client: MilvusClient) -> None:
    """Create vector + scalar indexes if absent (idempotent)."""
    existing = set(client.list_indexes(config.ZILLIZ_COLLECTION) or [])
    if "vector" not in existing:
        ip = client.prepare_index_params()
        ip.add_index(field_name="vector", index_type="AUTOINDEX",
                     metric_type="IP")  # IP == cosine sim on normalized vecs
        client.create_index(config.ZILLIZ_COLLECTION, index_params=ip)
    for f in FILTER_FIELDS:
        try:
            ip = client.prepare_index_params()
            ip.add_index(field_name=f, index_type="AUTOINDEX")
            client.create_index(config.ZILLIZ_COLLECTION, index_params=ip)
        except Exception:
            pass  # scalar index may already exist / unsupported


def _entity(c: dict, vector: list[float]) -> dict:
    def s(v):
        return "" if v is None else str(v)
    return {
        "id": c["chunk_id"],
        "vector": vector,
        "scheme_id": s(c.get("scheme_id")),
        "scheme_name": s(c.get("scheme_name")),
        "source_url": s(c.get("source_url")),
        "source_type": s(c.get("source_type")),
        "chunk_kind": s(c.get("chunk_kind")),
        "field_label": s(c.get("field_label")),
        "section_heading": s(c.get("section_heading")),
        "page_updated": s(c.get("page_updated")),
        "fetched_at": s(c.get("fetched_at")),
        "content_hash": s(c.get("content_hash")),
        "token_count": int(c.get("token_count") or 0),
        "text": c["chunk_text"],
    }


def upsert_chunks(chunks: list[dict], vectors: list[list[float]]) -> int:
    client = _get_client()
    client.upsert(config.ZILLIZ_COLLECTION,
                  [_entity(c, v) for c, v in zip(chunks, vectors)])
    return len(chunks)


def delete_chunks_for_source(source_url: str, keep_chunk_ids: set[str]) -> int:
    """Delete chunks for a URL whose IDs are not in keep_chunk_ids."""
    client = _get_client()
    rows = client.query(
        collection_name=config.ZILLIZ_COLLECTION,
        filter=f'source_url == "{source_url}"',
        output_fields=["id"],
    )
    stale = [r["id"] for r in rows if r["id"] not in keep_chunk_ids]
    if stale:
        client.delete(config.ZILLIZ_COLLECTION, ids=stale)
    return len(stale)


def delete_all_for_source(source_url: str) -> int:
    client = _get_client()
    rows = client.query(
        collection_name=config.ZILLIZ_COLLECTION,
        filter=f'source_url == "{source_url}"',
        output_fields=["id"],
    )
    ids = [r["id"] for r in rows]
    if ids:
        client.delete(config.ZILLIZ_COLLECTION, ids=ids)
    return len(ids)
