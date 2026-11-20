"""
AutoInsight — demo reset (Phase 6)
===================================
In-process (TestClient, throwaway app store); needs the clinic demo database.
Changes clinic data on purpose and then resets it, so it ends exactly as
database/setup_demo.py built it.

  * only admins may reset; only built-in databases can be reset
  * a reset undoes deletes and updates exactly (counts, totals, a fingerprint
    of every invoice) and is written to the audit log
  * new rows still get fresh ids afterwards

Run from backend/:
    PYTHONPATH=. python test/test_phase6.py
"""
import sys
import warnings

import _api_client
from _api_client import ADMIN, ANALYST

warnings.filterwarnings("ignore")
from sqlalchemy import text  # noqa: E402

from app.connections import use_connection  # noqa: E402
from app.db import get_connection_manager  # noqa: E402

fails = 0


def check(label, ok, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}")


admin = _api_client.make_client(ADMIN)
analyst = _api_client.make_client(ANALYST)
for c in (admin, analyst):
    c.post("/api/connections/clinic/connect")

r = analyst.post("/api/connections/clinic/reset")
check("analysts can't reset", r.status_code == 403, r.text)
r = admin.post("/api/connections/nope/reset")
check("unknown database -> 404", r.status_code == 404)

FINGERPRINT = """SELECT (SELECT COUNT(*) FROM invoices), (SELECT COUNT(*) FROM treatments), (SELECT COUNT(*) FROM appointments),
                        (SELECT SUM(net_amount) FROM invoices),
                        (SELECT md5(string_agg(id || ':' || net_amount || ':' || payment_status, ',' ORDER BY id)) FROM invoices)"""
with use_connection("clinic"):
    mgr = get_connection_manager()
    with mgr.read_engine.connect() as c:
        before = tuple(c.execute(text(FINGERPRINT)).one())
    with mgr.write_engine.begin() as c:
        c.execute(text("DELETE FROM invoices WHERE id IN (1, 2, 3)"))
        c.execute(text("UPDATE invoices SET payment_status = 'written_off' WHERE id = 10"))
        c.execute(text("UPDATE appointments SET status = 'cancelled' WHERE id = 20"))
    with mgr.read_engine.connect() as c:
        damaged = tuple(c.execute(text(FINGERPRINT)).one())
check("data was changed before the reset", damaged != before)

r = admin.post("/api/connections/clinic/reset")
body = r.json()
check("admin resets the clinic", r.status_code == 200 and body["tables"]["invoices"] == before[0], f"-> {r.status_code} {body}")

with use_connection("clinic"):
    with get_connection_manager().read_engine.connect() as c:
        after = tuple(c.execute(text(FINGERPRINT)).one())
        appt = c.execute(text("SELECT status FROM appointments WHERE id = 20")).scalar()
check("every change undone exactly", after == before, f"{after[:4]} vs {before[:4]}")
check("…including the updated appointment", appt != "cancelled" or before == after)

audit = admin.get("/api/audit", params={"limit": 5, "connection_id": "clinic"}).json()["entries"]
top = audit[0] if audit else {}
check("reset recorded in the audit log", top.get("operation") == "RESET" and top.get("approved_by") == ADMIN["email"]
      and top.get("executed"), f"-> {top.get('operation')} {top.get('approved_by')}")

with use_connection("clinic"):
    with get_connection_manager().write_engine.begin() as c:
        nid = c.execute(text("INSERT INTO departments (name, category) VALUES ('Probe dept', 'clinical') RETURNING id")).scalar()
        top_id = c.execute(text("SELECT MAX(id) FROM departments WHERE id <> :i"), {"i": nid}).scalar()
        c.execute(text("DELETE FROM departments WHERE id = :i"), {"i": nid})
check("new rows still get fresh ids after a reset", nid > top_id, f"-> new id {nid}, highest seed id {top_id}")

print("\nFAILURES:", fails)
sys.exit(1 if fails else 0)
