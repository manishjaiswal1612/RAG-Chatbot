"""Configuration for the scraping service.

All values can be overridden via environment variables so the same code
runs locally, in GitHub Actions, or against a hosted vector DB.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DATA_DIR = Path(os.getenv("SCRAPER_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# --- Source registry -------------------------------------------------------
# The 5 curated HDFC fund pages (hdfcfund.com official scheme pages).
# scheme_id is derived from the URL slug; category is informational.
SCHEMES: list[dict] = [
    {"scheme_id": "hdfc-elss-tax-saver-fund", "category": "ELSS",
     "url": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-elss-tax-saver-fund/direct"},
    {"scheme_id": "hdfc-flexi-cap-fund", "category": "Flexi-cap",
     "url": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-flexi-cap-fund/direct"},
    {"scheme_id": "hdfc-mid-cap-fund", "category": "Mid-cap",
     "url": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct"},
    {"scheme_id": "hdfc-focused-fund", "category": "Focused",
     "url": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-focused-fund/direct"},
    {"scheme_id": "hdfc-small-cap-fund", "category": "Small-cap",
     "url": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-small-cap-fund/direct"},
]

# --- Storage ---------------------------------------------------------------
DB_PATH = Path(os.getenv("SCRAPER_DB_PATH", DATA_DIR / "registry.db"))
AUDIT_LOG = DATA_DIR / "audit.log"

# --- Zilliz Cloud (https://cloud.zilliz.com) -------------------------------
# Cluster URI + API key (or "user:password") from the Zilliz console.
ZILLIZ_URI = os.getenv("ZILLIZ_URI", "")
ZILLIZ_TOKEN = os.getenv("ZILLIZ_TOKEN", "")
ZILLIZ_COLLECTION = os.getenv("ZILLIZ_COLLECTION", "mf_faq_chunks")

# --- Embeddings ------------------------------------------------------------
# Local bge-small-en-v1.5 (384-dim) is the default; set EMBEDDING_PROVIDER=openai
# + OPENAI_API_KEY only if a hosted embedding API is preferred.
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local")  # local | openai
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
LOCAL_EMBEDDING_MODEL = os.getenv("LOCAL_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "384"))
EMBEDDING_API_KEY = os.getenv("OPENAI_API_KEY", "")

# --- Fetching --------------------------------------------------------------
FETCH_TIMEOUT_MS = int(os.getenv("FETCH_TIMEOUT_MS", "45000"))
FETCH_RETRIES = int(os.getenv("FETCH_RETRIES", "3"))
FETCH_BACKOFF_S = float(os.getenv("FETCH_BACKOFF_S", "2.0"))
USER_AGENT = os.getenv("SCRAPER_USER_AGENT", "")  # empty = Playwright default

# --- Chunking --------------------------------------------------------------
CHUNK_TOKEN_BUDGET = int(os.getenv("CHUNK_TOKEN_BUDGET", "450"))
CHUNK_OVERLAP_RATIO = float(os.getenv("CHUNK_OVERLAP_RATIO", "0.12"))
# Rough chars-per-token estimate for budget checks (no tokenizer dep).
CHARS_PER_TOKEN = 4
