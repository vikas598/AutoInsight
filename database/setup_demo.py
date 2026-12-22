#!/usr/bin/env python3
"""
AutoInsight — build the built-in demo databases
================================================
Creates, seeds and secures every built-in demo database on your local
PostgreSQL server:

    dealership   autoinsight            Car dealership (the original)
    retail       autoinsight_retail     Multi-category retailer
    clinic       autoinsight_clinic     Multi-specialty hospital
    markets      autoinsight_markets    Indian stocks, gold & silver (synthetic)

For each database: CREATE DATABASE -> schema.sql -> grants for the two
restricted app roles -> seed.sql -> verification as the read-only role.

The roles are the ones the app already uses (from DATABASE_URL_READ /
DATABASE_URL_WRITE in your .env). They are created if missing, with the
passwords from .env; an existing role's password is never changed.

Usage (from the project root, with the virtualenv active):
    python database/setup_demo.py                    # build every database that doesn't exist yet
    python database/setup_demo.py retail markets     # only these
    python database/setup_demo.py --reset clinic     # drop and rebuild (restores demo data)
    python database/setup_demo.py --regenerate       # re-run the seed generators first

The PostgreSQL superuser password is read from PGPASSWORD, or asked for.
It is never written anywhere. Existing databases are left untouched unless
named with --reset.
"""

from __future__ import annotations

import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse, unquote

import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# id -> (database name, folder holding schema.sql / seed.sql / generate_seed_data.py, title)
DEMO_DATABASES: dict[str, tuple[str, Path, str]] = {
    "dealership": ("autoinsight", HERE, "Car dealership"),
    "retail": ("autoinsight_retail", HERE / "retail", "Retail store"),
    "clinic": ("autoinsight_clinic", HERE / "clinic", "Hospital / clinic"),
    "markets": ("autoinsight_markets", HERE / "markets", "Indian stock market (synthetic)"),
}


# ---------------------------------------------------------------------------
# Configuration from .env
# ---------------------------------------------------------------------------
def load_config(superuser: str) -> dict:
    for candidate in (ROOT / ".env", ROOT / "backend" / ".env"):
        if candidate.exists():
            load_dotenv(candidate)
            break
    read_url, write_url = os.environ.get("DATABASE_URL_READ"), os.environ.get("DATABASE_URL_WRITE")
    if not read_url or not write_url:
        sys.exit("DATABASE_URL_READ and DATABASE_URL_WRITE must be set in .env (see backend/app/.env.example).")
    r, w = urlparse(read_url), urlparse(write_url)
    password = os.environ.get("PGPASSWORD")
    if not password:
        if not sys.stdin.isatty():
            sys.exit("Set PGPASSWORD, or run this in a terminal so it can ask for the password.")
        password = getpass.getpass(f"PostgreSQL password for superuser '{superuser}': ")
    return {
        "host": r.hostname or "localhost", "port": r.port or 5432,
        "superuser": superuser, "password": password,
        "reader": (unquote(r.username or ""), unquote(r.password or "")),
        "writer": (unquote(w.username or ""), unquote(w.password or "")),
    }


def connect(cfg: dict, dbname: str, *, user: str | None = None, password: str | None = None):
    conn = psycopg2.connect(host=cfg["host"], port=cfg["port"], dbname=dbname,
                            user=user or cfg["superuser"], password=password or cfg["password"], sslmode="require")
    conn.autocommit = True        # schema/seed files manage their own BEGIN/COMMIT
    return conn


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------
def ensure_roles(cfg: dict) -> None:
    with connect(cfg, "postgres") as conn, conn.cursor() as cur:
        for name, pw in (cfg["reader"], cfg["writer"]):
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,))
            if cur.fetchone():
                print(f"  role {name}: exists (password unchanged)")
            else:
                cur.execute(sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD %s").format(sql.Identifier(name)), (pw,))
                print(f"  role {name}: created")
            cur.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = '30s'").format(sql.Identifier(name)))


def database_exists(cfg: dict, dbname: str) -> bool:
    with connect(cfg, "postgres") as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
        return cur.fetchone() is not None


def recreate_database(cfg: dict, dbname: str, drop: bool) -> None:
    conn = connect(cfg, "postgres")
    try:
        with conn.cursor() as cur:
            if drop:
                # WITH (FORCE) also closes the app's pooled connections (PostgreSQL 13+)
                cur.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(dbname)))
            cur.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(dbname)))
    finally:
        conn.close()


def run_file(cfg: dict, dbname: str, path: Path) -> None:
    conn = connect(cfg, dbname)
    try:
        with conn.cursor() as cur:
            cur.execute(path.read_text(encoding="utf-8"))
    finally:
        conn.close()


def grant(cfg: dict, dbname: str) -> None:
    reader, writer = sql.Identifier(cfg["reader"][0]), sql.Identifier(cfg["writer"][0])
    db = sql.Identifier(dbname)
    statements = [
        sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(db),
        sql.SQL("REVOKE ALL ON SCHEMA public FROM PUBLIC"),
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}").format(db, reader, writer),
        sql.SQL("GRANT USAGE ON SCHEMA public TO {}, {}").format(reader, writer),
        sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(reader),
        sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(writer),
        sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(writer),
        sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {}").format(reader),
        sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}").format(writer),
        sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {}").format(writer),
        sql.SQL("REVOKE CREATE ON SCHEMA public FROM {}, {}").format(reader, writer),
    ]
    conn = connect(cfg, dbname)
    try:
        with conn.cursor() as cur:
            for st in statements:
                cur.execute(st)
    finally:
        conn.close()


def verify(cfg: dict, dbname: str) -> list[str]:
    """Row counts and privilege checks, connected as the read-only app role."""
    user, pw = cfg["reader"]
    conn = connect(cfg, dbname, user=user, password=pw)
    problems: list[str] = []
    try:
        with conn.cursor() as cur:
            cur.execute("""SELECT table_name, table_type FROM information_schema.tables
                           WHERE table_schema = 'public' ORDER BY table_type, table_name""")
            objects = cur.fetchall()
            parts = []
            for name, kind in objects:
                cur.execute(sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(name)))
                n = cur.fetchone()[0]
                parts.append(f"{name}{' (view)' if kind == 'VIEW' else ''}={n:,}")
                if n == 0 and kind != "VIEW":
                    problems.append(f"{name} is empty")
            print("    " + ", ".join(parts))
            cur.execute("""SELECT COALESCE(bool_or(has_table_privilege(current_user, c.oid,
                                  'INSERT, UPDATE, DELETE, TRUNCATE')), FALSE)
                           FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                           WHERE c.relkind = 'r' AND n.nspname = 'public'""")
            if cur.fetchone()[0]:
                problems.append("the read-only role can modify tables")
    finally:
        conn.close()
    return problems


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Build AutoInsight's built-in demo databases.")
    ap.add_argument("names", nargs="*", metavar="NAME",
                    help=f"which to build ({', '.join(DEMO_DATABASES)}); default: all")
    ap.add_argument("--reset", action="store_true",
                    help="drop and rebuild the NAMED databases (names required)")
    ap.add_argument("--regenerate", action="store_true", help="re-run the seed generators first")
    ap.add_argument("--superuser", default="postgres", help="PostgreSQL superuser (default: postgres)")
    args = ap.parse_args()

    unknown = [n for n in args.names if n not in DEMO_DATABASES]
    if unknown:
        sys.exit(f"Unknown database(s): {', '.join(unknown)}. Choose from: {', '.join(DEMO_DATABASES)}")
    if args.reset and not args.names:
        sys.exit("--reset needs the database names to rebuild, e.g.  --reset retail")
    names = args.names or list(DEMO_DATABASES)

    if args.regenerate:
        for name in names:
            gen = DEMO_DATABASES[name][1] / "generate_seed_data.py"
            if name == "dealership":
                subprocess.run([sys.executable, str(gen), "-o", str(HERE)], check=True)
            else:
                subprocess.run([sys.executable, str(gen)], check=True)

    cfg = load_config(args.superuser)
    print(f"PostgreSQL at {cfg['host']}:{cfg['port']}")
    ensure_roles(cfg)

    failures = 0
    for name in names:
        dbname, folder, title = DEMO_DATABASES[name]
        print(f"\n[{name}] {title} -> {dbname}")
        exists = database_exists(cfg, dbname)
        if exists and not args.reset:
            print("  exists — left unchanged (use --reset to rebuild)")
        else:
            for f in ("schema.sql", "seed.sql"):
                if not (folder / f).exists():
                    sys.exit(f"  missing {folder / f}" + (" — run with --regenerate" if f == "seed.sql" else ""))
            print("  dropping and recreating" if exists else "  creating")
            recreate_database(cfg, dbname, drop=exists)
            run_file(cfg, dbname, folder / "schema.sql")
            grant(cfg, dbname)
            print("  loading seed data ...")
            run_file(cfg, dbname, folder / "seed.sql")
        problems = verify(cfg, dbname)
        for p in problems:
            print(f"  PROBLEM: {p}")
        failures += bool(problems)

    print("\nDone." if not failures else f"\n{failures} database(s) have problems — see above.")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
