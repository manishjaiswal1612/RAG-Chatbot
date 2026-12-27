"""FastAPI chat service.

Endpoints:
  GET  /               -> serves the minimal chat UI (ui/index.html)
  GET  /api/threads    -> list threads
  POST /api/threads    -> create thread
  GET  /api/threads/{id}/messages -> history
  POST /api/chat       -> {thread_id, message} -> answer payload
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import pipeline, store

BASE_DIR = Path(__file__).resolve().parent.parent
UI_FILE = BASE_DIR / "ui" / "index.html"
TEST_FILE = BASE_DIR / "ui" / "test.html"

app = FastAPI(title="MF FAQ Assistant", version="0.1.0")


class ChatRequest(BaseModel):
    thread_id: str
    message: str


@app.get("/")
def index():
    if UI_FILE.exists():
        return FileResponse(UI_FILE)
    return {"service": "MF FAQ Assistant", "ui": "ui/index.html missing"}


@app.get("/test")
def test_page():
    if TEST_FILE.exists():
        return FileResponse(TEST_FILE)
    raise HTTPException(404, "ui/test.html missing")


@app.get("/ui/{filename}")
def ui_asset(filename: str):
    # Serve static UI assets (css/js) referenced by the pages.
    from fastapi.responses import FileResponse as FR
    safe = Path(filename).name  # strip any path traversal
    f = BASE_DIR / "ui" / safe
    if f.exists() and f.suffix in {".css", ".js"}:
        return FR(f)
    raise HTTPException(404, "not found")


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
