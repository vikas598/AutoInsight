# langgraph routing functions

from __future__ import annotations

from typing import Literal

from langgraph.graph import END

from app.state import MAX_RETRIES, AutoInsightState


def route_from_supervisor(
    state: AutoInsightState,
) -> Literal["sql_agent", "ml_agent", "respond", "__end__"]:
    intent = state.get("intent")

    if intent in ("sql_read", "sql_write"):
        return "sql_agent"

    if intent in ("ml_forecast", "ml_cluster", "ml_anomaly"):
        return "ml_agent"

    if intent in ("clarification", "unsupported"):
        return "respond"

    return "respond"


def route_after_agent(
    state: AutoInsightState,
) -> Literal["supervisor", "respond", "wait_approval", "__end__"]:
    if state.get("requires_approval") and state.get("approval_status") == "pending":
        return "wait_approval"

    err = state.get("error")
    retries = state.get("retry_count", 0)

    if err and retries < MAX_RETRIES:
        return "supervisor"

    if err and retries >= MAX_RETRIES:
        return "respond"

    return "respond"


# resume path after the user clicks Approve or Reject
def route_after_approval(
    state: AutoInsightState,
) -> Literal["sql_agent", "respond"]:
    status = state.get("approval_status")
    if status in ("approved", "rejected"):
        return "sql_agent"
    return "respond"