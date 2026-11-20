"""
AutoInsight — FastAPI application
===================================
Thin HTTP layer over the LangGraph. All business logic lives in the agents
and services; this file just translates HTTP ↔ graph state.

Several databases can be connected at once. There is no server-wide
"current database": every data route names its connection in the path,
and a chat session stays tied to the database it started on.

Connections:
    GET    /api/connections                       — built-in + custom databases, pending counts
    POST   /api/connections                       — add a database by URI (stored encrypted)
    POST   /api/connections/{id}/connect          — connect (max MAX_CONNECTED at once)
    POST   /api/connections/{id}/disconnect       — disconnect, closing its engines
    DELETE /api/connections/{id}                  — remove a custom database

Per database ({id} = connection id, e.g. dealership, retail):
    GET  /api/db/{id}/schema                      — introspected schema
    GET  /api/db/{id}/schema/tables/{t}/preview   — first rows of one table (read-only)
    GET  /api/db/{id}/system/status               — non-secret system & config status
    GET  /api/db/{id}/dashboard/overview?period=P — Overview aggregates (where available)
    POST /api/db/{id}/chat                        — send a query, get a response

Across databases:
    GET  /api/health                              — liveness check
    GET  /api/approvals/pending[?connection_id=]  — writes paused awaiting approval
    POST /api/approve/{session_id}                — decide; runs on the session's database
    GET  /api/audit?limit=N[&connection_id=]      — recent audit entries
    POST /api/report/{session_id}                 — build a PDF of a session
    GET  /api/download-report/{filename}          — download a built PDF

Session continuity is via LangGraph's checkpointer — the session_id becomes
the LangGraph thread_id, so multi-turn flows (query → approval → execute)
keep their state server-side between HTTP calls. The checkpointer and the
per-session history live in the SQLite app store (app/services/app_store.py),
so paused approvals and report history survive a restart.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from app.connections import (
    MAX_CONNECTED,
    ConnectionFailed,
    ConnectionInfo,
    ConnectionLimitReached,
    ConnectionProblem,
    InvalidConnectionRequest,
    UnknownConnection,
    get_registry,
    use_connection,
)
from app.graph import build_graph
from app.services.app_store import DEFAULT_CONNECTION_ID, get_checkpointer, get_session_history
from app.services.approval_queue import list_pending, pending_state, session_lock, thread_exists
from app.services.audit_log import get_audit_logger
from app.services.data_explorer_service import PREVIEW_MAX_ROWS, UnknownTable, system_status, table_preview
from app.services.dashboard_service import get_overview
from app.services.schema_service import get_schema_service
from app.services.visualization_service import get_visualization_service
from app.state import new_state


# ---------------------------------------------------------------------------
# App + CORS
# ---------------------------------------------------------------------------
app = FastAPI(
    title="AutoInsight API",
    version="0.2.0",
    description="Multi-agent conversational AI data analyst for PostgreSQL databases.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",     # Vite dev server
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Shared state — graph singleton backed by the persistent app store
# ---------------------------------------------------------------------------
graph = build_graph(checkpointer=get_checkpointer())


# ---------------------------------------------------------------------------
# Request/response schemas
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    session_id: Optional[str] = Field(None, description="Session id. Omit to start fresh.")
    user_query: str = Field(..., description="Natural-language question or command.")


class ApprovalRequest(BaseModel):
    decision: str = Field(..., description="'approved' or 'rejected'")
    approved_by: Optional[str] = Field("user", description="User identifier for the audit log.")


class ChatResponse(BaseModel):
    session_id: str
    connection_id: str                     # the database this session works on
    status: str                            # "complete" | "needs_approval" | "error"
    intent: Optional[str] = None
    response: Optional[str] = None
    sql_query: Optional[str] = None
    query_result: Optional[dict] = None
    chart_config: Optional[dict] = None
    assessment: Optional[dict] = None      # populated when status == "needs_approval"
    ml_result: Optional[dict] = None       # technique, summary, metrics, chart_data — ML intents only
    error: Optional[str] = None


class AddConnectionRequest(BaseModel):
    name: str = Field(..., max_length=60, description="A name to show in the app.")
    uri: str = Field(..., max_length=2000, description="PostgreSQL URI used for reads.")
    write_uri: Optional[str] = Field(None, max_length=2000, description="Separate URI for approved writes.")
    allow_writes: bool = Field(False, description="Allow approved writes through `uri` when no write_uri is given.")


class PendingApproval(BaseModel):
    session_id: str
    connection_id: str
    proposed_at: Optional[str] = None
    user_query: str = ""
    summary: str = ""
    assessment: dict


class PendingApprovalsResponse(BaseModel):
    pending: list[PendingApproval]
    count: int


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------
_PROBLEM_STATUS: dict[type, int] = {
    UnknownConnection: 404,
    ConnectionLimitReached: 409,
    InvalidConnectionRequest: 400,
    ConnectionFailed: 503,
}


def _problem(e: ConnectionProblem) -> HTTPException:
    return HTTPException(status_code=_PROBLEM_STATUS.get(type(e), 400), detail=str(e))


def _connected(connection_id: str) -> ConnectionInfo:
    """The database a data route names. It must be connected."""
    try:
        info = get_registry().get(connection_id)
    except ConnectionProblem as e:
        raise _problem(e)
    if not info.connected:
        raise HTTPException(
            status_code=409,
            detail=f"The {info.name} database is not connected. Connect it to use it.",
        )
    return info


# ---------------------------------------------------------------------------
# Routes — health and connections
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "autoinsight"}


@app.get("/api/connections")
def api_connections() -> dict:
    """Every known database (built-in and custom) with its pending-approval count."""
    pending: dict[str, int] = {}
    for item in list_pending(graph):
        pending[item["connection_id"]] = pending.get(item["connection_id"], 0) + 1
    try:
        conns = get_registry().list()
    except ConnectionProblem as e:
        raise _problem(e)
    return {
        "connections": [{**c.public(), "pending_approvals": pending.get(c.id, 0)} for c in conns],
        "max_connected": MAX_CONNECTED,
    }


@app.post("/api/connections", status_code=201)
def api_add_connection(req: AddConnectionRequest) -> dict:
    """Add a database by URI. It is tested first; the URI is stored encrypted and never returned."""
    try:
        return get_registry().add_custom(req.name, req.uri, req.write_uri, req.allow_writes).public()
    except ConnectionProblem as e:
        # A failed test here is a problem with what was entered, not a server fault
        raise HTTPException(status_code=409 if isinstance(e, ConnectionLimitReached) else 400, detail=str(e))


@app.post("/api/connections/{connection_id}/connect")
def api_connect(connection_id: str) -> dict:
    try:
        return get_registry().connect(connection_id).public()
    except ConnectionProblem as e:
        raise _problem(e)


@app.post("/api/connections/{connection_id}/disconnect")
def api_disconnect(connection_id: str) -> dict:
    try:
        return get_registry().disconnect(connection_id).public()
    except ConnectionProblem as e:
        raise _problem(e)


@app.delete("/api/connections/{connection_id}", status_code=204)
def api_remove_connection(connection_id: str) -> None:
    try:
        get_registry().remove_custom(connection_id)
    except ConnectionProblem as e:
        raise _problem(e)


# ---------------------------------------------------------------------------
# Routes — per database
# ---------------------------------------------------------------------------
@app.get("/api/db/{connection_id}/schema")
def api_schema(connection_id: str) -> dict:
    """Return the introspected schema for the explorer."""
    _connected(connection_id)
    with use_connection(connection_id):
        try:
            schema = get_schema_service().get_schema()
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")
    return {
        "table_count": schema.table_count,
        "total_rows":  schema.total_rows,
        "enriched":    schema.enriched,
        "tables": [
            {
                "name":        t.name,
                "description": t.description,
                "row_count":   t.row_count,
                "columns": [
                    {
                        "name":          c.name,
                        "type":          c.type,
                        "nullable":      c.nullable,
                        "primary_key":   c.primary_key,
                        "description":   c.description,
                        "check_values":  c.check_values,
                    }
                    for c in t.columns
                ],
                "foreign_keys": [
                    {"column": fk.column, "to_table": fk.references_table,
                     "to_column": fk.references_column}
                    for fk in t.foreign_keys
                ],
            }
            for t in schema.tables.values()
        ],
    }


@app.get("/api/db/{connection_id}/schema/tables/{table}/preview")
def api_table_preview(
    connection_id: str,
    table: str,
    limit: int = Query(10, ge=1, le=PREVIEW_MAX_ROWS),
) -> dict:
    """First rows of one discovered table, on the read-only role. Contact fields withheld."""
    _connected(connection_id)
    with use_connection(connection_id):
        try:
            return table_preview(table, limit)
        except UnknownTable:
            raise HTTPException(status_code=404, detail="Unknown table.")
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")


@app.get("/api/db/{connection_id}/system/status")
def api_system_status(connection_id: str) -> dict:
    """Non-secret status: reachability, roles, models in use, approval settings."""
    info = _connected(connection_id)
    with use_connection(connection_id):
        status = system_status(app_name=app.title, app_version=app.version, checkpointer=graph.checkpointer)
    status["connection"] = info.public()
    return status


@app.get("/api/db/{connection_id}/dashboard/overview")
def api_dashboard_overview(
    connection_id: str,
    period: Optional[str] = Query(
        None,
        max_length=8,
        description="A calendar year with sales (e.g. '2024') or 'all'. Defaults to the latest year with sales.",
    ),
) -> dict:
    """Read-only, deterministic aggregates for the Overview dashboard."""
    info = _connected(connection_id)
    if "overview" not in info.features:
        raise HTTPException(
            status_code=501,
            detail=f"The Overview dashboard isn't set up for the {info.name} database yet. "
                   "You can explore its data in the AI Analyst and on the Data & Settings page.",
        )
    with use_connection(connection_id):
        try:
            return get_overview(period)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")


@app.post("/api/db/{connection_id}/chat", response_model=ChatResponse)
def api_chat(connection_id: str, req: ChatRequest) -> ChatResponse:
    """Send a user query to the agent pipeline, against one database."""
    _connected(connection_id)
    session_id = req.session_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": session_id}}

    if req.session_id:
        existing = graph.get_state(config).values or {}
        # A session belongs to the database it started on
        owner = existing.get("connection_id") or (DEFAULT_CONNECTION_ID if existing else None)
        if owner and owner != connection_id:
            raise HTTPException(
                status_code=409,
                detail="This conversation belongs to another database. Start a new conversation here.",
            )
        # A new turn would discard a paused write without deciding it
        if pending_state(graph, session_id) is not None:
            raise HTTPException(
                status_code=409,
                detail="A change in this conversation is awaiting approval. Approve or reject it first.",
            )

    state = new_state(user_query=req.user_query, session_id=session_id, connection_id=connection_id)

    with use_connection(connection_id):
        try:
            final = graph.invoke(state, config=config)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Graph error: {e}")

    return _build_response(session_id, final)


# ---------------------------------------------------------------------------
# Routes — across databases
# ---------------------------------------------------------------------------
@app.get("/api/audit")
def api_audit(
    limit: int = 20,
    connection_id: Optional[str] = Query(None, max_length=64, description="Only this database's entries."),
) -> dict:
    """Return the most recent write-path audit entries, newest first."""
    entries = get_audit_logger().tail(min(max(1, limit), 200), connection_id=connection_id)
    return {"entries": entries, "count": len(entries)}


@app.post("/api/approve/{session_id}", response_model=ChatResponse)
def api_approve(session_id: str, req: ApprovalRequest) -> ChatResponse:
    """
    Post an approval decision for a paused write. The write runs on the
    database its session belongs to (carried in the checkpointed state), not
    on whatever database the caller is looking at.
    """
    if req.decision not in ("approved", "rejected"):
        raise HTTPException(
            status_code=400,
            detail="decision must be 'approved' or 'rejected'",
        )

    config = {"configurable": {"thread_id": session_id}}

    # Only resume a thread that is actually paused for approval, and only
    # once. Without this, a repeated or late decision on a finished thread
    # would route back through sql_agent with approval_status set and run
    # the write again. The lock serialises concurrent decisions (e.g. the AI
    # Analyst and the Action Center) for the same session.
    with session_lock(session_id):
        paused = pending_state(graph, session_id)
        if paused is None:
            if not thread_exists(graph, session_id):
                raise HTTPException(status_code=404, detail="No conversation with this session id exists.")
            raise HTTPException(
                status_code=409,
                detail="No change is awaiting approval in this session. It may already have been decided.",
            )
        connection_id = paused["values"].get("connection_id") or DEFAULT_CONNECTION_ID

        # as_node="supervisor" so the resume routes through sql_agent (where
        # _handle_approval lives) instead of auto-advancing to respond
        try:
            graph.update_state(
                config,
                {"approval_status": req.decision, "approved_by": req.approved_by},
                as_node="supervisor",
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"update_state error: {e}")

        with use_connection(connection_id):
            try:
                final = graph.invoke(None, config=config)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Resume error: {e}")

    return _build_response(session_id, final)


@app.get("/api/approvals/pending", response_model=PendingApprovalsResponse)
def api_pending_approvals(
    connection_id: Optional[str] = Query(None, max_length=64, description="Only this database's approvals."),
) -> PendingApprovalsResponse:
    """
    Writes currently paused for a human decision, read directly from the
    LangGraph checkpointer (no separate store). The checkpointer is persistent,
    so paused writes are still listed — and can be decided — after a restart.
    Each item names the database it would change.
    """
    items = [
        PendingApproval(**i) for i in list_pending(graph)
        if connection_id is None or i["connection_id"] == connection_id
    ]
    return PendingApprovalsResponse(pending=items, count=len(items))


@app.post("/api/report/{session_id}")
def api_report(session_id: str) -> dict:
    """Build a PDF of the session so far, titled with its database."""
    history = get_session_history()
    entries = history.get(session_id)
    if not entries:
        raise HTTPException(status_code=404, detail="No history for this session")

    connection_id = history.connection_of(session_id) or DEFAULT_CONNECTION_ID
    try:
        db_name = get_registry().get(connection_id).name
    except ConnectionProblem:
        db_name = connection_id

    viz = get_visualization_service()
    filename = f"report-{session_id[:8]}.pdf"
    path = viz.build_pdf_report(
        entries, Path("reports") / filename, title=f"AutoInsight — Session Report ({db_name})",
    )
    return {
        "filename": path.name,
        "url":      f"/api/download-report/{path.name}",
        "size_kb":  path.stat().st_size // 1024,
        "entries":  len(entries),
    }


@app.get("/api/download-report/{filename}")
def api_download_report(filename: str):
    """Download a previously built PDF."""
    # Prevent path traversal
    if "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename")
    path = Path("reports") / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(
        str(path),
        media_type="application/pdf",
        filename=filename,
    )


# ---------------------------------------------------------------------------
# Shared response builder
# ---------------------------------------------------------------------------
def _build_response(session_id: str, state: dict) -> ChatResponse:
    """Turn a LangGraph final state into a ChatResponse + record history."""
    viz = get_visualization_service()
    chart_config = viz.generate_chart_config(state)
    connection_id = state.get("connection_id") or DEFAULT_CONNECTION_ID

    requires_approval = bool(state.get("requires_approval"))
    approval_status = state.get("approval_status")
    error = state.get("error")

    if requires_approval and approval_status == "pending":
        status = "needs_approval"
    elif error:
        status = "error"
    else:
        status = "complete"

    # Record every turn for PDF export (even approval-pending ones so the
    # history shows the proposed change)
    get_session_history().append(session_id, {
        "user_query": state.get("user_query", ""),
        "response":   state.get("response", ""),
        "sql_query":  state.get("sql_query", ""),
        "viz_config": chart_config,
        "row_count":  (state.get("query_result") or {}).get("row_count"),
    }, connection_id=connection_id)

    return ChatResponse(
        session_id=session_id,
        connection_id=connection_id,
        status=status,
        intent=state.get("intent"),
        response=state.get("response"),
        sql_query=state.get("sql_query"),
        query_result=state.get("query_result"),
        chart_config=chart_config,
        assessment=state.get("write_assessment") if requires_approval else None,
        ml_result=state.get("ml_result") or None,
        error=error,
    )
