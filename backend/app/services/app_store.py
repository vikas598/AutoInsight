# app metadata store (sqlite)

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

DEFAULT_CONNECTION_ID = "dealership"


def _db_path() -> Path:
    path = Path(os.environ.get("APP_DB_PATH", "data/app.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


# process-wide SqliteSaver (it locks internally, so one connection is safe)
@lru_cache(maxsize=1)
def get_checkpointer():
    from langgraph.checkpoint.sqlite import SqliteSaver

    saver = SqliteSaver(_connect())
    saver.setup()
    return saver


# distinct thread ids in a SqliteSaver, read with one query instead of loading every
def checkpoint_thread_ids(checkpointer) -> list[str] | None:
    conn = getattr(checkpointer, "conn", None)
    lock = getattr(checkpointer, "lock", None)
    if not isinstance(conn, sqlite3.Connection) or lock is None:
        return None
    with lock:
        rows = conn.execute(
            "SELECT thread_id FROM checkpoints GROUP BY thread_id ORDER BY MIN(rowid)"
        ).fetchall()
    return [r[0] for r in rows]


# append-only per-session turn history
class SessionHistory:

    def __init__(self) -> None:
        self._conn = _connect()
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS session_history (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id    TEXT NOT NULL,
                    connection_id TEXT NOT NULL DEFAULT 'default',
                    created_at    TEXT NOT NULL,
                    entry         TEXT NOT NULL
                )
            """)
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_session_history_session "
                "ON session_history (session_id, id)"
            )
            self._conn.execute(
                "UPDATE session_history SET connection_id = ? WHERE connection_id = 'default'",
                (DEFAULT_CONNECTION_ID,),
            )

    def append(
        self,
        session_id: str,
        entry: dict[str, Any],
        connection_id: str = DEFAULT_CONNECTION_ID,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO session_history (session_id, connection_id, created_at, entry) "
                "VALUES (?, ?, ?, ?)",
                (
                    session_id,
                    connection_id,
                    datetime.now(timezone.utc).isoformat(),
                    json.dumps(entry, default=str),
                ),
            )

    # the database a session's history was recorded against, if any
    def connection_of(self, session_id: str) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT connection_id FROM session_history WHERE session_id = ? ORDER BY id LIMIT 1",
                (session_id,),
            ).fetchone()
        return row[0] if row else None

    # every recorded turn of a session, oldest first
    def get(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT entry FROM session_history WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return [json.loads(r[0]) for r in rows]

    # recent user/assistant turns, bounded for prompts
    def conversation_context(self, session_id: str, turns: int = 6) -> str:
        entries = self.get(session_id)[-turns:]
        if not entries:
            return ""
        lines = []
        for entry in entries:
            question = str(entry.get("user_query") or "").strip()
            answer = str(entry.get("response") or "").strip()
            if question:
                lines.append(f"User: {question[:500]}")
            if answer:
                lines.append(f"Assistant: {answer[:1000]}")
        return "\n".join(lines)


@lru_cache(maxsize=1)
def get_session_history() -> SessionHistory:
    return SessionHistory()
