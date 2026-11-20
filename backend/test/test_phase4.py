"""
AutoInsight — Insights on every database (Phase 4)
====================================================
In-process (TestClient, throwaway app store). Needs the four built-in demo
databases; works without an LLM (narratives then fall back to plain text).

  * the insights catalog of each built-in database
  * every analysis runs on every built-in database through
    POST /api/db/{id}/insights/run, with labels, units and entities from
    its spec, and charts titled accordingly
  * the spec validator drops what doesn't fit the schema, with a reason
  * forecast metric picking from a question

Run from backend/:
    PYTHONPATH=. python test/test_phase4.py
"""
import sys
import warnings

import _api_client

warnings.filterwarnings("ignore")
fails = 0


def check(label, ok, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}")


client = _api_client.make_client()
for cid in ("retail", "clinic", "markets"):
    client.post(f"/api/connections/{cid}/connect")

EXPECT = {
    "dealership": {"metrics": {"count", "revenue"}, "seg": "customers", "anom": "sales"},
    "retail": {"metrics": {"orders", "revenue"}, "seg": "customers", "anom": "orders"},
    "clinic": {"metrics": {"appointments", "billed"}, "seg": "patients", "anom": "invoices"},
    "markets": {"metrics": {"volume", "investor_value"}, "seg": "investors", "anom": "trades"},
}

for cid, exp in EXPECT.items():
    r = client.get(f"/api/db/{cid}/insights")
    cat = r.json() if r.status_code == 200 else {}
    check(f"{cid}: catalog", r.status_code == 200 and cat.get("source") == "builtin"
          and {m["id"] for m in cat["forecast"]} == exp["metrics"]
          and cat["segments"]["entity_plural"] == exp["seg"] and cat["anomalies"]["entity_plural"] == exp["anom"]
          and not cat["problems"], f"-> {r.status_code} {cat.get('problems')}")

    for metric in sorted(exp["metrics"]):
        r = client.post(f"/api/db/{cid}/insights/run", json={"kind": "forecast", "metric": metric, "horizon": 6})
        b = r.json()
        s = (b.get("ml_result") or {}).get("summary", {})
        rows = (b.get("chart_config") or {}).get("data") or []
        future = [x for x in rows if x.get("forecast") is not None]
        plausible = all(x["forecast"] >= 0 for x in future)
        check(f"{cid}: forecast {metric}", b.get("status") == "complete" and s.get("metric") == metric
              and s.get("metric_label") and s.get("unit") and s.get("horizon_months") == 6 and len(future) == 6 and plausible,
              f"-> {b.get('status')} {s.get('metric_label')!r} {s.get('model')} {b.get('error') or ''} {s.get('note') or ''}")

    r = client.post(f"/api/db/{cid}/insights/run", json={"kind": "segments"})
    b = r.json()
    s = (b.get("ml_result") or {}).get("summary", {})
    rows = (b.get("chart_config") or {}).get("data") or []
    ids = [f["id"] for f in s.get("features", [])]
    check(f"{cid}: segments", b.get("status") == "complete" and s.get("entity_plural") == exp["seg"]
          and len(ids) == 3 and rows and all(k in rows[0] for k in ids + ["cluster", "size"])
          and exp["seg"] in (b.get("chart_config") or {}).get("title", "").lower(),
          f"-> k={s.get('k')} sil={s.get('silhouette_score')} n={s.get('n_records')} {b.get('error') or ''}")

    r = client.post(f"/api/db/{cid}/insights/run", json={"kind": "anomalies"})
    b = r.json()
    s = (b.get("ml_result") or {}).get("summary", {})
    rows = (b.get("chart_config") or {}).get("data") or []
    ids = [f["id"] for f in s.get("features", [])]
    check(f"{cid}: anomalies", b.get("status") == "complete" and s.get("entity_plural") == exp["anom"]
          and rows and "record_id" in rows[0] and all(k in rows[0] for k in ids) and s.get("anomalies_found", 0) > 0,
          f"-> {s.get('anomalies_found')} of {s.get('total_records')} {b.get('error') or ''}")

check("unknown kind refused", client.post("/api/db/retail/insights/run", json={"kind": "magic"}).status_code == 400)
check("unknown metric explained", client.post("/api/db/retail/insights/run",
      json={"kind": "forecast", "metric": "nope"}).json().get("status") == "error")

# ---- Validator -------------------------------------------------------------------
from app.connections import use_connection  # noqa: E402
from app.insights import pick_metric, validate  # noqa: E402
from app.services.schema_service import get_schema_service  # noqa: E402

with use_connection("retail"):
    schema = get_schema_service().get_schema()
    good = {"id": "orders", "label": "Orders", "unit": "count", "table": "orders", "date_column": "order_date", "agg": "count"}
    cases = [
        ("unknown table", {**good, "table": "nope"}),
        ("date column that isn't a date", {**good, "date_column": "status"}),
        ("sum of a text column", {**good, "agg": "sum", "value": "status"}),
        ("bad id", {**good, "id": "Bad Id!"}),
        ("filter on unknown column", {**good, "filters": [{"column": "ghost", "op": "eq", "value": 1}]}),
        ("unknown filter op", {**good, "filters": [{"column": "status", "op": "like", "value": "x"}]}),
        ("SQL in a value", {**good, "agg": "sum", "value": "total_amount); DROP TABLE orders; --"}),
    ]
    for label, metric in cases:
        clean, problems = validate({"forecast": [metric]}, schema)
        check(f"validator drops: {label}", "forecast" not in clean and problems, f"-> {problems[:1]}")
    clean, problems = validate({"forecast": [good], "segments": {"entity": "x"}}, schema)
    check("validator keeps the good part, explains the bad", "forecast" in clean and "segments" not in clean
          and any(p.startswith("segments") for p in problems))

    spec = {"forecast": [{"id": "orders", "label": "Number of orders", "unit": "count"},
                         {"id": "revenue", "label": "Revenue", "unit": "money"}]}
    check("metric picked from question: revenue", pick_metric(spec, "Forecast revenue for next quarter")["id"] == "revenue")
    check("metric picked from question: orders", pick_metric(spec, "How many orders next month?")["id"] == "orders")
    check("metric default is the first", pick_metric(spec, "forecast please")["id"] == "orders")

print("\nFAILURES:", fails)
sys.exit(1 if fails else 0)
