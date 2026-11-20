"""
AutoInsight — Test for the Data & Settings endpoints
=====================================================
  * GET /api/db/dealership/system/status reports reachability, role separation and a live
    privilege check, and never leaks a secret.
  * GET /api/db/dealership/schema/tables/{t}/preview only serves discovered tables, binds
    the limit, withholds contact fields, matches the database, and runs
    with the read-only role.
  * GET /api/db/dealership/schema and the above responses contain no secret from the
    environment (API key, Fernet key, DB passwords/users/URLs).

Read-only. Needs the database; no LLM calls beyond what /api/db/dealership/schema may
already have cached. Run from backend/:
    python test/test_data_settings.py
"""

from __future__ import annotations

import _api_client  # noqa: F401  (must come first: isolates the app store, logs in)
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

load_dotenv()

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.main import app
from app.db import get_connection_manager

BAR = "=" * 72
failures: list[str] = []
client = _api_client.make_client()


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{' - ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


def secrets() -> list[str]:
    """Every secret-bearing value from the environment, plus the URL parts."""
    vals = [os.environ.get(k) for k in ("LLM_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "FERNET_KEY",
                                         "DATABASE_URL", "DATABASE_URL_READ", "DATABASE_URL_WRITE")]
    for k in ("DATABASE_URL", "DATABASE_URL_READ", "DATABASE_URL_WRITE"):
        u = os.environ.get(k)
        if u:
            p = urlparse(u)
            vals += [p.password, p.username, p.netloc]
    return [v for v in vals if v and len(v) >= 6]


def q(sql: str, **params):
    with get_connection_manager().read_engine.connect() as c:
        return c.execute(text(sql), params).fetchall()


def main() -> int:
    print(BAR, "\nData & Settings endpoints\n", BAR, sep="")
    secret_values = secrets()
    print(f"  [INFO] scanning responses for {len(secret_values)} secret values")

    # ---- System status ----
    print("\nGET /api/db/dealership/system/status")
    r = client.get("/api/db/dealership/system/status")
    check("200", r.status_code == 200)
    s = r.json()
    check("app version from FastAPI app", s["app"]["version"] == app.version, s["app"]["version"])
    check("database reachable", s["database"]["reachable"] is True)
    check("database type", s["database"]["type"] == "PostgreSQL")
    check("separate read/write roles", s["database"]["separate_read_write_roles"] is True)
    check("read role has no write privilege (live check)", s["database"]["read_role_can_modify"] is False)
    check("api key reported only as a boolean", isinstance(s["llm"]["api_key_configured"], bool))
    check("risk threshold reported", isinstance(s["safety"]["approval_risk_threshold"], int), str(s["safety"]["approval_risk_threshold"]))
    check("persistent approval store reported", s["safety"]["approval_store_persistent"] is True, s["safety"]["approval_store"])

    # ---- Preview ----
    print("\nGET /api/db/dealership/schema/tables/{t}/preview")
    tables = [t["name"] for t in client.get("/api/db/dealership/schema").json()["tables"]]
    for t in tables:
        r = client.get(f"/api/db/dealership/schema/tables/{t}/preview", params={"limit": 5})
        ok = r.status_code == 200
        p = r.json() if ok else {}
        live = q(f'SELECT COUNT(*) FROM "{t}"')[0][0]
        first_id = q(f'SELECT id FROM "{t}" ORDER BY id LIMIT 1')[0][0] if live else None
        check(f"{t}: 200, <=5 rows, live count {live}",
              ok and len(p["rows"]) <= 5 and p["row_count"] == live
              and (not p["rows"] or p["rows"][0][p["columns"].index("id")] == first_id))
        if ok:
            check(f"{t}: no contact fields", not {"email", "phone"} & set(p["columns"]),
                  f"withheld {p['withheld_columns']}" if p["withheld_columns"] else "")

    for bad in ["nope", "sales; DROP TABLE sales", "pg_user", "information_schema.tables", "SALES"]:
        r = client.get(f"/api/db/dealership/schema/tables/{bad}/preview")
        check(f"unknown table {bad!r} -> 404", r.status_code == 404)
    check("limit 0 -> 422", client.get("/api/db/dealership/schema/tables/sales/preview", params={"limit": 0}).status_code == 422)
    check("limit 26 -> 422", client.get("/api/db/dealership/schema/tables/sales/preview", params={"limit": 26}).status_code == 422)
    check("limit text -> 422", client.get("/api/db/dealership/schema/tables/sales/preview", params={"limit": "1;drop"}).status_code == 422)
    check("sales table still intact", q("SELECT COUNT(*) FROM sales")[0][0] > 0)

    # ---- Secrets ----
    print("\nNo secrets in any response")
    bodies = {
        "status": client.get("/api/db/dealership/system/status").text,
        "schema": client.get("/api/db/dealership/schema").text,
        "health": client.get("/api/health").text,
        **{f"preview:{t}": client.get(f"/api/db/dealership/schema/tables/{t}/preview", params={"limit": 25}).text for t in tables},
    }
    leaks = [(name, v[:4] + "…") for name, body in bodies.items() for v in secret_values if v in body]
    check("no secret value appears", not leaks, str(leaks))

    print("\n" + BAR)
    print("ALL PASSED" if not failures else f"{len(failures)} FAILED: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
