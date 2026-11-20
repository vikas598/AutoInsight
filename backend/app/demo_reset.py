"""
AutoInsight — Reset a built-in demo database to its seed data
==============================================================
For demos: after approving a few deletes and updates, an admin can put a
built-in database back exactly as database/setup_demo.py created it —
without the PostgreSQL superuser password.

How: in ONE transaction on the database's write login,
  1. DELETE every row of every table, children before parents (foreign keys)
  2. replay the INSERT statements of its seed.sql

The seed's sequence statements (ALTER SEQUENCE / setval) are skipped: the
write login may not run them, and they aren't needed — the inserts use
explicit ids, and a sequence only ever moves forward, so new rows still get
fresh ids. If anything fails, the transaction rolls back and nothing changes.

Only for built-in databases (their seed file is part of the project), only
for admins (enforced by the API), and always written to the audit log.
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from app.connections import BUILTIN_FILE, use_connection
from app.db import get_connection_manager
from app.services.audit_log import get_audit_logger
from app.services.schema_service import Schema, drop_schema_service, get_schema_service, quote_table

PROJECT_ROOT = BUILTIN_FILE.resolve().parents[2]
SEEDS = {
    "dealership": "database/seed.sql",
    "retail": "database/retail/seed.sql",
    "clinic": "database/clinic/seed.sql",
    "markets": "database/markets/seed.sql",
}
_SKIP = re.compile(r"^\s*(BEGIN|COMMIT|ALTER\s+SEQUENCE|SELECT\s+setval)\b", re.IGNORECASE)


class ResetError(Exception):
    """Message is safe to show the user."""


def _delete_order(schema: Schema) -> list[str]:
    """Tables ordered so every table comes before the tables it references."""
    tables = [t for t in schema.tables.values() if t.kind == "table"]
    refs = {t.name: {fk.references_table for fk in t.foreign_keys if fk.references_table != t.name} for t in tables}
    order: list[str] = []
    remaining = set(refs)
    while remaining:
        # a table can go once no remaining table references it
        ready = sorted(t for t in remaining if not any(t in refs[o] for o in remaining if o != t))
        if not ready:                                   # a cycle: fall back to name order
            ready = sorted(remaining)
        order += ready
        remaining -= set(ready)
    return order


def _seed_sql(path: Path) -> str:
    keep = [line for line in path.read_text(encoding="utf-8").splitlines() if not _SKIP.match(line)]
    return "\n".join(keep)


def reset_demo(connection_id: str, by: str) -> dict:
    if connection_id not in SEEDS:
        raise ResetError("Only built-in demo databases can be reset.")
    seed = PROJECT_ROOT / SEEDS[connection_id]
    if not seed.exists():
        raise ResetError(f"The seed file {SEEDS[connection_id]} is missing. Run database/setup_demo.py --regenerate.")

    started = time.monotonic()
    with use_connection(connection_id):
        schema = get_schema_service().get_schema()
        mgr = get_connection_manager()
        engine = mgr.write_engine
        order = _delete_order(schema)
        raw = engine.raw_connection()          # plain DB-API: the seed contains '%' characters
        try:
            cur = raw.cursor()
            cur.execute("SET LOCAL statement_timeout = '180s'")
            for name in order:
                cur.execute(f"DELETE FROM {quote_table(schema.tables[name], engine)}")
            cur.execute(_seed_sql(seed))
            raw.commit()
        except Exception as e:
            raw.rollback()
            root = str(e).strip().splitlines()[0][:200]
            raise ResetError(f"The reset failed and nothing was changed: {root}")
        finally:
            raw.close()

        drop_schema_service(connection_id)       # row counts changed
        counts = {t.name: t.row_count for t in get_schema_service().get_schema().tables.values() if t.kind == "table"}
        get_audit_logger().log(
            session_id="demo-reset", user_query="Reset the demo data", requested_by=by,
            sql=f"-- delete all rows from {len(order)} tables, then replay {SEEDS[connection_id]}",
            operation="RESET", target_table="(all tables)", risk_score=100, risk_factors={},
            affected_rows=sum(counts.values()), decision="approved", executed=True, approved_by=by,
        )
    return {"connection_id": connection_id, "tables": counts, "seconds": round(time.monotonic() - started, 1)}
