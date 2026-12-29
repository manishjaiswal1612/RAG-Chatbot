"""FastAPI chat service.

Endpoints:
  GET  /                         -> serves the built Next.js frontend when available
  GET  /api/threads              -> list threads
  POST /api/threads              -> create thread
  GET  /api/threads/{id}/messages -> history
  POST /api/chat                 -> {thread_id, message} -> answer payload
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, pipeline, store

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_OUT = BASE_DIR / "frontend" / "out"
FRONTEND_INDEX = FRONTEND_OUT / "index.html"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # The chat service reads sources_registry for the citation allowlist and
    # scheme-name resolution; seed it so a fresh deploy works without the
    # scraper having run on this host first.
    from scraper.registry import seed_registry
    seed_registry(db_path=config.REGISTRY_DB)
    yield


app = FastAPI(title="MF FAQ Assistant", version="0.1.0", lifespan=lifespan)

# Local dev origins always allowed; deployed origins come from CORS_ORIGINS
# (comma-separated, e.g. "https://app.vercel.app"). CORS_ORIGIN_REGEX can
# replace the localhost pattern entirely (e.g. to allow Vercel previews).
_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",")
                 if o.strip()]
_origin_regex = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"https?://(localhost|127[.]0[.]0[.]1)(:[0-9]+)?")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    thread_id: str
    message: str


@app.get("/")
def index():
    if FRONTEND_INDEX.exists():
        return FileResponse(FRONTEND_INDEX)
    return {
        "service": "MF FAQ Assistant",
        "frontend": "frontend/out not built. Run `cd frontend && npm install && npm run dev` for development, or `npm run build` to serve the static export from this API.",
    }


@app.get("/api/threads")
def threads():
    return {"threads": store.list_threads()}


@app.post("/api/threads")
def new_thread():
    return {"thread_id": store.create_thread()}


@app.get("/api/threads/{thread_id}/messages")
def messages(thread_id: str):
    return {"thread_id": thread_id, "messages": store.get_history(thread_id, limit=200)}


@app.post("/api/chat")
def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(400, "empty message")
    if len(req.message) > 2000:
        raise HTTPException(400, "message too long")
    try:
        return pipeline.answer(req.thread_id, req.message.strip())
    except Exception as e:  # noqa: BLE001 - surface safe error to client
        raise HTTPException(500, f"pipeline error: {type(e).__name__}") from e


if FRONTEND_OUT.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_OUT, html=True), name="frontend")
