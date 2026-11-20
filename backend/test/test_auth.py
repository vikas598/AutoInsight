"""
AutoInsight — accounts, sessions, roles and per-user privacy
=============================================================
In-process (TestClient) against a throwaway app store; no LLM calls.
Needs Postgres (the built-in dealership database) for connect checks.

Run from backend/:
    PYTHONPATH=. python test/test_auth.py
"""
import sys

import _api_client
from _api_client import ADMIN, ANALYST
from fastapi.testclient import TestClient

from app.api.main import app
from app.auth import SESSION_COOKIE

fails = 0


def check(label, ok, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}")


H = {"X-AutoInsight": "1"}
anon = TestClient(app, headers=H)

# ---- before anyone logs in ---------------------------------------------------
check("health is public", anon.get("/api/health").status_code == 200)
check("data routes need a login", anon.get("/api/connections").status_code == 401)
check("me needs a login", anon.get("/api/auth/me").status_code == 401)

# ---- sign-up -------------------------------------------------------------------
r = anon.post("/api/auth/signup", json={"name": "X", "email": "not-an-email", "password": "longenough1"})
check("invalid email refused", r.status_code == 400, r.text)
r = anon.post("/api/auth/signup", json={"name": "X", "email": "x@test.local", "password": "short"})
check("short password refused", r.status_code == 400, r.text)

admin = _api_client.make_client(ADMIN)
me = admin.get("/api/auth/me").json()["user"]
check("first account is the admin", me["role"] == "admin", str(me))
cookie = admin.cookies.get(SESSION_COOKIE)
check("session cookie set", bool(cookie))

r = TestClient(app, headers=H).post("/api/auth/signup", json=ADMIN)
check("duplicate email refused", r.status_code == 409, r.text)

analyst = _api_client.make_client(ANALYST)
check("later accounts are analysts", analyst.get("/api/auth/me").json()["user"]["role"] == "analyst")

# ---- login -----------------------------------------------------------------------
c = TestClient(app, headers=H)
r = c.post("/api/auth/login", json={"email": ANALYST["email"], "password": "wrong-password"})
check("wrong password refused (same message as unknown email)", r.status_code == 401
      and r.json()["detail"] == c.post("/api/auth/login", json={"email": "nobody@test.local", "password": "x" * 9}).json()["detail"])
r = c.post("/api/auth/login", json={"email": ANALYST["email"].upper(), "password": ANALYST["password"]})
check("login works, email case-insensitive", r.status_code == 200, r.text)
set_cookie = r.headers.get("set-cookie", "").lower()
check("cookie is HttpOnly and SameSite=Lax", "httponly" in set_cookie and "samesite=lax" in set_cookie, set_cookie)

locked = TestClient(app, headers=H)
codes = [locked.post("/api/auth/login", json={"email": "victim@test.local", "password": f"guess-{i}xx"}).status_code
         for i in range(10)]
check("repeated failures are locked out", codes[-1] == 429, str(codes))

# ---- CSRF header --------------------------------------------------------------------
no_header = TestClient(app)
no_header.cookies.set(SESSION_COOKIE, cookie)
check("changing request without X-AutoInsight refused", no_header.post("/api/connections/retail/connect").status_code == 403)
check("reading request without the header allowed", no_header.get("/api/auth/me").status_code == 200)

# ---- roles ---------------------------------------------------------------------------
check("analyst can't list users", analyst.get("/api/users").status_code == 403)
users = admin.get("/api/users").json()["users"]
check("admin lists users", len(users) == 2 and all("password_hash" not in u for u in users))
admin_id = next(u["id"] for u in users if u["role"] == "admin")
analyst_id = next(u["id"] for u in users if u["role"] == "analyst")
r = admin.patch(f"/api/users/{admin_id}", json={"role": "analyst"})
check("the last admin can't be demoted", r.status_code == 409, r.text)
r = admin.patch(f"/api/users/{analyst_id}", json={"role": "admin"})
check("admin promotes analyst", r.status_code == 200 and r.json()["user"]["role"] == "admin")
check("promotion applies to the open session", analyst.get("/api/users").status_code == 200)
admin.patch(f"/api/users/{analyst_id}", json={"role": "analyst"})
check("…and demotion too", analyst.get("/api/users").status_code == 403)

# ---- per-user connected lists --------------------------------------------------------
def connected(client):
    return {x["id"] for x in client.get("/api/connections").json()["connections"] if x["connected"]}

check("new users start with the dealership connected", "dealership" in connected(admin) and "dealership" in connected(analyst))
r = analyst.post("/api/connections/retail/connect")
check("analyst connects retail", r.status_code == 200, r.text)
check("…only for themselves", "retail" in connected(analyst) and "retail" not in connected(admin))
analyst.post("/api/connections/dealership/disconnect")
check("disconnecting doesn't affect other users", "dealership" not in connected(analyst) and "dealership" in connected(admin))
check("data routes follow the user's own list", analyst.get("/api/db/dealership/schema").status_code == 409
      and admin.get("/api/db/dealership/schema").status_code == 200)

# ---- databases added by URI are private ---------------------------------------------
import os  # noqa: E402
from dotenv import dotenv_values  # noqa: E402
env = dotenv_values(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
uri = env["DATABASE_URL_READ"].rsplit("/", 1)[0] + "/autoinsight_clinic"
r = analyst.post("/api/connections", json={"name": "My clinic copy", "uri": uri})
check("analyst adds a database by URI", r.status_code == 201, r.text)
cid = r.json()["id"]
check("owner sees it", cid in {x["id"] for x in analyst.get("/api/connections").json()["connections"]})
check("other users (even admins) don't", cid not in {x["id"] for x in admin.get("/api/connections").json()["connections"]})
check("other users can't use it", admin.get(f"/api/db/{cid}/schema").status_code == 404
      and admin.post(f"/api/connections/{cid}/connect").status_code == 404)
check("other users can't remove it", admin.delete(f"/api/connections/{cid}").status_code == 404)
check("owner removes it", analyst.delete(f"/api/connections/{cid}").status_code == 204)

# ---- approvals & audit visibility (no pending items in a fresh store) -----------------
check("analyst can't approve an unknown session", analyst.post("/api/approve/nope", json={"decision": "approved"}).status_code == 404)
check("pending list works for both roles", admin.get("/api/approvals/pending").status_code == 200
      and analyst.get("/api/approvals/pending").status_code == 200)

# ---- logout ------------------------------------------------------------------------------
c = _api_client.make_client(ANALYST)
check("logout", c.post("/api/auth/logout").status_code == 200)
stale = TestClient(app, headers=H)
stale.cookies.set(SESSION_COOKIE, cookie)
admin.post("/api/auth/logout")
check("a logged-out session token no longer works", stale.get("/api/auth/me").status_code == 401)

print("\nFAILURES:", fails)
sys.exit(1 if fails else 0)
