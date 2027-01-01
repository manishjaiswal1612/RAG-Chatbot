# Mutual Fund FAQ Assistant (Facts-Only Q&A)

A lightweight RAG-based assistant that answers **factual** questions about
HDFC mutual fund schemes using a curated corpus of 5 official HDFC fund
pages (hdfcfund.com). No investment advice, opinions, or recommendations —
every answer carries exactly one source link and a "Last updated from
sources" footer.

## Setup

```powershell
# 1. Install dependencies (scraper + chat service)
pip install -r requirements-scraper.txt -r requirements-chat.txt
playwright install chromium

# 2. Configure environment (see .env.example)
#    Embeddings: local bge-small-en-v1.5 — no key needed (default).
#    LLM answers: set LLM_PROVIDER=gemini + GEMINI_API_KEY (free tier)
#    or LLM_PROVIDER=openai + OPENAI_API_KEY in .env; without a key the
#    service returns the top retrieved passage verbatim (safe fallback).
# Zilliz Cloud (required): cluster URI + API key from https://cloud.zilliz.com
setx ZILLIZ_URI "https://your-cluster.api.region.zillizcloud.com"
setx ZILLIZ_TOKEN "your-api-key-or-user:password"

# 3. Build the corpus (run once, then daily via GitHub Actions)
python -m scraper.runner

# 4. Start the API service
.venv\Scripts\python -m uvicorn chatbot.app:app --port 8000

# 5. Run the Next.js frontend (requires Node.js 20.9+)
cd frontend
npm install
npm run dev
# Open http://localhost:3000 (API calls go to http://localhost:8000)
# If the API is on another host/port, set NEXT_PUBLIC_API_URL first.
```

For a single-port deployment, build the static frontend export and restart
the API — FastAPI will serve `frontend/out` at `http://localhost:8000`:

```powershell
cd frontend
npm run build
cd ..
.venv\Scripts\python -m uvicorn chatbot.app:app --port 8000
```

## Tests & eval

```powershell
# Unit tests (no network/LLM needed)
pip install -r requirements-dev.txt
python -m pytest tests -q

# Golden-set eval against live corpus + Zilliz + LLM
python -m evals.run_eval          # add --json for a report
```

## Selected AMC & schemes

**AMC:** HDFC Mutual Fund · **5 schemes** (official hdfcfund.com pages):

| Scheme | Category |
|---|---|
| HDFC ELSS Tax Saver Fund | ELSS |
| HDFC Flexi Cap Fund | Flexi-cap |
| HDFC Mid Cap Fund | Mid-cap |
| HDFC Focused Fund | Focused |
| HDFC Small Cap Fund | Small-cap |

## Architecture overview

See `rag_architecture.md` for the full design. In short:

```
User → UI (frontend/, Next.js) → FastAPI (chatbot/app.py)
          │
          ├─ Stage 0 guardrails: PII filter + intent classifier
          │    (advisory/performance queries refused before LLM)
          ├─ Stage 1 retrieval: embed query → Zilliz Cloud (scheme-filtered)
          │    → relevance threshold gate
          ├─ Stage 2 generation: LLM, JSON-only, ≤3 sentences,
          │    exactly one citation
          └─ Stage 3 validation: citation allowlist check,
               "Last updated" footer, advice-language lint

Corpus: scraper/ (Playwright fetch → extract → chunk → embed → Zilliz Cloud)
Schedule: GitHub Actions daily 09:15 IST (.github/workflows/daily-scrape.yml)
Details: chunking_embedding_architecture.md
```

## Project layout

```
chatbot/    Stage 0-3 pipeline + FastAPI app
scraper/    Ingestion service (fetch/extract/chunk/embed/index/runner)
frontend/   Next.js dark-themed chat UI (App Router + Tailwind)
tests/      Unit tests (pytest) — guardrails, chunker, validator
evals/      Golden-set regression harness (20 cases)
.github/    Scheduled scrape workflow
data/       Runtime artifacts (registry.db and other local state) — gitignored
```

## Disclaimer snippet

> **Facts-only. No investment advice.**

Displayed persistently in the UI header; enforced by guardrails
(classifier + refusal templates) and Stage-3 answer linting.

## Chat history

Chats are ephemeral by design. The UI can keep multiple session-only
threads in browser memory and sends only the recent turns needed for
follow-up context with each `/api/chat` request. The API does not persist
threads or messages, and refreshing the page clears them.

## Known limitations

- Corpus covers only the 5 registered HDFC schemes — other AMCs/schemes
  get a polite "not found" reply.
- Sources are official HDFC Mutual Fund pages (hdfcfund.com); cited
  figures are spot-checked against HDFC factsheets during ingestion QA.
- Facts reflect the last successful scrape (daily 09:15 IST); the footer
  shows the source date.
- hdfcfund.com DOM/JSON changes can break extraction — monitored via
  `extract_empty` audit entries.
- No personalization and no PII stored, by design.
