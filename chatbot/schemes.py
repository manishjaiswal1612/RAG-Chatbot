"""Scheme registry + alias matching shared by retrieval and guardrails."""
from __future__ import annotations

# alias (lowercase substring) -> scheme_id. Ordered longest-first is not
# required; first substring hit wins, so keep aliases specific.
SCHEME_ALIASES = {
    "elss": "hdfc-elss-tax-saver-fund",
    "tax saver": "hdfc-elss-tax-saver-fund",
    "focused": "hdfc-focused-fund",
    "flexi": "hdfc-flexi-cap-fund",
    "flexi cap": "hdfc-flexi-cap-fund",
    "flexi-cap": "hdfc-flexi-cap-fund",
    "mid cap": "hdfc-mid-cap-fund",
    "mid-cap": "hdfc-mid-cap-fund",
    "small cap": "hdfc-small-cap-fund",
    "small-cap": "hdfc-small-cap-fund",
}

# scheme_id -> citation URL (mirrors scraper/config.py SCHEMES; kept here so
# guardrails/retrieval don't import the scraper package).
SCHEME_URLS = {
    "hdfc-elss-tax-saver-fund": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-elss-tax-saver-fund/direct",
    "hdfc-flexi-cap-fund": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-flexi-cap-fund/direct",
    "hdfc-mid-cap-fund": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct",
    "hdfc-focused-fund": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-focused-fund/direct",
    "hdfc-small-cap-fund": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-small-cap-fund/direct",
}


def match_scheme(text: str) -> str | None:
    """Return scheme_id if `text` references a covered scheme, else None."""
    q = text.lower()
    for alias, sid in SCHEME_ALIASES.items():
        if alias in q:
            return sid
    return None
