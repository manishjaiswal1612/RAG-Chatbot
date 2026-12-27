"""Scheme registry + alias matching shared by retrieval and guardrails."""
from __future__ import annotations

# alias (lowercase substring) -> scheme_id. Ordered longest-first is not
# required; first substring hit wins, so keep aliases specific.
SCHEME_ALIASES = {
    "elss": "hdfc-elss-tax-saver-fund",
    "tax saver": "hdfc-elss-tax-saver-fund",
    "retirement": "hdfc-retirement-savings-fund-equity-plan",
    "large cap": "hdfc-large-cap-fund",
    "large-cap": "hdfc-large-cap-fund",
    "nifty 50": "hdfc-nifty-50-index-fund",
    "index fund": "hdfc-nifty-50-index-fund",
    "focused": "hdfc-focused-fund",
    "flexi": "hdfc-flexi-cap-fund",
    "flexi cap": "hdfc-flexi-cap-fund",
    "flexi-cap": "hdfc-flexi-cap-fund",
    "mid cap": "hdfc-mid-cap-fund",
    "mid-cap": "hdfc-mid-cap-fund",
    "corporate bond": "hdfc-corporate-bond-fund",
    "bond": "hdfc-corporate-bond-fund",
    "debt": "hdfc-corporate-bond-fund",
    "gold": "hdfc-gold-etf-fund-of-fund",
    "children": "hdfc-childrens-fund",
    "child": "hdfc-childrens-fund",
}

# scheme_id -> citation URL (mirrors scraper/config.py SCHEMES; kept here so
# guardrails/retrieval don't import the scraper package).
SCHEME_URLS = {
    "hdfc-elss-tax-saver-fund": "https://www.indmoney.com/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth-option",
    "hdfc-retirement-savings-fund-equity-plan": "https://www.indmoney.com/mutual-funds/hdfc-retirement-savings-fund-equity-plan-direct-plan-5653",
    "hdfc-large-cap-fund": "https://www.indmoney.com/mutual-funds/hdfc-large-cap-fund-direct-plan-growth-option-2989",
    "hdfc-nifty-50-index-fund": "https://www.indmoney.com/mutual-funds/hdfc-nifty-50-index-fund-direct-plan-5532",
    "hdfc-focused-fund": "https://www.indmoney.com/mutual-funds/hdfc-focused-fund-direct-plan-growth-option-2795",
    "hdfc-flexi-cap-fund": "https://www.indmoney.com/mutual-funds/hdfc-flexi-cap-fund-direct-plan-growth-option-3184",
    "hdfc-mid-cap-fund": "https://www.indmoney.com/mutual-funds/hdfc-mid-cap-fund-direct-plan-growth-option-3097",
    "hdfc-corporate-bond-fund": "https://www.indmoney.com/mutual-funds/hdfc-corporate-bond-fund-direct-plan-growth-option-228",
    "hdfc-gold-etf-fund-of-fund": "https://www.indmoney.com/mutual-funds/hdfc-gold-etf-fund-of-fund-direct-plan-growth-5359",
    "hdfc-childrens-fund": "https://www.indmoney.com/mutual-funds/hdfc-childrens-fund-direct-plan-1000824",
}


def match_scheme(text: str) -> str | None:
    """Return scheme_id if `text` references a covered scheme, else None."""
    q = text.lower()
    for alias, sid in SCHEME_ALIASES.items():
        if alias in q:
            return sid
    return None
