"""
AutoInsight — Overview dashboards as specs (any database)
=========================================================
The Overview page of a database is described by an *overview spec* in its
profile, compiled to SQL by the same validated builder as the insights specs
(app/insights.py: columns checked against the schema, identifiers quoted,
filter values bound — never SQL text from a spec):

    {
      "date": {"table": "orders", "column": "order_date", "noun": "orders"},
      "kpis": [                                   # 2-5 key figures
        {"id": "revenue", "label": "Revenue", "unit": "money", "agg": "sum", "value": "total_amount",
         "filters": [...], "caption": "Orders not cancelled or returned"},
        {"id": "customers", "label": "Customers who ordered", "unit": "count",
         "agg": "count_distinct", "value": "customer_id"},
        {"id": "no_show", "label": "No-show rate", "unit": "ratio", "agg": "share",
         "match": [{"column": "status", "op": "eq", "value": "no_show"}]},
        {"id": "billed", "label": "Billed revenue", "unit": "money", "agg": "sum", "value": "net_amount",
         "table": "invoices", "date_column": "invoice_date"},          # own table and date
        {"id": "stock", "label": "Available inventory", "unit": "count", "agg": "count",
         "table": "vehicles", "snapshot": true, "filters": [...]}    # not tied to the period
      ],
      "trend": {"title": "Orders by month", "series": ["orders", "revenue"]},   # 1-2 dated KPIs
      "breakdowns": [                             # 0-2 "top N" tables
        {"id": "categories", "title": "Revenue by category", "table": "order_items",
         "joins": [{"table": "products", "on": [["product_id", "id"]]},
                   {"table": "orders", "on": [["order_id", "id"]]}],
         "date_column": "orders.order_date", "group_by": ["products.category"], "group_label": "Category",
         "measures": [{"id": "revenue", "label": "Revenue", "unit": "money", "agg": "sum", "value": "line_total"}],
         "sort": "revenue", "limit": 8}
      ],
      "status": {"title": "Orders by status", "table": "orders", "column": "status",
                 "date_column": "order_date", "highlight": "delivered"}   # date_column optional
    }

Aggregates: count, sum, avg, count_distinct (of a column), share (fraction of
rows matching `match` filters). Values use the insights expression language.

Periods come from the data, never today's date: each calendar year with
records in the main date column, plus "all". A comparison with the previous
year is offered only when the data fully covers both years.

Where specs come from: curated for the built-in databases; proposed by the
LLM for databases added by URI (validated, cached with the profile); else a
generic overview derived from the schema (records per period and month, and
a breakdown by the first categorical column).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text

from app.db import get_connection_manager
from app.insights import AGGS as _BASE_AGGS
from app.insights import SpecError, _check_meta, _ctx
from app.services.schema_service import Schema, _extract_check_values, get_schema_service

AGGS = _BASE_AGGS | {"count_distinct", "share"}
MAX_BREAKDOWN_ROWS = 15


# ===========================================================================
# Periods (as in the original dealership dashboard)
# ===========================================================================
@dataclass(frozen=True)
class Period:
    id: str
    label: str
    start: date          # inclusive
    end: date            # exclusive

    def as_dict(self, complete: bool | None = None) -> dict[str, Any]:
        d = {"id": self.id, "label": self.label, "start": self.start.isoformat(), "end_exclusive": self.end.isoformat()}
        if complete is not None:
            d["complete"] = complete
        return d


def _year(y: int) -> Period:
    return Period(str(y), str(y), date(y, 1, 1), date(y + 1, 1, 1))


def _month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def _next_month(d: date) -> date:
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def _covers(first: date, last: date, p: Period) -> bool:
    return first <= p.start and last >= date.fromordinal(p.end.toordinal() - 1)


def _as_date(v: Any) -> date:
    return v.date() if isinstance(v, datetime) else v


# ===========================================================================
# Compiling one aggregate
# ===========================================================================
def _measure(ctx, m: dict, params: dict) -> str:
    agg = m.get("agg", "count")
    if agg not in AGGS:
        raise SpecError(f"unknown aggregate {agg!r}")
    if agg == "count":
        return "COUNT(*)::float"
    if agg == "count_distinct":
        return f"COUNT(DISTINCT {ctx.column(str(m.get('value')))})::float"
    if agg == "share":
        conds = ctx.filters(m.get("match"), params)
        if not conds:
            raise SpecError("a share needs `match` filters")
        return f"AVG(CASE WHEN {' AND '.join(conds)} THEN 1.0 ELSE 0.0 END)::float"
    val = ctx.value(m.get("value"))
    return f"COALESCE(SUM({val}), 0)::float" if agg == "sum" else f"AVG({val})::float"


def _kpi_sql(schema: Schema, spec: dict, k: dict, grouped_by_month: bool = False) -> tuple[str, dict]:
    """SQL for one KPI over [:start, :end) (or all rows for snapshots)."""
    _check_meta(k, "key figure")
    date_spec = spec["date"]
    snapshot = bool(k.get("snapshot"))
    table = str(k.get("table") or date_spec["table"])
    ctx, from_sql = _ctx(schema, table, k.get("joins"))
    params: dict = {}
    measure = _measure(ctx, k, params)
    where = ctx.filters(k.get("filters"), params)
    if snapshot:
        if grouped_by_month:
            raise SpecError(f"`{k['id']}` is a snapshot and can't be shown by month")
        return f"SELECT {measure} AS value FROM {from_sql}{' WHERE ' + ' AND '.join(where) if where else ''}", params
    date_col = ctx.column(str(k.get("date_column") or (date_spec["column"] if table == date_spec["table"] else "")), date=True)
    where = [f"{date_col} >= :start", f"{date_col} < :end"] + where
    if grouped_by_month:
        return (f"SELECT to_char(DATE_TRUNC('month', {date_col}), 'YYYY-MM') AS month, {measure} AS value "
                f"FROM {from_sql} WHERE {' AND '.join(where)} GROUP BY 1 ORDER BY 1"), params
    return f"SELECT {measure} AS value FROM {from_sql} WHERE {' AND '.join(where)}", params


def _breakdown_sql(schema: Schema, spec: dict, b: dict) -> tuple[str, dict]:
    _check_meta({**b, "label": b.get("title")}, "breakdown")
    table = str(b.get("table") or spec["date"]["table"])
    ctx, from_sql = _ctx(schema, table, b.get("joins"))
    groups = b.get("group_by")
    if not isinstance(groups, list) or not 1 <= len(groups) <= 3:
        raise SpecError("a breakdown needs 1-3 group_by columns")
    group_sql = [f"({ctx.column(str(g))})::text" for g in groups]
    label = group_sql[0] if len(group_sql) == 1 else f"CONCAT_WS(' ', {', '.join(group_sql)})"
    measures = b.get("measures") or []
    if not 1 <= len(measures) <= 3:
        raise SpecError("a breakdown needs 1-3 measures")
    params: dict = {}
    selects = []
    for m in measures:
        _check_meta(m, "breakdown measure")
        selects.append(f"{_measure(ctx, m, params)} AS {ctx.q(m['id'])}")
    sort = b.get("sort") or measures[0]["id"]
    if sort not in {m["id"] for m in measures}:
        raise SpecError("breakdown `sort` must name one of its measures")
    date_col = ctx.column(str(b.get("date_column") or (spec["date"]["column"] if table == spec["date"]["table"] else "")), date=True)
    where = [f"{date_col} >= :start", f"{date_col} < :end"] + ctx.filters(b.get("filters"), params)
    limit = max(1, min(MAX_BREAKDOWN_ROWS, int(b.get("limit", 8))))
    # Ties: by the other measures (in the order listed), then by label
    order = [sort] + [m["id"] for m in measures if m["id"] != sort]
    order_sql = ", ".join(f"{ctx.q(o)} DESC NULLS LAST" for o in order)
    return (f"SELECT {label} AS label, {', '.join(selects)} FROM {from_sql} WHERE {' AND '.join(where)} "
            f"GROUP BY 1 ORDER BY {order_sql}, 1 LIMIT {limit}"), params


def _status_sql(schema: Schema, spec: dict, s: dict) -> tuple[str, dict, list[str]]:
    table = str(s.get("table"))
    ctx, from_sql = _ctx(schema, table)
    col = ctx.column(str(s.get("column")))
    if not str(s.get("title", "")).strip():
        raise SpecError("status needs a title")
    where, params = [], {}
    if s.get("date_column"):
        d = ctx.column(str(s["date_column"]), date=True)
        where = [f"{d} >= :start", f"{d} < :end"]
    sql = (f"SELECT ({col})::text AS status, COUNT(*) AS n FROM {from_sql}"
           f"{' WHERE ' + ' AND '.join(where) if where else ''} GROUP BY 1 ORDER BY 2 DESC LIMIT 20")
    info = schema.tables[table]
    allowed = _extract_check_values(get_connection_manager().read_engine, info.relname, schema=info.schema).get(str(s["column"]), [])
    return sql, params, allowed


# ===========================================================================
# Validation
# ===========================================================================
def validate(spec: dict | None, schema: Schema) -> tuple[dict, list[str]]:
    """The usable part of an overview spec, plus a reason for each part dropped."""
    problems: list[str] = []
    spec = spec if isinstance(spec, dict) else {}
    d = spec.get("date") or {}
    try:
        ctx, _ = _ctx(schema, str(d.get("table")))
        ctx.column(str(d.get("column")), date=True)
    except (SpecError, AttributeError, TypeError) as e:
        return {}, [f"date: {e}"]
    clean: dict = {"date": {"table": d["table"], "column": d["column"], "noun": str(d.get("noun") or "records")}}

    kpis = []
    for k in (spec.get("kpis") or [])[:6]:
        try:
            _kpi_sql(schema, clean, k)
            kpis.append(k)
        except (SpecError, AttributeError, TypeError, ValueError) as e:
            problems.append(f"key figure `{(k or {}).get('id', '?')}`: {e}")
    clean["kpis"] = kpis

    trend = spec.get("trend") or {}
    ids = {k["id"]: k for k in kpis}
    series = [s for s in (trend.get("series") or []) if s in ids and not ids[s].get("snapshot")][:2]
    if series:
        clean["trend"] = {"title": str(trend.get("title") or "By month"), "series": series}
    elif trend:
        problems.append("trend: its series must name dated key figures")

    clean["breakdowns"] = []
    for b in (spec.get("breakdowns") or [])[:3]:
        try:
            _breakdown_sql(schema, clean, b)
            clean["breakdowns"].append(b)
        except (SpecError, AttributeError, TypeError, ValueError) as e:
            problems.append(f"breakdown `{(b or {}).get('id', '?')}`: {e}")

    if spec.get("status"):
        try:
            _status_sql(schema, clean, spec["status"])
            clean["status"] = spec["status"]
        except (SpecError, AttributeError, TypeError, KeyError) as e:
            problems.append(f"status: {e}")
    if not kpis:
        problems.append("no usable key figures")
        return {}, problems
    return clean, problems


# ===========================================================================
# A generic overview from the schema alone
# ===========================================================================
def derived_spec(profile, schema: Schema) -> dict:
    if not profile.date_column or "." not in profile.date_column:
        return {}
    table, col = profile.date_column.rsplit(".", 1)
    info = schema.tables.get(table)
    if info is None:
        return {}
    noun = table.split(".")[-1].replace("_", " ")
    spec: dict = {
        "date": {"table": table, "column": col, "noun": f"{noun} records"},
        "kpis": [{"id": "records", "label": f"{noun.capitalize()} records", "unit": "count", "agg": "count",
                  "caption": f"Rows in {table} dated in the period"}],
        "trend": {"title": f"{noun.capitalize()} records by month", "series": ["records"]},
        "breakdowns": [],
    }
    money = next((c for c in info.columns if c.type and any(t in c.type.upper() for t in ("NUMERIC", "DECIMAL", "MONEY"))
                  and not c.primary_key), None)
    if money:
        spec["kpis"].append({"id": "total", "label": f"Total {money.name.replace('_', ' ')}", "unit": "number",
                             "agg": "sum", "value": money.name})
    cat = next((c for c in info.columns if (c.check_values or c.samples) and not c.primary_key), None)
    if cat:
        spec["breakdowns"].append({"id": "by_category", "title": f"{noun.capitalize()} by {cat.name.replace('_', ' ')}",
                                   "group_by": [cat.name], "group_label": cat.name.replace("_", " ").capitalize(),
                                   "measures": [{"id": "records", "label": "Records", "unit": "count", "agg": "count"}]})
    return spec


GENERATE_PROMPT = """You design an at-a-glance dashboard for a PostgreSQL database that belongs to {subject}.

Return a JSON object (valid JSON only) in this shape, using ONLY the tables and columns listed below:
{{
  "date": {{"table": "<main activity table>", "column": "<its date column>", "noun": "<plural noun, e.g. orders>"}},
  "kpis": [   // 3-4 key figures for a period, e.g. revenue, number of orders, average order value, customers
    {{"id": "revenue", "label": "Revenue", "unit": "money", "agg": "sum", "value": "<numeric column>", "caption": "<one short line>"}},
    {{"id": "orders", "label": "Orders", "unit": "count", "agg": "count"}},
    {{"id": "customers", "label": "Customers", "unit": "count", "agg": "count_distinct", "value": "<customer id column>"}}
  ],
  "trend": {{"title": "<e.g. Orders by month>", "series": ["orders", "revenue"]}},
  "breakdowns": [   // 1-2 top-N tables
    {{"id": "by_x", "title": "<e.g. Revenue by country>", "group_by": ["<column>"], "group_label": "<e.g. Country>",
      "measures": [{{"id": "revenue", "label": "Revenue", "unit": "money", "agg": "sum", "value": "<numeric column>"}}], "limit": 8}}
  ]
}}

Rules:
- KPIs and breakdowns use the "date" table unless they add "table" plus "date_column" (another table with a date)
  or "joins": [{{"table": "<t>", "on": [["<column here>", "<column in t>"]]}}]; joined columns are written "t.column".
- agg is one of count, sum, avg, count_distinct. units: count, money, number, ratio. ids: lowercase letters, digits, _.
- Numeric values must be numeric columns; the date column must be a date or timestamp.

Tables:
{tables}

Return ONLY the JSON object."""


def generate_spec(profile, schema: Schema) -> dict | None:
    from app.llm import chat, is_llm_available
    from app.profiles import _schema_digest

    if not is_llm_available():
        return None
    try:
        raw = chat(messages=[{"role": "user", "content": GENERATE_PROMPT.format(subject=profile.subject, tables=_schema_digest(schema))}],
                   temperature=0, json_mode=True, max_tokens=1200)
        data = json.loads(raw)
    except Exception as e:
        print(f"[overview] spec generation failed: {e}")
        return None
    return data if isinstance(data, dict) else None


_specs: dict[str, tuple[dict, list[str], str]] = {}


def get_spec(connection_id: str | None = None) -> tuple[dict, list[str], str]:
    """(spec, problems, source); source is builtin, generated or derived."""
    from app.connections import current_connection_id
    from app.profiles import get_profile, save_profile

    cid = connection_id or current_connection_id()
    if cid in _specs:
        return _specs[cid]
    profile = get_profile(cid)
    schema = get_schema_service(connection_id=cid).get_schema()
    raw, source, retry_later = profile.overview, profile.source, False
    if raw is None and profile.source == "generated":
        raw = generate_spec(profile, schema)
        if raw is not None:
            profile.overview = raw
            save_profile(profile, schema)
        else:
            retry_later = True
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


# ===========================================================================
# Building the dashboard
# ===========================================================================
def _meta(m: dict) -> dict:
    return {"id": m["id"], "label": m["label"], "unit": m.get("unit", "number")}


def build_overview(period: str | None = None) -> dict[str, Any]:
    """The Overview payload for the current database. ValueError for an unknown period."""
    spec, problems, source = get_spec()
    now = datetime.now(timezone.utc).isoformat()
    if not spec:
        return {"generated_at": now, "source": source, "problems": problems, "data_extent": None, "periods": [],
                "period": None, "comparison": None, "comparison_unavailable_reason": "No date column to report on.",
                "kpis": [], "trend": None, "breakdowns": [], "status": None}

    schema = get_schema_service().get_schema()
    engine = get_connection_manager().read_engine
    ctx, from_sql = _ctx(schema, spec["date"]["table"])
    dcol = ctx.column(spec["date"]["column"], date=True)

    with engine.connect() as conn:
        ext = conn.execute(text(f"SELECT MIN({dcol}) AS first, MAX({dcol}) AS last, COUNT({dcol}) AS n FROM {from_sql}")).mappings().one()
        years = [int(r[0]) for r in conn.execute(text(
            f"SELECT DISTINCT EXTRACT(YEAR FROM {dcol})::int FROM {from_sql} WHERE {dcol} IS NOT NULL ORDER BY 1"))]

        def run_scalar(k: dict, p: Period | None) -> float | None:
            sql, params = _kpi_sql(schema, spec, k)
            if p is not None:
                params = {**params, "start": p.start, "end": p.end}
            v = conn.execute(text(sql), params).scalar()
            return float(v) if v is not None else None

        snapshot_kpis = [{**_meta(k), "value": run_scalar(k, None), "previous": None, "snapshot": True,
                          "caption": k.get("caption")} for k in spec["kpis"] if k.get("snapshot")]

        if not ext["n"]:
            return {"generated_at": now, "source": source, "problems": problems,
                    "data_extent": None, "periods": [], "period": None, "comparison": None,
                    "comparison_unavailable_reason": f"There are no {spec['date']['noun']} yet.",
                    "kpis": [{**_meta(k), "value": None, "previous": None, "snapshot": False, "caption": k.get("caption")}
                             for k in spec["kpis"] if not k.get("snapshot")] + snapshot_kpis,
                    "trend": None, "breakdowns": [], "status": None}

        first, last = _as_date(ext["first"]), _as_date(ext["last"])
        all_p = Period("all", f"{first.strftime('%b %Y')} – {last.strftime('%b %Y')}", _month_start(first), _next_month(last))
        options = [_year(y) for y in reversed(years)] + [all_p]
        by_id = {p.id: p for p in options}
        sel_id = period or str(years[-1])
        if sel_id not in by_id:
            raise ValueError(f"Unknown period '{period}'. Choose one of: {', '.join(by_id)}.")
        sel = by_id[sel_id]

        comparison, reason = None, None
        if sel.id == "all":
            reason = "Comparison is not available for the full date range."
        else:
            prev = _year(int(sel.id) - 1)
            if prev.id not in by_id:
                reason = f"There are no {spec['date']['noun']} in {prev.label} to compare against."
            elif not (_covers(first, last, sel) and _covers(first, last, prev)):
                reason = "The recorded data does not cover both full years, so a comparison would be misleading."
            else:
                comparison = prev

        kpis = []
        for k in spec["kpis"]:
            if k.get("snapshot"):
                continue
            kpis.append({**_meta(k), "value": run_scalar(k, sel),
                         "previous": run_scalar(k, comparison) if comparison else None,
                         "snapshot": False, "caption": k.get("caption")})
        kpis += snapshot_kpis

        trend = None
        if spec.get("trend"):
            months, m = [], sel.start
            while m < sel.end:
                months.append(m.strftime("%Y-%m"))
                m = _next_month(m)
            rows = {mm: {"month": mm} for mm in months}
            series = []
            for sid in spec["trend"]["series"]:
                k = next(x for x in spec["kpis"] if x["id"] == sid)
                sql, params = _kpi_sql(schema, spec, k, grouped_by_month=True)
                got = {r.month: float(r.value) if r.value is not None else None
                       for r in conn.execute(text(sql), {**params, "start": sel.start, "end": sel.end})}
                zero = 0.0 if k.get("agg", "count") in ("count", "sum", "count_distinct") else None
                for mm in months:
                    rows[mm][sid] = got.get(mm, zero)
                series.append(_meta(k))
            trend = {"title": spec["trend"]["title"], "series": series, "months": list(rows.values())}

        breakdowns = []
        for b in spec.get("breakdowns", []):
            sql, params = _breakdown_sql(schema, spec, b)
            out_rows = [dict(r._mapping) for r in conn.execute(text(sql), {**params, "start": sel.start, "end": sel.end})]
            breakdowns.append({"id": b["id"], "title": b["title"], "group_label": b.get("group_label") or "Group",
                               "measures": [_meta(m) for m in b["measures"]],
                               "rows": [{k2: (float(v) if isinstance(v, (int, float)) or hasattr(v, "is_finite") else v)
                                         for k2, v in r.items()} for r in out_rows]})

        status = None
        if spec.get("status"):
            s = spec["status"]
            sql, params, allowed = _status_sql(schema, spec, s)
            if s.get("date_column"):
                params = {**params, "start": sel.start, "end": sel.end}
            counts = {r.status: int(r.n) for r in conn.execute(text(sql), params)}
            order = list(allowed) + [x for x in counts if x not in allowed]
            status = {"title": s["title"], "caption": s.get("caption"), "snapshot": not s.get("date_column"),
                      "highlight": s.get("highlight"), "total": sum(counts.values()),
                      "rows": [{"status": x, "count": counts.get(x, 0)} for x in order]}

    return {
        "generated_at": now, "source": source, "problems": problems,
        "data_extent": {"first": first.isoformat(), "last": last.isoformat(), "total": int(ext["n"]),
                        "noun": spec["date"]["noun"]},
        "periods": [p.as_dict(complete=_covers(first, last, p)) for p in options],
        "period": sel.as_dict(complete=_covers(first, last, sel)),
        "comparison": comparison.as_dict() if comparison else None,
        "comparison_unavailable_reason": reason,
        "kpis": kpis, "trend": trend, "breakdowns": breakdowns, "status": status,
    }
