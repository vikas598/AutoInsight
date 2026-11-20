#!/usr/bin/env python3
"""
AutoInsight — offline checks for the demo-database seed generators
====================================================================
Runs each generator's build() in memory (no database needed) and checks:

  1. Integrity against schema.sql — CHECK (... IN ...) values, NOT NULL
     columns without a default, foreign keys, UNIQUE columns / pairs.
  2. Business invariants — totals add up, prices are consistent, etc.
  3. Planted patterns — using the backend's own ML functions
     (app/services/ml_service.py): seasonality for forecasting, groups for
     segmentation, planted records among the most anomalous.

Usage (from the project root):
    python database/verify_seed_data.py              # all three
    python database/verify_seed_data.py markets      # one
"""

from __future__ import annotations

import importlib.util
import re
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
warnings.filterwarnings("ignore")
from app.services.ml_service import run_anomaly_detection, run_clustering, run_forecast  # noqa: E402

FAILS: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def load_generator(name: str):
    spec = importlib.util.spec_from_file_location(f"gen_{name}", HERE / name / "generate_seed_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Integrity against schema.sql
# ---------------------------------------------------------------------------
def parse_schema(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    tables = {}
    for m in re.finditer(r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\n\);", text, re.S):
        name, body = m.group(1), m.group(2)
        info = {"checks": {}, "required": [], "fks": {}, "unique": [], "unique_pairs": []}
        for cm in re.finditer(r"CHECK\s*\((\w+)\s+IN\s*\(([^)]*)\)\)", body, re.S):
            info["checks"][cm.group(1)] = re.findall(r"'([^']*)'", cm.group(2))
        for line in body.splitlines():
            line = line.strip()
            col = re.match(r"(\w+)\s+(?!CHECK|UNIQUE)[A-Z]", line)
            if not col or line.startswith(("UNIQUE", "CHECK")):
                continue
            c = col.group(1)
            if "NOT NULL" in line and "DEFAULT" not in line and "SERIAL" not in line:
                info["required"].append(c)
            fk = re.search(r"REFERENCES (\w+)\(id\)", line)
            if fk:
                info["fks"][c] = fk.group(1)
            if re.search(r"\bUNIQUE\b", line):
                info["unique"].append(c)
        for um in re.finditer(r"^\s*UNIQUE \((\w+), (\w+)\)", body, re.M):
            info["unique_pairs"].append((um.group(1), um.group(2)))
        tables[name] = info
    return tables


def check_integrity(name: str, data: dict, columns: dict[str, list[str]]) -> None:
    schema = parse_schema(HERE / name / "schema.sql")
    ids = {t: {r["id"] for r in rows} for t, rows in data.items() if not t.startswith("_")}
    for table, info in schema.items():
        rows = data[table]
        cols = columns[table]
        bad = [(c, r.get(c)) for r in rows for c, allowed in info["checks"].items()
               if r.get(c) is not None and r.get(c) not in allowed]
        check(f"{table}: CHECK values", not bad, f"{bad[:3]}" if bad else f"{len(info['checks'])} constrained columns")
        missing = [c for c in info["required"] if c not in cols and c not in ("created_at",)]
        nulls = [(c, r["id"]) for r in rows for c in info["required"] if c in cols and r.get(c) is None]
        check(f"{table}: required columns present & non-null", not missing and not nulls,
              f"missing={missing} nulls={nulls[:3]}" if missing or nulls else "")
        dangling = [(c, r[c]) for r in rows for c, ref in info["fks"].items()
                    if r.get(c) is not None and r[c] not in ids[ref]]
        check(f"{table}: foreign keys resolve", not dangling, f"{dangling[:3]}" if dangling else f"{len(info['fks'])} FKs")
        dup = [c for c in info["unique"] + ["id"]
               if len({r[c] for r in rows if r.get(c) is not None}) != sum(r.get(c) is not None for r in rows)]
        dup += [p for p in info["unique_pairs"] if len({(r[p[0]], r[p[1]]) for r in rows}) != len(rows)]
        check(f"{table}: unique columns", not dup, f"duplicates in {dup}" if dup else "")


# ---------------------------------------------------------------------------
# Shared pattern helpers
# ---------------------------------------------------------------------------
def monthly_forecast(label: str, dates: list, values: list | None = None, peak_months=(), low_months=()):
    s = pd.Series(values if values is not None else [1] * len(dates), index=pd.to_datetime(dates))
    monthly = s.resample("MS").sum()
    by_month = monthly.groupby(monthly.index.month).mean()
    peaks = list(by_month.sort_values(ascending=False).index[:3])
    check(f"{label}: seasonal peak months {list(peak_months)} among the top 3", all(m in peaks for m in peak_months),
          f"top months {peaks}")
    if low_months:
        lows = list(by_month.sort_values().index[:4])
        check(f"{label}: low months {list(low_months)} among the bottom 4", all(m in lows for m in low_months),
              f"bottom months {lows}")
    df = pd.DataFrame({"month": monthly.index, "value": monthly.values.astype(float)})
    r = run_forecast(df, horizon=3)
    lower_ok = all(f["lower"] > 0 for f in r["forecast"])
    check(f"{label}: forecast runs ({r['model']}), 80% band stays positive", lower_ok,
          f"{len(df)} months; next = {r['forecast'][0]['forecast']:,.0f} "
          f"({r['forecast'][0]['lower']:,.0f}–{r['forecast'][0]['upper']:,.0f})")


def segmentation(label: str, df: pd.DataFrame, features: list[str], expect_k=(2, 4)):
    r = run_clustering(df, features)
    check(f"{label}: segmentation finds {expect_k[0]}–{expect_k[1]} groups", expect_k[0] <= r["optimal_k"] <= expect_k[1],
          f"k={r['optimal_k']}, separation {r['silhouette_score']:.2f}, sizes "
          f"{sorted((c['size'] for c in r['cluster_sizes']), reverse=True)}")
    return r


def anomalies(label: str, df: pd.DataFrame, features: list[str], planted: set, min_found: int):
    r = run_anomaly_detection(df, features)
    flagged = [a["label"] for a in r["anomalies"]]
    top = set(flagged[:20])
    found = planted & set(flagged)
    check(f"{label}: ≥{min_found} of {len(planted)} planted records flagged", len(found) >= min_found,
          f"{len(found)} flagged ({len(planted & top)} in the top 20 of {r['anomaly_count']})")


def planted_ids(notes: list[str], prefix: str) -> set[int]:
    return {int(re.match(rf"{prefix} (\d+)", n).group(1)) for n in notes if n.startswith(prefix + " ")}


# ---------------------------------------------------------------------------
# Per-database checks
# ---------------------------------------------------------------------------
def verify_retail(mod) -> None:
    d = mod.build()
    check_integrity("retail", d, dict(mod.TABLES))
    items_by_order = defaultdict(list)
    for it in d["order_items"]:
        items_by_order[it["order_id"]].append(it)
    bad = [o["id"] for o in d["orders"]
           if abs(sum(i["line_total"] for i in items_by_order[o["id"]]) - o["gross_amount"]) > 0.05
           or abs(o["gross_amount"] - o["discount_amount"] - o["total_amount"]) > 0.05
           or sum(i["quantity"] for i in items_by_order[o["id"]]) != o["items_count"]]
    check("orders: gross = Σ lines, total = gross − discount, items_count = Σ qty", not bad, f"{bad[:5]}")
    online = {s["id"] for s in d["stores"] if s["store_type"] == "online"}
    check("online orders use the online store", all((o["store_id"] in online) == (o["channel"] == "online") for o in d["orders"]))
    first = {}
    for o in d["orders"]:
        first.setdefault(o["customer_id"], o["order_date"])
    check("customers sign up before their first order",
          all(c["signup_date"] <= first.get(c["id"], c["signup_date"]) for c in d["customers"]))
    share = {y: np.mean([o["channel"] == "online" for o in d["orders"] if o["order_date"].year == y]) for y in (2022, 2023, 2024)}
    check("online share grows every year", share[2022] < share[2023] < share[2024],
          ", ".join(f"{y}: {v:.0%}" for y, v in share.items()))
    cat = {p["id"]: p["category"] for p in d["products"]}
    sold = Counter(cat[i["product_id"]] for i in d["order_items"])
    ret = Counter(cat[r["product_id"]] for r in d["returns"])
    rates = {c: ret[c] / sold[c] for c in sold}
    check("apparel has the highest return rate", max(rates, key=rates.get) == "apparel",
          ", ".join(f"{c} {v:.1%}" for c, v in sorted(rates.items(), key=lambda x: -x[1])[:3]))

    monthly_forecast("orders per month", [o["order_date"] for o in d["orders"]], peak_months=(10, 11))
    orders = pd.DataFrame(d["orders"])
    cust = orders.groupby("customer_id").agg(num_orders=("id", "count"), total_spend=("total_amount", "sum"),
                                              avg_order_value=("total_amount", "mean")).reset_index()
    cust = cust.rename(columns={"customer_id": "label"})
    segmentation("customers", cust, ["num_orders", "total_spend", "avg_order_value"])
    orders["discount_pct"] = orders["discount_amount"] / orders["gross_amount"].where(orders["gross_amount"] > 0, 1)
    orders["label"] = orders["id"]
    anomalies("orders", orders, ["gross_amount", "discount_amount", "total_amount", "items_count", "discount_pct"],
              # the ₹1 line is a line-level glitch (unit price vs MRP), not visible in order totals
              planted_ids([n for n in d["_anomalies"] if "priced at ₹1" not in n], "order"), 5)


def verify_clinic(mod) -> None:
    d = mod.build()
    check_integrity("clinic", d, dict(mod.TABLES))
    tr = defaultdict(float)
    for t in d["treatments"]:
        tr[t["appointment_id"]] += t["cost"]
    bad = [i["id"] for i in d["invoices"]
           if abs(i["net_amount"] - max(0.0, i["gross_amount"] - i["discount_amount"] - i["insurance_covered"])) > 0.05
           or abs(tr[i["appointment_id"]] - i["gross_amount"]) > 0.05]
    check("invoices: gross = Σ treatments, net = gross − discount − insurance (≥ 0)", not bad, f"{bad[:5]}")
    status = {a["id"]: a["status"] for a in d["appointments"]}
    check("invoices only for completed appointments", all(status[i["appointment_id"]] == "completed" for i in d["invoices"]))
    appt_dates = {a["id"]: a["appointment_date"] for a in d["appointments"]}
    check("no treatment / invoice for a future appointment date",
          all(appt_dates[i["appointment_id"]] <= i["invoice_date"] for i in d["invoices"]))
    tele = [a for a in d["appointments"] if a["visit_type"] == "teleconsult"]
    tele_share = {y: np.mean([a["visit_type"] == "teleconsult" for a in d["appointments"] if a["appointment_date"].year == y])
                  for y in (2022, 2023, 2024)}
    check("teleconsult share grows every year", tele_share[2022] < tele_share[2023] < tele_share[2024],
          ", ".join(f"{y}: {v:.0%}" for y, v in tele_share.items()))
    ns = lambda rows: np.mean([a["status"] == "no_show" for a in rows])  # noqa: E731
    others = [a for a in d["appointments"] if a["visit_type"] != "teleconsult"]
    check("teleconsults have fewer no-shows", ns(tele) < ns(others), f"{ns(tele):.1%} vs {ns(others):.1%}")

    dept_of_doc = {doc["id"]: doc["department_id"] for doc in d["doctors"]}
    dept_name = {x["id"]: x["name"] for x in d["departments"]}
    gm = [a["appointment_date"] for a in d["appointments"] if dept_name[dept_of_doc[a["doctor_id"]]] == "General Medicine"]
    monthly_forecast("General Medicine visits per month", gm, peak_months=(8,))
    pul = [a["appointment_date"] for a in d["appointments"] if dept_name[dept_of_doc[a["doctor_id"]]] == "Pulmonology"]
    s = pd.Series(1, index=pd.to_datetime(pul)).resample("MS").sum()
    top = list(s.groupby(s.index.month).mean().sort_values(ascending=False).index[:3])
    check("Pulmonology peaks in winter (Nov–Jan)", all(m in (11, 12, 1) for m in top), f"top months {top}")
    monthly_forecast("all appointments per month", [a["appointment_date"] for a in d["appointments"]])

    inv = pd.DataFrame(d["invoices"])
    pat = inv.groupby("patient_id").agg(num_visits=("id", "count"), total_billed=("gross_amount", "sum"),
                                         avg_bill=("gross_amount", "mean")).reset_index().rename(columns={"patient_id": "label"})
    segmentation("patients", pat, ["num_visits", "total_billed", "avg_bill"])
    n_tr = Counter(t["appointment_id"] for t in d["treatments"])
    inv["num_treatments"] = inv["appointment_id"].map(n_tr)
    inv["cost_per_treatment"] = inv["gross_amount"] / inv["num_treatments"]
    inv["label"] = inv["id"]
    anomalies("invoices", inv, ["gross_amount", "discount_amount", "insurance_covered", "net_amount",
                                "num_treatments", "cost_per_treatment"],
              planted_ids(d["_anomalies"], "invoice"), 3)


def verify_markets(mod) -> None:
    d = mod.build()
    check_integrity("markets", d, dict(mod.TABLES))
    p = pd.DataFrame(d["daily_prices"])
    check("prices: low ≤ open/close ≤ high", bool(((p["low"] <= p[["open", "close"]].min(axis=1) + 0.01) &
                                                   (p[["open", "close"]].max(axis=1) <= p["high"] + 0.01)).all()))
    days = sorted(p["trade_date"].unique())
    check("no weekend trading days", all(x.weekday() < 5 for x in days), f"{len(days)} trading days")
    sym = {i["id"]: i["symbol"] for i in d["instruments"]}
    p["symbol"] = p["instrument_id"].map(sym)
    close = p.pivot(index="trade_date", columns="symbol", values="close")
    rets = close.pct_change().dropna()
    vol = rets.std() * np.sqrt(252)
    groups = {s[0]: s[8] for s in mod.STOCKS}
    gv = {g: vol[[s for s, gg in groups.items() if gg == g]].mean() for g in ("defensive", "core", "volatile")}
    check("volatility: defensive < core < volatile", gv["defensive"] < gv["core"] < gv["volatile"],
          ", ".join(f"{g} {v:.0%}" for g, v in gv.items()))
    idx = close["AIX50"]
    crash = idx.loc[pd.Timestamp("2023-02-28").date():pd.Timestamp("2023-03-24").date()]
    fall = crash.iloc[-1] / crash.iloc[0] - 1
    check("index falls 10–25% in the March 2023 crash", -0.25 < fall < -0.10, f"{fall:.1%}")
    gold = close["GOLD"].loc[crash.index]
    check("gold rises during the crash", gold.iloc[-1] > gold.iloc[0], f"{gold.iloc[-1] / gold.iloc[0] - 1:+.1%}")
    corr = rets["GOLD"].corr(rets["AIX50"])
    check("gold vs index daily returns mildly negative", corr < 0, f"correlation {corr:.2f}")
    eq = p[p["volume"].notna()]
    monthly_forecast("trading volume per month", list(eq["trade_date"]), list(eq["volume"].astype(float)),
                     peak_months=(3,), low_months=(8,))

    t = pd.DataFrame(d["trades"])
    # sells never exceed holdings (planted trades are buys)
    held = defaultdict(int)
    oversold = 0
    for r in t.sort_values("id").itertuples():                 # ids follow (date, time)
        key = (r.investor_id, r.instrument_id)
        held[key] += r.quantity if r.side == "buy" else -r.quantity
        oversold += held[key] < 0
    check("no investor sells more than they hold", oversold == 0)
    t["value"] = t["price"] * t["quantity"]
    inv = t.groupby("investor_id").agg(num_trades=("id", "count"), total_traded=("value", "sum"),
                                        avg_trade_value=("value", "mean")).reset_index().rename(columns={"investor_id": "label"})
    segmentation("investors", inv, ["num_trades", "total_traded", "avg_trade_value"])
    mclose = p.set_index(["instrument_id", "trade_date"])["close"]
    t["market_close"] = [mclose.get((i, dt), np.nan) for i, dt in zip(t["instrument_id"], t["trade_date"])]
    t["market_close"] = t["market_close"].fillna(t["price"])
    t["price_vs_market"] = t["price"] / t["market_close"]
    t["brokerage_pct"] = t["brokerage"] / t["value"]
    t["label"] = t["id"]
    anomalies("trades", t, ["quantity", "value", "price_vs_market", "brokerage_pct"],
              planted_ids(d["_anomalies"], "trade"), 4)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    names = sys.argv[1:] or ["retail", "clinic", "markets"]
    for name in names:
        print(f"\n=== {name} ===")
        {"retail": verify_retail, "clinic": verify_clinic, "markets": verify_markets}[name](load_generator(name))
    print(f"\n{len(FAILS)} failure(s)" + (": " + "; ".join(FAILS) if FAILS else ""))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
