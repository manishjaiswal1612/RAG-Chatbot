# Deployment Plan — MF FAQ RAG Assistant

Target topology:

```
User ──► Vercel (Next.js static export, frontend/)
            │  HTTPS fetch to NEXT_PUBLIC_API_URL
            ▼
        Render Web Service (FastAPI, chatbot/app.py)
            │  pymilvus ──► Zilliz Cloud (mf_faq_chunks)
            │  fastembed/ONNX (local bge-small-en-v1.5, query embedding)
            │  LLM_PROVIDER=gemini ──► Google Gemini API
            │  SQLite: chat.db (threads/messages) + registry.db (source allowlist)
            ▲
GitHub Actions (.github/workflows/daily-scrape.yml, 09:15 IST daily)
            │  Playwright fetch → extract → chunk → embed → upsert Zilliz
            └── same Zilliz collection; writes data/audit.log artifact
```

The scraper stays on GitHub Actions (already implemented). The chat backend
goes on Render. The frontend goes on Vercel as a static export
(`output: "export"` in `frontend/next.config.ts`).

---

## 1. Components

| Component | Host | Entry point | Notes |
|---|---|---|---|
| Scheduler / ingestion | GitHub Actions | `python -m scraper.runner` | `.github/workflows/daily-scrape.yml`; manual `workflow_dispatch` with `force` |
| Backend API | Render Web Service | `uvicorn chatbot.app:app --host 0.0.0.0 --port $PORT` | Python 3.11+; serves `/api/*` |
| Frontend | Vercel | `npm run build` in `frontend/` | Static export → `frontend/out` |
| Vector DB | Zilliz Cloud | `mf_faq_chunks` collection | Shared by scraper (writer) and backend (reader) |
| LLM | Google Gemini | OpenAI-compatible endpoint | `LLM_PROVIDER=gemini` |

---

## 2. Required code/config changes BEFORE deploying

These are gaps that will break or degrade the deployed app if skipped.

### 2.1 CORS must allow the Vercel origin — DONE in code

`chatbot/app.py` now reads `CORS_ORIGINS` (comma-separated) at startup and
keeps the localhost regex for dev. On Render, set:

```
CORS_ORIGINS=https://<app>.vercel.app
```

For Vercel preview deployments, either add each preview URL to
`CORS_ORIGINS`, or set `CORS_ORIGIN_REGEX=https://.*\.vercel\.app` (this
replaces the localhost regex — fine on the deployed service).

### 2.2 `registry.db` must exist on Render — DONE in code

`chatbot/retrieval.py` reads `sources_registry` from `REGISTRY_DB_PATH`
for two things:

- `validator.py` → `allowed_source_urls()`: **if the DB is missing the
  allowlist is empty and EVERY answer is declined** with the not-found
  reply. Citations will never appear.
- `_rewrite_query()`: scheme display names for follow-up questions
  ("what about its exit load?"). Without it, anaphora resolution degrades.

The app now seeds the registry automatically at startup: `app.py`'s
lifespan calls `scraper.registry.seed_registry(db_path=config.REGISTRY_DB)`
— a static INSERT OR IGNORE of the 10 curated schemes, no network needed.
If you override `REGISTRY_DB_PATH`, the seed follows it automatically.

### 2.3 `chat.db` persistence decision

`chatbot/store.py` uses SQLite at `CHAT_DB_PATH` (default `./data/chat.db`).
Render's free/starter instances have an **ephemeral filesystem** — every
deploy or restart wipes chat history. Options:

- **Accept it** for a demo (threads reset on redeploy).
- **Render paid instance + persistent disk** mounted at e.g. `/var/data`,
  with `CHAT_DATA_DIR=/var/data` (disk must be attached to the service).
- **Later:** migrate `store.py` to Postgres (Neon/Supabase/Render PG).

### 2.4 Instance sizing — free tier is viable via fastembed/ONNX

Query embedding uses `fastembed` (ONNX Runtime) with
`BAAI/bge-small-en-v1.5` (384-dim, L2-normalized) — no torch. Runtime
footprint is ~300 MB, so **Render's free instance (512 MB) works**.
`render.yaml` ships with `plan: free`.

Trade-offs of the free tier:

- **Cold starts**: the service sleeps after ~15 min idle; the first
  request takes ~30–60 s while the ONNX model loads (and ~30 s extra on
  a fresh deploy while the ~130 MB model downloads to the ephemeral
  filesystem).
- **No persistent disk on free** → `chat.db` resets on every deploy
  (see §2.3).
- The embedding provider **must stay `local`** — vectors must match the
  384-dim bge model used by the scraper at ingestion time. Do not switch
  the backend to OpenAI embeddings without re-ingesting the corpus with
  the same provider/dimension.

### 2.5 Vercel env var is build-time

`NEXT_PUBLIC_API_URL` is inlined into the static bundle at build time.
Set it **before** the first build, and trigger a redeploy after changing
it. In production builds `API_BASE` falls back to `""` (same-origin),
which would hit Vercel, not Render — so the env var is mandatory.

---

## 3. GitHub Actions — scheduler (already built, needs secrets)

Workflow: `.github/workflows/daily-scrape.yml`
(cron `45 3 * * *` UTC = 09:15 IST, plus manual `workflow_dispatch`).

Setup:

1. Repo → **Settings → Secrets and variables → Actions** → add:
   - `ZILLIZ_URI` — cluster URI from cloud.zilliz.com
   - `ZILLIZ_TOKEN` — API key (or `user:password`)
2. Push the repo; the workflow runs on schedule automatically.
3. Manual run: **Actions → "Daily corpus scrape" → Run workflow**
   (tick `force` to reprocess all 10 pages ignoring content hash).

Behavior notes (already documented in `scraper/README.md`):

- Runners are ephemeral → `registry.db` doesn't persist → every run is a
  **full re-scrape of all 10 pages** (~7 min observed locally; Actions
  should be similar). Upserts are idempotent by `chunk_id`.
- Per-URL isolation: one failed page keeps its previous chunks; the job
  exits non-zero if any page fails.
- Artifact `scrape-audit-<run_id>` uploads `data/audit.log` — the JSONL
  activity log (init → plan → fetch → extract → chunk → embed → index →
  audit run_end) added in this workspace.
- Cron on GitHub Actions can be delayed a few minutes under load —
  acceptable for a daily corpus refresh.

---

## 4. Render — backend

### 4.1 Create the service

**Option A — blueprint (recommended):** a `render.yaml` is committed at the
repo root. Render dashboard → **New → Blueprint** → connect the repo →
apply. It pre-fills the Python runtime, build/start commands, health
check, env vars (secrets prompted), `plan: free`, and commented-out
persistent-disk config. Just fill in the `sync: false` secrets.

**Option B — manual:** Render dashboard → **New → Web Service** → connect
the GitHub repo, then set:

- **Name:** e.g. `mf-faq-api`
- **Root Directory:** leave blank (repo root — `chatbot/` is a package
  at root level)
- **Runtime:** Python 3 (3.11/3.12)
- **Build Command:** `pip install -r requirements-chat.txt`
- **Start Command:**
  ```bash
  uvicorn chatbot.app:app --host 0.0.0.0 --port $PORT
  ```
  (registry seeding happens automatically in the app lifespan — §2.2)
- **Instance type:** Free is sufficient (fastembed/ONNX) — see §2.4
- **Health Check Path:** `/api/threads` (returns 200 JSON)

### 4.2 Environment variables (Render → Environment)

| Var | Value | Required |
|---|---|---|
| `ZILLIZ_URI` | same as GitHub secret | yes |
| `ZILLIZ_TOKEN` | same as GitHub secret | yes |
| `ZILLIZ_COLLECTION` | `mf_faq_chunks` | yes |
| `LLM_PROVIDER` | `gemini` | yes |
| `GEMINI_API_KEY` | Gemini API key | yes |
| `EMBEDDING_PROVIDER` | `local` | yes (must match scraper) |
| `LOCAL_EMBEDDING_MODEL`/`EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | default OK |
| `CORS_ORIGINS` | `https://<app>.vercel.app` | yes |
| `CORS_ORIGIN_REGEX` | e.g. `https://.*\.vercel\.app` for preview deploys | optional |
| `CHAT_DATA_DIR` | `/var/data` only if a persistent disk is attached | optional |
| `RETRIEVAL_TOP_K` / `RELEVANCE_THRESHOLD` / `HISTORY_TURNS` | defaults (5 / 0.55 / 3) | optional |

Note: Render injects `PORT`; the start command uses `$PORT`.

### 4.3 Verify backend

```bash
curl https://<service>.onrender.com/api/threads          # {"threads": []}
curl -X POST https://<service>.onrender.com/api/threads  # -> thread_id
curl -X POST https://<service>.onrender.com/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"thread_id":"<id>","message":"What is the expense ratio of HDFC Flexi Cap?"}'
# expect: answer + citation_url + footer (NOT the declined not-found reply)
```

If every answer returns the not-found reply, `registry.db` wasn't seeded —
check §2.2.

---

## 5. Vercel — frontend

### 5.1 Project settings

1. Vercel → **Add New → Project** → import the repo.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Next.js
   - **Build Command:** `npm run build` (default)
   - **Output Directory:** `out` — Vercel detects `output: "export"`
     automatically; set it manually only if the dashboard asks.
3. **Environment Variables** (Project → Settings → Environment Variables,
   apply to Production + Preview):
   - `NEXT_PUBLIC_API_URL` = `https://<service>.onrender.com`
4. Deploy.

### 5.2 Verify frontend

- Open `https://<app>.vercel.app` → new chat works, sidebar lists threads.
- Browser devtools → Network: `/api/*` calls go to the Render URL, no
  CORS errors in Console.
- Send "What is the expense ratio of HDFC Flexi Cap?" → answer with
  citation link to indmoney.com.

---

## 6. End-to-end verification checklist

- [ ] GitHub Actions secret `ZILLIZ_URI`/`ZILLIZ_TOKEN` set; manual
      "Daily corpus scrape" run green; `data/audit.log` artifact present
      with `run_end ... failures=0`
- [ ] Render `/api/threads` returns 200; `/api/chat` returns a real
      answer with `citation_url` (not the declined template)
- [ ] Vercel UI loads, threads persist across reload **if** a persistent
      disk was configured (otherwise they reset on redeploy — expected)
- [ ] CORS: no browser console errors when the Vercel origin calls Render
- [ ] Follow-up anaphora works: ask about a scheme, then "what about its
      exit load?" in the same thread

---

## 7. Operations

| Concern | Where to look / what to do |
|---|---|
| Scraper run logs | GitHub Actions run log (stdout) + `data/audit.log` artifact (JSONL phases) |
| Backend logs | Render dashboard → service → Logs (uvicorn access + errors) |
| Backend health | Render health check `/api/threads`; free tier cold starts ~50 s on first request |
| Corpus freshness | Zilliz `fetched_at`/`page_updated` in citations; `sources_registry.last_crawled` in `registry.db` |
| Redeploys | Vercel: push to `main` auto-deploys; Render: auto-deploy on push if enabled |
| Rollback | Vercel: promote previous deployment; Render: rollback to previous deploy; corpus: re-run scraper `--force` |
| Secrets rotation | Update GitHub secrets + Render env vars together — Zilliz creds are shared |

### Known limitations to revisit later

- **Chat history is ephemeral** unless a Render disk or Postgres migration
  happens (§2.3).
- **GitHub Actions does a full re-scrape every run** (~10 pages, cheap but
  ~7 min). To get hash-diff skipping in CI, persist `data/registry.db`
  via Actions cache or a state branch.
- **Free Render tier cold starts** (~30–60 s) will make the first chat
  request after idle time slow; the model load dominates.
- **Single-region**: Vercel edge + Render region + Zilliz cluster region —
  pick a Render region close to the Zilliz cluster for lowest latency.
- If the frontend is ever served by Render instead (`frontend/out` is
  already mounted by `app.py` when built), `NEXT_PUBLIC_API_URL` can be
  omitted and CORS becomes unnecessary — useful as a fallback deploy.
