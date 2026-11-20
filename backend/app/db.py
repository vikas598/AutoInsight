"""
AutoInsight — Database Connection Manager
==========================================
One ConnectionManager per connected database. Each owns two SQLAlchemy
engines:
  * read_engine   → the read login (built-ins: autoinsight_reader), and every
                    transaction is opened READ ONLY, so even a custom URI with
                    a powerful login can't change data on the read path
  * write_engine  → the write login (built-ins: autoinsight_writer). Only
                    used AFTER the Safety Pipeline has approved a write. None
                    when the connection has writes disabled.

Separating them at the Postgres role level means a buggy LLM-generated SELECT
can never accidentally UPDATE anything — even if the SQL text looks like an
UPDATE, Postgres will refuse it.

Which database a call uses is decided by app.connections (the registry and
the current-connection context). `get_connection_manager()` returns the
manager for the current connection.

Connection pooling: both engines use pool_pre_ping=True so stale connections
are detected and refreshed. statement_timeout=30s is set at the role level
(see db_users.sql) and reinforced here via connect_args.
"""

from __future__ import annotations

from sqlalchemy import Engine, create_engine


class WritesDisabled(RuntimeError):
    """The connection was added without write access."""


class ConnectionManager:
    """Holds the two restricted engines of one database."""

    def __init__(self, read_url: str, write_url: str | None, *, application_name: str = "autoinsight"):
        self._read_url = read_url
        self._write_url = write_url
        self._app_name = application_name
        self._read_engine: Engine | None = None
        self._write_engine: Engine | None = None

    @property
    def writes_enabled(self) -> bool:
        return self._write_url is not None

    # ---- Lazy engine construction ----
    @property
    def read_engine(self) -> Engine:
        if self._read_engine is None:
            self._read_engine = create_engine(
                self._read_url,
                pool_size=3,
                max_overflow=4,
                pool_pre_ping=True,
                pool_recycle=1800,     # recycle connections every 30 min
                connect_args={
                    # 30s hard cap; every transaction read-only
                    "options": "-c statement_timeout=30000 -c default_transaction_read_only=on",
                    "application_name": f"{self._app_name}_read"[:63],
                    "connect_timeout": 5,
                },
            )
        return self._read_engine

    @property
    def write_engine(self) -> Engine:
        if self._write_url is None:
            raise WritesDisabled("This database is connected read-only, so data changes are not allowed.")
        if self._write_engine is None:
            self._write_engine = create_engine(
                self._write_url,
                pool_size=2,
                max_overflow=2,
                pool_pre_ping=True,
                pool_recycle=1800,
                connect_args={
                    "options": "-c statement_timeout=30000",
                    "application_name": f"{self._app_name}_write"[:63],
                    "connect_timeout": 5,
                },
            )
        return self._write_engine

    def dispose(self) -> None:
        """Close all pooled connections."""
        if self._read_engine:
            self._read_engine.dispose()
            self._read_engine = None
        if self._write_engine:
            self._write_engine.dispose()
            self._write_engine = None


def get_connection_manager(connection_id: str | None = None) -> ConnectionManager:
    """The engines of `connection_id`, or of the current connection."""
    from app.connections import get_registry     # imported late: connections imports this module

    return get_registry().manager(connection_id)
