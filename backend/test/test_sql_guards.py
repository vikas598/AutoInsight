"""
AutoInsight — SQL guard tests (Phase 0)
========================================
  * Write path: a data-changing statement nested inside another (for example
    WITH d AS (DELETE ...) INSERT ...) is blocked. Postgres runs such a CTE
    even when nothing references it, so it would be an unscored second write.
  * Write path: a read-only WITH clause is allowed; the target table and the
    row-count preview are computed correctly.
  * Read path: queries using WITH ... AS (...) validate and run; unknown
    tables / columns are still rejected, including inside a CTE body.

Read-only: only SafetyPipeline.assess() runs (SELECT previews), nothing is
executed. No LLM needed. Run from backend/:
    PYTHONPATH=. python test/test_sql_guards.py
"""
import sys

from app.services.schema_service import get_schema_service
svc = get_schema_service(use_llm=False)          # stub descriptions, no LLM call
from app.services.safety_pipeline import get_safety_pipeline
from app.agents.sql_agent import _validate_read_sql
from app.services.sql_executor import execute_read_query

p = get_safety_pipeline()
fails = 0
def check(label, ok, detail=""):
    global fails
    fails += (not ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}")

W = [
 ("bypass: CTE DELETE hidden in INSERT", "WITH d AS (DELETE FROM sales WHERE id > 0 RETURNING id) INSERT INTO leads (customer_id, source, status) VALUES (1,'walk_in','new')", "blocked"),
 ("CTE UPDATE hidden in DELETE", "WITH u AS (UPDATE vehicles SET price = 1 RETURNING id) DELETE FROM leads WHERE id = 1", "blocked"),
 ("plain DELETE by PK still works", "DELETE FROM leads WHERE id = 1", "needs_approval"),
 ("single INSERT still auto-approved", "INSERT INTO leads (customer_id, source, status) VALUES (1,'website','new')", "auto_approved"),
 ("DROP still blocked", "DROP TABLE sales", "blocked"),
]
for label, sql, want in W:
    a = p.assess(sql)
    check(label, a.decision == want, f"-> {a.decision} target={a.target_table!r} rows={a.affected_rows} err={a.error}")

# read-only CTE on the write path: allowed, preview must see the CTE
a = p.assess("WITH lost AS (SELECT id FROM leads WHERE status = 'lost') DELETE FROM leads WHERE id IN (SELECT id FROM lost)")
check("read-only CTE in DELETE: correct target + preview counts rows", a.decision == "needs_approval" and a.target_table == "leads" and a.affected_rows > 0,
      f"-> {a.decision} target={a.target_table} rows={a.affected_rows}")
a = p.assess("WITH src AS (SELECT id AS customer_id FROM customers ORDER BY id LIMIT 3) INSERT INTO leads (customer_id, source, status) SELECT customer_id, 'website', 'new' FROM src")
check("INSERT ... SELECT from CTE: target is leads, counts 3", a.target_table == "leads" and a.affected_rows == 3, f"-> target={a.target_table} rows={a.affected_rows} {a.decision}")

# read path
R = [
 ("CTE read query validates", "WITH m AS (SELECT DATE_TRUNC('month', sale_date) AS month, COUNT(*) AS n FROM sales GROUP BY 1) SELECT m.month, m.n FROM m ORDER BY m.month", True),
 ("unknown table still rejected", "SELECT * FROM nonexistent_table", False),
 ("unknown column still rejected", "SELECT s.not_a_col FROM sales s", False),
 ("CTE body with bad column still rejected", "WITH m AS (SELECT s.bogus FROM sales s) SELECT * FROM m", False),
 ("data-modifying CTE on read path rejected", "WITH d AS (DELETE FROM sales RETURNING id) SELECT * FROM d", False),
]
for label, sql, want in R:
    ok, errs = _validate_read_sql(sql, svc)
    check(label, ok == want, f"-> valid={ok} {errs}")

res = execute_read_query(R[0][1])
check("CTE read query executes", res["row_count"] == 36, f"-> {res['row_count']} rows")
print("\nFAILURES:", fails)
sys.exit(1 if fails else 0)
