"""
AutoInsight — offline checks for the domain-agnostic pieces (Phase 3)
======================================================================
No database or LLM needed: every check runs on hand-built Schema objects.

  * select_tables picks the relevant tables (and their join partners) when a
    database has more tables than fit in a prompt
  * validate_references understands schema-qualified tables, aliases, CTEs
    and rejects aliases that are defined nowhere
  * risk scoring: "surgical" means the WHERE pins the table's real primary
    key (composite keys, IN lists, OR / NOT), and sensitivity is derived from
    the schema when no profile rates the table
  * generated profiles: placeholder questions and rules naming unknown
    columns are filtered out

Run from backend/:
    PYTHONPATH=. python test/test_phase3.py
"""
import sys
from datetime import datetime

import sqlglot

from app.profiles import _PLACEHOLDER, _names_known
from app.services.safety_pipeline import _derived_sensitivity, _where_specificity
from app.services.schema_service import (
    ColumnInfo, ForeignKeyInfo, Schema, SchemaService, TableInfo, format_schema_for_prompt, select_tables,
)

fails = 0


def check(label, ok, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}")


def col(name, pk=False, type_="INTEGER"):
    return ColumnInfo(name=name, type=type_, nullable=not pk, primary_key=pk)


def table(name, cols, pk=("id",), fks=(), rows=100, schema="public"):
    columns = [col(c, pk=c in pk) for c in cols]
    return TableInfo(
        name=name if schema == "public" else f"{schema}.{name}",
        columns=columns, primary_key=list(pk),
        foreign_keys=[ForeignKeyInfo(c, t, "id") for c, t in fks],
        row_count=rows, schema=schema, relname=name,
    )


# ---------------------------------------------------------------------------
# A 40-table schema: 4 meaningful tables + 36 fillers
# ---------------------------------------------------------------------------
tables = {
    "customer": table("customer", ["id", "first_name", "email", "country"], rows=59),
    "invoice": table("invoice", ["id", "customer_id", "invoice_date", "total"], fks=[("customer_id", "customer")], rows=412),
    "invoice_line": table("invoice_line", ["id", "invoice_id", "track_id", "unit_price", "quantity"],
                          fks=[("invoice_id", "invoice"), ("track_id", "track")], rows=2240),
    "track": table("track", ["id", "name", "genre_id", "milliseconds"], rows=3503),
}
tables["playlist_track"] = table("playlist_track", ["playlist_id", "track_id"], pk=("playlist_id", "track_id"),
                                 fks=[("track_id", "track")])
tables["hr.employee"] = table("employee", ["id", "last_name", "title"], schema="hr", rows=8)
for i in range(34):
    tables[f"filler_{i:02d}"] = table(f"filler_{i:02d}", ["id", "code", "label"], rows=10)
big = Schema(tables=tables, discovered_at=datetime.utcnow())
check("synthetic schema has more tables than fit in a prompt", big.table_count == 40)

picked = select_tables(big, "Which countries have the highest invoice totals?")
check("relevant tables picked for an invoice question", {"invoice", "customer"} <= set(picked), f"-> {picked[:8]}")
check("join partners added (invoice_line references invoice)", "invoice_line" in picked)
check("fillers mostly left out", sum(p.startswith("filler") for p in picked) <= 2, f"-> {len(picked)} picked")

text = format_schema_for_prompt(big, picked)
check("prompt lists the remaining tables by name only", "Other tables" in text and "`filler_00`" in text
      and "## `filler_00`" not in text)
check("schema-qualified table shown as hr.employee", "`hr.employee`" in text)

# ---------------------------------------------------------------------------
# validate_references with a hand-built cache
# ---------------------------------------------------------------------------
svc = SchemaService(use_llm=False)
svc._cache = big
svc._cache_text = format_schema_for_prompt(big)
cases = [
    ("SELECT c.country, SUM(i.total) FROM invoice i JOIN customer c ON c.id = i.customer_id GROUP BY c.country", True),
    ("SELECT e.last_name FROM hr.employee e", True),
    ("SELECT last_name FROM employee", False),                       # not in public
    ("SELECT bad.total FROM invoice i", False),                      # undefined alias
    ("SELECT i.nope FROM invoice i", False),                         # unknown column
    ("WITH t AS (SELECT customer_id, total FROM invoice) SELECT t.total FROM t", True),
    ("SELECT s.n FROM (SELECT COUNT(*) AS n FROM track) s", True),   # subquery alias
    ("SELECT invoice.total FROM invoice", True),                     # qualified by table name
]
for sql, want in cases:
    ok, errs = svc.validate_references(sql)
    check(f"validate: {sql[:60]}", ok == want, f"-> valid={ok} {errs}")

# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------
def spec(sql, pk):
    return _where_specificity(sqlglot.parse_one(sql, read="postgres"), "DELETE", pk)

check("WHERE on the primary key is surgical", spec("DELETE FROM invoice WHERE id = 7", ["id"]) == 0)
check("WHERE on a foreign key is NOT surgical", spec("DELETE FROM invoice WHERE customer_id = 7", ["id"]) == 10)
check("short IN list on the key is surgical", spec("DELETE FROM invoice WHERE id IN (1, 2, 3)", ["id"]) == 0)
check("OR makes it a generic predicate", spec("DELETE FROM invoice WHERE id = 1 OR total > 5", ["id"]) == 10)
check("composite key needs every column", spec("DELETE FROM playlist_track WHERE track_id = 5", ["playlist_id", "track_id"]) == 10)
check("composite key fully pinned is surgical",
      spec("DELETE FROM playlist_track WHERE playlist_id = 1 AND track_id = 5", ["playlist_id", "track_id"]) == 0)
check("no WHERE is unbounded", spec("DELETE FROM invoice", ["id"]) == 20)
check("table without a primary key is never surgical", spec("DELETE FROM x WHERE id = 1", []) == 10)

check("derived sensitivity: parent table with money > leaf filler",
      _derived_sensitivity(big, "invoice") > _derived_sensitivity(big, "filler_00"),
      f"-> invoice={_derived_sensitivity(big, 'invoice')} filler={_derived_sensitivity(big, 'filler_00')}")
check("derived sensitivity: personal data counts", _derived_sensitivity(big, "customer") >= 20,
      f"-> customer={_derived_sensitivity(big, 'customer')}")
check("derived sensitivity capped at 25", all(_derived_sensitivity(big, t) <= 25 for t in big.tables))

# ---------------------------------------------------------------------------
# Generated-profile filters
# ---------------------------------------------------------------------------
check("placeholder question dropped", bool(_PLACEHOLDER.search("What were sales for a given customer?")))
check("concrete question kept", not _PLACEHOLDER.search("Which 5 countries spent the most in 2024?"))
check("rule naming a real column kept", _names_known("Revenue is SUM(invoice.total) per invoice_date", big))
check("rule naming an unknown column dropped", not _names_known("Active customers have customer.is_active", big))
check("rule naming an unknown snake_case name dropped", not _names_known("Use loyalty_points for tiers", big))

print("\nFAILURES:", fails)
sys.exit(1 if fails else 0)
