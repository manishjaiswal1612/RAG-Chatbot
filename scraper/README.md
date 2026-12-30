# Scraper — corpus ingestion service

Implements `rag_architecture.md` §2.3–2.4 and
`chunking_embedding_architecture.md`. Fetches the 5 registered HDFC fund
pages (hdfcfund.com), extracts scheme facts, chunks, embeds with local
`bge-small-en-v1.5`, and upserts into **Zilliz Cloud** (cloud.zilliz.com,
Milvus protocol).
Runs daily at 09:15 IST via GitHub Actions
(`.github/workflows/daily-scrape.yml`).

## Layout

| File | Role |
|---|---|
| `config.py` | URLs, paths, env-driven settings |
| `registry.py` | `sources_registry` + `audit_log` (SQLite) |
| `fetcher.py` | Playwright headless fetch of rendered DOM |
| `extractor.py` | `__NEXT_DATA__` JSON → structured scheme doc (DOM fallback) |
| `chunker.py` | fact-field + section-body chunks with full metadata |
| `embedder.py` | local `bge-small-en-v1.5` via fastembed/ONNX (384-dim, ~100 MB, no torch) |
| `indexer.py` | Zilliz Cloud upsert + stale-chunk pruning |
| `runner.py` | orchestration entry point |

## Setup (local)

```powershell
pip install -r requirements-scraper.txt
playwright install chromium
```

Environment variables (see `config.py` for defaults):

| Var | Purpose |
|---|---|
| `EMBEDDING_PROVIDER` | `local` (default, bge-small-en-v1.5, no key) or `openai` |
| `LOCAL_EMBEDDING_MODEL` | HF model id (default `BAAI/bge-small-en-v1.5`) |
| `OPENAI_API_KEY` | only needed when `EMBEDDING_PROVIDER=openai` |
| `ZILLIZ_URI` / `ZILLIZ_TOKEN` | **required** — cluster URI + API key (or `user:password`) from cloud.zilliz.com |
| `ZILLIZ_COLLECTION` | default `mf_faq_chunks` |
| `SCRAPER_DB_PATH` | registry DB (default `data/registry.db`) |

## Run

```powershell
python -m scraper.runner          # incremental (skips unchanged pages)
python -m scraper.runner --force  # re-process all 5 pages
```

Exit code is non-zero if any page failed, so CI flags bad runs.

Every run appends JSONL events to `data/audit.log` (gitignored): `audit`
rows (`run_start`, per-URL `ok`/`fetch_failed`/`error`, `run_end`) plus
`activity` rows tracing each phase — init, plan, fetch, extract, chunk,
embed, index (upsert + prune). Filter by `run_id` to inspect one run.

## GitHub Actions

- Schedule: `cron: '45 3 * * *'` UTC = **09:15 IST** daily.
- Manual: Actions → "Daily corpus scrape" → Run workflow (optional `force`).
- Required secrets: `ZILLIZ_URI`, `ZILLIZ_TOKEN`.
- Artifacts: `data/audit.log` uploaded per run.

### CI persistence caveat

GitHub runners are ephemeral: `data/registry.db` (content hashes) does
**not** persist between runs, so each run does a full re-scrape of all 10
pages (cheap — fetch dominates; re-embedding is sub-second on CPU).
Zilliz Cloud holds the vectors, so upserts are idempotent by `chunk_id`.
To get hash-diff skipping in CI, persist `registry.db` (e.g., commit to a
`scraper-state` branch or use Actions cache).

## Migrating from the old local Qdrant / Chroma index

Previous vector stores (`data/qdrant`, Chroma Cloud) are no longer used.
After configuring Zilliz credentials, run `python -m scraper.runner
--force` once to populate the collection; the old `data/qdrant` folder
can be deleted.

## Failure behavior

- Per-URL isolation: one failed page never blocks the other nine.
- Failed fetch → previous chunks for that `source_url` remain in Zilliz.
- `extract_empty` (zero facts found) is logged as a possible DOM breakage
  and the page's old chunks are kept.
- Every run writes `run_start` / per-URL / `run_end` rows to `audit_log`.
