"""
Shared set-up for tests that call the API in-process (FastAPI TestClient).

Import this module BEFORE anything from `app`:

    from _api_client import make_client
    client = make_client()                 # logged in as the admin of a throwaway store

It points the app store (accounts, sessions, checkpoints, connections) at a
fresh temporary file, so tests never create accounts in — or read
conversations from — the real backend/data/app.db. The first account in a
fresh store is the admin. Every request carries the `X-AutoInsight` header
the API requires on changing requests.
"""
from __future__ import annotations

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

if "app" in sys.modules:
    raise RuntimeError("Import _api_client before any `app` module, so the app store can be redirected.")

_tmp = Path(tempfile.mkdtemp(prefix="autoinsight-test-"))
os.environ["APP_DB_PATH"] = str(_tmp / "app.db")
os.environ["AUDIT_LOG_PATH"] = str(_tmp / "audit.jsonl")   # keep test decisions out of the real log
atexit.register(shutil.rmtree, _tmp, ignore_errors=True)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # backend/

from fastapi.testclient import TestClient  # noqa: E402

ADMIN = {"name": "Test Admin", "email": "admin@test.local", "password": "admin-pass-123"}
ANALYST = {"name": "Test Analyst", "email": "analyst@test.local", "password": "analyst-pass-123"}


def make_client(account: dict = ADMIN) -> TestClient:
    """A TestClient logged in as `account` (signed up on first use)."""
    from app.api.main import app

    client = TestClient(app, headers={"X-AutoInsight": "1"})
    r = client.post("/api/auth/signup", json=account)
    if r.status_code == 409:                                  # already exists
        r = client.post("/api/auth/login", json={"email": account["email"], "password": account["password"]})
    r.raise_for_status()
    return client
