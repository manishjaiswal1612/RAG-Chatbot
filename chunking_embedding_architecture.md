# Chunking & Embedding Architecture — Mutual Fund FAQ Assistant

**Scope:** how extracted INDMoney scheme-page content becomes retrievable
vector chunks. Companion to `rag_architecture.md` (see §2.3–2.4).

**Corpus:** 10 HDFC scheme pages → expected ~150–400 chunks.

---

## 1. Pipeline Position

```
fetcher.py → extractor.py → [CHUNKING] → [EMBEDDING] → indexer.py → Zilliz Cloud
                              ▲ this document
```

Inputs: clean per-page structured text + section headings (from
`extractor.py`).
Outputs: vector-indexed chunks, each carrying full provenance metadata.

---

## 2. Design Goals

| Goal | Why |
|---|---|
| One fact ≈ one chunk | Queries are atomic ("expense ratio?", "exit load?"); a dedicated chunk per fact-field gives the highest retrieval precision |
| Preserve provenance on every chunk | Citation URL + section + date must survive to Stage 3 |
| Deterministic & idempotent | Same page content → same chunks → same IDs; daily re-runs are cheap diffs |
| Scheme isolation | `scheme_id` metadata filter prevents cross-scheme contamination ("HDFC flexi cap expense ratio" must never return mid-cap data) |
| Embedding-model stability | Fixed model + fixed dimensions; versioned so re-embedding is deliberate, not accidental |

---

## 3. Input: Extracted Page Structure

`extractor.py` emits, per scheme page, a normalized document:

```json
{
  "scheme_id": "hdfc-flexi-cap-fund-direct-plan-growth",
  "source_url": "https://www.indmoney.com/mutual-funds/hdfc-flexi-cap-fund-direct-plan-growth-option-3184",
  "scheme_name": "HDFC Flexi Cap Fund – Direct Plan – Growth",
  "category": "Flexi-cap",
  "page_updated": "2026-12-20",
  "sections": [
    {
      "heading": "Key Facts",
      "fields": [
        {"label": "Expense Ratio", "value": "0.82%"},
        {"label": "Exit Load", "value": "1% if redeemed within 1 year"},
        {"label": "Minimum SIP", "value": "₹500"},
        {"label": "Riskometer", "value": "Very High"},
        {"label": "Benchmark", "value": "Nifty 500 TRI"}
      ]
    },
    { "heading": "About the Fund", "body": "..." },
    { "heading": "How to download statement", "body": "..." }
  ]
}
```

Two content shapes exist and are chunked differently (§4.1, §4.2).

---

## 4. Chunking Strategy

### 4.1 Fact-field chunks (primary — highest value)

Each labeled fact becomes its own chunk so single-fact queries retrieve
exactly one tight context:

```
chunk_text = "HDFC Flexi Cap Fund (Direct Plan – Growth): Expense Ratio = 0.82%"
```

- **Rationale:** embedding a bare "0.82%" is meaningless; prepending
  scheme name + field label makes the vector semantically complete.
- Covers: expense ratio, exit load, minimum SIP/lumpsum, lock-in period,
  riskometer, benchmark, AUM, fund manager, inception date, tax
  treatment notes.
- Expected: ~8–15 fact chunks per scheme → ~80–150 total.

### 4.2 Section-body chunks (secondary — for process/how-to queries)

Prose sections ("How to download account statement", "About the fund",
"Risk factors") are chunked by section:

- Split on `##`-level headings; a section exceeding the token budget is
  split further with 10–15% overlap at sentence boundaries.
- Each chunk is prefixed with context header:
  `"[HDFC Flexi Cap Fund – Direct Plan Growth | Section: How to download statement]"`
- Budget: **300–500 tokens** per chunk (~200–350 words).
- Expected: ~5–15 chunks per scheme → ~50–150 total.

### 4.3 What is NOT chunked

- Nav, footer, ads, reviews, "similar funds" carousels, performance
  charts/return tables (performance data is out of scope — queries get
  the factsheet redirect instead).
- Raw HTML, scripts, image alt-text noise.

### 4.4 Chunk identity & versioning

```
chunk_id = sha256(source_url + section_heading + field_label + chunk_index)[:16]
```

- Deterministic → re-scraping unchanged content reproduces identical IDs.
- Page-level `content_hash` (sha256 of normalized extracted text) gates
  the whole page: unchanged → skip re-chunk entirely.
- On change: delete all chunks where `source_url = <page>` that are not
  in the new ID set, then upsert new/changed ones (upsert is keyed on
  `chunk_id`; Milvus `upsert` overwrites by primary key.

---

## 5. Chunk Metadata Schema

Every chunk carries this payload (stored in the Zilliz Cloud collection
as vector + scalar fields + text, and mirrored in
the metadata store for audit):

| Field | Type | Example | Used for |
|---|---|---|---|
| `chunk_id` | string (PK) | `a3f9c1...` | upsert/dedup key |
| `scheme_id` | string | `hdfc-flexi-cap-fund` | metadata pre-filter |
| `scheme_name` | string | `HDFC Flexi Cap Fund` | query-time display |
| `source_url` | string (URL) | `https://www.indmoney.com/...` | citation (Stage 3) |
| `source_type` | enum | `indmoney_scheme_page` | registry validation |
| `section_heading` | string | `Key Facts` | rerank context |
| `field_label` | string\|null | `Expense Ratio` | exact-field retrieval |
| `chunk_kind` | enum | `fact_field` \| `section_body` | filtering/rerank |
| `page_updated` | date | `2026-12-20` | "Last updated" footer |
| `fetched_at` | datetime (UTC) | `2026-12-27T03:45:12Z` | staleness tracking |
| `content_hash` | string | `b71e...` | change detection |
| `token_count` | int | `42` | QA/analytics |

Indexes/payload indexes created on: `scheme_id`, `source_url`,
`chunk_kind`, `field_label` (filterable); `source_url` also used for the
daily diff-delete.

---

## 6. Embedding Design

### 6.1 Model choice

| Option | Dim | Notes |
|---|---|---|
| **`bge-small-en-v1.5` (local, sentence-transformers) — SELECTED** | 384 | Free, runs offline in scraper + chat service, no API key/cost, strong retrieval quality for a small corpus |
| `text-embedding-3-small` (OpenAI) | 1536 | Alternative if a hosted embedding API is preferred later |
| `all-MiniLM-L6-v2` (local) | 384 | Lighter/faster fallback if load time matters |

**Decision:** `BAAI/bge-small-en-v1.5` via `sentence-transformers`,
`normalize_embeddings=True`. Runs locally everywhere (dev machine,
GitHub Actions runner, chat service) — no embedding API costs or keys.
Changing models later = full re-ingest (new collection, dim 384).

### 6.2 What gets embedded

- The **full rendered `chunk_text`** (including the
  `[Scheme | Field]` prefix) — never the bare value.
- Query side uses the **same model, same prefix convention**: queries
  are embedded raw (no prefix), which is fine since the doc-side prefix
  only adds disambiguating context.

### 6.3 Vector storage

- **Zilliz Cloud** collection `mf_faq_chunks` (cloud.zilliz.com, Milvus
  protocol via `pymilvus.MilvusClient`), **dim 384** (bge-small-en-v1.5),
  **IP metric** — embeddings are L2-normalized so inner product equals
  cosine similarity. Auth: cluster `ZILLIZ_URI` + `ZILLIZ_TOKEN`
  (API key or `user:password`).
- One entity per chunk: `id = chunk_id` (VARCHAR PK), `vector`,
  `text` (chunk text, VARCHAR), and §5 schema fields as scalar columns
  (`scheme_id`, `source_url`, `field_label`, `section_heading`,
  `page_updated`, `fetched_at`, `content_hash`, `chunk_kind`,
  `scheme_name`, `source_type`, `token_count`). AUTOINDEX scalar indexes
  on the filter fields (`scheme_id`, `source_url`, `source_type`,
  `chunk_kind`); retrieval filters via Milvus boolean expressions.

### 6.4 Re-embedding policy

- **Never** re-embed unchanged chunks (content-hash gate).
- Model change = full re-ingest: bump `embedding_model` +
  `embedding_version` fields, drop & recreate collection. Recorded in
  `audit_log`.
- Batch embed all chunks of a page in one API call per page (10 calls
  per run — trivially cheap).

---

## 7. Worked Example

Input fact: `{scheme: "HDFC ELSS Tax Saver Fund", field: "Lock-in Period", value: "3 years"}`

```
chunk_text  = "HDFC ELSS Tax Saver Fund – Direct Plan Growth: Lock-in Period = 3 years (tax-saving benefit under Section 80C)"
chunk_id    = sha256(url + "Key Facts" + "Lock-in Period" + "0")[:16]
payload     = { scheme_id: "hdfc-elss-tax-saver", field_label: "Lock-in Period",
                chunk_kind: "fact_field", source_url: <page url>, ... }
embedding   = text-embedding-3-small(chunk_text)   # 1536-dim
```

Query "What is the lock-in for HDFC ELSS?" → embeds to a vector nearest
this chunk (lock-in phrasing aligns; `scheme_id` filter already narrowed
to ELSS page chunks) → top-1 retrieval → LLM answers "3 years" with the
INDMoney ELSS page citation.

---

## 8. Failure & Edge Cases

| Case | Handling |
|---|---|
| Page fetch/extract fails | Keep prior chunks for that `source_url`; log warning; run continues for other 9 pages |
| Extracted page has zero fact fields | Skip chunking, flag in `audit_log` (possible DOM breakage) |
| Duplicate field labels within a page | Disambiguate with `chunk_index`; keep both, retrieval picks best |
| Field value missing/"–" | Do not create a chunk (absent data ≠ retrievable data) |
| Section > token budget | Sentence-boundary split with 10–15% overlap; prefix repeated on each piece |
| Embedding API failure mid-run | Retry w/ backoff (3×); abort run before indexer step → old index intact |
| INDMoney DOM restructure | Extraction selectors break → zero-field detection → alert; manual selector update required |

---

## 9. Cost & Performance Estimate

- Corpus: ~200 chunks × ~60 tokens avg ≈ **12K tokens** — local
  bge-small inference costs nothing; daily re-embed of changed pages is
  sub-second on CPU.
- Retrieval: single Zilliz Cloud filtered vector search, <100ms typical —
  no re-ranking needed at this corpus size (cross-encoder is v2 optional).

---

## 10. Testing the Chunker

- **Golden extraction fixture**: save one rendered DOM snapshot per
  scheme (or extracted JSON) as test fixtures.
- **Unit tests**: chunk-count bounds per scheme, every chunk has all §5
  metadata fields, fact-field chunks contain `label = value` pattern,
  no chunk exceeds token budget.
- **Retrieval smoke test**: embed the 8 canonical FAQ queries
  (expense ratio, exit load, SIP min, ELSS lock-in, riskometer,
  benchmark, statement download) and assert top-1 hits the expected
  scheme + field.
