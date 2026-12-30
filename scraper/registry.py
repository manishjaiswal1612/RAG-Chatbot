"""sources_registry + audit_log persistence (SQLite).

Registry is the single source of truth for which URLs are allowed.
The chat service reads `allowed` URLs for citation validation.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources_registry (
    url            TEXT PRIMARY KEY,
    scheme_id      TEXT NOT NULL,
    scheme_name    TEXT,
    category       TEXT,
    allowed        INTEGER NOT NULL DEFAULT 1,
    content_hash   TEXT,
    last_crawled   TEXT,
    page_updated   TEXT,
    chunk_count    INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      TEXT NOT NULL,
    ts          TEXT NOT NULL,
    url         TEXT,
    scheme_id   TEXT,
    status      TEXT NOT NULL,
    detail      TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_run ON audit_log(run_id);
"""


def _conn(db_path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _append_file_log(entry: dict) -> None:
    try:
        config.AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with config.AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except OSError:
        pass


def log_activity(run_id: str, phase: str, message: str = "", **fields) -> None:
    """Append a phase/activity event to the file audit log (data/audit.log)."""
    entry = {
        "ts": utcnow(),
        "run_id": run_id,
        "type": "activity",
        "phase": phase,
        "message": message,
    }
    entry.update({k: v for k, v in fields.items() if v is not None})
    _append_file_log(entry)


def _pretty_name(scheme_id: str) -> str:
    return scheme_id.replace("-", " ").title().replace("Hdfc", "HDFC")


def seed_registry(db_path: Path | None = None) -> None:
    """Insert the curated scheme list if not already present."""
    with _conn(db_path) as conn:
        for s in config.SCHEMES:
            conn.execute(
                "INSERT OR IGNORE INTO sources_registry"
                " (url, scheme_id, scheme_name, category, allowed)"
                " VALUES (?, ?, ?, ?, 1)",
                (s["url"], s["scheme_id"], _pretty_name(s["scheme_id"]),
                 s["category"]),
            )
            # Backfill name for rows seeded before this column was used.
            conn.execute(
                "UPDATE sources_registry SET scheme_name = ?"
                " WHERE url = ? AND (scheme_name IS NULL OR scheme_name = '')",
                (_pretty_name(s["scheme_id"]), s["url"]),
            )
        # config.SCHEMES is authoritative: deactivate URLs no longer listed
        # so stale sources stop being fetched/cited after a corpus change.
        urls = [s["url"] for s in config.SCHEMES]
        if urls:
            conn.execute(
                "UPDATE sources_registry SET allowed = 0"
                f" WHERE url NOT IN ({','.join('?' * len(urls))})",
                urls,
            )


def get_allowed_sources() -> list[sqlite3.Row]:
    with _conn() as conn:
        return conn.execute(
            "SELECT * FROM sources_registry WHERE allowed = 1 ORDER BY scheme_id"
        ).fetchall()


def get_source(url: str) -> sqlite3.Row | None:
    with _conn() as conn:
        return conn.execute(
            "SELECT * FROM sources_registry WHERE url = ?", (url,)
        ).fetchone()


def update_source(url: str, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k} = ?" for k in fields)
    with _conn() as conn:
        conn.execute(
            f"UPDATE sources_registry SET {cols} WHERE url = ?",
            (*fields.values(), url),
        )


def log_audit(run_id: str, status: str, url: str | None = None,
              scheme_id: str | None = None, detail: str = "") -> None:
    ts = utcnow()
    with _conn() as conn:
        conn.execute(
            "INSERT INTO audit_log (run_id, ts, url, scheme_id, status, detail)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (run_id, ts, url, scheme_id, status, detail[:2000]),
        )
    _append_file_log({
        "ts": ts,
        "run_id": run_id,
        "type": "audit",
        "status": status,
        "url": url,
        "scheme_id": scheme_id,
        "detail": detail[:2000],
    })
