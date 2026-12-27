"""Stage 2 — generation: grounded LLM call with forced JSON output.

Constraints (rag_architecture.md §3 Stage 2):
- answer ONLY from retrieved context; decline if not answerable
- max 3 sentences; exactly ONE citation = best chunk's source_url
- no advice, no performance numbers, no comparisons
"""
from __future__ import annotations

import json

import requests

from . import config

SYSTEM_PROMPT = """You are a facts-only FAQ assistant for HDFC mutual fund schemes.

Rules (strict):
- Answer ONLY using the provided context passages. If the context does not
  contain the answer, set "answerable" to false.
- Maximum 3 sentences. Plain factual language only.
- NEVER give investment advice, recommendations, opinions, performance
  numbers, return calculations, or comparisons between funds.
- "source_url" must be copied verbatim from the context passage that best
  supports the answer (exactly one URL).
- "source_date" must be copied verbatim from that same passage's
  page_updated or fetched_at field.

Respond with JSON only:
{"answerable": true|false, "answer": "...", "source_url": "...", "source_date": "..."}
"""


def _format_context(hits: list[dict]) -> str:
    parts = []
    for i, h in enumerate(hits, 1):
        parts.append(
            f"[Passage {i}] scheme={h['scheme_name']} | section={h['section_heading']}"
            f" | field={h['field_label']} | source_url={h['source_url']}"
            f" | page_updated={h['page_updated']} | fetched_at={h['fetched_at']}\n"
            f"{h['chunk_text']}"
        )
    return "\n\n".join(parts)


def generate(query: str, hits: list[dict], history: list[dict]) -> dict:
    """Returns parsed {answerable, answer, source_url, source_date}."""
    if not config.LLM_API_KEY:
        raise RuntimeError(
            f"No LLM API key configured for provider '{config.LLM_PROVIDER}' "
            "(set GEMINI_API_KEY or OPENAI_API_KEY in .env)")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in history[-4:]:  # last 2 turns for follow-up coherence
        messages.append({"role": "user" if turn["role"] == "user" else "assistant",
                         "content": turn["content"]})
    messages.append({
        "role": "user",
        "content": f"Context passages:\n\n{_format_context(hits)}\n\n"
                   f"Question: {query}\n\nAnswer with JSON only.",
    })

    resp = requests.post(
        f"{config.LLM_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
        json={
            "model": config.LLM_MODEL,
            "temperature": config.LLM_TEMPERATURE,
            "response_format": {"type": "json_object"},
            "messages": messages,
        },
        timeout=60,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return json.loads(content)
