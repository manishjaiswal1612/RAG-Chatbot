"""Chat service configuration (env-overridable)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DATA_DIR = Path(os.getenv("CHAT_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# --- Storage ---------------------------------------------------------------
# Shares the scraper's registry DB for the source allowlist by default.
REGISTRY_DB = Path(os.getenv("REGISTRY_DB_PATH",
                             BASE_DIR / "data" / "registry.db"))
CHAT_DB = Path(os.getenv("CHAT_DB_PATH", DATA_DIR / "chat.db"))

# --- Zilliz Cloud (https://cloud.zilliz.com) — must match scraper's collection
ZILLIZ_URI = os.getenv("ZILLIZ_URI", "")
ZILLIZ_TOKEN = os.getenv("ZILLIZ_TOKEN", "")
ZILLIZ_COLLECTION = os.getenv("ZILLIZ_COLLECTION", "mf_faq_chunks")

RETRIEVAL_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "5"))
# Cosine similarity floor; below -> "not found" reply (no fabrication).
RELEVANCE_THRESHOLD = float(os.getenv("RELEVANCE_THRESHOLD", "0.55"))
HISTORY_TURNS = int(os.getenv("HISTORY_TURNS", "3"))

# --- LLM -------------------------------------------------------------------
# LLM_PROVIDER: "openai" (default) or "gemini" (free tier, OpenAI-compatible API)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")
if LLM_PROVIDER == "gemini":
    LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL",
                             "https://generativelanguage.googleapis.com/v1beta/openai")
    LLM_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
else:
    LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    LLM_API_KEY = os.getenv("OPENAI_API_KEY", "")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))

# --- Embeddings (shared with scraper) --------------------------------------
# Local bge-small-en-v1.5 via fastembed/ONNX (384-dim) is the default; must
# match the model used at ingestion time or retrieval vectors won't align.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local")  # local | openai
EMBEDDING_API_KEY = os.getenv("OPENAI_API_KEY", "")

# --- Refusal / redirect links (official educational sources) ---------------
AMFI_EDUCATION_URL = "https://www.amfiindia.com/investor/knowledge-center-centre.html"
SEBI_INVESTOR_URL = "https://www.sebi.gov.in/sebiweb/other/OtherAction.do?doRecognisedFpi=yes&intmId=14"
