"""Pipeline orchestrator: guardrails -> retrieve -> generate -> validate."""
from __future__ import annotations

from . import generator, guardrails, retrieval, store, validator

DISCLAIMER = "Facts-only. No investment advice."


def answer(thread_id: str, message: str) -> dict:
    # Threads are fully isolated: history, scheme-context rewrite and LLM
    # context all key off thread_id. Auto-create unknown ids so a stale or
    # hand-crafted id can't merge into another conversation.
    store.ensure_thread(thread_id)

    # Stage 0 — guardrails (PII / advisory / performance / out-of-scope)
    guard = guardrails.classify(message)
    if guard.kind != "factual":
        reply = guard.reply or ""
        cite = guard.citation_url
        if guard.kind == "performance":
            # Prefer the scheme page if we can resolve one.
            hits = retrieval.retrieve(message, thread_id)
            cite = hits[0]["source_url"] if hits else cite
        store.add_message(thread_id, "user", message)
        store.add_message(thread_id, "assistant", reply, cite)
        return {"answer": reply, "citation_url": cite, "footer": "",
                "declined": True, "intent": guard.kind}

    # Stage 1 — retrieval
    hits = retrieval.retrieve(message, thread_id)
    if not hits:
        reply = validator.NOT_FOUND_REPLY
        store.add_message(thread_id, "user", message)
        store.add_message(thread_id, "assistant", reply)
        return {"answer": reply, "citation_url": None, "footer": "",
                "declined": True, "intent": "not_found"}

    # Stage 2 — generation
    history = store.get_history(thread_id)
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

    store.add_message(thread_id, "user", message)
    store.add_message(thread_id, "assistant", result["answer"],
                      result["citation_url"])
    result["intent"] = "factual"
    result["disclaimer"] = DISCLAIMER
    return result
