#!/usr/bin/env python3
"""
AutoInsight — load a third-party sample database for testing
=============================================================
Loads a well-known open-source sample database that AutoInsight has never
seen, so you can check that the AI Analyst works on any schema. It is NOT a
built-in: after loading it, add it in the app with "Connect or manage" →
"Add a PostgreSQL database", using the URI this script prints.

    chinook   Chinook 1.4.5 (a digital music store: artists, albums, tracks,
              customers, invoices). Licence: MIT, by Luis Rocha —
              https://github.com/lerocha/chinook-database

The SQL file is downloaded from the project's tagged release and checked
against a pinned SHA-256 before anything runs. Its first lines (DROP/CREATE
DATABASE and psql's `\\c`) are skipped; the database is created here instead.
The two app roles get the same grants as on the demo databases.

Usage (from the project root, with the virtualenv active):
    python database/setup_sample.py chinook            # create if missing
    python database/setup_sample.py chinook --reset    # drop and reload

The PostgreSQL superuser password is read from PGPASSWORD, or asked for.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import setup_demo as demo  # noqa: E402  (shares connection, role and grant helpers)

SAMPLES = {
    "chinook": {
        "database": "chinook_sample",
        "url": "https://raw.githubusercontent.com/lerocha/chinook-database/v1.4.5/"
               "ChinookDatabase/DataSources/Chinook_PostgreSql.sql",
        "sha256": "e3fde5c1a5b51a2a91429a702c9ca6e69ba56e6c7f5e112724d70c3d03db695e",
        "start_marker": "Create Tables",
    },
}
CACHE = HERE / ".samples"          # downloaded files (git-ignored)


def fetch(name: str) -> str:
    spec = SAMPLES[name]
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{name}.sql"
    if not path.exists():
        print(f"  downloading {spec['url']}")
        with urllib.request.urlopen(spec["url"], timeout=60) as r:
            path.write_bytes(r.read())
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec["sha256"]:
        path.unlink()
        sys.exit(f"  {path.name} does not match the pinned SHA-256 ({digest}); refusing to load it.")
    sql = data.decode("utf-8-sig")
    # Skip DROP/CREATE DATABASE and psql's \c — start at the comment block
    # that precedes the table definitions
    marker = sql.index(spec["start_marker"])
    block_start = sql.rfind("/*", 0, marker)
    return sql[block_start:]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Load a third-party sample database for testing AutoInsight.")
    ap.add_argument("name", choices=list(SAMPLES))
    ap.add_argument("--reset", action="store_true", help="drop and reload it")
    ap.add_argument("--superuser", default="postgres")
    args = ap.parse_args()

    spec = SAMPLES[args.name]
    dbname = spec["database"]
    sql = fetch(args.name)

    cfg = demo.load_config(args.superuser)
    print(f"PostgreSQL at {cfg['host']}:{cfg['port']}")
    demo.ensure_roles(cfg)

    exists = demo.database_exists(cfg, dbname)
    if exists and not args.reset:
        print(f"  {dbname} exists — left unchanged (use --reset to reload)")
    else:
        print(f"  {'dropping and recreating' if exists else 'creating'} {dbname}")
        demo.recreate_database(cfg, dbname, drop=exists)
        conn = demo.connect(cfg, dbname)
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
        finally:
            conn.close()
        demo.grant(cfg, dbname)

    problems = demo.verify(cfg, dbname)
    for p in problems:
        print(f"  PROBLEM: {p}")

    reader, writer = cfg["reader"][0], cfg["writer"][0]
    print("\nAdd it in the app (Connect or manage → Add a PostgreSQL database):")
    print(f"  Database URI: postgresql://{reader}:<reader password>@{cfg['host']}:{cfg['port']}/{dbname}")
    print(f"  Write URI (optional, to try approvals): postgresql://{writer}:<writer password>@{cfg['host']}:{cfg['port']}/{dbname}")
    print("  The passwords are the ones in DATABASE_URL_READ / DATABASE_URL_WRITE in your .env.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
