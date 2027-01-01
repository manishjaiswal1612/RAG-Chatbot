"""Pipeline orchestrator: guardrails -> retrieve -> generate -> validate."""
from __future__ import annotations

from . import config, generator, guardrails, retrieval, validator

DISCLAIMER = "Facts-only. No investment advice."
MAX_HISTORY_CONTENT = 2000


def _clean_history(history: list[dict] | None) -> list[dict]:
    """Keep only recent valid turns supplied by the client for this request."""
    cleaned = []
    for turn in (history or [])[-(config.HISTORY_TURNS * 2):]:
        if not isinstance(turn, dict):
            continue
        role = turn.get("role")
        content = turn.get("content")
        if role in {"user", "assistant"} and isinstance(content, str) and content.strip():
            cleaned.append({"role": role, "content": content.strip()[:MAX_HISTORY_CONTENT]})
    return cleaned


def answer(message: str, history: list[dict] | None = None) -> dict:
    # Chat history is intentionally ephemeral: the client sends the recent
    # turns it needs for follow-up context, and nothing is persisted here.
    history = _clean_history(history)

    # Stage 0 — guardrails (PII / advisory / performance / out-of-scope)
    guard = guardrails.classify(message)
    if guard.kind != "factual":
        reply = guard.reply or ""
        cite = guard.citation_url
        if guard.kind == "performance":
            # Prefer the scheme page if we can resolve one.
            hits = retrieval.retrieve(message, history)
            cite = hits[0]["source_url"] if hits else cite
        return {"answer": reply, "citation_url": cite, "footer": "",
                "declined": True, "intent": guard.kind}

    # Stage 1 — retrieval
    hits = retrieval.retrieve(message, history)
    if not hits:
        return {"answer": validator.NOT_FOUND_REPLY, "citation_url": None,
                "footer": "", "declined": True, "intent": "not_found"}

    # Stage 2 — generation
    try:
        gen = generator.generate(message, hits, history)
    except Exception:
        # LLM failure: degrade to a safe factual summary of top hit.
        top = hits[0]
        gen = {"answerable": True,
               "answer": top["chunk_text"],
               "source_url": top["source_url"],
               "source_date": top.get("page_updated") or top.get("fetched_at")}

    # Stage 3 — validation & formatting
    result = validator.validate_and_format(gen, hits)
    result["intent"] = "factual"
    result["disclaimer"] = DISCLAIMER
    return result
