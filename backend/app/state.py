# langgraph state object

from __future__ import annotations

from typing import Any, Literal, TypedDict

from langchain_core.messages import BaseMessage

from app.services.app_store import DEFAULT_CONNECTION_ID


Intent = Literal[
    "sql_read",
    "sql_write",
    "ml_forecast",
    "ml_cluster",
    "ml_anomaly",
    "clarification",
    "unsupported",
]

ApprovalStatus = Literal["not_required", "pending", "approved", "rejected"]


class SchemaContext(TypedDict, total=False):
    tables: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    enum_values: dict[str, list[str]]
    row_counts: dict[str, int]


class QueryResult(TypedDict, total=False):
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool
    executed_sql: str


class MLResult(TypedDict, total=False):
    technique: Literal["forecast", "cluster", "anomaly"]
    summary: dict[str, Any]
    chart_data: list[dict[str, Any]]
    metrics: dict[str, float]


class VizConfig(TypedDict, total=False):
    chart_type: Literal["line", "bar", "pie", "scatter", "area", "table"]
    data: list[dict[str, Any]]
    x_key: str
    y_keys: list[str]
    title: str


# serialized SafetyPipeline.Assessment
class WriteAssessment(TypedDict, total=False):
    sql: str
    operation: str
    target_table: str
    risk_score: int
    risk_factors: dict[str, int]
    requires_approval: bool
    preview_columns: list[str]
    preview_rows: list[list[Any]]
    affected_rows: int
    decision: str
    error: str | None


# the single state object flowing through the LangGraph
class AutoInsightState(TypedDict, total=False):

    messages: list[BaseMessage]
    conversation_context: str
    user_query: str
    session_id: str
    connection_id: str
    user_id: int | None
    requested_by: str | None

    intent: Intent | None
    plan: list[str]
    current_step: int

    schema_context: SchemaContext

    sql_query: str
    query_result: QueryResult
    risk_score: int
    preview_result: QueryResult
    write_assessment: WriteAssessment

    ml_result: MLResult

    viz_config: VizConfig

    error: str | None
    retry_count: int
    requires_approval: bool
    approval_status: ApprovalStatus
    approved_by: str | None

    response: str


# build a fresh state for a new user turn
def new_state(
    user_query: str, session_id: str, connection_id: str = DEFAULT_CONNECTION_ID,
    user_id: int | None = None, requested_by: str | None = None,
    conversation_context: str = "",
) -> AutoInsightState:
    return AutoInsightState(
        messages=[],
        conversation_context=conversation_context,
        user_query=user_query,
        session_id=session_id,
        connection_id=connection_id,
        user_id=user_id,
        requested_by=requested_by,
        intent=None,
        plan=[],
        current_step=0,
        schema_context=SchemaContext(),
        sql_query="",
        query_result=QueryResult(),
        risk_score=0,
        preview_result=QueryResult(),
        write_assessment=WriteAssessment(),
        ml_result=MLResult(),
        viz_config=VizConfig(),
        error=None,
        retry_count=0,
        requires_approval=False,
        approval_status="not_required",
        approved_by=None,
        response="",
    )


MAX_RETRIES = 2
RISK_SCORE_THRESHOLD = 50
