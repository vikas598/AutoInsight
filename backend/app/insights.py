"""
AutoInsight — Insights as specs (forecast, segments, anomalies on any database)
================================================================================
The three analyses (SARIMA forecast, K-Means segmentation, Isolation Forest
anomaly detection — app/services/ml_service.py, unchanged) need data shaped a
certain way: a monthly series, one row per entity with a few numeric
features, one row per record with a few numeric features. A *spec* says how
to get that data from a particular database:

    {
      "forecast": [                                   # one or more metrics
        {"id": "orders", "label": "Number of orders", "unit": "count",
         "table": "orders", "date_column": "order_date", "agg": "count",
         "filters": [{"column": "status", "op": "not_in", "values": ["cancelled"]}]},
        {"id": "revenue", "label": "Revenue", "unit": "money", "table": "orders",
         "date_column": "order_date", "agg": "sum", "value": "total_amount"}
      ],
      "segments": {
        "entity": "customer", "entity_plural": "customers",
        "table": "customers", "key": "id",
        "fact": {"table": "orders", "fk": "customer_id", "filters": [...]},
        "features": [
          {"id": "num_orders", "label": "orders", "title": "How often they order", "unit": "count", "agg": "count"},
          {"id": "total_spend", "label": "total spend", "unit": "money", "agg": "sum", "value": "total_amount"}
        ]
      },
      "anomalies": {
        "entity": "order", "entity_plural": "orders", "table": "orders", "key": "id",
        "joins": [{"table": "products", "on": [["product_id", "id"]]}],
        "features": [
          {"id": "total_amount", "label": "Order total", "unit": "money", "value": "total_amount"},
          {"id": "discount_pct", "label": "Discount share", "unit": "ratio",
           "value": {"div": ["discount_amount", "gross_amount"]}}
        ],
        "compare": {"bars": ["gross_amount", "total_amount"], "warn_if_below": ["total_amount", "cost"]}
      }
    }

A *value* is a column ("col" of the main table, or "table.col" of a joined
one), {"mul": [a, b]}, {"div": [a, b]} or, for anomalies,
{"count_related": {"table": t, "fk": col_in_t, "local": col_in_main}}.

Safety: specs are data, never SQL. Every table and column is checked
against the discovered schema (and its type: dates for date columns, numbers
for values), identifiers are quoted by the dialect, filter values are bound
parameters. Invalid analyses are dropped with a reason, not run.

Where specs come from: the built-in databases have curated ones (in
builtin_connections.json, via their profile); a database added by URI gets
one proposed by the LLM from its schema (validated the same way, cached with
its profile); without an LLM a minimal one is derived (forecast the number
of records per month of the profile's main date column).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import text

from app.db import get_connection_manager
from app.services.ml_service import run_anomaly_detection, run_clustering, run_forecast
from app.services.schema_service import Schema, TableInfo, get_schema_service, quote_table

UNITS = {"count", "money", "number", "ratio"}
AGGS = {"count", "sum", "avg"}
OPS = {"eq", "ne", "in", "not_in", "not_null", "is_null"}
MAX_ROWS = 200_000
_ID = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
_NUMERIC = re.compile(r"(INT|NUMERIC|DECIMAL|REAL|DOUBLE|FLOAT|MONEY)", re.I)
_DATE = re.compile(r"(DATE|TIMESTAMP)", re.I)


class SpecError(ValueError):
    """A spec refers to something that doesn't exist or doesn't fit."""


# ===========================================================================
# Compiling values and filters to SQL
# ===========================================================================
@dataclass
class _Ctx:
    schema: Schema
    q: Any                                  # identifier quoting function
    tables: dict[str, tuple[str, TableInfo]]  # table key -> (alias, info); "" = main table
    main: str

    def column(self, ref: str, numeric: bool = False, date: bool = False) -> str:
        if not isinstance(ref, str) or not ref:
            raise SpecError(f"expected a column name, got {ref!r}")
        if "." in ref and ref.rsplit(".", 1)[0] in self.tables:
            tkey, col = ref.rsplit(".", 1)
        else:
            tkey, col = self.main, ref
        alias, info = self.tables[tkey]
        match = next((c for c in info.columns if c.name == col), None)
        if match is None:
            raise SpecError(f"no column `{col}` in `{info.name}`")
        if numeric and not _NUMERIC.search(match.type):
            raise SpecError(f"`{info.name}.{col}` is {match.type}, not a number")
        if date and not _DATE.search(match.type):
            raise SpecError(f"`{info.name}.{col}` is {match.type}, not a date")
        return f"{alias}.{self.q(col)}"

    def value(self, v: Any, allow_related: bool = False) -> str:
        if isinstance(v, str):
            return f"({self.column(v, numeric=True)})::float"
        if isinstance(v, dict) and len(v) == 1:
            op, args = next(iter(v.items()))
            if op in ("mul", "div") and isinstance(args, list) and len(args) == 2:
                a, b = (self.value(x, allow_related) for x in args)
                return f"({a} * {b})" if op == "mul" else f"({a} / NULLIF({b}, 0))"
            if op == "count_related" and allow_related and isinstance(args, dict):
                rel = self.schema.tables.get(str(args.get("table")))
                if rel is None:
                    raise SpecError(f"no table `{args.get('table')}`")
                fk, local = str(args.get("fk")), str(args.get("local"))
                if fk not in {c.name for c in rel.columns}:
                    raise SpecError(f"no column `{fk}` in `{rel.name}`")
                local_sql = self.column(local)
                return f"(SELECT COUNT(*) FROM {quote_table(rel)} r WHERE r.{self.q(fk)} = {local_sql})::float"
        raise SpecError(f"unsupported value {json.dumps(v)[:80]}")

    def filters(self, filters: Any, params: dict) -> list[str]:
        out = []
        for i, f in enumerate(filters or []):
            if not isinstance(f, dict) or f.get("op") not in OPS:
                raise SpecError(f"bad filter {json.dumps(f)[:80]}")
            col = self.column(str(f.get("column")))
            op = f["op"]
            if op == "not_null":
                out.append(f"{col} IS NOT NULL")
            elif op == "is_null":
                out.append(f"{col} IS NULL")
            elif op in ("eq", "ne"):
                if not isinstance(f.get("value"), (str, int, float, bool)):
                    raise SpecError("filter value must be a string or number")
                key = f"p{len(params)}"
                params[key] = f["value"]
                out.append(f"{col} {'=' if op == 'eq' else '<>'} :{key}")
            else:
                values = f.get("values")
                if not isinstance(values, list) or not values or not all(isinstance(x, (str, int, float)) for x in values):
                    raise SpecError("filter values must be a list of strings or numbers")
                keys = []
                for x in values:
                    key = f"p{len(params)}"
                    params[key] = x
                    keys.append(f":{key}")
                out.append(f"{col} {'IN' if op == 'in' else 'NOT IN'} ({', '.join(keys)})")
        return out


def _ctx(schema: Schema, main: str, joins: Any = None) -> tuple[_Ctx, str]:
    """Context with the main table aliased `b` and joins `j0, j1, …`; returns the FROM clause."""
    engine = get_connection_manager().read_engine
    q = engine.dialect.identifier_preparer.quote_identifier
    info = schema.tables.get(main)
    if info is None:
        raise SpecError(f"no table `{main}`")
    ctx = _Ctx(schema=schema, q=q, tables={main: ("b", info)}, main=main)
    from_sql = f"{quote_table(info, engine)} b"
    for i, j in enumerate(joins or []):
        jt = schema.tables.get(str((j or {}).get("table")))
        on = (j or {}).get("on")
        if jt is None or not isinstance(on, list) or not on:
            raise SpecError(f"bad join {json.dumps(j)[:80]}")
        alias = f"j{i}"
        conds = []
        for pair in on:
            if not (isinstance(pair, list) and len(pair) == 2):
                raise SpecError("join `on` needs [local_column, joined_column] pairs")
            local = ctx.column(str(pair[0]))
            if pair[1] not in {c.name for c in jt.columns}:
                raise SpecError(f"no column `{pair[1]}` in `{jt.name}`")
            conds.append(f"{alias}.{q(pair[1])} = {local}")
        ctx.tables[jt.name] = (alias, jt)
        from_sql += f" LEFT JOIN {quote_table(jt, engine)} {alias} ON {' AND '.join(conds)}"
    return ctx, from_sql


def _check_meta(item: dict, what: str) -> None:
    if not _ID.match(str(item.get("id", ""))):
        raise SpecError(f"{what} needs an id of lowercase letters, digits and _")
    if not str(item.get("label", "")).strip():
        raise SpecError(f"{what} `{item.get('id')}` needs a label")
    if item.get("unit", "number") not in UNITS:
        raise SpecError(f"{what} `{item.get('id')}` has an unknown unit")


# ===========================================================================
# SQL for each analysis
# ===========================================================================
def forecast_sql(schema: Schema, m: dict) -> tuple[str, dict]:
    _check_meta(m, "forecast metric")
    ctx, from_sql = _ctx(schema, str(m.get("table")), m.get("joins"))
    date = ctx.column(str(m.get("date_column")), date=True)
    agg = m.get("agg", "count")
    if agg not in AGGS:
        raise SpecError(f"unknown aggregate {agg!r}")
    if agg == "count":
        measure = "COUNT(*)"
    else:
        val = ctx.value(m.get("value"))
        measure = f"COALESCE(SUM({val}), 0)" if agg == "sum" else f"AVG({val})"
    params: dict = {}
    where = [f"{date} IS NOT NULL"] + ctx.filters(m.get("filters"), params)
    sql = (f"SELECT DATE_TRUNC('month', {date})::date AS month, ({measure})::float AS value "
           f"FROM {from_sql} WHERE {' AND '.join(where)} GROUP BY 1 ORDER BY 1")
    return sql, params


def segments_sql(schema: Schema, s: dict) -> tuple[str, dict]:
    for k in ("entity", "entity_plural"):
        if not str(s.get(k, "")).strip():
            raise SpecError(f"segments need `{k}`")
    entity = schema.tables.get(str(s.get("table")))
    if entity is None:
        raise SpecError(f"no table `{s.get('table')}`")
    key = str(s.get("key"))
    if key not in {c.name for c in entity.columns}:
        raise SpecError(f"no column `{key}` in `{entity.name}`")
    fact = s.get("fact") or {}
    ctx, from_sql = _ctx(schema, str(fact.get("table")))
    fk = ctx.column(str(fact.get("fk")))
    features = s.get("features") or []
    if not 2 <= len(features) <= 6:
        raise SpecError("segments need 2 to 6 features")
    selects = []
    for f in features:
        _check_meta(f, "segment feature")
        agg = f.get("agg", "sum")
        if agg not in AGGS:
            raise SpecError(f"unknown aggregate {agg!r}")
        if agg == "count":
            expr = "COUNT(*)::float"
        else:
            val = ctx.value(f.get("value"))
            expr = f"COALESCE({'SUM' if agg == 'sum' else 'AVG'}({val}), 0)::float"
        selects.append(f"{expr} AS {ctx.q(f['id'])}")
    params: dict = {}
    where = ctx.filters(fact.get("filters"), params)
    engine = get_connection_manager().read_engine
    sql = (f"SELECT e.{ctx.q(key)} AS label, {', '.join(selects)} "
           f"FROM {quote_table(entity, engine)} e JOIN {from_sql} ON {fk} = e.{ctx.q(key)} "
           f"{'WHERE ' + ' AND '.join(where) if where else ''} "
           f"GROUP BY e.{ctx.q(key)} HAVING COUNT(*) > 0")
    return sql, params


def anomalies_sql(schema: Schema, a: dict) -> tuple[str, dict]:
    for k in ("entity", "entity_plural"):
        if not str(a.get(k, "")).strip():
            raise SpecError(f"anomalies need `{k}`")
    ctx, from_sql = _ctx(schema, str(a.get("table")), a.get("joins"))
    key = ctx.column(str(a.get("key")))
    features = a.get("features") or []
    if not 2 <= len(features) <= 8:
        raise SpecError("anomalies need 2 to 8 features")
    selects = []
    for f in features:
        _check_meta(f, "anomaly feature")
        selects.append(f"{ctx.value(f.get('value'), allow_related=True)} AS {ctx.q(f['id'])}")
    ids = {f["id"] for f in features}
    compare = a.get("compare")
    if compare:
        bars = compare.get("bars") or []
        if not (isinstance(bars, list) and 1 <= len(bars) <= 2 and set(bars) <= ids):
            raise SpecError("compare.bars must name 1-2 features")
        warn = compare.get("warn_if_below")
        if warn and not (isinstance(warn, list) and len(warn) == 2 and set(warn) <= ids):
            raise SpecError("compare.warn_if_below must name 2 features")
    params: dict = {}
    where = ctx.filters(a.get("filters"), params)
    sql = (f"SELECT {key} AS label, {', '.join(selects)} FROM {from_sql} "
           f"{'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY 1 LIMIT {MAX_ROWS}")
    return sql, params


# ===========================================================================
# Validation: keep what compiles, explain what doesn't
# ===========================================================================
def validate(spec: dict | None, schema: Schema) -> tuple[dict, list[str]]:
    """The usable part of `spec`, plus a reason for every part dropped."""
    clean: dict = {}
    problems: list[str] = []
    spec = spec if isinstance(spec, dict) else {}

    metrics = []
    for m in spec.get("forecast") or []:
        try:
            forecast_sql(schema, m)
            metrics.append(m)
        except (SpecError, AttributeError, TypeError) as e:
            problems.append(f"forecast `{(m or {}).get('id', '?')}`: {e}")
    seen: set[str] = set()
    metrics = [m for m in metrics if not (m["id"] in seen or seen.add(m["id"]))]
    if metrics:
        clean["forecast"] = metrics

    for kind, build in (("segments", segments_sql), ("anomalies", anomalies_sql)):
        part = spec.get(kind)
        if not part:
            continue
        try:
            build(schema, part)
            clean[kind] = part
        except (SpecError, AttributeError, TypeError) as e:
            problems.append(f"{kind}: {e}")
    return clean, problems


def catalog(spec: dict) -> dict:
    """What the Insights page needs to offer the analyses (no SQL)."""
    def feats(fs):
        return [{"id": f["id"], "label": f["label"], "title": f.get("title"), "unit": f.get("unit", "number")} for f in fs]
    out: dict = {"forecast": [], "segments": None, "anomalies": None}
    for m in spec.get("forecast", []):
        out["forecast"].append({"id": m["id"], "label": m["label"], "unit": m.get("unit", "number")})
    if spec.get("segments"):
        s = spec["segments"]
        out["segments"] = {"entity": s["entity"], "entity_plural": s["entity_plural"], "features": feats(s["features"])}
    if spec.get("anomalies"):
        a = spec["anomalies"]
        out["anomalies"] = {"entity": a["entity"], "entity_plural": a["entity_plural"], "features": feats(a["features"])}
    return out


# ===========================================================================
# Running an analysis
# ===========================================================================
def _read(sql: str, params: dict) -> pd.DataFrame:
    engine = get_connection_manager().read_engine
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def _fill_missing(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Models can't take NaN: use each column's median (0 if all missing)."""
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
        med = df[c].median()
        df[c] = df[c].fillna(0.0 if np.isnan(med) else med)
    return df


def pick_metric(spec: dict, query: str = "", metric_id: str | None = None) -> dict:
    """The forecast metric asked for: by id, else by words in the question, else the first."""
    metrics = spec.get("forecast") or []
    if not metrics:
        raise SpecError("no forecast is set up for this database")
    if metric_id:
        for m in metrics:
            if m["id"] == metric_id:
                return m
        raise SpecError(f"unknown forecast metric {metric_id!r}")
    words = set(re.findall(r"[a-z]+", query.lower()))
    money_words = {"revenue", "rupees", "value", "turnover", "sales", "amount", "billing", "billed", "income", "money"}
    def score(m):
        label = set(re.findall(r"[a-z]+", f"{m['id']} {m['label']}".lower().replace("_", " ")))
        s = len(words & label) * 2
        if m.get("unit") == "money" and words & money_words - {"sales"}:
            s += 3
        return s
    best = max(metrics, key=score)
    return best if score(best) > 0 else metrics[0]


def forecast(spec: dict, metric: dict, horizon: int) -> dict:
    schema = get_schema_service().get_schema()
    sql, params = forecast_sql(schema, metric)
    df = _read(sql, params)
    if df.empty:
        raise ValueError("Forecast needs ≥24 monthly points, got 0")
    df["month"] = pd.to_datetime(df["month"])
    # Months with no records count as zero (sums/counts); averages interpolate
    full = df.set_index("month").asfreq("MS")
    full["value"] = full["value"].fillna(0.0) if metric.get("agg", "count") != "avg" else full["value"].interpolate()
    df = full.reset_index()
    result = run_forecast(df, horizon=horizon)
    if _implausible(result, df["value"]):
        # A seasonal model on ~3 years can overreact to one outlier month;
        # the plain trend model is steadier. Keep whichever is plausible.
        plain = run_forecast(df, horizon=horizon, seasonal=False)
        if not _implausible(plain, df["value"]):
            plain["note"] = "The seasonal model gave implausible values, so a trend-only model (ARIMA) was used."
            return plain
        result["note"] = "The forecast looks unreliable: the history is short or irregular. Treat it with caution."
    return result


def _implausible(result: dict, history: pd.Series) -> bool:
    """Negative forecasts for a never-negative series, or more than 3x the record high."""
    preds = [f["forecast"] for f in result["forecast"]]
    hi = float(history.max()) if len(history) else 0.0
    if (history >= 0).all() and any(p < 0 for p in preds):
        return True
    return hi > 0 and any(p > 3 * hi for p in preds)


def segments(spec: dict) -> dict:
    s = spec["segments"]
    schema = get_schema_service().get_schema()
    sql, params = segments_sql(schema, s)
    cols = [f["id"] for f in s["features"]]
    df = _fill_missing(_read(sql, params), cols)
    return run_clustering(df, cols)


def anomalies(spec: dict) -> dict:
    a = spec["anomalies"]
    schema = get_schema_service().get_schema()
    sql, params = anomalies_sql(schema, a)
    cols = [f["id"] for f in a["features"]]
    df = _fill_missing(_read(sql, params), cols)
    return run_anomaly_detection(df, cols)


# ===========================================================================
# Specs: built-in, generated, or derived
# ===========================================================================
def derived_spec(profile, schema: Schema) -> dict:
    """Without an LLM: forecast the number of records per month of the main date column."""
    if not profile.date_column or "." not in profile.date_column:
        return {}
    table, col = profile.date_column.rsplit(".", 1)
    noun = table.split(".")[-1].replace("_", " ")
    return {"forecast": [{"id": "records", "label": f"Number of {noun} records", "unit": "count",
                          "table": table, "date_column": col, "agg": "count"}]}


GENERATE_PROMPT = """You design analyses for a data tool on a PostgreSQL database that belongs to {subject}.
The tool can run three analyses; describe how to get each one's data from the tables below.

Return a JSON object (valid JSON only) with these keys; leave a key out if the tables can't support it:
{{
  "forecast": [   // 1-2 monthly measures worth forecasting, e.g. number of orders and revenue
    {{"id": "orders", "label": "Number of orders", "unit": "count", "table": "<table>",
      "date_column": "<date column of that table>", "agg": "count"}},
    {{"id": "revenue", "label": "Revenue", "unit": "money", "table": "<table>",
      "date_column": "<date column>", "agg": "sum", "value": "<numeric column of that table>"}}
  ],
  "segments": {{  // group the main kind of customer/person by their activity in a related table
    "entity": "customer", "entity_plural": "customers", "table": "<entity table>", "key": "<its primary key>",
    "fact": {{"table": "<activity table>", "fk": "<column in it pointing at the entity key>"}},
    "features": [   // 3 features
      {{"id": "num_orders", "label": "orders", "title": "How often they buy", "unit": "count", "agg": "count"}},
      {{"id": "total_spend", "label": "total spend", "title": "How much they spend", "unit": "money", "agg": "sum", "value": "<numeric column of the activity table>"}},
      {{"id": "avg_order", "label": "average order", "title": "Typical order size", "unit": "money", "agg": "avg", "value": "<same column>"}}
    ]
  }},
  "anomalies": {{  // find unusual records in the main transaction table
    "entity": "order", "entity_plural": "orders", "table": "<table>", "key": "<its primary key>",
    "features": [   // 3-5 numeric measures of one record
      {{"id": "total", "label": "Total", "unit": "money", "value": "<numeric column>"}},
      {{"id": "discount_share", "label": "Discount share", "unit": "ratio", "value": {{"div": ["<column>", "<column>"]}}}}
    ]
  }}
}}

Rules:
- Use ONLY tables and columns listed below; numeric values must use numeric columns, date_column a date column.
- A "value" is a column name of the table, or {{"mul": [a, b]}} / {{"div": [a, b]}} of two values.
- units: "count", "money", "number" or "ratio". ids: lowercase letters, digits and _.

Tables:
{tables}

Return ONLY the JSON object."""


def generate_spec(profile, schema: Schema) -> dict | None:
    from app.llm import chat, is_llm_available
    from app.profiles import _schema_digest

    if not is_llm_available():
        return None
    try:
        raw = chat(
            messages=[{"role": "user", "content": GENERATE_PROMPT.format(subject=profile.subject, tables=_schema_digest(schema))}],
            temperature=0, json_mode=True, max_tokens=1200,
        )
        data = json.loads(raw)
    except Exception as e:
        print(f"[insights] spec generation failed: {e}")
        return None
    return data if isinstance(data, dict) else None


# ===========================================================================
# The usable spec of a database (cached per connection)
# ===========================================================================
_specs: dict[str, tuple[dict, list[str], str]] = {}


def get_spec(connection_id: str | None = None) -> tuple[dict, list[str], str]:
    """
    (spec, problems, source) for a database. source is "builtin",
    "generated" or "derived". A generated spec is saved with the profile.
    """
    from app.connections import current_connection_id
    from app.profiles import get_profile, save_profile

    cid = connection_id or current_connection_id()
    if cid in _specs:
        return _specs[cid]
    profile = get_profile(cid)
    schema = get_schema_service(connection_id=cid).get_schema()
    raw, source = profile.insights, profile.source
    retry_later = False
    if raw is None and profile.source == "generated":
        raw = generate_spec(profile, schema)
        if raw is not None:
            profile.insights = raw
            save_profile(profile, schema)
        else:
            retry_later = True              # e.g. the LLM was rate-limited: try again next time
    clean, problems = validate(raw, schema) if raw else ({}, [])
    if not clean:
        clean, more = validate(derived_spec(profile, schema), schema)
        problems += more
        source = "derived"
    result = (clean, problems, source)
    if not retry_later:
        _specs[cid] = result
    return result


def forget_spec(connection_id: str) -> None:
    _specs.pop(connection_id, None)
