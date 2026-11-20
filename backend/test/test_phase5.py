"""
AutoInsight — Overview dashboards on every database (Phase 5)
==============================================================
Replaces test_dashboard.py (the dealership-only service it tested is gone).
In-process (TestClient, throwaway app store); needs the four built-in demo
databases; no LLM.

  * dealership figures checked against direct SQL (as the old test did):
    revenue, units, average, monthly trend, top models, inventory, periods
    and the fair-comparison rule
  * every built-in database: a meaningful overview (KPIs with values and
    comparisons, a trend, breakdowns, a status chart)
  * the API: period validation, 409 for a database not connected
  * the validator: drops what doesn't fit, keeps the rest; generic fallback

Run from backend/:
    PYTHONPATH=. python test/test_phase5.py
"""
import sys
import warnings
from datetime import date

import _api_client

warnings.filterwarnings("ignore")
from sqlalchemy import text  # noqa: E402

from app.connections import use_connection  # noqa: E402
from app.db import get_connection_manager  # noqa: E402

fails = 0


def check(label, ok, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}")


def close(a, b, tol=0.01):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def q(cid, sql, **params):
    with use_connection(cid):
        with get_connection_manager().read_engine.connect() as c:
            return c.execute(text(sql), params).fetchall()


client = _api_client.make_client()
for cid in ("retail", "clinic", "markets"):
    client.post(f"/api/connections/{cid}/connect")


def overview(cid, period=None):
    r = client.get(f"/api/db/{cid}/dashboard/overview", params={"period": period} if period else None)
    return r.status_code, r.json()


# ---- Dealership against direct SQL --------------------------------------------------
latest = q("dealership", "SELECT MAX(EXTRACT(YEAR FROM sale_date))::int FROM sales")[0][0]
s, ov = overview("dealership")
check("dealership: default period is the latest year with sales", s == 200 and ov["period"]["id"] == str(latest), ov.get("period"))
for period in [str(latest), str(latest - 1), "all"]:
    s, ov = overview("dealership", period)
    start, end = date.fromisoformat(ov["period"]["start"]), date.fromisoformat(ov["period"]["end_exclusive"])
    units, revenue = q("dealership", "SELECT COUNT(*), COALESCE(SUM(sale_price),0) FROM sales WHERE sale_date >= :s AND sale_date < :e",
                       s=start, e=end)[0]
    k = {x["id"]: x for x in ov["kpis"]}
    check(f"dealership {period}: units", k["units"]["value"] == units, f"{k['units']['value']} vs {units}")
    check(f"dealership {period}: revenue", close(k["revenue"]["value"], revenue))
    check(f"dealership {period}: average = revenue / units", close(k["avg_sale"]["value"], float(revenue) / units))
    m = ov["trend"]["months"]
    check(f"dealership {period}: trend sums to units and revenue",
          sum(x["units"] for x in m) == units and close(sum(x["revenue"] for x in m), revenue, tol=0.05))
    check(f"dealership {period}: every month present, in order",
          all(a["month"] < b["month"] for a, b in zip(m, m[1:])) and m[0]["month"] == ov["period"]["start"][:7])
    ref = q("dealership", """SELECT v.make || ' ' || v.model, COUNT(*), SUM(s.sale_price) FROM sales s JOIN vehicles v ON v.id = s.vehicle_id
                             WHERE s.sale_date >= :s AND s.sale_date < :e GROUP BY v.make, v.model
                             ORDER BY 2 DESC, 3 DESC, 1 LIMIT 10""", s=start, e=end)
    got = [(r["label"], int(r["units"])) for r in ov["breakdowns"][0]["rows"]]
    check(f"dealership {period}: top models", got == [(r[0], r[1]) for r in ref])

s, ov = overview("dealership", str(latest))
check("dealership: comparison with the previous full year", ov["comparison"] and ov["comparison"]["id"] == str(latest - 1))
earliest = q("dealership", "SELECT MIN(EXTRACT(YEAR FROM sale_date))::int FROM sales")[0][0]
s, ov = overview("dealership", str(earliest))
check("dealership: earliest year has no comparison", ov["comparison"] is None and ov["comparison_unavailable_reason"])
s, ov = overview("dealership", "all")
check("dealership: 'all' has no comparison", ov["comparison"] is None)
status = {r[0]: r[1] for r in q("dealership", "SELECT status, COUNT(*) FROM vehicles GROUP BY status")}
st = ov["status"]
check("dealership: inventory status counts", all(r["count"] == status.get(r["status"], 0) for r in st["rows"])
      and st["total"] == sum(status.values()) and st["snapshot"])
check("dealership: available inventory = status 'available'",
      {x["id"]: x for x in ov["kpis"]}["available"]["value"] == status.get("available", 0))

# ---- Every built-in database -------------------------------------------------------------
for cid in ("dealership", "retail", "clinic", "markets"):
    s, ov = overview(cid)
    dated = [k for k in ov.get("kpis", []) if not k["snapshot"]]
    check(f"{cid}: meaningful overview", s == 200 and ov["source"] == "builtin" and not ov["problems"]
          and len(ov["kpis"]) >= 4 and all(k["value"] is not None and k["value"] > 0 for k in dated)
          and ov["comparison"] and all(k["previous"] is not None for k in dated)
          and ov["trend"] and len(ov["trend"]["months"]) == 12 and len(ov["trend"]["series"]) == 2
          and ov["breakdowns"] and all(b["rows"] for b in ov["breakdowns"]) and ov["status"] and ov["status"]["total"] > 0,
          f"-> {s} {ov.get('problems')} kpis={[(k['id'], round(k['value'] or 0, 2)) for k in ov.get('kpis', [])]}")

orders = q("retail", "SELECT COUNT(*) FROM orders WHERE status <> 'cancelled' AND EXTRACT(YEAR FROM order_date) = :y", y=latest)[0][0]
k = {x["id"]: x for x in overview("retail")[1]["kpis"]}
check("retail: orders KPI matches SQL", k["orders"]["value"] == orders, f"{k['orders']['value']} vs {orders}")
ns = q("clinic", "SELECT AVG((status = 'no_show')::int) FROM appointments WHERE EXTRACT(YEAR FROM appointment_date) = :y", y=latest)[0][0]
k = {x["id"]: x for x in overview("clinic")[1]["kpis"]}
check("clinic: no-show rate matches SQL", close(k["no_show"]["value"], ns, 1e-9), f"{k['no_show']['value']:.4f} vs {float(ns):.4f}")
inv = q("markets", "SELECT COUNT(DISTINCT investor_id) FROM trades WHERE EXTRACT(YEAR FROM trade_date) = :y", y=latest)[0][0]
k = {x["id"]: x for x in overview("markets")[1]["kpis"]}
check("markets: active investors matches SQL", k["investors"]["value"] == inv)

# ---- API --------------------------------------------------------------------------------------
check("unknown period -> 400", overview("retail", "1999")[0] == 400)
check("over-long period -> 422", client.get("/api/db/retail/dashboard/overview", params={"period": "x" * 20}).status_code == 422)
client.post("/api/connections/markets/disconnect")
check("database not connected -> 409", overview("markets")[0] == 409)

# ---- Validator and generic fallback -----------------------------------------------------------
from app.overview import derived_spec, validate  # noqa: E402
from app.profiles import get_profile  # noqa: E402
from app.services.schema_service import get_schema_service  # noqa: E402

with use_connection("retail"):
    schema = get_schema_service().get_schema()
    good = {"date": {"table": "orders", "column": "order_date", "noun": "orders"},
            "kpis": [{"id": "orders", "label": "Orders", "unit": "count", "agg": "count"}]}
    clean, problems = validate({**good, "kpis": good["kpis"] + [
        {"id": "bad", "label": "Bad", "unit": "money", "agg": "sum", "value": "status"},
        {"id": "x", "label": "X", "unit": "count", "agg": "median"}]}, schema)
    check("validator keeps good KPIs, drops bad ones with reasons", [k["id"] for k in clean["kpis"]] == ["orders"] and len(problems) == 2,
          f"-> {problems}")
    clean, problems = validate({**good, "date": {"table": "orders", "column": "status"}}, schema)
    check("validator rejects a non-date date column", not clean and problems)
    clean, problems = validate({**good, "breakdowns": [{"id": "b", "title": "B", "group_by": ["ghost"],
                                                        "measures": [{"id": "n", "label": "N", "unit": "count", "agg": "count"}]}]}, schema)
    check("validator drops a breakdown on an unknown column", clean["breakdowns"] == [] and problems)
    derived = derived_spec(get_profile("retail"), schema)
    clean, problems = validate(derived, schema)
    check("generic fallback overview is valid", clean and clean["kpis"] and not problems, f"-> {problems}")

print("\nFAILURES:", fails)
sys.exit(1 if fails else 0)
