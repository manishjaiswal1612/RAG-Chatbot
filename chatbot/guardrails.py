"""Stage 0 — guardrails: PII filter + intent classifier + refusal templates.

Runs BEFORE any LLM call. Deterministic rules only — no model spend on
queries that will be refused anyway.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import config, schemes

# ---------------------------------------------------------------- PII filter
PII_PATTERNS = {
    "pan": re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    "aadhaar": re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
    "phone": re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"),
    "otp_like": re.compile(r"(?i)\b(otp|one[- ]time password|verification code)\b\s*[:#]?\s*\d{4,8}\b"),
    "account_like": re.compile(r"(?i)\b(account|folio|client)\s*(number|no\.?|#)?\s*[:#]?\s*\d{6,}\b"),
}

# ------------------------------------------------------- intent classifier
ADVISORY_RE = re.compile(
    r"(?i)\b(should i|which (fund|scheme|is better)|better (fund|scheme|option)"
    r"|recommend|suggest|advise|tip|worth (it|investing)|good (fund|investment)"
    r"|will (it|this|the fund) (go up|rise|grow|double)|predict|forecast"
    r"|guarantee|sure (thing|shot)|safe (bet|investment))\b"
)
PERFORMANCE_RE = re.compile(
    r"(?i)\b(returns?|cagr|performance|how (did|has|is) .* perform"
    r"|past \d+ years?|last \d+ years?|ytd|since inception returns?)\b"
)
COMPARISON_RE = re.compile(
    r"(?i)\b(compare|comparison|vs\.?|versus|difference between|better than)\b"
)

# Out-of-corpus detection: explicit mention of a non-HDFC AMC, or a
# Capitalized "X Fund" name that doesn't match any covered scheme.
OTHER_AMC_RE = re.compile(
    r"(?i)\b(sbi|axis|icici prudential|nippon india|kotak|uti|sundaram"
    r"|motilal oswal|pgim|franklin templeton|hsbc|lic|canara robeco|idfc"
    r"|invesco|quantum|tata|mahindra|bandhan|jm financial|navi|groww"
    r"|zerodha|aditya birla|sahara|quant)\b"
)
FUND_NAME_RE = re.compile(
    r"\b([A-Z][\w&'().-]*(?:\s+[A-Z0-9][\w&'().-]*){0,4})\s+"
    r"(?:Mutual\s+)?Fund\b"
)
# Capitalized tokens that are generic, not scheme names.
GENERIC_FUND_TOKENS = {
    "The", "This", "That", "These", "Those", "A", "An", "My", "Our", "Your",
    "Index", "ETF", "FoF", "Fund", "Mutual", "Direct", "Growth", "Option",
    "Plan", "Equity", "Debt", "Hybrid", "Large", "Mid", "Small", "Flexi",
    "ELSS", "Nifty", "Sensex", "Gold", "Children", "Child", "Retirement",
    "Focused", "Corporate", "Bond", "Cap", "Tax", "Saver", "HDFC",
}


@dataclass
class GuardResult:
    kind: str            # "factual" | "advisory" | "performance" | "pii" | "out_of_scope"
    reply: str | None = None
    citation_url: str | None = None


def _refusal_advisory() -> GuardResult:
    return GuardResult(
        kind="advisory",
        reply=("I'm a facts-only assistant — I can't advise whether to invest "
               "or which fund is better. I can share objective scheme details "
               "like expense ratio, exit load, lock-in, or benchmark."),
        citation_url=config.AMFI_EDUCATION_URL,
    )


def _refusal_performance() -> GuardResult:
    return GuardResult(
        kind="performance",
        reply=("I don't generate performance numbers or return calculations. "
               "For official returns data, please check the scheme's factsheet "
               "on its page."),
        citation_url=None,  # filled with scheme factsheet URL when known
    )


def _refusal_pii() -> GuardResult:
    return GuardResult(
        kind="pii",
        reply=("For your security, please don't share personal identifiers "
               "(PAN, Aadhaar, account numbers, OTPs, emails, or phone "
               "numbers). I'm happy to answer factual mutual fund questions."),
        citation_url=config.AMFI_EDUCATION_URL,
    )


def _refusal_out_of_scope() -> GuardResult:
    return GuardResult(
        kind="out_of_scope",
        reply=("I can only answer factual questions about the HDFC mutual "
               "fund schemes in my official-source corpus (expense ratio, "
               "exit load, SIP minimums, lock-in, riskometer, benchmark, "
               "statement downloads)."),
        citation_url=config.AMFI_EDUCATION_URL,
    )


def contains_pii(text: str) -> str | None:
    for name, pat in PII_PATTERNS.items():
        if pat.search(text):
            return name
    return None


def _mentions_uncovered_scheme(message: str) -> bool:
    """True if the query names a scheme/AMC outside the 10-scheme corpus."""
    if OTHER_AMC_RE.search(message):
        return True
    if schemes.match_scheme(message):
        return False
    for m in FUND_NAME_RE.finditer(message):
        name = m.group(1).strip()
        tokens = [t for t in name.split() if t not in GENERIC_FUND_TOKENS]
        # A proper-noun-ish name (e.g. "SBI Bluechip") not covered -> OOS.
        if tokens and any(t[:1].isupper() for t in tokens):
            return True
    return False


def classify(message: str) -> GuardResult:
    """Route a user message. 'factual' means proceed to retrieval."""
    if contains_pii(message):
        return _refusal_pii()
    if ADVISORY_RE.search(message):
        return _refusal_advisory()
    if PERFORMANCE_RE.search(message) or COMPARISON_RE.search(message):
        return _refusal_performance()
    if _mentions_uncovered_scheme(message):
        return _refusal_out_of_scope()
    # Everything else is treated as potentially factual; retrieval's
    # relevance gate catches out-of-corpus questions.
    return GuardResult(kind="factual")


def refusal_footer(citation_url: str | None) -> str:
    if citation_url:
        return f"Source: {citation_url}"
    return ""
