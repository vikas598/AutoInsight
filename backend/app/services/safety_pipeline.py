# safety pipeline

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import re

import sqlglot
import sqlglot.expressions as exp
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_connection_manager
from app.services.audit_log import get_audit_logger
from app.services.schema_service import Schema, get_schema_service, quote_table, table_key
from app.services.sql_executor import _serialize


RISK_THRESHOLD = int(__import__("os").environ.get("SAFETY_RISK_THRESHOLD", "30"))

PREVIEW_MAX_ROWS = 50

_MONEY_COLUMN = re.compile(r"(price|amount|cost|revenue|salary|fee|balance|total|payment|refund|wage|invoice)", re.I)
_PERSONAL_COLUMN = re.compile(r"(e_?mail|phone|mobile|address|birth|dob|gender|ssn|aadhaar|passport)", re.I)

OP_WEIGHTS = {
    "INSERT": 10,
    "UPDATE": 25,
    "DELETE": 40,
}


Decision = Literal[
    "auto_approved",
    "needs_approval",
    "approved",
    "rejected",
    "blocked",
    "error",
]


# result of `pipeline.assess()`
@dataclass
class Assessment:
    sql: str
    operation: str
    target_table: str
    risk_score: int
    risk_factors: dict[str, int]
    requires_approval: bool
    preview_columns: list[str] = field(default_factory=list)
    preview_rows: list[list[Any]] = field(default_factory=list)
    affected_rows: int = 0
    decision: Decision = "needs_approval"
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "sql": self.sql,
            "operation": self.operation,
            "target_table": self.target_table,
            "risk_score": self.risk_score,
            "risk_factors": self.risk_factors,
            "requires_approval": self.requires_approval,
            "preview": {
                "columns": self.preview_columns,
                "rows": self.preview_rows,
                "affected_rows": self.affected_rows,
            },
            "decision": self.decision,
            "error": self.error,
        }


# stages 1-4 happen in assess()
class SafetyPipeline:

    # run stages 1-4 and return an Assessment
    def assess(
        self,
        sql: str,
        *,
        session_id: str = "unknown",
        user_query: str = "",
    ) -> Assessment:
        ast_ok, operation, target_table, parsed, err = _parse_and_classify(sql)
        if not ast_ok:
            return Assessment(
                sql=sql, operation=operation or "UNKNOWN",
                target_table=target_table or "",
                risk_score=100, risk_factors={},
                requires_approval=True, decision="blocked", error=err,
            )

        schema_svc = get_schema_service()
        schema = schema_svc.get_schema()
        target_info = schema.tables.get(target_table)
        if target_info is not None and target_info.kind != "table":
            return Assessment(
                sql=sql, operation=operation, target_table=target_table,
                risk_score=100, risk_factors={},
                requires_approval=True, decision="blocked",
                error=f"`{target_table}` is a view; only tables can be changed.",
            )
        schema_ok, schema_errs = schema_svc.validate_references(sql)
        if not schema_ok:
            return Assessment(
                sql=sql, operation=operation, target_table=target_table,
                risk_score=100, risk_factors={},
                requires_approval=True, decision="blocked",
                error="Schema validation failed: " + "; ".join(schema_errs),
            )

        preview_cols, preview_rows, affected = _run_preview(
            sql, parsed, operation, target_table
        )
        risk_score, factors = _score_risk(
            operation=operation,
            target_table=target_table,
            parsed=parsed,
            affected_rows=affected,
            schema=schema,
        )
        requires_approval = risk_score >= RISK_THRESHOLD

        return Assessment(
            sql=sql,
            operation=operation,
            target_table=target_table,
            risk_score=risk_score,
            risk_factors=factors,
            requires_approval=requires_approval,
            preview_columns=preview_cols,
            preview_rows=preview_rows,
            affected_rows=affected,
            decision="needs_approval" if requires_approval else "auto_approved",
        )

    # execute the write in its own transaction, write an audit entry, return a result dict
    def execute(
        self,
        assessment: Assessment,
        *,
        session_id: str,
        user_query: str,
        approved_by: str | None = None,
    ) -> dict[str, Any]:
        audit = get_audit_logger()

        if assessment.decision == "blocked":
            audit.log(
                session_id=session_id, user_query=user_query, sql=assessment.sql,
                operation=assessment.operation, target_table=assessment.target_table,
                risk_score=assessment.risk_score, risk_factors=assessment.risk_factors,
                affected_rows=0, decision="blocked", executed=False,
                approved_by=approved_by, error=assessment.error,
            )
            return {
                "executed": False,
                "error": assessment.error,
                "affected_rows": 0,
                "sql": assessment.sql,
            }

        engine = get_connection_manager().write_engine
        decision_label: Decision = "approved" if approved_by else "auto_approved"
        rows_affected = 0
        err: str | None = None

        try:
            with engine.begin() as conn:
                result = conn.execute(text(assessment.sql))
                rows_affected = result.rowcount if result.rowcount is not None else 0
        except SQLAlchemyError as e:
            root = e.__cause__ or e
            err = f"{type(root).__name__}: {str(root)[:300]}"
            decision_label = "error"

        audit.log(
            session_id=session_id, user_query=user_query, sql=assessment.sql,
            operation=assessment.operation, target_table=assessment.target_table,
            risk_score=assessment.risk_score, risk_factors=assessment.risk_factors,
            affected_rows=rows_affected, decision=decision_label,
            executed=(err is None), approved_by=approved_by, error=err,
        )

        return {
            "executed": err is None,
            "error": err,
            "affected_rows": rows_affected,
            "sql": assessment.sql,
            "decision": decision_label,
        }

    # user chose Reject on the ApprovalCard — audit it
    def reject(
        self,
        assessment: Assessment,
        *,
        session_id: str,
        user_query: str,
        rejected_by: str | None = None,
    ) -> dict[str, Any]:
        get_audit_logger().log(
            session_id=session_id, user_query=user_query, sql=assessment.sql,
            operation=assessment.operation, target_table=assessment.target_table,
            risk_score=assessment.risk_score, risk_factors=assessment.risk_factors,
            affected_rows=0, decision="rejected", executed=False,
            approved_by=rejected_by, error=None,
        )
        return {
            "executed": False, "error": None, "affected_rows": 0,
            "sql": assessment.sql, "decision": "rejected",
        }


_ALLOWED_WRITE = {exp.Insert: "INSERT", exp.Update: "UPDATE", exp.Delete: "DELETE"}

_FORBIDDEN = (
    exp.Drop, exp.Create, exp.Alter, exp.TruncateTable, exp.Merge,
)

_DML = (exp.Insert, exp.Update, exp.Delete)


# return (ok, operation, target_table, parsed, error)
def _parse_and_classify(sql: str):
    try:
        parsed = sqlglot.parse_one(sql, read="postgres")
    except Exception as e:
        return (False, None, None, None, f"SQL parse error: {e}")

    if parsed is None:
        return (False, None, None, None, "Empty SQL")

    for walked in parsed.walk():
        node = walked[0] if isinstance(walked, tuple) else walked
        if isinstance(node, _FORBIDDEN):
            return (False, None, None, None,
                    f"DDL / destructive operation not allowed: {type(node).__name__}")
        if node is not parsed and isinstance(node, _DML):
            return (False, None, None, None,
                    f"Only one data change per request: found a nested "
                    f"{_ALLOWED_WRITE.get(type(node), type(node).__name__)} inside the statement")

    operation = None
    for cls, name in _ALLOWED_WRITE.items():
        if isinstance(parsed, cls):
            operation = name
            break
    if operation is None:
        return (False, None, None, None,
                f"Write path requires INSERT/UPDATE/DELETE — got {type(parsed).__name__}")

    target_table = _extract_target_table(parsed, operation)
    if not target_table:
        return (False, operation, None, parsed, "Could not identify target table")

    return (True, operation, target_table, parsed, None)


# pull the target table name out of an INSERT / UPDATE / DELETE AST
def _extract_target_table(parsed, operation: str) -> str | None:
    target = parsed.this
    if isinstance(target, exp.Schema):
        target = target.this
    if not (isinstance(target, exp.Table) and target.name):
        return None
    wanted = table_key((target.db or "").lower() or None, target.name.lower()).lower()
    try:
        tables = get_schema_service().get_schema().tables
        return next((k for k in tables if k.lower() == wanted), wanted)
    except Exception:
        return wanted


# return (score, factor_breakdown) where score is 0-100
def _score_risk(
    *,
    operation: str,
    target_table: str,
    parsed,
    affected_rows: int,
    schema: Schema | None = None,
) -> tuple[int, dict[str, int]]:
    f_op = OP_WEIGHTS.get(operation, 25)
    f_tbl = _table_sensitivity(schema, target_table)
    table = schema.tables.get(target_table) if schema else None
    f_where = _where_specificity(parsed, operation, table.primary_key if table else [])
    f_rows = _row_count_factor(affected_rows)

    score = f_op + f_tbl + f_where + f_rows
    return score, {
        "op": f_op,
        "table_sensitivity": f_tbl,
        "where_specificity": f_where,
        "estimated_rows": f_rows,
    }


# the profile's rating for the table, else one derived from the schema
def _table_sensitivity(schema: Schema | None, table: str) -> int:
    try:
        from app.profiles import get_profile
        rated = get_profile().table_sensitivity.get(table)
        if rated is not None:
            return max(0, min(25, int(rated)))
    except Exception:
        pass
    return _derived_sensitivity(schema, table)


# 10 for an ordinary table, more when changing it matters more: +5 / +10 other tables
def _derived_sensitivity(schema: Schema | None, key: str) -> int:
    table = schema.tables.get(key) if schema else None
    if table is None:
        return 10
    score = 10
    refs = sum(
        1 for other in schema.tables.values() if other.name != key
        for fk in other.foreign_keys if fk.references_table == key
    )
    score += 10 if refs >= 3 else 5 if refs >= 1 else 0
    if any(_MONEY_COLUMN.search(c.name) for c in table.columns):
        score += 5
    if any(_PERSONAL_COLUMN.search(c.name) for c in table.columns):
        score += 5
    return min(score, 25)


_MAX_PINNED_IN = 10


# how targeted is the WHERE clause? no WHERE -> 20 (unbounded; worst) WHERE that
def _where_specificity(parsed, operation: str, primary_key: list[str] | None = None) -> int:
    if operation == "INSERT":
        return 0

    where = parsed.find(exp.Where)
    if where is None:
        return 20

    pk = {c.lower() for c in (primary_key or [])}
    if not pk or where.find(exp.Or) is not None or where.find(exp.Not) is not None:
        return 10

    pinned: set[str] = set()
    for node in where.walk():
        n = node[0] if isinstance(node, tuple) else node
        if isinstance(n, exp.EQ):
            sides = (n.this, n.expression)
            col = next((x for x in sides if isinstance(x, exp.Column)), None)
            lit = next((x for x in sides if isinstance(x, exp.Literal)), None)
            if col is not None and lit is not None and col.name.lower() in pk:
                pinned.add(col.name.lower())
        elif isinstance(n, exp.In) and isinstance(n.this, exp.Column) and n.this.name.lower() in pk:
            values = n.expressions
            if values and len(values) <= _MAX_PINNED_IN and all(isinstance(v, exp.Literal) for v in values):
                pinned.add(n.this.name.lower())
    return 0 if pinned >= pk else 10


def _row_count_factor(affected: int) -> int:
    if affected <= 0:
        return 0
    if affected <= 10:
        return 5
    if affected <= 100:
        return 10
    return 15


# return (columns, rows, affected_count)
def _run_preview(
    sql: str, parsed, operation: str, target_table: str,
) -> tuple[list[str], list[list[Any]], int]:
    engine = get_connection_manager().read_engine

    with_clause = parsed.args.get("with_") or parsed.args.get("with")
    cte_prefix = f"{with_clause.sql(dialect='postgres')} " if with_clause else ""

    if operation == "INSERT":
        values_count = _count_insert_values(parsed)
        if values_count is not None:
            return ([], [], values_count)
        source = parsed.args.get("expression")
        if source is None:
            return ([], [], 0)
        count_sql = f"{cte_prefix}SELECT COUNT(*) FROM ({source.sql(dialect='postgres')}) sub"
        try:
            with engine.connect() as conn:
                n = conn.execute(text(count_sql)).scalar() or 0
            return ([], [], int(n))
        except Exception:
            return ([], [], 0)

    where = parsed.find(exp.Where)
    where_sql = f"WHERE {where.this.sql(dialect='postgres')}" if where else ""
    table_info = get_schema_service().get_schema().tables.get(target_table)
    rel = quote_table(table_info, engine) if table_info else '"' + target_table.replace('"', '""') + '"'
    preview_sql = f"{cte_prefix}SELECT * FROM {rel} {where_sql} LIMIT {PREVIEW_MAX_ROWS}"
    count_sql = f"{cte_prefix}SELECT COUNT(*) FROM {rel} {where_sql}"

    cols: list[str] = []
    rows: list[list[Any]] = []
    affected = 0

    try:
        with engine.connect() as conn:
            affected = int(conn.execute(text(count_sql)).scalar() or 0)
            result = conn.execute(text(preview_sql))
            cols = list(result.keys())
            raw = result.fetchall()
            rows = [[_serialize(v) for v in r] for r in raw]
    except SQLAlchemyError:
        pass

    return cols, rows, affected


# for an INSERT ... VALUES, return the number of value tuples
def _count_insert_values(parsed) -> int | None:
    values = parsed.args.get("expression")
    if not isinstance(values, exp.Values):
        return None
    return len(values.expressions)


_pipeline: SafetyPipeline | None = None


def get_safety_pipeline() -> SafetyPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = SafetyPipeline()
    return _pipeline
