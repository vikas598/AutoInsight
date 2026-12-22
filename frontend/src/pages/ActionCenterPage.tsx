// ActionCenterPage — review and decide AI-proposed data changes, and inspect
// the audit trail. Pending items come from the LangGraph checkpointer via
// GET /api/approvals/pending; decisions use POST /api/approve/{session_id};
// history is GET /api/audit.

import { CircleAlert, CircleCheck, CircleX, Info, RefreshCw, X } from "lucide-react";
import { AuditLog } from "../components/actions/AuditLog";
import { PendingApprovals } from "../components/actions/PendingApprovals";
import { PageContainer } from "../components/layout/PageContainer";
import { RichText } from "../components/RichText";
import { Button } from "../components/ui/Button";
import type { ActionCenterState, DecisionFeedback } from "../hooks/useActionCenter";
import type { Connection } from "../types";
import { outcomeOf, type OutcomeGroup } from "../lib/actions";
import { plural } from "../lib/format";

interface Props {
  state: ActionCenterState;
  /** Session ids of this tab's open AI Analyst conversations. */
  analystSessionIds: ReadonlySet<string>;
  /** Every known database, for names and the filter. */
  databases: Connection[];
  /** Admins approve and see everyone's activity; analysts see their own. */
  canApprove: boolean;
}

export function ActionCenterPage({ state, analystSessionIds, databases, canApprove }: Props) {
  const dbOf = (id: string) => databases.find((c) => c.id === id) ?? null;
  return (
    <PageContainer>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Summary state={state} />
          <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
            <label className="flex items-center gap-1.5 text-xs text-ink-muted">
              Database
              <select
                value={state.dbFilter ?? ""}
                onChange={(e) => state.setDbFilter(e.target.value || null)}
                className="focus-ring h-8 rounded-control border border-line-strong bg-surface px-2 text-xs text-ink"
              >
                <option value="">All databases</option>
                {databases.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </label>
            <Button size="sm" icon={RefreshCw} onClick={state.refresh} disabled={state.busy} aria-label="Refresh Action Center">
              {state.busy ? "Refreshing…" : "Refresh"}
            </Button>
          </div>
        </div>

        {state.feedback && <FeedbackBanner feedback={state.feedback} onDismiss={state.dismissFeedback} />}

        <PendingApprovals state={state} analystSessionIds={analystSessionIds} dbOf={dbOf} canApprove={canApprove} />

        <AuditLog state={state} dbOf={dbOf} />
      </div>
    </PageContainer>
  );
}

/** Counts derived only from what was loaded — and labelled with that scope. */
function Summary({ state }: { state: ActionCenterState }) {
  const { pending, audit } = state;
  if (pending.status !== "ready" && audit.status !== "ready") return null;

  const groups: Record<OutcomeGroup, number> = { executed: 0, rejected: 0, blocked: 0, failed: 0, other: 0 };
  if (audit.status === "ready") for (const e of audit.data) groups[outcomeOf(e).group] += 1;
  const n = audit.status === "ready" ? audit.data.length : 0;

  const counts = [
    ...(pending.status === "ready" ? [{ label: "awaiting approval", value: pending.data.length }] : []),
    ...(audit.status === "ready" && n > 0 ? [
      { label: "executed", value: groups.executed },
      { label: "rejected", value: groups.rejected },
      { label: "blocked or failed", value: groups.blocked + groups.failed },
    ] : []),
  ];
  if (!counts.length) return null;

  return (
    <p className="flex flex-wrap items-baseline gap-x-5 gap-y-1 text-sm text-ink-secondary">
      {counts.map((c) => (
        <span key={c.label}>
          <strong className="mr-1.5 font-display text-xl font-bold tabular-nums text-ink">{c.value}</strong>
          {c.label}
        </span>
      ))}
      {audit.status === "ready" && n > 0 && (
        <span className="text-xs text-ink-muted">past results: latest {plural(n, "audit entry", "audit entries")}</span>
      )}
    </p>
  );
}

/** The server's confirmed result of the last decision made here. */
function FeedbackBanner({ feedback, onDismiss }: { feedback: DecisionFeedback; onDismiss: () => void }) {
  let tone: string, Icon: typeof CircleCheck, title: string, body: string | null;

  if (feedback.kind === "done") {
    const r = feedback.response;
    const rows = r.query_result?.row_count;
    if (r.status === "error") {
      tone = "border-danger/25 bg-danger-soft"; Icon = CircleAlert;
      title = feedback.decision === "approved" ? "Approved, but execution failed" : "The decision could not be completed";
      body = r.response || r.error;
    } else if (feedback.decision === "rejected") {
      tone = "border-line bg-surface"; Icon = CircleX;
      title = `Rejected — ${feedback.operation} on ${feedback.table} was not executed`;
      body = r.response;
    } else {
      tone = "border-success/25 bg-success-soft"; Icon = CircleCheck;
      title = `Approved and executed — ${feedback.operation} on ${feedback.table}${typeof rows === "number" ? `, ${plural(rows, "row")} affected` : ""}`;
      body = r.response;
    }
  } else if (feedback.kind === "conflict") {
    tone = "border-warning/30 bg-warning-soft"; Icon = Info;
    title = "This change is no longer awaiting approval";
    body = `${feedback.message} Check the audit log below for what happened.`;
  } else {
    tone = "border-danger/25 bg-danger-soft"; Icon = CircleAlert;
    title = "The server did not confirm the decision";
    body = `${feedback.message} The queue and audit log below show the server’s current state — check them before trying again.`;
  }

  return (
    <div role={feedback.kind === "done" && feedback.response.status !== "error" ? "status" : "alert"}
         className={`flex animate-fade-down items-start gap-3 rounded-card border px-4 py-3 ${tone}`}>
      <Icon className="mt-0.5 h-5 w-5 shrink-0 text-ink-secondary" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-ink">{title}</p>
        {body && <RichText text={body} className="mt-0.5 !text-sm text-ink-secondary" />}
      </div>
      <button type="button" onClick={onDismiss} aria-label="Dismiss" className="focus-ring -m-1 rounded p-1 text-ink-muted hover:text-ink">
        <X className="h-4 w-4" aria-hidden />
      </button>
    </div>
  );
}
