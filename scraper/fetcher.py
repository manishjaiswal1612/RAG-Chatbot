"""Fetcher: retrieve fully-rendered DOM for each registered URL.

INDMoney pages are JS-heavy, so we use Playwright (headless Chromium).
Falls back gracefully per-URL: a failed page keeps its previous chunks.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from . import config


@dataclass
class FetchResult:
    url: str
    ok: bool
    html: str = ""
    status: int = 0
    error: str = ""


def fetch_all(urls: list[str]) -> list[FetchResult]:
    """Fetch all URLs in one browser session. Requires `playwright` installed."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "playwright is required: pip install playwright && playwright install chromium"
        ) from e

    results: list[FetchResult] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=config.USER_AGENT,
            viewport={"width": 1366, "height": 900},
        )
        page = context.new_page()
        for url in urls:
            results.append(_fetch_one(page, url))
        browser.close()
    return results


def _fetch_one(page, url: str) -> FetchResult:
    last_err = ""
    for attempt in range(1, config.FETCH_RETRIES + 1):
        try:
            resp = page.goto(url, wait_until="networkidle", timeout=config.FETCH_TIMEOUT_MS)
            # Give client-side hydration a moment to render fact sections.
            page.wait_for_timeout(1500)
            html = page.content()
            status = resp.status if resp else 0
            if status == 200 and len(html) > 10_000:
                return FetchResult(url=url, ok=True, html=html, status=status)
            last_err = f"http_status={status} html_len={len(html)}"
        except Exception as e:  # noqa: BLE001 - per-URL isolation
            last_err = f"{type(e).__name__}: {e}"
        time.sleep(config.FETCH_BACKOFF_S * attempt)
    return FetchResult(url=url, ok=False, error=last_err)
