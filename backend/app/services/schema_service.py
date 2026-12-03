# schema service

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from sqlalchemy import Engine, inspect, text
from sqlalchemy.sql import sqltypes

from app.db import get_connection_manager
from app.llm import chat, is_llm_available

MAX_TABLES = 300
MAX_PROFILED_TABLES = 80
SAMPLE_ROWS = 2000
MAX_CATEGORIES = 12
EXACT_COUNT_BELOW = 200_000
PROMPT_FULL_TABLES = 30

_PRIVATE_COLUMN = re.compile(
    r"(e_?mail|phone|mobile|address|street|password|passwd|secret|token|ssn|aadhaar|"
    r"pan_?(no|number)?$|dob$|birth|ip_?addr|card_?(no|number))",
    re.IGNORECASE,
)
_PERSON_NAME = re.compile(r"^(name|first_?name|last_?name|full_?name|middle_?name)$", re.IGNORECASE)


@dataclass
class ColumnInfo:
    name: str
    type: str
    nullable: bool
    primary_key: bool = False
    default: str | None = None
    description: str = ""
    check_values: list[str] = field(default_factory=list)
    samples: list[str] = field(default_factory=list)
    value_range: tuple[str, str] | None = None


@dataclass
class ForeignKeyInfo:
    column: str
    references_table: str
    references_column: str


@dataclass
class TableInfo:
    name: str
    columns: list[ColumnInfo]
    foreign_keys: list[ForeignKeyInfo]
    primary_key: list[str]
    row_count: int = 0
    description: str = ""
    schema: str = "public"
    relname: str = ""
    kind: str = "table"
    row_count_estimated: bool = False

    def __post_init__(self) -> None:
        if not self.relname:
            self.relname = self.name.split(".")[-1]


@dataclass
class Schema:
    tables: dict[str, TableInfo]
    discovered_at: datetime
    enriched: bool = False

    @property
    def table_count(self) -> int:
        return len(self.tables)

    @property
    def total_rows(self) -> int:
        return sum(t.row_count for t in self.tables.values())


# the key a relation is known by: bare in public, schema-qualified elsewhere
def table_key(schema: str | None, name: str) -> str:
    return name if schema in (None, "", "public") else f"{schema}.{name}"


# safely quoted `"schema"."table"` for building SQL
def quote_table(table: TableInfo, engine: Engine | None = None) -> str:
    def q(ident: str) -> str:
        if engine is not None:
            return engine.dialect.identifier_preparer.quote_identifier(ident)
        return '"' + ident.replace('"', '""') + '"'
    return f"{q(table.schema)}.{q(table.relname)}"


_SQL_RELATIONS = text(r"""
    SELECT n.nspname AS schema_name, c.relname AS rel_name, c.relkind AS rel_kind,
           c.reltuples::bigint AS estimate
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind IN ('r', 'p', 'v', 'm')
      AND NOT c.relispartition
      AND n.nspname NOT IN ('pg_catalog', 'information_schema')
      AND n.nspname NOT LIKE 'pg\_%'
      AND has_table_privilege(c.oid, 'SELECT')
    ORDER BY (n.nspname = 'public') DESC, n.nspname, c.relname
    LIMIT :limit
""")


# pull schema metadata (and a light data profile) from Postgres
def discover_schema(engine: Engine) -> Schema:
    inspector = inspect(engine)
    with engine.connect() as conn:
        relations = conn.execute(_SQL_RELATIONS, {"limit": MAX_TABLES}).fetchall()

    tables: dict[str, TableInfo] = {}
    sa_types: dict[str, dict[str, Any]] = {}

    for schema_name, rel_name, rel_kind, estimate in relations:
        key = table_key(schema_name, rel_name)
        kind = "view" if rel_kind in ("v", "m") else "table"

        columns: list[ColumnInfo] = []
        types: dict[str, Any] = {}
        try:
            raw_columns = inspector.get_columns(rel_name, schema=schema_name)
        except Exception:
            continue
        for col in raw_columns:
            types[col["name"]] = col["type"]
            columns.append(ColumnInfo(
                name=col["name"],
                type=str(col["type"]),
                nullable=col["nullable"],
                default=str(col["default"]) if col.get("default") is not None else None,
            ))

        pk_cols: list[str] = []
        fks: list[ForeignKeyInfo] = []
        if kind == "table":
            pk_cols = inspector.get_pk_constraint(rel_name, schema=schema_name).get("constrained_columns") or []
            for col in columns:
                col.primary_key = col.name in pk_cols
            for fk in inspector.get_foreign_keys(rel_name, schema=schema_name):
                ref_schema = fk.get("referred_schema") or "public"
                for i, col_name in enumerate(fk["constrained_columns"]):
                    fks.append(ForeignKeyInfo(
                        column=col_name,
                        references_table=table_key(ref_schema, fk["referred_table"]),
                        references_column=fk["referred_columns"][i],
                    ))

        table = TableInfo(
            name=key, columns=columns, foreign_keys=fks, primary_key=pk_cols,
            schema=schema_name, relname=rel_name, kind=kind,
        )

        if kind == "table":
            if estimate is not None and estimate >= EXACT_COUNT_BELOW:
                table.row_count, table.row_count_estimated = int(estimate), True
            else:
                table.row_count = _safe_row_count(engine, table)

        if kind == "table":
            check_values = _extract_check_values(engine, rel_name, schema=schema_name)
            for col in columns:
                if col.name in check_values:
                    col.check_values = check_values[col.name]

        tables[key] = table
        sa_types[key] = types

    for key in list(tables)[:MAX_PROFILED_TABLES]:
        if tables[key].kind == "table":
            _profile_table(engine, tables[key], sa_types[key])

    return Schema(tables=tables, discovered_at=datetime.utcnow())


# count rows safely — quoted identifier, 0 on error
def _safe_row_count(engine: Engine, table: TableInfo) -> int:
    try:
        with engine.connect() as conn:
            return conn.execute(text(f"SELECT COUNT(*) FROM {quote_table(table, engine)}")).scalar() or 0
    except Exception:
        return 0


def _is_date(t: Any) -> bool:
    return isinstance(t, (sqltypes.Date, sqltypes.DateTime))


def _is_text(t: Any) -> bool:
    return isinstance(t, (sqltypes.String, sqltypes.Enum))


# record categorical sample values and date ranges
def _profile_table(engine: Engine, table: TableInfo, types: dict[str, Any]) -> None:
    q = engine.dialect.identifier_preparer.quote_identifier
    rel = quote_table(table, engine)
    person_table = any(_PRIVATE_COLUMN.search(c.name) for c in table.columns)

    text_cols = [
        c for c in table.columns
        if _is_text(types.get(c.name)) and not c.check_values and not c.primary_key
        and not _PRIVATE_COLUMN.search(c.name)
        and not (person_table and _PERSON_NAME.match(c.name))
        and not any(fk.column == c.name for fk in table.foreign_keys)
    ][:20]
    date_cols = [c for c in table.columns if _is_date(types.get(c.name))][:10]

    try:
        with engine.connect() as conn:
            if text_cols:
                select = ", ".join(q(c.name) for c in text_cols)
                rows = conn.execute(text(f"SELECT {select} FROM {rel} LIMIT {SAMPLE_ROWS}")).fetchall()
                for i, col in enumerate(text_cols):
                    seen: dict[str, None] = {}
                    for r in rows:
                        v = r[i]
                        if v is not None and str(v).strip():
                            seen.setdefault(str(v)[:40], None)
                            if len(seen) > MAX_CATEGORIES:
                                break
                    if 0 < len(seen) <= MAX_CATEGORIES:
                        col.samples = list(seen)
            if date_cols:
                select = ", ".join(f"MIN({q(c.name)}), MAX({q(c.name)})" for c in date_cols)
                row = conn.execute(text(f"SELECT {select} FROM {rel}")).fetchone()
                for i, col in enumerate(date_cols):
                    lo, hi = row[2 * i], row[2 * i + 1]
                    if lo is not None and hi is not None:
                        col.value_range = (_iso(lo), _iso(hi))
    except Exception:
        pass


def _iso(v: Any) -> str:
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return str(v)[:10]


_CHECK_PATTERNS = [
    re.compile(
        r"\(?(?P<col>\w+)\)?::\w+\s*=\s*ANY\s*\(\s*ARRAY\[(?P<vals>.*?)\]\s*\)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?P<col>\w+)\s*=\s*ANY\s*\(\s*ARRAY\[(?P<vals>.*?)\]\s*\)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?P<col>\w+)\s+IN\s*\(\s*(?P<vals>[^)]+?)\s*\)",
        re.IGNORECASE,
    ),
]
_VAL_PATTERN = re.compile(r"'([^']*)'")


# parse CHECK constraints to recover enum-like allowed values
def _extract_check_values(engine: Engine, table_name: str, schema: str = "public") -> dict[str, list[str]]:
    sql = """
        SELECT con.conname,
               pg_get_constraintdef(con.oid, true) AS definition
        FROM   pg_constraint con
        JOIN   pg_class     rel ON rel.oid = con.conrelid
        JOIN   pg_namespace ns  ON ns.oid  = rel.relnamespace
        WHERE  rel.relname = :tbl
          AND  ns.nspname  = :schema
          AND  con.contype = 'c'
    """
    result: dict[str, list[str]] = {}
    try:
        with engine.connect() as conn:
            rows = conn.execute(text(sql), {"tbl": table_name, "schema": schema}).fetchall()
    except Exception:
        return result

    for _, definition in rows:
        for pattern in _CHECK_PATTERNS:
            m = pattern.search(definition)
            if m:
                col = m.group("col")
                values = _VAL_PATTERN.findall(m.group("vals"))
                if values:
                    result.setdefault(col, values)
                    break
    return result


ENRICHMENT_PROMPT = """You are a database documentation assistant.

Given these tables from {subject}, write:
- ONE short sentence (<= 15 words) describing what each table holds
- ONE short phrase (<= 8 words) describing what each column represents

Return a JSON object with exactly this shape (output valid JSON only):
{{
  "tables": {{
    "<table_name>": {{
      "description": "<one sentence>",
      "columns": {{"<col_name>": "<phrase>", ...}}
    }}, ...
  }}
}}

Tables:
{schema_json}

Return ONLY the JSON object, no prose, no markdown fences."""

ENRICH_BATCH = 15


# add one-line descriptions to every table and column
def enrich_schema(schema: Schema, use_llm: bool = True, subject: str = "a business database") -> Schema:
    _enrich_from_stub(schema)
    if not use_llm or not is_llm_available():
        return schema

    names = list(schema.tables)
    for start in range(0, len(names), ENRICH_BATCH):
        batch = names[start:start + ENRICH_BATCH]
        schema_json = json.dumps(
            {
                tbl: {"columns": [
                    {"name": c.name, "type": c.type, **({"examples": c.samples[:4]} if c.samples else {})}
                    for c in schema.tables[tbl].columns
                ]}
                for tbl in batch
            },
            indent=1,
        )
        try:
            content = chat(
                messages=[{"role": "user", "content": ENRICHMENT_PROMPT.format(subject=subject, schema_json=schema_json)}],
                temperature=0,
                json_mode=True,
            )
            enrichment = json.loads(content)
        except Exception as e:
            print(f"[schema_service] LLM enrichment failed for a batch ({e}); keeping stub descriptions.")
            continue

        for tbl_name, tbl_data in (enrichment.get("tables") or {}).items():
            table = schema.tables.get(tbl_name)
            if table is None or not isinstance(tbl_data, dict):
                continue
            table.description = str(tbl_data.get("description") or table.description)
            col_descs = tbl_data.get("columns") or {}
            for col in table.columns:
                if isinstance(col_descs, dict) and col_descs.get(col.name):
                    col.description = str(col_descs[col.name])

    return schema


_STUB: dict[str, dict[str, Any]] = {
    "customers": {
        "description": "People who have bought vehicles or booked services at the dealership.",
        "columns": {
            "id": "Primary key", "name": "Full name of the customer",
            "email": "Unique contact email", "phone": "Mobile number with country code",
            "city": "City where the customer resides", "state": "Indian state of residence",
            "created_at": "When the record was created", "updated_at": "Last modification timestamp",
        },
    },
    "vehicles": {
        "description": "Cars in dealership inventory — available, sold, or reserved.",
        "columns": {
            "id": "Primary key", "make": "Manufacturer brand (Maruti Suzuki, Hyundai, etc.)",
            "model": "Model name (Swift, Creta, etc.)", "year": "Model year", "variant": "Trim level",
            "colour": "Exterior colour", "fuel_type": "Fuel type",
            "price": "Listed selling price in INR", "cost_price": "Dealer acquisition cost in INR",
            "vin": "Vehicle Identification Number (unique)", "status": "Inventory status",
            "created_at": "When the record was created", "updated_at": "Last modification timestamp",
        },
    },
    "sales": {
        "description": "Completed vehicle sale transactions.",
        "columns": {
            "id": "Primary key", "customer_id": "Buyer (FK to customers)",
            "vehicle_id": "Vehicle sold (FK to vehicles)",
            "salesperson_id": "Salesperson who closed (FK to salespersons)",
            "sale_date": "Date of the sale", "sale_price": "Final price paid in INR",
            "discount": "Discount offered in INR", "payment_method": "Mode of payment",
            "created_at": "When the record was created", "updated_at": "Last modification timestamp",
        },
    },
    "salespersons": {
        "description": "Staff who sell vehicles or handle service bookings.",
        "columns": {
            "id": "Primary key", "name": "Full name", "email": "Work email",
            "phone": "Contact number", "hire_date": "Date they joined the dealership",
            "department": "Department they work in", "commission_rate": "Percentage commission on sales",
            "is_active": "Whether currently employed",
            "created_at": "When the record was created", "updated_at": "Last modification timestamp",
        },
    },
    "services": {
        "description": "Workshop service and maintenance jobs on vehicles.",
        "columns": {
            "id": "Primary key", "vehicle_id": "Vehicle serviced (FK to vehicles)",
            "customer_id": "Customer who requested (FK to customers)",
            "service_date": "Date of service", "service_type": "Category of service performed",
            "description": "Free-text description of work done",
            "cost": "Billed amount in INR", "status": "Service status",
            "created_at": "When the record was created", "updated_at": "Last modification timestamp",
        },
    },
    "inventory_log": {
        "description": "Audit log of vehicle inventory movements.",
        "columns": {
            "id": "Primary key", "vehicle_id": "Vehicle involved (FK to vehicles)",
            "action": "Type of inventory action", "notes": "Optional free-text notes",
            "logged_at": "When the action occurred", "created_at": "When the record was created",
        },
    },
    "leads": {
        "description": "Sales lead funnel — prospective buyers and their status.",
        "columns": {
            "id": "Primary key", "customer_id": "Prospect (FK to customers)",
            "vehicle_id": "Vehicle of interest (FK to vehicles)",
            "salesperson_id": "Assigned salesperson (FK to salespersons)",
            "source": "Channel the lead came through", "status": "Lead funnel stage",
            "notes": "Free-text notes", "created_at": "When the lead was captured",
            "updated_at": "Last modification timestamp",
        },
    },
    "expenses": {
        "description": "Operational expenses — rent, utilities, marketing, etc.",
        "columns": {
            "id": "Primary key", "category": "Expense category", "amount": "Amount in INR",
            "description": "Free-text description", "expense_date": "Date the expense occurred",
            "created_at": "When the record was created", "updated_at": "Last modification timestamp",
        },
    },
}


_DEALERSHIP_MARKERS = {"vehicles", "sales", "salespersons"}


def _humanize(name: str) -> str:
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", name).replace("_", " ").strip()
    return words[:1].upper() + words[1:]


# offline descriptions: hand-written ones for the dealership schema (only when the
def _enrich_from_stub(schema: Schema) -> Schema:
    is_dealership = _DEALERSHIP_MARKERS <= set(schema.tables)
    for tbl_name, table in schema.tables.items():
        stub = _STUB.get(tbl_name, {}) if is_dealership else {}
        table.description = stub.get("description") or (
            f"{_humanize(table.relname)} ({'view' if table.kind == 'view' else 'table'})"
        )
        col_descs = stub.get("columns", {})
        fk_of = {fk.column: fk for fk in table.foreign_keys}
        for col in table.columns:
            if col.name in col_descs:
                col.description = col_descs[col.name]
            elif col.primary_key:
                col.description = "Unique identifier"
            elif col.name in fk_of:
                col.description = f"Links to {fk_of[col.name].references_table}"
            else:
                col.description = ""
    schema.enriched = True
    return schema


_SAFE_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")


# how to write an identifier in SQL: bare when lowercase-simple, else quoted
def sql_name(name: str) -> str:
    return ".".join(p if _SAFE_IDENT.match(p) else '"' + p.replace('"', '""') + '"' for p in name.split("."))


# format the schema as compact markdown for LLM prompt injection
def format_schema_for_prompt(schema: Schema, only: list[str] | None = None) -> str:
    shown = [t for t in (only or list(schema.tables)) if t in schema.tables]
    lines: list[str] = ["# Database Schema", ""]
    if any(sql_name(t) != t for t in schema.tables):
        lines += ["Names shown in double quotes must be written with the same quotes and capitalisation.", ""]

    for tbl_name in shown:
        table = schema.tables[tbl_name]
        if table.kind == "view":
            size = "view"
        else:
            size = f"{'~' if table.row_count_estimated else ''}{table.row_count:,} rows"
        lines.append(f"## `{sql_name(tbl_name)}`  — {size}")
        if table.description:
            lines.append(f"_{table.description}_")
        lines.append("")

        lines.append("| Column | Type | Null | Notes |")
        lines.append("|---|---|---|---|")
        for col in table.columns:
            notes: list[str] = []
            if col.primary_key:
                notes.append("**PK**")
            if col.check_values:
                notes.append("one of: " + ", ".join(f"`{v}`" for v in col.check_values))
            elif col.samples:
                notes.append("values such as: " + ", ".join(f"`{v}`" for v in col.samples[:8]))
            if col.value_range:
                notes.append(f"from {col.value_range[0]} to {col.value_range[1]}")
            if col.description:
                notes.append(col.description)
            nullable = "Y" if col.nullable else "N"
            lines.append(f"| `{sql_name(col.name)}` | {col.type} | {nullable} | {' · '.join(notes)} |")

        if table.foreign_keys:
            lines.append("")
            lines.append("**Foreign keys:**")
            for fk in table.foreign_keys:
                lines.append(f"- `{sql_name(fk.column)}` → `{sql_name(fk.references_table)}.{sql_name(fk.references_column)}`")

        lines.append("")

    others = [t for t in schema.tables if t not in shown]
    if others:
        lines.append("## Other tables (not described above; use only if clearly needed)")
        lines.append(", ".join(f"`{sql_name(t)}`" for t in others))
        lines.append("")

    return "\n".join(lines)


_WORD = re.compile(r"[a-z0-9]+")


def _stem(w: str) -> str:
    for suffix in ("ies", "es", "s"):
        if len(w) > 4 and w.endswith(suffix):
            return w[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return w


def _words(textish: str) -> set[str]:
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", textish).lower().replace("_", " ")
    return {_stem(w) for w in _WORD.findall(spaced) if len(w) > 2}


# the tables most likely needed for `question`: tables whose names, columns,
def select_tables(schema: Schema, question: str, limit: int = 25) -> list[str]:
    q = _words(question)
    scores: dict[str, int] = {}
    for key, t in schema.tables.items():
        s = 3 * len(q & _words(t.relname))
        s += len(q & _words(" ".join(c.name for c in t.columns)))
        s += len(q & _words(t.description))
        s += 2 * len(q & _words(" ".join(v for c in t.columns for v in (c.samples + c.check_values))))
        scores[key] = s

    ranked = sorted(schema.tables, key=lambda k: (-scores[k], -schema.tables[k].row_count))
    picked = [k for k in ranked if scores[k] > 0][:12] or ranked[:12]

    neighbours: list[str] = []
    for key in picked:
        for fk in schema.tables[key].foreign_keys:
            neighbours.append(fk.references_table)
    for key, t in schema.tables.items():
        if any(fk.references_table in picked for fk in t.foreign_keys):
            neighbours.append(key)
    for key in neighbours:
        if key in schema.tables and key not in picked and len(picked) < limit:
            picked.append(key)
    return picked


# caches the discovered + enriched schema and exposes: * introspect() — run (or reuse)
class SchemaService:

    def __init__(self, use_llm: bool = True, connection_id: str | None = None):
        self._use_llm = use_llm
        self._connection_id = connection_id
        self._cache: Schema | None = None
        self._cache_text: str | None = None
        self._lock = threading.Lock()

    # run (or reuse cached) discovery + enrichment
    def introspect(self, force_refresh: bool = False) -> Schema:
        if self._cache is not None and not force_refresh:
            return self._cache
        with self._lock:
            if self._cache is not None and not force_refresh:
                return self._cache
            engine = get_connection_manager(self._connection_id).read_engine
            schema = discover_schema(engine)
            schema = enrich_schema(schema, use_llm=self._use_llm, subject=self._subject())
            self._cache_text = format_schema_for_prompt(
                schema, None if schema.table_count <= PROMPT_FULL_TABLES else []
            )
            self._cache = schema
            return schema

    def _subject(self) -> str:
        from app.connections import current_connection_id, get_registry
        try:
            return get_registry().get(self._connection_id or current_connection_id()).subject
        except Exception:
            return "a business database"

    def get_schema(self) -> Schema:
        if self._cache is None:
            self.introspect()
        return self._cache  # type: ignore[return-value]

    # the schema for an LLM prompt
    def get_schema_text(self, question: str | None = None) -> str:
        schema = self.get_schema()
        if schema.table_count > PROMPT_FULL_TABLES and question:
            return format_schema_for_prompt(schema, select_tables(schema, question))
        return self._cache_text  # type: ignore[return-value]

    def invalidate(self) -> None:
        self._cache = None
        self._cache_text = None

    # check that every table and qualified column reference in `sql` exists in the cached
    def validate_references(self, sql: str) -> tuple[bool, list[str]]:
        schema = self.get_schema()
        errors: list[str] = []

        try:
            import sqlglot
            import sqlglot.expressions as exp
        except ImportError:
            errors.append("sqlglot not installed — skipping reference validation")
            return (False, errors)

        try:
            parsed = sqlglot.parse_one(sql, read="postgres")
        except Exception as e:
            return (False, [f"SQL parse error: {e}"])

        by_lower = {t.lower(): t for t in schema.tables}

        def resolve(tbl) -> str | None:
            key = table_key((tbl.db or "").lower() or None, tbl.name.lower()).lower()
            return by_lower.get(key)

        cte_names = {cte.alias.lower() for cte in parsed.find_all(exp.CTE) if cte.alias}

        for tbl in parsed.find_all(exp.Table):
            if not tbl.name:
                continue
            if tbl.name.lower() in cte_names and not tbl.db:
                continue
            if resolve(tbl) is None:
                shown = f"{tbl.db}.{tbl.name}" if tbl.db else tbl.name
                errors.append(f"Unknown table: `{shown}`")

        alias_to_table: dict[str, str] = {}
        for tbl in parsed.find_all(exp.Table):
            key = resolve(tbl)
            if key is None:
                continue
            alias_to_table[(tbl.alias or tbl.name).lower()] = key
            alias_to_table.setdefault(schema.tables[key].relname.lower(), key)

        defined = {ta.name.lower() for ta in parsed.find_all(exp.TableAlias) if ta.name} | cte_names
        defined |= set(alias_to_table)

        for col in parsed.find_all(exp.Column):
            if not col.table:
                continue
            tbl_alias = col.table.lower()
            if tbl_alias not in defined:
                errors.append(f"Unknown table or alias: `{col.table}` (in `{col.table}.{col.name}`)")
                continue
            if tbl_alias in cte_names:
                continue
            key = alias_to_table.get(tbl_alias)
            if key is None:
                continue
            table_cols = {c.name.lower() for c in schema.tables[key].columns}
            col_name = col.name.lower()
            if col_name != "*" and col_name not in table_cols:
                errors.append(f"Unknown column: `{key}.{col.name}`")

        return (len(errors) == 0, errors)


_schema_services: dict[str, SchemaService] = {}
_schema_services_lock = threading.Lock()


# the SchemaService of `connection_id` (default: the current connection)
def get_schema_service(use_llm: bool = True, connection_id: str | None = None) -> SchemaService:
    from app.connections import current_connection_id

    cid = connection_id or current_connection_id()
    with _schema_services_lock:
        svc = _schema_services.get(cid)
        if svc is None:
            svc = _schema_services[cid] = SchemaService(use_llm=use_llm, connection_id=cid)
        return svc


# forget a database's cached schema (it was disconnected or removed)
def drop_schema_service(connection_id: str) -> None:
    with _schema_services_lock:
        _schema_services.pop(connection_id, None)
