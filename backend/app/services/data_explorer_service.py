"""
AutoInsight — Data Explorer & System Status (read-only)
========================================================
Two small, read-only capabilities for the Data & Settings page:

  * table_preview(): the first N rows of one table, for orientation.
      - The table must be one the schema service discovered; columns come
        from that same metadata. Nothing user-supplied reaches SQL except
        the row limit, which is a bound parameter.
      - Identifiers are quoted by the dialect's own preparer.
      - Runs on the restricted reader engine (SELECT-only role, 30 s
        statement timeout set in app/db.py).
      - Contact details (email, phone) are withheld: they are not needed to
        understand the data and the page has no authentication.

  * system_status(): non-secret facts about the running system. It never
    returns keys, passwords, usernames, hosts or connection strings — only
    whether things are configured/reachable and which models are in use.
"""

from __future__ import annotations

import os
import re
from typing import Any

from sqlalchemy import text

from app.db import get_connection_manager
from app.llm import get_llm_config
from app.services.safety_pipeline import RISK_THRESHOLD
from app.services.schema_service import get_schema_service, quote_table
from app.services.sql_executor import _serialize

PREVIEW_MAX_ROWS = 25
# Contact details and secrets are withheld from samples (the page has no
# authentication). Matched on column names, so it covers any database.
WITHHELD_COLUMNS = re.compile(
    r"(e_?mail|phone|mobile|address|street|password|passwd|secret|token|ssn|aadhaar|passport|card_?(no|number))",
    re.IGNORECASE,
)


class UnknownTable(LookupError):
    pass


def table_preview(table: str, limit: int = 10) -> dict[str, Any]:
    if not 1 <= limit <= PREVIEW_MAX_ROWS:
        raise ValueError(f"limit must be between 1 and {PREVIEW_MAX_ROWS}")

    schema = get_schema_service().get_schema()
    meta = schema.tables.get(table)
    if meta is None:
        raise UnknownTable(table)

    shown = [c.name for c in meta.columns if not WITHHELD_COLUMNS.search(c.name)]
    withheld = [c.name for c in meta.columns if WITHHELD_COLUMNS.search(c.name)]
    pk = [c.name for c in meta.columns if c.primary_key]

    engine = get_connection_manager().read_engine
    q = engine.dialect.identifier_preparer.quote_identifier
    rel = quote_table(meta, engine)
    cols_sql = ", ".join(q(c) for c in shown) or "NULL AS no_columns_shown"
    order_sql = f" ORDER BY {', '.join(q(c) for c in pk)}" if pk else ""

    with engine.connect() as conn:
        rows = conn.execute(
            text(f"SELECT {cols_sql} FROM {rel}{order_sql} LIMIT :limit"),
            {"limit": limit},
        ).fetchall()
        # Huge tables: the planner's estimate instead of a slow full count
        row_count = meta.row_count if meta.row_count_estimated else int(
            conn.execute(text(f"SELECT COUNT(*) FROM {rel}")).scalar_one()
        )

    return {
        "table": meta.name,
        "columns": shown,
        "rows": [[_serialize(v) for v in r] for r in rows],
        "limit": limit,
        "ordered_by": pk,
        "withheld_columns": withheld,
        "row_count": row_count,
    }


# ---------------------------------------------------------------------------
# System status
# ---------------------------------------------------------------------------
_DB_LABELS = {"postgresql": "PostgreSQL", "mysql": "MySQL", "sqlite": "SQLite"}

# True if the connected role holds any write privilege on any user table
_SQL_READER_CAN_WRITE = text("""
    SELECT COALESCE(bool_or(has_table_privilege(current_user, c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE')), FALSE)
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind = 'r' AND n.nspname NOT IN ('pg_catalog', 'information_schema')
""")


def system_status(*, app_name: str, app_version: str, checkpointer: Any) -> dict[str, Any]:
    cm = get_connection_manager()
    read_engine = cm.read_engine
    dialect = read_engine.dialect.name

    database: dict[str, Any] = {
        "type": _DB_LABELS.get(dialect, dialect),
        "reachable": False,
        # Compared, never returned: whether reads and writes use different roles
        "separate_read_write_roles": (
            cm.writes_enabled and read_engine.url.username != cm.write_engine.url.username
        ),
        "writes_enabled": cm.writes_enabled,
        # Every read transaction is opened READ ONLY (app/db.py)
        "read_only_transactions": True,
        "read_role_can_modify": None,
    }
    try:
        with read_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            database["reachable"] = True
            if dialect == "postgresql":
                database["read_role_can_modify"] = bool(conn.execute(_SQL_READER_CAN_WRITE).scalar_one())
    except Exception:
        # Deliberately generic: driver errors can contain host names and users
        database["error"] = "The database could not be reached."

    llm = get_llm_config()
    return {
        "app": {"name": app_name, "version": app_version},
        "database": database,
        "llm": {
            "provider": llm.provider,
            "model": llm.model,
            "fast_model": llm.fast_model,
            "api_key_configured": bool(llm.api_key),
            "custom_endpoint": bool(os.environ.get("LLM_BASE_URL")),
        },
        "safety": {
            "approval_risk_threshold": RISK_THRESHOLD,
            "approval_store": type(checkpointer).__name__,
            "approval_store_persistent": type(checkpointer).__name__ not in ("MemorySaver", "InMemorySaver"),
        },
    }
