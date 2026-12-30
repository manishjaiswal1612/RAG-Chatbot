"""Extractor: rendered DOM / __NEXT_DATA__ JSON -> normalized scheme document.

Primary paths (both sites embed a `__NEXT_DATA__` JSON blob):
- hdfcfund.com: pageProps.singleFundResponse.data (Overview facts,
  managers, performance, FAQs, fund documents, product labelling)
- INDMoney (legacy): fund_overview.info fact fields, static_content.faqs
  Q&A, risk_meter, about text

Fallback path: generic DOM section/label:value extraction if the JSON
blob is absent (page structure change).

Output structure consumed by chunker.py (chunking_embedding_architecture.md §3):
    {scheme_id, source_url, scheme_name, page_updated,
     sections: [{heading, fields:[{label,value}], body}]}
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from . import config

DROP_TAGS = ["script", "style", "noscript", "svg", "iframe", "nav",
             "footer", "header", "form", "button"]
DROP_SELECTORS = [
    "nav", "footer", "header", "aside", "[class*=cookie]", "[id*=cookie]",
    "[class*=banner]", "[class*=similar]", "[class*=review]",
    "[class*=carousel]", "[class*=signup]", "[class*=newsletter]",
    "[class*=chat]", "[id*=intercom]",
]
CONTENT_SELECTORS = [
    "main", "article", "[role='main']", "[class*='scheme-detail']",
    "[class*='fund-detail']", "[class*='mutual-fund']", "#__next", "body",
]
FACT_LABEL_RE = re.compile(
    r"(?i)\b(expense\s*ratio|exit\s*load|minimum\s*(sip|lumpsum|investment)"
    r"|lock-?in|tenure|riskometer|benchmark|aum|fund\s*manager|inception"
    r"|plan|option|category|type|nav|ter|sharpe|standard\s*deviation"
    r"|entry\s*load|sip\s*amount|lumpsum\s*amount|min\s*lumpsum)\b"
)
HEADING_TAGS = ["h1", "h2", "h3", "h4"]
MAX_BODY_CHARS = 4000

_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class FactField:
    label: str
    value: str


@dataclass
class Section:
    heading: str
    fields: list[FactField] = field(default_factory=list)
    body: str = ""


@dataclass
class SchemeDoc:
    scheme_id: str
    source_url: str
    scheme_name: str
    category: str
    page_updated: str | None
    sections: list[Section]
    content_hash: str

    def to_json(self) -> dict:
        return {
            "scheme_id": self.scheme_id,
            "source_url": self.source_url,
            "scheme_name": self.scheme_name,
            "category": self.category,
            "page_updated": self.page_updated,
            "sections": [
                {"heading": s.heading,
                 "fields": [{"label": f.label, "value": f.value} for f in s.fields],
                 "body": s.body}
                for s in self.sections
            ],
        }


# ------------------------------------------------------------------ helpers
def _clean_text(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True))


def _strip_html(html: str) -> str:
    text = _TAG_RE.sub(" ", html or "")
    return re.sub(r"\s+", " ", text).strip()


def _faq_answer_text(ans: list) -> str:
    """Flatten an FAQ answer block (list of {type, text|list}) to prose."""
    parts: list[str] = []
    for block in ans or []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text" and isinstance(block.get("text"), dict):
            label = block["text"].get("label", "")
            if label:
                parts.append(label)
        elif block.get("type") in ("ul", "ol"):
            for item in block.get("list", []):
                label = item.get("label", "") if isinstance(item, dict) else str(item)
                if label:
                    parts.append(f"- {label}")
    return "\n".join(parts).strip()


# ------------------------------------------------------- primary: JSON path
def _extract_from_next_data(html: str, meta: dict) -> SchemeDoc | None:
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return None
    try:
        data = json.loads(tag.string)
        mfd = data["props"]["pageProps"]["mutualFundsDetailData"]["data"]
    except (KeyError, TypeError, json.JSONDecodeError):
        return None

    sections: list[Section] = []

    # --- Section: Fund Overview (fact fields) ---
    overview = Section(heading="Fund Overview")
    for item in (mfd.get("fund_overview") or {}).get("info", []):
        if not isinstance(item, dict):
            continue
        name, value = item.get("name"), item.get("value")
        if not name or not value:
            continue
        desc = item.get("description")
        overview.fields.append(FactField(
            label=name.strip(),
            value=f"{value} — {desc}" if desc else str(value),
        ))
    # Riskometer from risk_meter widget.
    risk = ((mfd.get("risk_meter") or {}).get("widget_properties") or {})
    if risk.get("zone_title"):
        overview.fields.append(FactField(label="Riskometer", value=str(risk["zone_title"])))
    if overview.fields:
        sections.append(overview)

    # --- Section: Frequently Asked Questions (Q -> A as fields) ---
    faqs = Section(heading="Frequently Asked Questions")
    for faq in ((mfd.get("static_content") or {}).get("faqs") or []):
        q = (faq.get("ques") or "").strip()
        a = _faq_answer_text(faq.get("ans"))
        if q and a:
            faqs.fields.append(FactField(label=q, value=a[:1500]))
    if faqs.fields:
        sections.append(faqs)

    # --- Section: About the Fund (prose body) ---
    about_parts = []
    for block in (mfd.get("about") or {}).get("about_fund", []):
        for t in block.get("text", []) if isinstance(block, dict) else []:
            if isinstance(t, dict) and t.get("title"):
                txt = _strip_html(t["title"])
                if txt:
                    about_parts.append(txt)
    if about_parts:
        sections.append(Section(heading="About the Fund",
                                body=" ".join(about_parts)[:MAX_BODY_CHARS]))

    if not sections:
        return None

    scheme_name = (mfd.get("name") or meta.get("scheme_name")
                   or meta["scheme_id"])[:160]
    page_updated = (mfd.get("nav_date") or "")[:40] or _find_page_updated(soup)

    canonical = json.dumps(
        {"n": scheme_name, "u": meta["url"], "s": [
            {"h": s.heading,
             "f": [(f.label, f.value) for f in s.fields],
             "b": s.body[:MAX_BODY_CHARS]}
            for s in sections]},
        sort_keys=True, ensure_ascii=False,
    )
    content_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    return SchemeDoc(
        scheme_id=meta["scheme_id"],
        source_url=meta["url"],
        scheme_name=scheme_name,
        category=meta.get("category", ""),
        page_updated=page_updated or None,
        sections=sections,
        content_hash=content_hash,
    )


# ---------------------------------------------------- HDFC fund pages (JSON)
def _html_to_text(fragment: str) -> str:
    """HTML fragment -> clean text (drops style/script blocks too)."""
    if not fragment:
        return ""
    frag = BeautifulSoup(fragment, "html.parser")
    for tag in frag.find_all(["style", "script"]):
        tag.decompose()
    return re.sub(r"\s+", " ", frag.get_text(" ", strip=True)).strip()


def _hdfc_details(d: dict):
    return d.get("details") or []


def _find_hdfc_detail(d: dict, *keys: str) -> dict | None:
    for item in _hdfc_details(d):
        if isinstance(item, dict) and any(k in item for k in keys):
            return item
    return None


def _parse_as_on(text: str) -> str | None:
    m = re.search(r"as on\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4})", text or "")
    if not m:
        return None
    from datetime import datetime
    raw = m.group(1).replace(",", "").strip()
    try:
        return datetime.strptime(raw, "%B %d %Y").date().isoformat()
    except ValueError:
        return m.group(1)[:40]


def _add_hdfc_field(sec: Section, label: str, value, max_len: int = 800) -> None:
    if value is None:
        return
    v = _html_to_text(str(value)) if "<" in str(value) else re.sub(r"\s+", " ", str(value)).strip()
    if v and v.lower() not in ("none", "null", "n/a", "-"):
        sec.fields.append(FactField(label=label, value=v[:max_len]))


def _extract_from_hdfc(html: str, meta: dict) -> SchemeDoc | None:
    """hdfcfund.com: __NEXT_DATA__ -> pageProps.singleFundResponse.data."""
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return None
    try:
        data = json.loads(tag.string)
        d = data["props"]["pageProps"]["singleFundResponse"]["data"]
    except (KeyError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(d, dict) or "details" not in d:
        return None

    sections: list[Section] = []

    # --- Fund Overview (structured fact fields) ---
    ov_item = _find_hdfc_detail(d, "Overview")
    ov = (ov_item or {}).get("Overview") or {}
    od = ov.get("data") or {} if isinstance(ov, dict) else {}
    facts = Section(heading="Fund Overview")
    aum = f"{od.get('aum', '')} {od.get('aumAsMonth', '')}".strip()
    _add_hdfc_field(facts, "AUM (INR crore)", aum)
    _add_hdfc_field(facts, "Inception Date", od.get("inceptionDate"))
    _add_hdfc_field(facts, "Expense Ratio - Direct Plan (%)", od.get("terDirecct"))
    _add_hdfc_field(facts, "Expense Ratio - Regular Plan (%)", od.get("terRegular"))
    _add_hdfc_field(facts, "Minimum SIP (INR)", od.get("minimumSip"))
    _add_hdfc_field(facts, "Exit Load", od.get("exitLoad"), max_len=1200)
    _add_hdfc_field(facts, "Lock-in Period", od.get("lockInValue"))
    _add_hdfc_field(facts, "Entry Load", od.get("entryLoadValue"))
    risk = od.get("risk") or []
    if risk and isinstance(risk[0], dict) and risk[0].get("name"):
        _add_hdfc_field(facts, "Riskometer", risk[0]["name"])
    if od.get("benchmark"):
        _add_hdfc_field(facts, "Benchmark", ", ".join(map(str, od["benchmark"])))
    _add_hdfc_field(facts, "Suggested For", od.get("suggestedFor"))
    if od.get("sutiableFor"):
        _add_hdfc_field(facts, "Suitable For", ", ".join(map(str, od["sutiableFor"])))
    if od.get("isActive"):
        _add_hdfc_field(facts, "Plan Active", od["isActive"])
    if facts.fields:
        sections.append(facts)

    # --- Fund Manager(s) ---
    mgr_item = _find_hdfc_detail(d, "managers")
    if mgr_item:
        sec = Section(heading="Fund Manager")
        for key in ("managers", "overseasManagers"):
            for m in mgr_item.get(key) or []:
                if not isinstance(m, dict):
                    continue
                name = (m.get("managerName") or "").strip()
                desig = (m.get("desgination") or m.get("designation") or "").strip()
                since = (m.get("since") or "").strip()
                info = _html_to_text(m.get("information") or "")[:600]
                label = name or "Fund Manager"
                value = " ".join(x for x in (desig, since) if x)
                if info:
                    value = f"{value}. {info}".strip(" .")
                if label:
                    sec.fields.append(FactField(label=label, value=value[:800]))
        if sec.fields:
            sections.append(sec)

    # --- Performance (annualized returns) ---
    perf_item = _find_hdfc_detail(d, "performanceData")
    pd = (perf_item or {}).get("performanceData")
    page_updated = None
    if isinstance(pd, dict):
        sec = Section(heading="Performance")
        for key, label in (("annulaisedPer", "Fund Return"),
                           ("benchmarkPer", "Benchmark Return")):
            for row in pd.get(key) or []:
                yr, val = row.get("year"), row.get("value")
                if yr and val:
                    sec.fields.append(FactField(
                        label=f"{label} - {yr}", value=str(val)))
        if sec.fields:
            sections.append(sec)
        page_updated = _parse_as_on(pd.get("bottomInfo") or "")

    # --- Fund Documents (SID / KIM / factsheet / presentation links) ---
    doc_item = _find_hdfc_detail(d, "values", "schemeSummaryFiles")
    if doc_item:
        lines = []
        for v in doc_item.get("values") or []:
            if isinstance(v, dict) and v.get("url"):
                lines.append(f"{v.get('description') or 'Document'}: {v['url']}")
        if lines:
            sections.append(Section(
                heading="Fund Documents",
                body=" | ".join(lines)[:MAX_BODY_CHARS]))

    # --- FAQs ---
    faq_item = _find_hdfc_detail(d, "faqs")
    if faq_item:
        sec = Section(heading="Frequently Asked Questions")
        for f in faq_item.get("faqs") or []:
            if not isinstance(f, dict):
                continue
            q = (f.get("title") or "").strip()
            a = _html_to_text(f.get("description") or "")[:1500]
            if q and a:
                sec.fields.append(FactField(label=q, value=a))
        if sec.fields:
            sections.append(sec)

    # --- About / suitability prose ---
    meta_d = d.get("meta") or {}
    about = _html_to_text(meta_d.get("fundDescription") or "")[:MAX_BODY_CHARS]
    bodies = [about] if about else []
    pl_item = _find_hdfc_detail(d, "productLabelling")
    if pl_item:
        pl = _html_to_text((pl_item.get("productLabelling") or {}).get("values") or "")
        if pl:
            bodies.append(f"Product Labelling: {pl}")
    if bodies:
        sections.append(Section(heading="About the Fund", body=" ".join(bodies)[:MAX_BODY_CHARS]))

    if not sections:
        return None

    scheme_name = (meta_d.get("fundTitle") or (d.get("banner") or {}).get("name")
                   or meta.get("scheme_name") or meta["scheme_id"])[:160]

    canonical = json.dumps(
        {"n": scheme_name, "u": meta["url"], "s": [
            {"h": s.heading,
             "f": [(f.label, f.value) for f in s.fields],
             "b": s.body[:MAX_BODY_CHARS]}
            for s in sections]},
        sort_keys=True, ensure_ascii=False,
    )
    return SchemeDoc(
        scheme_id=meta["scheme_id"],
        source_url=meta["url"],
        scheme_name=scheme_name,
        category=meta.get("category", ""),
        page_updated=page_updated or _find_page_updated(soup),
        sections=sections,
        content_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    )


# --------------------------------------------------------- fallback: DOM path
def _pick_content_root(soup: BeautifulSoup):
    for sel in CONTENT_SELECTORS:
        el = soup.select_one(sel)
        if el is not None and len(el.get_text(strip=True)) > 2000:
            return el
    return soup.body or soup


def _strip_noise(root) -> None:
    for tag in root.find_all(DROP_TAGS):
        tag.decompose()
    for sel in DROP_SELECTORS:
        for el in root.select(sel):
            el.decompose()


def _extract_sections_dom(root) -> list[Section]:
    sections: list[Section] = []
    current = Section(heading="Overview")
    for el in root.descendants:
        name = getattr(el, "name", None)
        if name in HEADING_TAGS:
            text = _clean_text(el)
            if text and len(text) < 120:
                if current.fields or current.body.strip():
                    sections.append(current)
                current = Section(heading=text)
                continue
        if name in ("p", "li", "td", "th", "span", "div"):
            text = _clean_text(el)
            if not text or len(text) < 3 or len(text) > MAX_BODY_CHARS:
                continue
            m = re.match(r"^(.{2,60}?)\s*[:\-–]\s*(.+)$", text)
            if m and FACT_LABEL_RE.search(m.group(1)):
                current.fields.append(FactField(label=m.group(1).strip(" :–-"),
                                                 value=m.group(2).strip()))
            elif name in ("p", "li"):
                current.body = (current.body + " " + text).strip()
    if current.fields or current.body.strip():
        sections.append(current)
    return sections


def _find_scheme_name(soup: BeautifulSoup, fallback: str) -> str:
    h1 = soup.find("h1")
    if h1:
        t = _clean_text(h1)
        if t:
            return t[:160]
    title = soup.title.string if soup.title and soup.title.string else ""
    title = re.sub(r"\s*[-|].*INDmoney.*$", "", title, flags=re.I).strip()
    return (title or fallback)[:160]


def _find_page_updated(soup: BeautifulSoup) -> str | None:
    for meta in soup.find_all("meta"):
        prop = (meta.get("property") or meta.get("name") or "").lower()
        if "modified" in prop or "updated" in prop:
            content = meta.get("content")
            if content:
                return content[:40]
    m = re.search(
        r"(?i)(?:last\s*)?updated[:\s]+([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2})",
        soup.get_text(" ", strip=True)[:20000])
    return m.group(1) if m else None


def _extract_from_dom(html: str, meta: dict) -> SchemeDoc:
    soup = BeautifulSoup(html, "html.parser")
    root = _pick_content_root(soup)
    _strip_noise(root)
    sections = _extract_sections_dom(root)
    # dedupe fields
    for s in sections:
        seen, uniq = set(), []
        for f in s.fields:
            key = f.label.lower()
            if key not in seen and f.value and f.value not in ("–", "-", "N/A"):
                seen.add(key)
                uniq.append(f)
        s.fields = uniq
    scheme_name = _find_scheme_name(soup, meta.get("scheme_name") or meta["scheme_id"])
    page_updated = _find_page_updated(soup)
    canonical = json.dumps(
        {"n": scheme_name, "u": meta["url"], "s": [
            {"h": s.heading,
             "f": [(f.label, f.value) for f in s.fields],
             "b": s.body[:MAX_BODY_CHARS]}
            for s in sections]},
        sort_keys=True, ensure_ascii=False)
    return SchemeDoc(
        scheme_id=meta["scheme_id"], source_url=meta["url"],
        scheme_name=scheme_name, category=meta.get("category", ""),
        page_updated=page_updated, sections=sections,
        content_hash=hashlib.sha256(canonical.encode("utf-8")).hexdigest())


def extract(html: str, meta: dict) -> SchemeDoc:
    """meta: {scheme_id, url, scheme_name?, category}."""
    doc = _extract_from_next_data(html, meta)
    if doc is not None:
        return doc
    doc = _extract_from_hdfc(html, meta)
    if doc is not None:
        return doc
    return _extract_from_dom(html, meta)
