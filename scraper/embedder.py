"""Embedder: chunk_text -> dense vector.

Default: OpenAI `text-embedding-3-small` (1536-dim).
Set EMBEDDING_PROVIDER=local to use a local sentence-transformers model
for offline/dev runs (dimension must match QDRANT config).
"""
from __future__ import annotations

import os

import requests

from . import config

_provider = config.EMBEDDING_PROVIDER
_local_model = None


def _embed_openai(texts: list[str]) -> list[list[float]]:
    if not config.EMBEDDING_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is required for embeddings")
    resp = requests.post(
        "https://api.openai.com/v1/embeddings",
        headers={"Authorization": f"Bearer {config.EMBEDDING_API_KEY}"},
        json={"model": config.EMBEDDING_MODEL, "input": texts},
        timeout=60,
    )
    resp.raise_for_status()
    data = sorted(resp.json()["data"], key=lambda d: d["index"])
    return [d["embedding"] for d in data]


def _embed_local(texts: list[str]) -> list[list[float]]:
    global _local_model
    if _local_model is None:
        from sentence_transformers import SentenceTransformer  # lazy import
        _local_model = SentenceTransformer(config.LOCAL_EMBEDDING_MODEL)
    return [v.tolist() for v in _local_model.encode(texts, normalize_embeddings=True)]


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts. Batches are small (one page at a time)."""
    if not texts:
        return []
    if _provider == "local":
        return _embed_local(texts)
    return _embed_openai(texts)
