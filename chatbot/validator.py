"""Stage 3 — response validation & formatting.

- citation must be an allowlisted source URL (returned verbatim)
- footer: "Last updated from sources: <date>"
- <= 3 sentences enforced
- advice-language lint -> fall back to refusal template
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from . import config, retrieval

_ADVICE_RE = re.compile(
    r"(?i)\b(you should|i recommend|we suggest|i advise|better (fund|option"
    r"|choice) (is|for you)|guaranteed|will (definitely|surely)"
    r"|book profit|sell (your|now|today))\b"
)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")

NOT_FOUND_REPLY = (
    "I couldn't find that in the official scheme sources I cover. "
    "Try asking about expense ratio, exit load, minimum SIP, lock-in period, "
    "riskometer, benchmark, returns, or scheme documents for one of the "
    "covered HDFC funds."
)


def _truncate_sentences(text: str, max_sentences: int = 3) -> str:
    sents = [s for s in _SENTENCE_SPLIT.split(text.strip()) if s]
    if len(sents) <= max_sentences:
        return text.strip()
    return " ".join(sents[:max_sentences])


def validate_and_format(gen: dict, hits: list[dict]) -> dict:
    """Validate the LLM output against retrieval hits + allowlist.

    Returns {answer, citation_url, footer, declined} ready for the client.
    """
    allowed = retrieval.allowed_source_urls()

    # LLM declined -> polite not-found (still factual-safe).
    if not gen.get("answerable") or not gen.get("answer"):
        return {"answer": NOT_FOUND_REPLY, "citation_url": None,
                "footer": "", "declined": True}

    answer = _truncate_sentences(gen["answer"])
    source_url = gen.get("source_url") or ""

    # Citation must be allowlisted AND present in retrieved hits.
    hit_urls = {h["source_url"] for h in hits}
    if source_url not in allowed or (hit_urls and source_url not in hit_urls):
        # Fall back to top hit's URL if the model cited something odd.
        source_url = hits[0]["source_url"] if hits else ""
        if source_url not in allowed:
            return {"answer": NOT_FOUND_REPLY, "citation_url": None,
                    "footer": "", "declined": True}

    # Date for footer: prefer the cited hit's page_updated/fetched_at.
    cited = next((h for h in hits if h["source_url"] == source_url), hits[0] if hits else {})
    date_str = cited.get("page_updated") or cited.get("fetched_at") or ""
    if date_str:
        try:
            dt = datetime.fromisoformat(str(date_str).replace("Z", "+00:00"))
            date_str = dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
        except ValueError:
            pass
    footer = f"Last updated from sources: {date_str}" if date_str else ""

    if _ADVICE_RE.search(answer):
        return {"answer": NOT_FOUND_REPLY, "citation_url": None,
                "footer": "", "declined": True}

    return {"answer": answer, "citation_url": source_url,
            "footer": footer, "declined": False}
