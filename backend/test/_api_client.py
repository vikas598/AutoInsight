# shared set-up for tests that call the api in-process (fastapi testclient)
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
os.environ["AUDIT_LOG_PATH"] = str(_tmp / "audit.jsonl")
atexit.register(shutil.rmtree, _tmp, ignore_errors=True)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

ADMIN = {"name": "Test Admin", "email": "admin@test.local", "password": "admin-pass-123"}
ANALYST = {"name": "Test Analyst", "email": "analyst@test.local", "password": "analyst-pass-123"}


# a TestClient logged in as `account` (signed up on first use)
def make_client(account: dict = ADMIN) -> TestClient:
    from app.api.main import app

    client = TestClient(app, headers={"X-AutoInsight": "1"})
    r = client.post("/api/auth/signup", json=account)
    if r.status_code == 409:
        r = client.post("/api/auth/login", json={"email": account["email"], "password": account["password"]})
    r.raise_for_status()
    return client
