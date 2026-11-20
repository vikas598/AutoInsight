"""
AutoInsight — App metadata store (SQLite)
==========================================
The app's OWN state, kept in a small SQLite file so it survives restarts.
It never holds the analysed database's tables — only what AutoInsight needs
to remember about its own sessions:

  * LangGraph checkpoints — per-session graph state, including writes paused
    for approval (tables `checkpoints` / `writes`, created by SqliteSaver)
  * session_history      — one row per answered turn, used for PDF export

Every history row carries the `connection_id` of the database the session
works on (see app/connections.py). The registry of connected databases is
kept in this file too (table `connections`).

Location: data/app.db relative to the working directory (run the API from
backend/, like logs/ and reports/). Override with APP_DB_PATH.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

# The built-in database used when no connection is named (tests, scripts)
DEFAULT_CONNECTION_ID = "dealership"


def _db_path() -> Path:
    path = Path(os.environ.get("APP_DB_PATH", "data/app.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI runs sync routes in a thread pool.
    # Every user of a connection below serialises access with a lock.
    conn = sqlite3.connect(_db_path(), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")      # readers don't block the writer
    return conn


# ---------------------------------------------------------------------------
# LangGraph checkpointer
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def get_checkpointer():
    """Process-wide SqliteSaver (it locks internally, so one connection is safe)."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    saver = SqliteSaver(_connect())
    saver.setup()
    return saver


def checkpoint_thread_ids(checkpointer) -> list[str] | None:
    """
    Distinct thread ids in a SqliteSaver, read with one query instead of
    loading every checkpoint. Returns None for other checkpointer types so
    the caller can fall back to checkpointer.list().
    """
    conn = getattr(checkpointer, "conn", None)
    lock = getattr(checkpointer, "lock", None)
    if not isinstance(conn, sqlite3.Connection) or lock is None:
        return None
    with lock:
        rows = conn.execute(
            "SELECT thread_id FROM checkpoints GROUP BY thread_id ORDER BY MIN(rowid)"
        ).fetchall()
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# Session history (for PDF export)
# ---------------------------------------------------------------------------
class SessionHistory:
    """Append-only per-session turn history."""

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
            # Rows written before databases had ids belong to the dealership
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

    def connection_of(self, session_id: str) -> str | None:
        """The database a session's history was recorded against, if any."""
        with self._lock:
            row = self._conn.execute(
                "SELECT connection_id FROM session_history WHERE session_id = ? ORDER BY id LIMIT 1",
                (session_id,),
            ).fetchone()
        return row[0] if row else None

    def get(self, session_id: str) -> list[dict[str, Any]]:
        """Every recorded turn of a session, oldest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT entry FROM session_history WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        return [json.loads(r[0]) for r in rows]


@lru_cache(maxsize=1)
def get_session_history() -> SessionHistory:
    return SessionHistory()
