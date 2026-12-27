"""Chat thread + message persistence (SQLite)."""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS threads (
    thread_id   TEXT PRIMARY KEY,
    title       TEXT,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id   TEXT NOT NULL REFERENCES threads(thread_id),
    role        TEXT NOT NULL,           -- user | assistant
    content     TEXT NOT NULL,
    source_url  TEXT,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id, id);
"""


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.CHAT_DB)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_thread(title: str = "New chat") -> str:
    tid = uuid.uuid4().hex
    with _conn() as conn:
        conn.execute(
            "INSERT INTO threads (thread_id, title, created_at) VALUES (?, ?, ?)",
            (tid, title[:80], _now()),
        )
    return tid


def ensure_thread(thread_id: str) -> None:
    """Create the thread row if missing (idempotent)."""
    with _conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO threads (thread_id, title, created_at)"
            " VALUES (?, 'New chat', ?)",
            (thread_id, _now()),
        )


def list_threads() -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT t.thread_id, t.title, t.created_at, "
            "(SELECT content FROM messages m WHERE m.thread_id = t.thread_id "
            " ORDER BY m.id DESC LIMIT 1) AS last_message "
            "FROM threads t ORDER BY t.created_at DESC LIMIT 50"
        ).fetchall()
    return [dict(r) for r in rows]


def get_history(thread_id: str, limit: int = config.HISTORY_TURNS) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE thread_id = ? "
            "ORDER BY id DESC LIMIT ?", (thread_id, limit * 2)
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def add_message(thread_id: str, role: str, content: str,
                source_url: str | None = None) -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT INTO messages (thread_id, role, content, source_url, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (thread_id, role, content, source_url, _now()),
        )
        if role == "user":
            conn.execute(
                "UPDATE threads SET title = ? WHERE thread_id = ? AND title = 'New chat'",
                (content[:60], thread_id),
            )
