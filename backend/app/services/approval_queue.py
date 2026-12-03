# approval queue (read-only view over langgraph state)

from __future__ import annotations

import threading
from typing import Any

from app.services.app_store import DEFAULT_CONNECTION_ID, checkpoint_thread_ids

WAIT_NODE = "wait_approval"

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


# one lock per session, so a decision can't be resumed twice concurrently
def session_lock(session_id: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(session_id, threading.Lock())


def _config(session_id: str) -> dict:
    return {"configurable": {"thread_id": session_id}}


# the paused state for `session_id` if it is awaiting an approval decision, else None
def pending_state(graph, session_id: str) -> dict[str, Any] | None:
    snap = graph.get_state(_config(session_id))
    values = snap.values or {}
    assessment = values.get("write_assessment") or {}
    if (
        tuple(snap.next) == (WAIT_NODE,)
        and values.get("requires_approval")
        and values.get("approval_status") == "pending"
        and assessment.get("sql")
    ):
        return {"snapshot": snap, "values": values, "assessment": assessment}
    return None


def thread_exists(graph, session_id: str) -> bool:
    return bool(graph.get_state(_config(session_id)).values)


# every session currently paused for approval, oldest proposal first
def list_pending(graph) -> list[dict[str, Any]]:
    thread_ids = checkpoint_thread_ids(graph.checkpointer)
    if thread_ids is None:
        thread_ids, seen = [], set()
        for cp in graph.checkpointer.list(None):
            tid = cp.config["configurable"]["thread_id"]
            if tid not in seen:
                seen.add(tid)
                thread_ids.append(tid)

    items = []
    for tid in thread_ids:
        p = pending_state(graph, tid)
        if not p:
            continue
        a = p["assessment"]
        items.append({
            "session_id":  tid,
            "connection_id": p["values"].get("connection_id") or DEFAULT_CONNECTION_ID,
            "user_id":       p["values"].get("user_id"),
            "requested_by":  p["values"].get("requested_by"),
            "proposed_at": p["snapshot"].created_at,
            "user_query":  p["values"].get("user_query", ""),
            "summary":     p["values"].get("response", ""),
            "assessment": {
                "sql":               a.get("sql"),
                "operation":         a.get("operation"),
                "target_table":      a.get("target_table"),
                "risk_score":        a.get("risk_score"),
                "risk_factors":      a.get("risk_factors") or {},
                "requires_approval": a.get("requires_approval", True),
                "preview_columns":   a.get("preview_columns") or [],
                "preview_rows":      a.get("preview_rows") or [],
                "affected_rows":     a.get("affected_rows", 0),
                "decision":          a.get("decision"),
                "error":             a.get("error"),
            },
        })
    items.sort(key=lambda i: i["proposed_at"] or "")
    return items
