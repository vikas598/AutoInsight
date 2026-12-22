# execution-accuracy evaluation of the SQL agent on the dealership database
#
# usage (from backend/, virtualenv active):
#   python eval/run_eval.py                 # 1 run over all gold questions
#   python eval/run_eval.py --runs 3        # repeat (LLM output varies) and report the mean
#   python eval/run_eval.py --ids Q06 Q17   # only these questions
#   python eval/run_eval.py --check-gold    # just verify every gold query runs
#
# A question is CORRECT when the agent's result set matches the gold query's result set
# (columns matched by value, extra columns allowed, numbers within a small tolerance,
# row order ignored unless the question is marked "ordered").

from __future__ import annotations

import argparse
import itertools
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.agents import sql_agent  # noqa: E402
from app.connections import use_connection  # noqa: E402
from app.services.schema_service import get_schema_service  # noqa: E402
from app.services.sql_executor import execute_read_query  # noqa: E402
from app.state import MAX_RETRIES, new_state  # noqa: E402

GOLD_FILE = Path(__file__).with_name("dealership_gold.json")
RESULTS_DIR = Path(__file__).with_name("results")


# ---------------------------------------------------------------------------
# result comparison
# ---------------------------------------------------------------------------
def _cell_eq(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= max(0.01, 0.005 * abs(b))   # tolerate rounding / percent vs fraction is NOT tolerated
    return str(a).strip().lower() == str(b).strip().lower()


def _row_eq(r1, r2) -> bool:
    return all(_cell_eq(a, b) for a, b in zip(r1, r2))


def _rows_match(gold_rows, agent_rows, ordered: bool) -> bool:
    if len(gold_rows) != len(agent_rows):
        return False
    if ordered:
        return all(_row_eq(g, a) for g, a in zip(gold_rows, agent_rows))
    unused = list(agent_rows)
    for g in gold_rows:
        hit = next((i for i, a in enumerate(unused) if _row_eq(g, a)), None)
        if hit is None:
            return False
        unused.pop(hit)
    return True


def results_match(gold: dict, agent: dict, ordered: bool) -> bool:
    gcols, acols = len(gold["columns"]), len(agent["columns"])
    if acols < gcols or gold["row_count"] != agent["row_count"]:
        return False
    if acols > 8:   # guard the permutation search; a 9+ column answer is not a match anyway
        return False
    # try every way of picking gold-column-count agent columns in some order
    for perm in itertools.permutations(range(acols), gcols):
        projected = [[row[i] for i in perm] for row in agent["rows"]]
        if _rows_match(gold["rows"], projected, ordered):
            return True
    return False


# ---------------------------------------------------------------------------
# running the agent (mirrors the graph: retry on error up to MAX_RETRIES)
# ---------------------------------------------------------------------------
def ask_agent(question: str, delay: float) -> dict:
    sql_agent._narrate_read_result = lambda *_a, **_k: ""     # narration is not part of SQL accuracy
    state = new_state(user_query=question, session_id="eval")
    state["intent"] = "sql_read"
    attempts: list[dict] = []
    t0 = time.perf_counter()
    rate_limit_waits = 0

    while True:
        t1 = time.perf_counter()
        out = sql_agent.sql_agent_node(state)
        ms = (time.perf_counter() - t1) * 1000
        err = out.get("error")
        # Groq free tier: back off and repeat the same attempt instead of counting it
        if err and classify(err) == "rate_limited" and rate_limit_waits < 4:
            rate_limit_waits += 1
            time.sleep(20)
            continue
        attempts.append({"sql": out.get("sql_query", ""), "error": err, "ms": round(ms),
                         "result": out.get("query_result") if not err else None})
        state.update(out)
        if not err or state.get("retry_count", 0) >= MAX_RETRIES:
            break
        time.sleep(delay)

    return {"attempts": attempts, "total_ms": round((time.perf_counter() - t0) * 1000)}


def classify(err: str | None) -> str:
    e = (err or "").lower()
    if "usage limit" in e or ("rate" in e and "limit" in e):
        return "rate_limited"
    if "validation failed" in e:
        return "validation_error"
    if "execution error" in e:
        return "execution_error"
    if "generation failed" in e or "empty sql" in e:
        return "generation_error"
    return "other_error" if err else "wrong_result"


def evaluate_question(item: dict, gold_results: list[dict], delay: float) -> dict:
    run = ask_agent(item["question"], delay)
    attempts = run["attempts"]
    first, last = attempts[0], attempts[-1]
    ordered = item["ordered"]

    def ok(a: dict) -> bool:
        return bool(a["result"]) and not a["error"] and any(results_match(g, a["result"], ordered) for g in gold_results)

    first_ok, final_ok = ok(first), ok(last)
    if final_ok:
        failure = None
    else:
        failure = classify(last["error"])
    return {
        "id": item["id"], "category": item["category"], "question": item["question"],
        "first_attempt_correct": first_ok, "correct": final_ok,
        "attempts": len(attempts), "recovered_by_retry": final_ok and not first_ok,
        "failure": failure, "agent_sql": last["sql"], "gold_sql": item["gold_sql"],
        "error": last["error"], "latency_ms": run["total_ms"],
    }


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------
def pct(n: int, d: int) -> str:
    return f"{100 * n / d:5.1f}%" if d else "  n/a"


def summarize(run_results: list[list[dict]]) -> str:
    all_flat = [r for run in run_results for r in run]
    skipped = [r for r in all_flat if r["failure"] == "rate_limited"]
    run_results = [[r for r in run if r["failure"] != "rate_limited"] for run in run_results]
    flat = [r for run in run_results for r in run]
    n = len(flat)
    lines = [f"\n{'=' * 64}", f"SQL AGENT EVAL — dealership  ({len(run_results)} run(s), {n} question-runs)", "=" * 64,
             f"Execution accuracy (after retries): {pct(sum(r['correct'] for r in flat), n)}"
             f"   ({sum(r['correct'] for r in flat)}/{n})",
             f"First-attempt accuracy            : {pct(sum(r['first_attempt_correct'] for r in flat), n)}",
             f"Recovered by self-correction      : {sum(r['recovered_by_retry'] for r in flat)} question-run(s)"]
    if len(run_results) > 1:
        per_run = [100 * sum(r["correct"] for r in run) / len(run) for run in run_results if run]
        lines.append(f"Per-run accuracy                  : {', '.join(f'{x:.0f}%' for x in per_run)}"
                     f"  (mean {statistics.mean(per_run):.1f}%, sd {statistics.pstdev(per_run):.1f})")
    if skipped:
        lines.append(f"EXCLUDED (LLM provider rate/usage limit, not an agent error): {len(skipped)} question-run(s)")
    lines.append("\nBy category:")
    for cat in dict.fromkeys(r["category"] for r in flat):
        rows = [r for r in flat if r["category"] == cat]
        lines.append(f"  {cat:<10} {pct(sum(r['correct'] for r in rows), len(rows))}  ({sum(r['correct'] for r in rows)}/{len(rows)})")
    lat = sorted(r["latency_ms"] for r in flat)
    p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))]
    lines.append(f"\nLatency (SQL generation + execution, no narration): "
                 f"p50 {statistics.median(lat) / 1000:.1f}s, p95 {p95 / 1000:.1f}s")
    fails = {}
    for r in flat:
        if r["failure"]:
            fails[r["failure"]] = fails.get(r["failure"], 0) + 1
    if fails:
        lines.append("Failure types: " + ", ".join(f"{k}={v}" for k, v in sorted(fails.items())))
    bad = [r for r in flat if not r["correct"]]
    if bad:
        lines.append("\nIncorrect:")
        for r in bad:
            lines.append(f"  {r['id']} [{r['failure']}] {r['question']}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--delay", type=float, default=2.5, help="seconds between LLM calls (rate limits)")
    ap.add_argument("--check-gold", action="store_true")
    args = ap.parse_args()

    spec = json.loads(GOLD_FILE.read_text(encoding="utf-8"))
    items = [q for q in spec["questions"] if not args.ids or q["id"] in args.ids]

    with use_connection(spec["database"]):
        gold = {}
        for it in items:
            gold[it["id"]] = [execute_read_query(sql) for sql in [it["gold_sql"], *it.get("alt_gold_sql", [])]]
        print(f"Gold queries OK: {len(gold)} / {len(items)}")
        if args.check_gold:
            return

        get_schema_service().introspect()          # warm the schema cache
        run_results: list[list[dict]] = []
        for run_no in range(1, args.runs + 1):
            print(f"\n--- run {run_no}/{args.runs} ---")
            results = []
            for it in items:
                r = evaluate_question(it, gold[it["id"]], args.delay)
                results.append(r)
                mark = "PASS" if r["correct"] else f"FAIL ({r['failure']})"
                print(f"  {it['id']} {mark:<28} {r['latency_ms'] / 1000:5.1f}s  attempts={r['attempts']}  {it['question'][:60]}")
                time.sleep(args.delay)
            run_results.append(results)

    print(summarize(run_results))
    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"eval_{datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({"database": spec["database"], "runs": run_results}, indent=2), encoding="utf-8")
    print(f"\nDetailed results: {out}")


if __name__ == "__main__":
    main()
