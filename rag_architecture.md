# RAG Architecture — Mutual Fund FAQ Assistant (Facts-Only Q&A)

**Reference product context:** INDMoney
**Problem source:** `problem_statement.md`
**Status:** Architecture design document (pre-implementation)

---

## 1. Architecture Overview

The system is a classic Retrieve-Augmented Generation pipeline with three
independent concerns: **ingestion**, **retrieval + guardrails**, and
**generation + citation**. A deterministic rule layer sits in front of the
LLM so that advisory queries never reach generation.

```
┌─────────────────────────────────────────────────────────────────────┐
│                         CLIENT LAYER                                 │
│  Web UI: welcome message · 3 example questions · disclaimer banner   │
│  "Facts-only. No investment advice." · session-only chat               │
│  Recent turns kept in browser memory; sent per request for context     │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTPS / JSON
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      API / CHAT SERVICE (FastAPI)                    │
│                                                                      │
│   POST /api/chat  { message, history? } → { answer, citation, footer } │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │ STAGE 0 — CLASSIFIER / GUARDRAIL (deterministic, pre-LLM)     │   │
│   │  • Facts-only classifier: factual vs advisory/performative    │   │
│   │  • PII filter: reject/redact PAN, Aadhaar, account nos, OTPs, │   │
│   │    emails, phone numbers (never reach LLM or logs)            │   │
│   │  • Advisory → canned refusal template + AMFI/SEBI link        │   │
│   │  • Performance query → redirect template to factsheet link    │   │
│   └──────────────────────────┬───────────────────────────────────┘   │
│                              ▼ (only factual queries proceed)        │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │ STAGE 1 — RETRIEVAL (stateless, request-scoped context)           │   │
│   │  1. Query rewrite (optional light normalization)              │   │
│   │  2. Embed query → dense vector                                │   │
│   │  3. Hybrid search: dense (cosine) + BM25 keyword              │   │
│   │  4. Metadata pre-filter: AMC + scheme allowlist               │   │
│   │  5. Re-rank top-k (cross-encoder), keep top 3–5 chunks        │   │
│   │  6. Relevance gate: if score < threshold → "not found" reply  │   │
│   └──────────────────────────┬───────────────────────────────────┘   │
│                              ▼                                        │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │ STAGE 2 — GENERATION (grounded, constrained LLM call)         │   │
│   │  • Prompt: system instructions (facts-only, ≤3 sentences)     │   │
│   │  • Context = retrieved chunks ONLY; no world knowledge        │   │
│   │  • Forced structured output: answer + source_url +            │   │
│   │    last_updated_date — exactly ONE citation                   │   │
│   │  • If LLM cannot ground answer → decline template             │   │
│   └──────────────────────────┬───────────────────────────────────┘   │
│                              ▼                                        │
│   ┌──────────────────────────────────────────────────────────────┐   │
│   │ STAGE 3 — RESPONSE VALIDATION & FORMATTING                    │   │
│   │  • Verify citation URL is in allowlist of ingested sources    │   │
│   │  • Append footer: "Last updated from sources: <date>"         │   │
│   │  • Enforce ≤3 sentences; strip any advice-shaped language     │   │
│   │  • Return answer without persisting the turn                     │   │
│   └──────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA / STORAGE LAYER                          │
│                                                                      │
│  Zilliz Cloud (cloud.zilliz.com) — hosted vector DB (Milvus)       │
│   collection mf_faq_chunks: id · vector · text · scalar metadata   │
│   (scheme_id · source_url · field_label · section · page_updated · │
│    fetched_at · content_hash)                                      │
│                                                                      │
│  Metadata store (SQLite/Postgres)                                    │
│   schemes · sources_registry (url, allowed, last_crawled, hash)      │
│   threads · messages · audit_log                                     │
│                                                                      │
│  LLM: hosted API (e.g., GPT-4o-mini / Claude Haiku / Gemini Flash)   │
│  Embeddings: bge-small-en-v1.5 (local, 384-dim, sentence-transformers)│
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Corpus Design (per problem statement)

### 2.1 Scope
- **AMC:** HDFC Mutual Fund (all schemes are HDFC schemes).
- **10 schemes** selected, spanning categories: ELSS (tax saver),
  retirement savings, large-cap, Nifty 50 index, focused, flexi-cap,
  mid-cap, corporate bond (debt), gold ETF FoF, and children's fund.
  This exceeds the required 3–5 schemes and gives broad category
  coverage for FAQ queries (expense ratio, exit load, SIP minimum,
  lock-in, riskometer, benchmark, statement downloads).

### 2.2 Source registry — curated allowlist (10 INDMoney scheme pages)
All corpus URLs are INDMoney scheme detail pages (HTML, no PDFs):

| # | Scheme | Category | URL |
|---|---|---|---|
| 1 | HDFC ELSS Tax Saver Fund – Direct Plan Growth | ELSS | `https://www.indmoney.com/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth-option` |
| 2 | HDFC Retirement Savings Fund – Equity Plan Direct | Retirement | `https://www.indmoney.com/mutual-funds/hdfc-retirement-savings-fund-equity-plan-direct-plan-5653` |
| 3 | HDFC Large Cap Fund – Direct Plan Growth | Large-cap | `https://www.indmoney.com/mutual-funds/hdfc-large-cap-fund-direct-plan-growth-option-2989` |
| 4 | HDFC Nifty 50 Index Fund – Direct Plan | Index | `https://www.indmoney.com/mutual-funds/hdfc-nifty-50-index-fund-direct-plan-5532` |
| 5 | HDFC Focused Fund – Direct Plan Growth | Focused | `https://www.indmoney.com/mutual-funds/hdfc-focused-fund-direct-plan-growth-option-2795` |
| 6 | HDFC Flexi Cap Fund – Direct Plan Growth | Flexi-cap | `https://www.indmoney.com/mutual-funds/hdfc-flexi-cap-fund-direct-plan-growth-option-3184` |
| 7 | HDFC Mid Cap Fund – Direct Plan Growth | Mid-cap | `https://www.indmoney.com/mutual-funds/hdfc-mid-cap-fund-direct-plan-growth-option-3097` |
| 8 | HDFC Corporate Bond Fund – Direct Plan Growth | Debt | `https://www.indmoney.com/mutual-funds/hdfc-corporate-bond-fund-direct-plan-growth-option-228` |
| 9 | HDFC Gold ETF Fund of Fund – Direct Plan Growth | Commodity FoF | `https://www.indmoney.com/mutual-funds/hdfc-gold-etf-fund-of-fund-direct-plan-growth-5359` |
| 10 | HDFC Children's Fund – Direct Plan | Solution-oriented | `https://www.indmoney.com/mutual-funds/hdfc-childrens-fund-direct-plan-1000824` |

> **Source-policy note:** the problem statement requires answers sourced
> only from official AMC/AMFI/SEBI pages. INDMoney pages are aggregator/
> distributor pages — acceptable here because INDMoney is the stated
> reference product context and these pages republish scheme facts
> (expense ratio, exit load, SIP minimums, riskometer, benchmark).
> **Decision: citations link directly to the INDMoney scheme page** —
> each response cites exactly one of the 10 registered URLs, validated
> against the allowlist at Stage 3. Factual figures are spot-checked
> against the corresponding HDFC AMC factsheet during ingestion QA to
> compensate for the non-official source.

Every URL is registered in a `sources_registry` table with
`allowed=true/false`. Retrieval is hard-filtered to this registry, so the
model can only ever cite registered sources.

### 2.3 Ingestion pipeline (offline batch — HTML only, no PDFs)
1. **Fetch** — polite crawler (rate-limited, robots.txt-respecting)
   fetching each of the 10 scheme pages. Each page is a single-page app
   in places, so the fetcher must capture the fully rendered DOM
   (headless browser, e.g., Playwright) rather than raw HTML if content
   is JS-injected; fall back to embedded JSON/`__NEXT_DATA__` payloads
   if present.
2. **Extract** — parse the rendered DOM with `BeautifulSoup`/`readability`
   to isolate the scheme-facts region. Target fields per scheme:
   expense ratio, exit load, minimum SIP/lumpsum, lock-in (ELSS/retirement/
   children's), riskometer, benchmark index, AUM, fund manager, and
   statement/download instructions. Preserve section headings as chunk
   context; drop nav, ads, reviews, and "similar funds" widgets.
3. **Chunk** — semantic chunking (~300–500 tokens, 10–15% overlap) with
   **metadata on every chunk**: `scheme_id`, `source_url`,
   `source_type=indmoney_scheme_page`, `document_date`/`page_updated`,
   `section_heading`. One chunk per fact-field where feasible so a query
   like "expense ratio of HDFC flexi cap" retrieves exactly that field.
4. **Embed** — dense embeddings for all chunks.
5. **Index** — upsert into vector DB with metadata filters enabled.
6. **Versioning** — `content_hash` per chunk; periodic re-ingestion diff
   updates only changed pages; `last_crawled`/`page_updated` drives the
   "Last updated from sources" footer date.

Because there are only 10 pages, the whole corpus is small enough that a
full re-crawl each run is cheap; chunk count is expected to be roughly
150–400 chunks.

### 2.4 Scraping service & daily scheduler

**Scraping service** — a standalone batch job (separate from the chat API)
that performs the §2.3 pipeline end-to-end:

```
scraper/
  fetcher.py      # Playwright headless fetch of the 10 registered URLs
  extractor.py    # DOM → structured scheme facts (selectors per section)
  chunker.py      # fact-field-aware chunking + metadata attachment
  embedder.py     # dense embeddings via local bge-small-en-v1.5
  indexer.py      # upsert into vector DB; diff via content_hash
  registry.py     # reads/writes sources_registry (urls, allowed, hashes)
  runner.py       # orchestrates one full ingestion run
```

Behavior per run:
1. Load the 10 URLs from `sources_registry` (single source of truth —
   new schemes are added by registry row, not code change).
2. Fetch each page with Playwright (wait for network idle / fact-section
   selector); capture rendered DOM + HTTP status. On fetch failure,
   keep the previous chunks for that scheme and log a warning — a failed
   scrape must never delete good data.
3. Extract scheme facts; compute `content_hash` per page.
4. Pages whose hash is unchanged → skip re-chunking/re-embedding
   (cheap no-op). Changed pages → re-chunk, re-embed, upsert; stale
   chunks for that `source_url` are deleted after successful upsert.
5. Update `sources_registry.last_crawled` and `page_updated`.
6. Write a run summary to `audit_log` (per-URL status, chunk counts,
   duration) for observability.

**Scheduler** — implemented as a **GitHub Actions scheduled workflow**
that runs the scraping service **once daily at 09:15 AM IST**
(early enough to pick up overnight INDMoney updates before market hours,
and aligned with AMFI's end-of-day data cycle):

- **Workflow**: `.github/workflows/daily-scrape.yml` with a `schedule:`
  cron trigger. GitHub cron is UTC-only, so 09:15 IST = `cron: '45 3 * * *'`
  (03:45 UTC, accounting for the fixed +5:30 offset; no DST in India).
- **Job steps**: checkout → setup Python → restore cached Playwright
  browsers → install deps → `python -m scraper.runner` → on failure,
  open/annotate an issue or send a notification (scrape failures must be
  visible, since there is no on-host monitoring).
- **State**: corpus state lives in the vector DB + `sources_registry`
  (Postgres/SQLite), so the workflow is stateless — each run is a fresh
  container that diffs by `content_hash` and upserts.
- **Credentials**: LLM + vector-DB secrets stored as GitHub Actions
  secrets; embeddings run locally (bge-small) so no embedding key needed.
- **Idempotency:** safe to re-run any time (manual `workflow_dispatch`
  supported); content-hash diffing makes repeat runs cheap.
- **Failure handling:** per-URL try/catch, exponential backoff on
  429/5xx, max 3 attempts; a failed run leaves the previous index
  serving and logs to `audit_log` + workflow failure notification.
- **Timezone:** schedule pinned to 09:15 IST via the UTC cron above;
  store all `fetched_at` timestamps in UTC, render footer dates in IST.

---

## 3. Query Flow Detail

### Stage 0 — Guardrails (before any LLM spend)
- **PII filter**: regex/NER screen for PAN (`[A-Z]{5}[0-9]{4}[A-Z]`),
  Aadhaar (12 digits), account numbers, OTP prompts, emails, phones.
  Matching queries are refused with a privacy-safe template; PII is never
  logged or sent to the LLM.
- **Intent classifier**: a lightweight classifier (small fine-tuned model
  or embedding-similarity against labeled examples) routes each query to:
  - `FACTUAL` → continue to retrieval
  - `ADVISORY` ("should I invest", "which is better", "will it go up")
    → canned refusal: polite facts-only message + relevant AMFI/SEBI
    educational link
  - `PERFORMANCE` (returns, CAGR, "how did it perform") → redirect
    template linking to the official factsheet URL only (no numbers
    generated)
  - `OUT_OF_SCOPE` → polite refusal
- Multi-turn context: follow-ups like "what about its exit load?" are
  resolved against the thread's prior entities (scheme name carried in
  conversation state) before retrieval.

### Stage 1 — Hybrid retrieval
- **Query rewrite**: resolve pronouns/anaphora using last N turns of the
  thread; optionally expand with scheme-name synonyms.
- **Dense search**: embed rewritten query, top-k by cosine similarity.
- **Sparse search**: BM25 keyword match (handles exact terms like
  "SEBI", "expense ratio", "exit load").
- **Fusion**: reciprocal rank fusion (RRF) of the two lists.
- **Metadata pre-filter**: restrict to registered schemes/sources; if the
  query names a scheme, filter to that scheme's chunks first.
- **Re-rank**: cross-encoder re-ranker over fused candidates; keep
  top 3–5 chunks.
- **Relevance gate**: if top score below threshold → respond with a
  "I couldn't find this in official sources" template (still no
  fabrication).

### Stage 2 — Generation
System prompt constraints (enforced by design + post-validation):
- Answer ONLY from provided context; if absent → decline.
- Maximum 3 sentences.
- Exactly ONE citation: the `source_url` of the single best chunk
  (prefer the most specific document — scheme factsheet over generic
  AMC page).
- No advice, no recommendations, no performance numbers, no
  comparisons.
- Output schema (JSON): `{ "answer": "...", "source_url": "...",
  "source_date": "..." }` — structured output / function calling.

Thread context (last 2–3 turns) is included for follow-up coherence, but
retrieval always grounds in fresh chunks, not prior answers.

### Stage 3 — Validation & formatting
- **Citation allowlist check**: `source_url` must be one of the 10
  registered INDMoney scheme-page URLs — it is returned verbatim as the
  user-facing citation link.
- **Footer**: `"Last updated from sources: <max fetched_at of cited
  source>"`.
- **Length check**: >3 sentences → truncate/regenerate once.
- **Advice-language lint**: regex/heuristic check for "you should",
  "I recommend", "better fund" → flag and fall back to refusal template.
- Do not persist `(query, answer, source_url, timestamp)`; chat history is
  intentionally ephemeral.

---

## 4. Ephemeral Chat Context

- There are no server-side threads or saved conversations.
- **Client**: can keep multiple session-only threads in React state with a
  simple switcher; "New chat" starts an empty thread and refresh clears all.
- **Request context**: each `POST /api/chat` sends the current message plus
  the last few user/assistant turns from the active thread so follow-ups and
  pronoun resolution still work without persistence.
- **Server**: validates and trims that request-scoped history, uses it only
  for retrieval/generation context, and stores nothing.
- Concurrency: API is stateless; Zilliz Cloud handles concurrent reads;
  no conversation locks are needed.

---

## 5. Tech Stack (recommended)

| Layer | Choice | Rationale |
|---|---|---|
| API | Python FastAPI | Lightweight, async, easy structured output |
| UI | Streamlit or static HTML+JS | "Minimal interface" requirement; Streamlit fastest for deliverable |
| Vector DB | **Zilliz Cloud** (`pymilvus.MilvusClient` → cluster URI) | Managed hosted Milvus; URI + API token auth |
| Embeddings | `bge-small-en-v1.5` local via sentence-transformers (384-dim) | Free, offline, no API key; HF cache in CI |
| LLM | GPT-4o-mini / Claude Haiku / Gemini Flash | Low cost, reliable JSON mode |
| Re-ranker | `bge-reranker-base` cross-encoder (optional v2) | Improves precision on small corpus |
| Scheduler | GitHub Actions cron (`daily-scrape.yml`, 03:45 UTC = 09:15 IST) | Managed, free for public/small repos, no host dependency |
| Scraper | Python + Playwright + BeautifulSoup | JS-rendered INDMoney pages; no PDFs in scope |
| Storage | SQLite for source registry; chat history ephemeral | Corpus metadata only; no chat persistence |

*Given the tiny corpus (10 HTML pages → ~150–400 chunks), dense retrieval
alone may suffice; hybrid + reranker is a v2 refinement.*

---

## 6. Compliance & Safety Mapping

| Requirement | Mechanism |
|---|---|
| Facts-only, no advice | Stage-0 classifier + prompt constraints + Stage-3 lint + refusal templates |
| Exactly one citation | Structured output schema + allowlist validation |
| Footer with date | Stage-3 formatter using `fetched_at`/`document_date` metadata |
| ≤3 sentences | Prompt + post-check |
| Performance queries | Redirect template to factsheet URL, no generated numbers |
| No PII | Stage-0 PII filter before LLM; nothing stored |
| Official sources only | Hard allowlist metadata filter on retrieval + citation validation |
| Ephemeral chats | Request-scoped history; stateless API; nothing persisted |

---

## 7. Evaluation Plan

- **Golden set**: 30–50 hand-labeled queries covering each FAQ type
  (expense ratio, exit load, SIP minimum, ELSS lock-in, riskometer,
  benchmark, statement download) + advisory/PII/performance negatives.
- **Metrics**: answer correctness (LLM-judge vs. source text), citation
  validity (URL in registry + supports answer), refusal accuracy,
  latency.
- **Regression**: re-run golden set after each corpus re-ingestion
  (i.e., after each daily 09:15 scrape that produced changes).

---

## 8. Known Limitations

- Corpus is narrow (HDFC schemes via 10 INDMoney pages) — queries about
  other AMCs/schemes will hit the relevance gate and decline.
- INDMoney pages update at their own cadence; answers reflect last
  ingestion — footer date communicates this but staleness is possible
  between crawls. DOM structure changes can break extraction selectors.
- Classifier errors could let an advisory query through; Stage-3 lint is
  the second line of defense.
- No personalization (by design — privacy constraint).

---

## 9. Deployment Shape

```
[Browser UI] → [FastAPI service] → [Zilliz Cloud] + [LLM API] + [SQLite/PG]
                  │
[GitHub Actions — daily 09:15 IST]
        │
        └── scraper.runner → Playwright fetch → extract → chunk → embed → upsert (Zilliz Cloud)
```

Single-machine deployment is sufficient for the deliverable; scale-out
only needed if corpus grows beyond ~hundreds of documents. The scraper
and chat service share only the vector DB + metadata store, so either
can be restarted independently.
