# fastapi application

from __future__ import annotations

import secrets
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from app.auth import (
    COOKIE_SECURE, SESSION_COOKIE, SESSION_DAYS, AuthError, User, as_user, current_user, get_auth_store,
)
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
from app.agents.ml_agent import run_analysis
from app.demo_reset import ResetError, reset_demo
from app.graph import build_graph
from app.insights import catalog as insights_catalog
from app.insights import get_spec
from app.overview import build_overview
from app.llm import LLMRateLimited
from app.profiles import get_profile
from app.services.app_store import DEFAULT_CONNECTION_ID, get_checkpointer, get_session_history
from app.services.approval_queue import list_pending, pending_state, session_lock, thread_exists
from app.services.audit_log import get_audit_logger
from app.services.data_explorer_service import PREVIEW_MAX_ROWS, UnknownTable, system_status, table_preview
from app.services.schema_service import get_schema_service
from app.services.visualization_service import get_visualization_service
from app.state import new_state


app = FastAPI(
    title="AutoInsight API",
    version="0.2.0",
    description="Multi-agent conversational AI data analyst for PostgreSQL databases.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_PUBLIC = {"/api/health", "/api/auth/signup", "/api/auth/login", "/api/auth/logout"}
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@app.middleware("http")
async def authenticate(request: Request, call_next):
    path = request.url.path
    if not path.startswith("/api/") or request.method == "OPTIONS":
        return await call_next(request)
    if request.method not in _SAFE_METHODS and request.headers.get("x-autoinsight") != "1":
        return JSONResponse({"detail": "Missing request header."}, status_code=403)
    user = get_auth_store().user_for_token(request.cookies.get(SESSION_COOKIE))
    if user is None and path not in _PUBLIC:
        return JSONResponse({"detail": "Log in to continue."}, status_code=401)
    with as_user(user):
        return await call_next(request)


def _me() -> User:
    user = current_user()
    if user is None:
        raise HTTPException(status_code=401, detail="Log in to continue.")
    return user


def _require_admin() -> User:
    user = _me()
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Only an admin can do this.")
    return user


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True,
        samesite="lax", secure=COOKIE_SECURE, path="/",
    )


graph = build_graph(checkpointer=get_checkpointer())


class ChatRequest(BaseModel):
    session_id: Optional[str] = Field(None, description="Session id. Omit to start fresh.")
    user_query: str = Field(..., description="Natural-language question or command.")


class ApprovalRequest(BaseModel):
    decision: str = Field(..., description="'approved' or 'rejected'")
    approved_by: Optional[str] = Field(None, description="Deprecated; the logged-in user is recorded.")


class SignUpRequest(BaseModel):
    name: str = Field(..., max_length=80)
    email: str = Field(..., max_length=320)
    password: str = Field(..., max_length=256)


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=320)
    password: str = Field(..., max_length=256)


class InsightRunRequest(BaseModel):
    kind: str = Field(..., description="'forecast', 'segments' or 'anomalies'")
    metric: Optional[str] = Field(None, max_length=41, description="Forecast metric id (default: the first).")
    horizon: int = Field(3, ge=1, le=12, description="Forecast horizon in months.")


class RoleRequest(BaseModel):
    role: str = Field(..., description="'admin' or 'analyst'")


class ChatResponse(BaseModel):
    session_id: str
    connection_id: str
    status: str
    intent: Optional[str] = None
    response: Optional[str] = None
    sql_query: Optional[str] = None
    query_result: Optional[dict] = None
    chart_config: Optional[dict] = None
    assessment: Optional[dict] = None
    ml_result: Optional[dict] = None
    error: Optional[str] = None


class AddConnectionRequest(BaseModel):
    name: str = Field(..., max_length=60, description="A name to show in the app.")
    uri: str = Field(..., max_length=2000, description="PostgreSQL URI used for reads.")
    write_uri: Optional[str] = Field(None, max_length=2000, description="Separate URI for approved writes.")
    allow_writes: bool = Field(False, description="Allow approved writes through `uri` when no write_uri is given.")


class PendingApproval(BaseModel):
    session_id: str
    connection_id: str
    connection_name: str = ""
    requested_by: Optional[str] = None
    proposed_at: Optional[str] = None
    user_query: str = ""
    summary: str = ""
    assessment: dict


class PendingApprovalsResponse(BaseModel):
    pending: list[PendingApproval]
    count: int


_PROBLEM_STATUS: dict[type, int] = {
    UnknownConnection: 404,
    ConnectionLimitReached: 409,
    InvalidConnectionRequest: 400,
    ConnectionFailed: 503,
}


def _problem(e: ConnectionProblem) -> HTTPException:
    return HTTPException(status_code=_PROBLEM_STATUS.get(type(e), 400), detail=str(e))


# the database a data route names
def _connected(connection_id: str) -> ConnectionInfo:
    try:
        info = get_registry().get(connection_id, _me().id)
    except ConnectionProblem as e:
        raise _problem(e)
    if not info.connected:
        raise HTTPException(
            status_code=409,
            detail=f"The {info.name} database is not connected. Connect it to use it.",
        )
    return info


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "autoinsight"}


def _auth_error(e: AuthError) -> HTTPException:
    return HTTPException(status_code=e.status, detail=str(e))


# create an account and log in
@app.post("/api/auth/signup", status_code=201)
def api_signup(req: SignUpRequest, response: Response) -> dict:
    store = get_auth_store()
    try:
        user = store.sign_up(req.name, req.email, req.password)
    except AuthError as e:
        raise _auth_error(e)
    try:
        get_registry().connect(DEFAULT_CONNECTION_ID, user.id)
    except ConnectionProblem:
        pass
    _set_session_cookie(response, store.create_session(user))
    return {"user": user.public()}


@app.post("/api/auth/login")
def api_login(req: LoginRequest, request: Request, response: Response) -> dict:
    store = get_auth_store()
    client = request.client.host if request.client else ""
    try:
        user = store.authenticate(req.email, req.password, client=client)
    except AuthError as e:
        raise _auth_error(e)
    _set_session_cookie(response, store.create_session(user))
    return {"user": user.public()}


@app.post("/api/auth/logout")
def api_logout(request: Request, response: Response) -> dict:
    get_auth_store().end_session(request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def api_me() -> dict:
    return {"user": _me().public()}


@app.get("/api/users")
def api_users() -> dict:
    _require_admin()
    return {"users": get_auth_store().list_users()}


@app.patch("/api/users/{user_id}")
def api_set_role(user_id: int, req: RoleRequest) -> dict:
    admin = _require_admin()
    try:
        return {"user": get_auth_store().set_role(user_id, req.role, admin).public()}
    except AuthError as e:
        raise _auth_error(e)


# every known database (built-in and custom) with its pending-approval count
@app.get("/api/connections")
def api_connections() -> dict:
    me = _me()
    pending: dict[str, int] = {}
    for item in _visible_pending(me):
        pending[item["connection_id"]] = pending.get(item["connection_id"], 0) + 1
    try:
        conns = get_registry().list(me.id)
    except ConnectionProblem as e:
        raise _problem(e)
    return {
        "connections": [{**c.public(), "pending_approvals": pending.get(c.id, 0)} for c in conns],
        "max_connected": MAX_CONNECTED,
    }


# add a database by URI. It is tested first; the URI is stored encrypted and never
@app.post("/api/connections", status_code=201)
def api_add_connection(req: AddConnectionRequest) -> dict:
    try:
        return get_registry().add_custom(req.name, req.uri, req.write_uri, req.allow_writes, user_id=_me().id).public()
    except ConnectionProblem as e:
        raise HTTPException(status_code=409 if isinstance(e, ConnectionLimitReached) else 400, detail=str(e))


@app.post("/api/connections/{connection_id}/connect")
def api_connect(connection_id: str) -> dict:
    try:
        return get_registry().connect(connection_id, _me().id).public()
    except ConnectionProblem as e:
        raise _problem(e)


@app.post("/api/connections/{connection_id}/disconnect")
def api_disconnect(connection_id: str) -> dict:
    try:
        return get_registry().disconnect(connection_id, _me().id).public()
    except ConnectionProblem as e:
        raise _problem(e)


# admins only: put a built-in demo database back to its seed data (audited)
@app.post("/api/connections/{connection_id}/reset")
def api_reset_demo(connection_id: str) -> dict:
    admin = _require_admin()
    _connected(connection_id)
    try:
        return reset_demo(connection_id, by=admin.email)
    except ResetError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/connections/{connection_id}", status_code=204)
def api_remove_connection(connection_id: str) -> None:
    try:
        get_registry().remove_custom(connection_id, _me().id)
    except ConnectionProblem as e:
        raise _problem(e)


# return the introspected schema for the explorer
@app.get("/api/db/{connection_id}/schema")
def api_schema(connection_id: str) -> dict:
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
                "kind":        t.kind,
                "description": t.description,
                "row_count":   t.row_count,
                "row_count_estimated": t.row_count_estimated,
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


# first rows of one discovered table, on the read-only role
@app.get("/api/db/{connection_id}/schema/tables/{table}/preview")
def api_table_preview(
    connection_id: str,
    table: str,
    limit: int = Query(10, ge=1, le=PREVIEW_MAX_ROWS),
) -> dict:
    _connected(connection_id)
    with use_connection(connection_id):
        try:
            return table_preview(table, limit)
        except UnknownTable:
            raise HTTPException(status_code=404, detail="Unknown table.")
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")


# non-secret status: reachability, roles, models in use, approval settings
@app.get("/api/db/{connection_id}/system/status")
def api_system_status(connection_id: str) -> dict:
    info = _connected(connection_id)
    with use_connection(connection_id):
        status = system_status(app_name=app.title, app_version=app.version, checkpointer=graph.checkpointer)
    status["connection"] = info.public()
    return status


# the database's profile: subject, currency, period covered, business terms and
@app.get("/api/db/{connection_id}/profile")
def api_profile(connection_id: str) -> dict:
    _connected(connection_id)
    with use_connection(connection_id):
        try:
            return get_profile().public()
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")


# the analyses this database supports, with their labels and units: curated for the
@app.get("/api/db/{connection_id}/insights")
def api_insights(connection_id: str) -> dict:
    _connected(connection_id)
    with use_connection(connection_id):
        try:
            spec, problems, source = get_spec()
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")
        except LLMRateLimited as e:
            raise HTTPException(status_code=429, detail=str(e))
    return {**insights_catalog(spec), "source": source, "problems": problems}


# run one analysis directly (no chat session, no intent classification): the result
@app.post("/api/db/{connection_id}/insights/run", response_model=ChatResponse)
def api_run_insight(connection_id: str, req: InsightRunRequest) -> ChatResponse:
    if req.kind not in ("forecast", "segments", "anomalies"):
        raise HTTPException(status_code=400, detail="kind must be 'forecast', 'segments' or 'anomalies'")
    _connected(connection_id)
    intent = {"forecast": "ml_forecast", "segments": "ml_cluster", "anomalies": "ml_anomaly"}[req.kind]
    with use_connection(connection_id):
        try:
            out = run_analysis(req.kind, metric=req.metric, horizon=req.horizon)
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")
    out.pop("final", None)
    state = {"intent": intent, "connection_id": connection_id, **out}
    return ChatResponse(
        session_id="",
        connection_id=connection_id,
        status="error" if out.get("error") else "complete",
        intent=intent,
        response=out.get("response"),
        chart_config=get_visualization_service().generate_chart_config(state) if out.get("ml_result") else None,
        ml_result=out.get("ml_result"),
        error=out.get("error"),
    )


# read-only, deterministic figures for the Overview dashboard, as described by the
@app.get("/api/db/{connection_id}/dashboard/overview")
def api_dashboard_overview(
    connection_id: str,
    period: Optional[str] = Query(
        None,
        max_length=8,
        description="A calendar year with records (e.g. '2024') or 'all'. Defaults to the latest year with records.",
    ),
) -> dict:
    _connected(connection_id)
    with use_connection(connection_id):
        try:
            return build_overview(period)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except LLMRateLimited as e:
            raise HTTPException(status_code=429, detail=str(e))
        except SQLAlchemyError:
            raise HTTPException(status_code=503, detail="The database is unavailable.")


# send a user query to the agent pipeline, against one database
@app.post("/api/db/{connection_id}/chat", response_model=ChatResponse)
def api_chat(connection_id: str, req: ChatRequest) -> ChatResponse:
    _connected(connection_id)
    me = _me()
    session_id = req.session_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": session_id}}

    if req.session_id:
        existing = graph.get_state(config).values or {}
        if existing and not _owns(me, existing):
            raise HTTPException(status_code=404, detail="No conversation with this session id exists.")
        owner = existing.get("connection_id") or (DEFAULT_CONNECTION_ID if existing else None)
        if owner and owner != connection_id:
            raise HTTPException(
                status_code=409,
                detail="This conversation belongs to another database. Start a new conversation here.",
            )
        if pending_state(graph, session_id) is not None:
            raise HTTPException(
                status_code=409,
                detail="A change in this conversation is awaiting approval. Approve or reject it first.",
            )

    state = new_state(
        user_query=req.user_query, session_id=session_id, connection_id=connection_id,
        user_id=me.id, requested_by=me.email,
        conversation_context=get_session_history().conversation_context(session_id),
    )

    with use_connection(connection_id):
        try:
            final = graph.invoke(state, config=config)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Graph error: {e}")

    return _build_response(session_id, final)


# recent write-path audit entries, newest first
@app.get("/api/audit")
def api_audit(
    limit: int = 20,
    connection_id: Optional[str] = Query(None, max_length=64, description="Only this database's entries."),
) -> dict:
    me = _me()
    entries = get_audit_logger().tail(
        min(max(1, limit), 200), connection_id=connection_id,
        requested_by=None if me.is_admin else me.email,
    )
    return {"entries": entries, "count": len(entries)}


# post an approval decision for a paused write
@app.post("/api/approve/{session_id}", response_model=ChatResponse)
def api_approve(session_id: str, req: ApprovalRequest) -> ChatResponse:
    if req.decision not in ("approved", "rejected"):
        raise HTTPException(
            status_code=400,
            detail="decision must be 'approved' or 'rejected'",
        )
    me = _me()
    config = {"configurable": {"thread_id": session_id}}

    with session_lock(session_id):
        paused = pending_state(graph, session_id)
        if paused is not None and not me.is_admin:
            if not _owns(me, paused["values"]):
                raise HTTPException(status_code=404, detail="No conversation with this session id exists.")
            if req.decision == "approved":
                raise HTTPException(status_code=403, detail="Only an admin can approve data changes.")
        if paused is None:
            if not thread_exists(graph, session_id) or not (me.is_admin or _owns(me, graph.get_state(config).values or {})):
                raise HTTPException(status_code=404, detail="No conversation with this session id exists.")
            raise HTTPException(
                status_code=409,
                detail="No change is awaiting approval in this session. It may already have been decided.",
            )
        connection_id = paused["values"].get("connection_id") or DEFAULT_CONNECTION_ID

        try:
            graph.update_state(
                config,
                {"approval_status": req.decision, "approved_by": me.email},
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


# writes currently paused for a human decision, read directly from the LangGraph
@app.get("/api/approvals/pending", response_model=PendingApprovalsResponse)
def api_pending_approvals(
    connection_id: Optional[str] = Query(None, max_length=64, description="Only this database's approvals."),
) -> PendingApprovalsResponse:
    items = [
        PendingApproval(**i) for i in _visible_pending(_me())
        if connection_id is None or i["connection_id"] == connection_id
    ]
    return PendingApprovalsResponse(pending=items, count=len(items))


# build a PDF of the session so far, titled with its database
@app.post("/api/report/{session_id}")
def api_report(session_id: str) -> dict:
    me = _me()
    history = get_session_history()
    entries = history.get(session_id)
    values = graph.get_state({"configurable": {"thread_id": session_id}}).values or {}
    if not entries or not (_owns(me, values) or (me.is_admin and not values.get("user_id"))):
        raise HTTPException(status_code=404, detail="No history for this session")

    connection_id = history.connection_of(session_id) or DEFAULT_CONNECTION_ID
    try:
        db_name = get_registry().get(connection_id).name
    except ConnectionProblem:
        db_name = connection_id

    viz = get_visualization_service()
    filename = f"report-{session_id[:8]}-{secrets.token_hex(6)}.pdf"
    path = viz.build_pdf_report(
        entries, Path("reports") / filename, title=f"AutoInsight — Session Report ({db_name})",
    )
    return {
        "filename": path.name,
        "url":      f"/api/download-report/{path.name}",
        "size_kb":  path.stat().st_size // 1024,
        "entries":  len(entries),
    }


# download a previously built PDF
@app.get("/api/download-report/{filename}")
def api_download_report(filename: str):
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


# whether a chat session (its graph state) belongs to `user`
def _owns(user: User, values: dict) -> bool:
    return values.get("user_id") == user.id


# admins see every proposal; analysts their own
def _visible_pending(user: User) -> list[dict]:
    registry = get_registry()
    out = []
    for item in list_pending(graph):
        if not user.is_admin and item.get("user_id") != user.id:
            continue
        try:
            item["connection_name"] = registry.get(item["connection_id"]).name
        except ConnectionProblem:
            item["connection_name"] = item["connection_id"]
        out.append(item)
    return out


# turn a LangGraph final state into a ChatResponse + record history
def _build_response(session_id: str, state: dict) -> ChatResponse:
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
