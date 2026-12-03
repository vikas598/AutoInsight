# ml analytics agent

from __future__ import annotations

import re

from app.insights import SpecError, anomalies, forecast, get_spec, pick_metric, segments
from app.llm import LLMRateLimited, chat, is_llm_available
from app.profiles import get_profile
from app.state import MAX_RETRIES, AutoInsightState


BULLET_FORMAT = """Reply with ONLY {bullets} bullet points — no heading, no introduction, no closing line.
- Start every line with "- ".
- At most 15 words per bullet, in plain words {audience} uses; no statistics jargon.
- Put the one key number in each bullet in **bold**."""

FORECAST_PROMPT = """You are a business analyst for {subject}. A forecast of "{metric}" just completed. Summarise it.
{money_rule}

Recent conversation:
{conversation_context}

User asked: {user_query}

Last 6 recorded months of {metric}:
{historical_tail}

Forecast for the next {horizon} months (with 80% range):
{forecast}

One bullet each for: (1) the overall trend direction, (2) the biggest rise or dip in the forecast window,
(3) the predicted value for the first month ahead. Do NOT describe the model.

""" + BULLET_FORMAT

CLUSTER_PROMPT = """You are a business analyst for {subject}. {entity_plural} were just grouped into segments by their activity. Summarise it.
{money_rule}

Recent conversation:
{conversation_context}

User asked: {user_query}

{k} segments of {total} {entity_plural}. Sizes: {sizes}
Average values per segment ({features}):
{centroids}

Describe the most important segments in plain business terms, starting with the largest and the highest-value;
group similar segments rather than listing every one. Quote the actual average numbers.

""" + BULLET_FORMAT

ANOMALY_PROMPT = """You are a business analyst for {subject}. A check for unusual {entity_plural} just ran. Summarise it.
{money_rule}

Recent conversation:
{conversation_context}

User asked: {user_query}

Flagged {count} of {total} {entity_plural} (the check always flags about {rate:.0%}).
Measures compared: {features}
Most unusual (first 5):
{top}

First bullet: how many were flagged. Next: what makes the top ones unusual, in terms of the measures above.
Last: that they should be reviewed — unusual is not proof of an error.

""" + BULLET_FORMAT


_INTENT_KIND = {"ml_forecast": "forecast", "ml_cluster": "segments", "ml_anomaly": "anomalies"}


def ml_agent_node(state: AutoInsightState) -> dict:
    kind = _INTENT_KIND.get(state.get("intent") or "")
    if kind is None:
        return {
            "error": f"ml_agent called with unexpected intent: {state.get('intent')}",
            "retry_count": state.get("retry_count", 0) + 1,
        }
    query = state.get("user_query", "")
    out = run_analysis(
        kind,
        user_query=query,
        horizon=_parse_horizon(query),
        conversation_context=state.get("conversation_context", ""),
    )
    final = out.pop("final", False)
    if out.get("error"):
        out["retry_count"] = MAX_RETRIES if final else state.get("retry_count", 0) + 1
    return out


# run one analysis on the current database
def run_analysis(
    kind: str,
    *,
    user_query: str = "",
    metric: str | None = None,
    horizon: int = 3,
    conversation_context: str = "",
) -> dict:
    try:
        spec, _problems, _source = get_spec()
    except LLMRateLimited as e:
        return {"error": str(e), "response": str(e), "final": True}

    name = {"forecast": "Forecasts", "segments": "Segmentation", "anomalies": "Checks for unusual records"}[kind]
    if not spec.get(kind if kind != "forecast" else "forecast"):
        msg = (f"{name} aren't available for this database: AutoInsight couldn't find suitable data for it. "
               "You can still ask questions about its data.")
        return {"error": msg, "response": msg, "final": True}

    try:
        if kind == "forecast":
            m = pick_metric(spec, user_query, metric)
            result = forecast(spec, m, max(1, min(12, int(horizon))))
            return _forecast_payload(user_query, m, result, conversation_context)
        if kind == "segments":
            return _segments_payload(user_query, spec["segments"], segments(spec), conversation_context)
        return _anomalies_payload(user_query, spec["anomalies"], anomalies(spec), conversation_context)
    except SpecError as e:
        return {"error": str(e), "response": f"That analysis isn't available: {e}", "final": True}
    except ValueError as e:
        return {"error": str(e), "response": f"The analysis could not run: {e}", "final": True}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}", "response": f"The analysis failed: {e}"}


def _feature_meta(features: list[dict]) -> list[dict]:
    return [{"id": f["id"], "label": f["label"], "title": f.get("title"), "unit": f.get("unit", "number")} for f in features]


def _forecast_payload(user_query: str, m: dict, r: dict, conversation_context: str = "") -> dict:
    return {
        "ml_result": {
            "technique": "forecast",
            "summary": {
                "model": r["model"], "metric": m["id"], "metric_label": m["label"],
                "unit": m.get("unit", "number"), "horizon_months": r["horizon"],
                "rmse": r["rmse_in_sample"], "n_training": r["n_training"],
                "note": r.get("note"), "follow_ups": m.get("follow_ups") or [],
            },
            "chart_data": _forecast_chart(r),
            "metrics": {"rmse_in_sample": r["rmse_in_sample"]},
        },
        "response": _narrate("forecast", user_query, m, r, conversation_context),
        "error": None,
    }


def _segments_payload(user_query: str, s: dict, r: dict, conversation_context: str = "") -> dict:
    centroid = {c["cluster"]: c["features"] for c in r["cluster_centroids"]}
    chart = [{"cluster": c["cluster"], "size": c["size"], **centroid[c["cluster"]]} for c in r["cluster_sizes"]]
    return {
        "ml_result": {
            "technique": "cluster",
            "summary": {
                "k": r["optimal_k"], "silhouette_score": r["silhouette_score"],
                "n_customers": r["n_records"], "n_records": r["n_records"], "all_scores": r["all_scores"],
                "entity": s["entity"], "entity_plural": s["entity_plural"],
                "features": _feature_meta(s["features"]), "follow_ups": s.get("follow_ups") or [],
            },
            "chart_data": chart,
            "metrics": {"silhouette": r["silhouette_score"]},
        },
        "response": _narrate("segments", user_query, s, r, conversation_context),
        "error": None,
    }


def _anomalies_payload(user_query: str, a: dict, r: dict, conversation_context: str = "") -> dict:
    chart = [{"record_id": x["label"], **x["features"], "score": x["score"]} for x in r["anomalies"]]
    return {
        "ml_result": {
            "technique": "anomaly",
            "summary": {
                "contamination": r["contamination"], "anomalies_found": r["anomaly_count"],
                "total_records": r["total_records"], "entity": a["entity"], "entity_plural": a["entity_plural"],
                "features": _feature_meta(a["features"]), "compare": a.get("compare"),
                "follow_ups": a.get("follow_ups") or [],
            },
            "chart_data": chart,
            "metrics": {"anomaly_rate": r["anomaly_rate"]},
        },
        "response": _narrate("anomalies", user_query, a, r, conversation_context),
        "error": None,
    }


# one continuous series: 'actual' for history, 'forecast' + range for the future
def _forecast_chart(r: dict) -> list[dict]:
    rows = [{"month": h["month"], "actual": h["value"], "forecast": None, "lower": None, "upper": None}
            for h in r["historical"]]
    rows += [{"month": f["month"], "actual": None, "forecast": f["forecast"], "lower": f["lower"], "upper": f["upper"]}
             for f in r["forecast"]]
    return rows


def _fmt(v: float) -> str:
    return f"{v:,.2f}" if abs(v) < 10 else f"{v:,.0f}"


def _narrate(
    kind: str,
    user_query: str,
    part: dict,
    r: dict,
    conversation_context: str = "",
) -> str:
    fallback = _simple(kind, part, r)
    if not is_llm_available():
        return fallback
    p = get_profile()
    common = {
        "subject": p.subject,
        "audience": p.audience,
        "money_rule": p.money_rule(),
        "user_query": user_query,
        "conversation_context": conversation_context or "(none)",
    }
    try:
        if kind == "forecast":
            prompt = FORECAST_PROMPT.format(
                **common, bullets="3", metric=part["label"], horizon=r["horizon"],
                historical_tail="\n".join(f"  {h['month']}: {_fmt(h['value'])}" for h in r["historical"][-6:]),
                forecast="\n".join(f"  {f['month']}: {_fmt(f['forecast'])} ({_fmt(f['lower'])} to {_fmt(f['upper'])})"
                                   for f in r["forecast"]),
            )
        elif kind == "segments":
            labels = {f["id"]: f["label"] for f in part["features"]}
            prompt = CLUSTER_PROMPT.format(
                **common, bullets="3 or 4", entity_plural=part["entity_plural"], k=r["optimal_k"],
                total=r["n_records"], features=", ".join(labels.values()),
                sizes=", ".join(f"segment {c['cluster']}: {c['size']}" for c in r["cluster_sizes"]),
                centroids="\n".join(
                    f"  segment {c['cluster']}: " + ", ".join(f"{labels.get(k, k)}={_fmt(v)}" for k, v in c["features"].items())
                    for c in r["cluster_centroids"]),
            )
        else:
            labels = {f["id"]: f["label"] for f in part["features"]}
            prompt = ANOMALY_PROMPT.format(
                **common, bullets="3", entity_plural=part["entity_plural"], count=r["anomaly_count"],
                total=r["total_records"], rate=r["contamination"], features=", ".join(labels.values()),
                top="\n".join(
                    f"  {part['entity']} {x['label']}: " + ", ".join(f"{labels.get(k, k)}={_fmt(v)}" for k, v in x["features"].items())
                    for x in r["anomalies"][:5]),
            )
        reply = chat(messages=[{"role": "user", "content": prompt}], temperature=0.3, max_tokens=300)
        return reply.strip() or fallback
    except Exception:
        return fallback


# narratives without an LLM (or when it fails)
def _simple(kind: str, s: dict, r: dict) -> str:
    if kind == "forecast":
        lines = [f"- Forecast of **{s['label'].lower()}** for the next **{r['horizon']} months**."]
        if r["forecast"]:
            f0 = r["forecast"][0]
            lines.append(f"- Next month: **{_fmt(f0['forecast'])}** (likely {_fmt(f0['lower'])}–{_fmt(f0['upper'])}).")
        return "\n".join(lines)
    if kind == "segments":
        return (f"- **{r['n_records']:,}** {s['entity_plural']} grouped into **{r['optimal_k']}** segments.\n"
                f"- Groups are based on {', '.join(f['label'] for f in s['features'])}.")
    return (f"- **{r['anomaly_count']:,}** of {r['total_records']:,} {s['entity_plural']} look unusual "
            f"({r['anomaly_rate']:.1%}).\n- Review them; unusual is not proof of an error.")


# forecast horizon in months from the user's question (default 3, max 12)
def _parse_horizon(query: str) -> int:
    q = query.lower()
    m = re.search(r"(\d+)\s*month", q)
    if m:
        return max(1, min(12, int(m.group(1))))
    m = re.search(r"(\d+)\s*quarter", q)
    if m:
        return max(1, min(12, int(m.group(1)) * 3))
    if "quarter" in q:
        return 3
    if "year" in q:
        return 12
    return 3


# kept for older tests: 'revenue' if the question is about money, else 'count'
def _parse_forecast_metric(query: str) -> str:
    q = query.lower()
    return "revenue" if any(w in q for w in ("revenue", "rupees", "₹", "value", "turnover")) else "count"
