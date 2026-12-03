# safe sql executor

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlglot
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_connection_manager
from app.state import QueryResult


DEFAULT_MAX_ROWS = 1000
DEFAULT_TIMEOUT_S = 30


# raised when SQL execution fails after validation has passed
class SQLExecutionError(Exception):
    pass


# execute a SELECT query via the reader engine and return a QueryResult
def execute_read_query(
    sql: str,
    *,
    max_rows: int = DEFAULT_MAX_ROWS,
) -> QueryResult:
    safe_sql = enforce_limit(sql, max_rows)
    engine = get_connection_manager().read_engine

    try:
        with engine.connect() as conn:
            result = conn.execute(text(safe_sql))
            columns = list(result.keys())
            raw_rows = result.fetchall()
    except SQLAlchemyError as e:
        root = e.__cause__ or e
        raise SQLExecutionError(f"{type(root).__name__}: {str(root)[:300]}") from e

    serialized = [[_serialize(v) for v in row] for row in raw_rows]
    truncated = len(serialized) >= max_rows

    return QueryResult(
        columns=columns,
        rows=serialized,
        row_count=len(serialized),
        truncated=truncated,
        executed_sql=safe_sql,
    )


# return `sql` with `LIMIT max_rows` added if no LIMIT is already present, OR with the
def enforce_limit(sql: str, max_rows: int) -> str:
    try:
        parsed = sqlglot.parse_one(sql, read="postgres")
    except Exception:
        clean = sql.rstrip().rstrip(";").strip()
        return f"{clean} LIMIT {max_rows}"

    existing = parsed.args.get("limit")
    if existing is None:
        parsed = parsed.limit(max_rows)
    else:
        try:
            current = int(existing.expression.name)
            if current > max_rows:
                parsed = parsed.limit(max_rows)
        except (AttributeError, ValueError):
            pass

    return parsed.sql(dialect="postgres")


# convert DB types to JSON-safe primitives
def _serialize(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return v
