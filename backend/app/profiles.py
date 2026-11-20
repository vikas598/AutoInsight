"""
AutoInsight — Database profiles
================================
What the AI Analyst knows about a database beyond its tables: what business
it belongs to, who reads the answers, its currency, the period the data
covers, business terms ("revenue means …") and good example questions.

Where a profile comes from:
  * built-in demo databases — hand-written, in builtin_connections.json
  * databases added by URI  — generated once by the LLM from the schema and a
                              sample of its values, then cached in the app
                              store until the schema changes
  * no LLM, or it failed    — a generic profile worked out from the schema

The period covered is always measured from the data itself (the earliest and
latest value of the profile's main date column), so prompts can resolve
"this year" or "recently" against the data rather than today's date.

Profiles are cached per connection in memory; `forget_profile()` clears one.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from app.connections import BUILTIN_FILE, current_connection_id, get_registry
from app.llm import chat, is_llm_available
from app.services.app_store import _connect
from app.services.schema_service import Schema, get_schema_service

_CURRENCY = re.compile(r"^[A-Z]{3}$")
_INDIAN_STYLE = {"INR", "NPR", "PKR", "LKR", "BDT"}
_HOUSEKEEPING_DATES = re.compile(r"^(created|updated|modified|deleted|inserted|last_update)(_at|_on|_date)?$", re.I)


@dataclass
class Profile:
    connection_id: str
    source: str                         # "builtin" | "generated" | "generic"
    domain: str
    subject: str                        # "an automobile dealership"
    audience: str                       # "a dealership manager"
    about: str                          # finishes "What would you like to know about …?"
    blurb: str
    currency: str | None = None         # ISO 4217, None when unknown
    money_style: str = "western"        # "indian" (lakh/crore) | "western"
    date_column: str | None = None      # "orders.order_date"
    date_range: tuple[str, str] | None = None
    glossary: list[str] = field(default_factory=list)
    suggestions: list[dict[str, str]] = field(default_factory=list)
    table_sensitivity: dict[str, int] = field(default_factory=dict)
    insights: dict | None = None        # analysis spec (app/insights.py); None = not made yet
    overview: dict | None = None        # dashboard spec (app/overview.py); None = not made yet

    # ---- prompt text ---------------------------------------------------------
    def money_rule(self) -> str:
        if self.currency == "INR":
            return ("Money is in Indian Rupees. Write large amounts with lakh/crore "
                    "(₹1.5 lakh, ₹2.3 crore) and smaller ones like ₹45,000.")
        if self.currency:
            return (f"Money is in {self.currency}. Write amounts with that currency and commas as "
                    "thousands separators (for example 1,234,567.50 {0}; 1.2 million {0}).".format(self.currency))
        return ("The currency is not known. Write amounts as plain numbers with commas as "
                "thousands separators (1,234,567), without a currency symbol.")

    def date_rule(self) -> str:
        if not self.date_range:
            return "Dates use the YYYY-MM-DD format."
        lo, hi = self.date_range
        return (f"The data runs from {lo} to {hi} ({self.date_column}). It is historical: "
                f"read 'this year', 'last month', 'recent' and similar relative to {hi}, "
                "not today's date.")

    def prompt_context(self) -> str:
        """The block every prompt about this database includes."""
        lines = [
            f"ABOUT THIS DATABASE: it belongs to {self.subject}; answers are read by {self.audience}.",
            f"- Money: {self.money_rule()}",
            f"- Dates: {self.date_rule()}",
        ]
        if self.glossary:
            lines.append("- Business terms:")
            lines += [f"  - {g}" for g in self.glossary]
        return "\n".join(lines)

    def coverage_label(self) -> str | None:
        if not self.date_range:
            return None
        def month(iso: str) -> str:
            d = date.fromisoformat(iso[:10])
            return d.strftime("%B %Y")
        lo, hi = (month(x) for x in self.date_range)
        return lo if lo == hi else f"{lo} – {hi}"

    def public(self) -> dict[str, Any]:
        out = asdict(self)
        out.pop("table_sensitivity")
        out.pop("insights")
        out.pop("overview")
        out["date_range"] = (
            {"from": self.date_range[0], "to": self.date_range[1], "column": self.date_column,
             "label": self.coverage_label()}
            if self.date_range else None
        )
        return out


# ===========================================================================
# Building profiles
# ===========================================================================
def _builtin_spec(cid: str) -> dict[str, Any] | None:
    for spec in json.loads(BUILTIN_FILE.read_text(encoding="utf-8"))["connections"]:
        if spec["id"] == cid:
            return spec
    return None


def _date_columns(schema: Schema) -> list[tuple[str, str, tuple[str, str]]]:
    """(table, column, range) for every profiled date column."""
    return [
        (t.name, c.name, c.value_range)
        for t in schema.tables.values() for c in t.columns if c.value_range
    ]


def _range_of(schema: Schema, column: str | None) -> tuple[str, str] | None:
    if not column or "." not in column:
        return None
    tbl, col = column.rsplit(".", 1)
    table = schema.tables.get(tbl)
    if table is None:
        return None
    for c in table.columns:
        if c.name == col:
            return c.value_range
    return None


def _pick_date_column(schema: Schema) -> str | None:
    """The main business date: in the largest table, ignoring created_at & co."""
    candidates = [
        (schema.tables[t].row_count, t, c) for t, c, _ in _date_columns(schema)
        if not _HOUSEKEEPING_DATES.match(c)
    ]
    if not candidates:
        return None
    _, t, c = max(candidates)
    return f"{t}.{c}"


def _humanize(name: str) -> str:
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", name.split(".")[-1]).replace("_", " ").strip().lower()


def _generic(cid: str, name: str, schema: Schema) -> Profile:
    """A profile worked out from the schema alone (no LLM)."""
    tables = sorted(
        (t for t in schema.tables.values() if t.kind == "table"),
        key=lambda t: -t.row_count,
    )
    date_column = _pick_date_column(schema)
    suggestions: list[dict[str, str]] = []
    for t in tables[:3]:
        suggestions.append({"category": _humanize(t.name).capitalize(),
                            "question": f"How many {_humanize(t.name)} records are there?"})
    if date_column:
        tbl = date_column.rsplit(".", 1)[0]
        suggestions.append({"category": "Trends", "question": f"Show the monthly number of {_humanize(tbl)} records."})
    for t in tables:
        cat = next((c for c in t.columns if c.check_values or c.samples), None)
        if cat:
            suggestions.append({"category": "Breakdown",
                                "question": f"Break down {_humanize(t.name)} by {_humanize(cat.name)}."})
            break
    return Profile(
        connection_id=cid, source="generic", domain="general",
        subject="the organisation that owns this database", audience="a business user",
        about=name, blurb="Ask in plain language about the data in this database. AutoInsight reads its tables and columns to answer.",
        date_column=date_column, date_range=_range_of(schema, date_column),
        suggestions=suggestions[:6],
    )


GENERATE_PROMPT = """You are documenting a PostgreSQL database for a data assistant that answers business questions.
From the tables below (with example values and date ranges), describe the business it serves.

Return a JSON object with exactly these keys (valid JSON only):
{{
  "domain": "<one or two words, e.g. 'music retail', 'logistics'>",
  "subject": "<noun phrase with an article, e.g. 'an online music store'>",
  "audience": "<who asks the questions, with an article, e.g. 'a store manager'>",
  "about": "<finishes 'What would you like to know about ___?', e.g. 'your music store'>",
  "blurb": "<one sentence naming the main things one can ask about>",
  "currency": "<ISO 4217 code if money columns clearly use one currency, otherwise null>",
  "date_column": "<table.column holding the main business event date, otherwise null>",
  "glossary": ["<up to 5 short rules for computing key measures, using real table.column names>"],
  "suggestions": [{{"category": "<1-2 words>", "question": "<a question>"}}]
}}

Rules:
- Use ONLY the tables and columns listed. Do not invent any.
- Give exactly 6 suggestions. Each must be answerable by reading these tables with one SQL query;
  never suggest changing data, forecasting or machine learning.
- Suggestions must be concrete and self-contained: use real values from the examples and real
  years from the date ranges. Never use placeholders such as "a given", "a specific",
  "a particular", "X" or "<...>".
- Glossary rules are short sentences explaining how to compute a business measure or what a
  value means, e.g. "Revenue is SUM(invoice.total)". Name only listed tables and columns, as table.column.
- Keep every string short and plain.

Tables:
{tables}

Return ONLY the JSON object."""


def _schema_digest(schema: Schema, max_tables: int = 40) -> str:
    tables = sorted(schema.tables.values(), key=lambda t: -t.row_count)[:max_tables]
    out = []
    for t in tables:
        cols = []
        for c in t.columns[:25]:
            extra = ""
            if c.check_values or c.samples:
                extra = " e.g. " + "/".join((c.check_values or c.samples)[:4])
            if c.value_range:
                extra = f" {c.value_range[0]}..{c.value_range[1]}"
            cols.append(f"{c.name} {c.type.lower()}{extra}")
        kind = " (view)" if t.kind == "view" else f" ({t.row_count} rows)"
        out.append(f"- {t.name}{kind}: " + "; ".join(cols))
    return "\n".join(out)


def _clean_str(v: Any, limit: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:limit]


# "for a given product", "on a specific date", "customer X", "<name>" — a
# question the SQL generator can't answer without guessing
_PLACEHOLDER = re.compile(r"\b(a|an|any|some) (given|specific|particular|certain)\b|\b[XYZN]\b|<[^>]*>|\.\.\.", re.I)
_IDENTIFIER = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?\b")


def _names_known(rule: str, schema: Schema) -> bool:
    """
    False if the rule names a table, column or table.column that doesn't
    exist. Checked: dotted names and names with an underscore (ordinary
    words can't be told apart from identifiers, so they are left alone).
    """
    tables = {t.lower() for t in schema.tables} | {t.relname.lower() for t in schema.tables.values()}
    columns = {c.name.lower() for t in schema.tables.values() for c in t.columns}
    for token in _IDENTIFIER.findall(rule):
        tok = token.lower()
        if "." in tok:
            tbl, col = tok.rsplit(".", 1)
            if tbl in tables and col not in columns:
                return False
            if tbl not in tables and "_" in tbl:
                return False
        elif "_" in tok and tok not in tables and tok not in columns:
            return False
    return True


def _generate(cid: str, name: str, schema: Schema) -> Profile | None:
    """Ask the LLM for a profile; None if it fails or answers nonsense."""
    try:
        raw = chat(
            messages=[{"role": "user", "content": GENERATE_PROMPT.format(tables=_schema_digest(schema))}],
            temperature=0, json_mode=True, max_tokens=900,
        )
        data = json.loads(raw)
    except Exception as e:
        print(f"[profiles] generation failed for {cid}: {e}")
        return None

    base = _generic(cid, name, schema)
    currency = str(data.get("currency") or "").upper().strip()
    currency = currency if _CURRENCY.match(currency) else None
    date_column = str(data.get("date_column") or "").strip() or None
    if _range_of(schema, date_column) is None:
        date_column = base.date_column                      # unknown or not a profiled date
    suggestions = [
        {"category": _clean_str(s.get("category"), 24) or "Question", "question": _clean_str(s.get("question"), 160)}
        for s in (data.get("suggestions") or [])
        if isinstance(s, dict) and s.get("question") and not _PLACEHOLDER.search(str(s.get("question")))
    ][:6]
    glossary = [
        _clean_str(g, 220) for g in (data.get("glossary") or [])
        if isinstance(g, str) and len(g.split()) >= 4 and _names_known(g, schema)   # a rule, not a bare name
    ][:5]

    return Profile(
        connection_id=cid, source="generated",
        domain=_clean_str(data.get("domain"), 40) or base.domain,
        subject=_clean_str(data.get("subject"), 80) or base.subject,
        audience=_clean_str(data.get("audience"), 60) or base.audience,
        about=_clean_str(data.get("about"), 60) or base.about,
        blurb=_clean_str(data.get("blurb"), 240) or base.blurb,
        currency=currency,
        money_style="indian" if currency in _INDIAN_STYLE else "western",
        date_column=date_column, date_range=_range_of(schema, date_column),
        glossary=glossary, suggestions=suggestions or base.suggestions,
    )


def _from_builtin(cid: str, spec: dict[str, Any], schema: Schema) -> Profile:
    p = spec.get("profile") or {}
    date_column = p.get("date_column")
    return Profile(
        connection_id=cid, source="builtin", domain=spec.get("domain", "general"),
        subject=spec.get("subject", "an organisation"),
        audience=p.get("audience", "a manager"), about=p.get("about", spec["name"]),
        blurb=p.get("blurb", ""), currency=p.get("currency"),
        money_style=p.get("money_style", "western"),
        date_column=date_column, date_range=_range_of(schema, date_column),
        glossary=list(p.get("glossary", [])), suggestions=list(p.get("suggestions", [])),
        table_sensitivity=dict(p.get("table_sensitivity", {})),
        insights=p.get("insights"),
        overview=p.get("overview"),
    )


# ===========================================================================
# Cache: memory per process, app store for generated profiles
# ===========================================================================
_memory: dict[str, Profile] = {}
_lock = threading.Lock()
_store_lock = threading.RLock()     # re-entered: callers hold it while _db() takes it
_store = None


def _db():
    global _store
    with _store_lock:
        if _store is None:
            _store = _connect()
            with _store:
                _store.execute("""
                    CREATE TABLE IF NOT EXISTS profiles (
                        connection_id TEXT PRIMARY KEY,
                        fingerprint   TEXT NOT NULL,
                        profile       TEXT NOT NULL,
                        created_at    TEXT NOT NULL
                    )
                """)
        return _store


def _fingerprint(schema: Schema) -> str:
    shape = sorted(f"{t}:{','.join(c.name for c in schema.tables[t].columns)}" for t in schema.tables)
    return hashlib.sha256("|".join(shape).encode()).hexdigest()[:24]


def _load_stored(cid: str, fingerprint: str, schema: Schema) -> Profile | None:
    with _store_lock:
        row = _db().execute("SELECT fingerprint, profile FROM profiles WHERE connection_id = ?", (cid,)).fetchone()
    if not row or row[0] != fingerprint:
        return None
    data = json.loads(row[1])
    data["date_range"] = _range_of(schema, data.get("date_column"))   # always re-measured
    return Profile(**data)


def _save(profile: Profile, fingerprint: str) -> None:
    data = asdict(profile)
    data.pop("date_range")
    with _store_lock:
        conn = _db()
        with conn:
            conn.execute(
                "INSERT INTO profiles (connection_id, fingerprint, profile, created_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(connection_id) DO UPDATE SET fingerprint = excluded.fingerprint, "
                "profile = excluded.profile, created_at = excluded.created_at",
                (profile.connection_id, fingerprint, json.dumps(data), datetime.now(timezone.utc).isoformat()),
            )


def save_profile(profile: Profile, schema: Schema) -> None:
    """Persist a generated profile (e.g. after its insights spec was added)."""
    if profile.source == "generated":
        _save(profile, _fingerprint(schema))


def get_profile(connection_id: str | None = None) -> Profile:
    """The profile of `connection_id` (default: the current connection)."""
    cid = connection_id or current_connection_id()
    with _lock:
        cached = _memory.get(cid)
    if cached:
        return cached

    schema = get_schema_service(connection_id=cid).get_schema()
    spec = _builtin_spec(cid)
    if spec is not None:
        profile = _from_builtin(cid, spec, schema)
    else:
        name = get_registry().get(cid).name
        fp = _fingerprint(schema)
        profile = _load_stored(cid, fp, schema)
        if profile is None:
            profile = (_generate(cid, name, schema) if is_llm_available() else None) or _generic(cid, name, schema)
            if profile.source == "generated":
                _save(profile, fp)                      # generic ones are cheap to rebuild

    with _lock:
        _memory[cid] = profile
    return profile


def forget_profile(connection_id: str, stored: bool = False) -> None:
    """Drop a cached profile (and, with `stored`, the saved generated one)."""
    with _lock:
        _memory.pop(connection_id, None)
    from app.insights import forget_spec
    from app.overview import forget_spec as forget_overview_spec
    forget_spec(connection_id)
    forget_overview_spec(connection_id)
    if stored:
        with _store_lock:
            conn = _db()
            with conn:
                conn.execute("DELETE FROM profiles WHERE connection_id = ?", (connection_id,))
