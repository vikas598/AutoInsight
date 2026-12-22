// ApprovalCard — the Safety Pipeline's assessment of a proposed write, with
// approve / reject controls. Nothing is executed until the server confirms a
// decision; the card stays in place (and usable) if that request fails.

import { Check, ChevronDown, X } from "lucide-react";
import { DataTable } from "./DataTable";
import { GateTrack } from "./GateTrack";
import { Button } from "./ui/Button";
import type { ReactNode } from "react";
import { explainFactor, riskBand } from "../lib/actions";
import { plural } from "../lib/format";
import type { Assessment, Decision } from "../types";

interface Props {
  assessment: Assessment;
  /** The database the change would be made on. */
  databaseName: string;
  /** Admins approve; analysts can only withdraw (reject) their own proposals. */
  canApprove: boolean;
  onDecide: (decision: Decision) => void;
  /** The decision currently being submitted, if any. */
  submitting: Decision | null;
  /** Any request is in flight (disables both buttons). */
  disabled: boolean;
  error: string | null;
  /** Who asked, when and how: shown under the headline. */
  meta?: ReactNode;
}

const VERB: Record<string, string> = { INSERT: "added", UPDATE: "updated", DELETE: "deleted" };

const OPERATION_STYLE: Record<string, string> = {
  INSERT: "bg-success-soft text-success",
  UPDATE: "bg-warning-soft text-warning",
  DELETE: "bg-danger-soft text-danger",
};

export function ApprovalCard({ assessment, databaseName, canApprove, onDecide, submitting, disabled, error, meta }: Props) {
  const { operation, target_table, risk_score, risk_factors,
          preview_columns, preview_rows, affected_rows, sql } = assessment;

  // This card only appears for writes that require approval, so the badge is
  // never shown as "safe": high risk is red, everything else amber — and the
  // band is always spelled out in text, not conveyed by colour alone.
  const high = risk_score >= 70;
  const band = riskBand(risk_score);

  return (
    <section
      aria-labelledby="approval-heading"
      className="animate-scale-in overflow-clip rounded-card border border-line bg-surface shadow-card [animation-delay:150ms]"
    >
      <header className="space-y-4 border-b border-line px-4 py-4 sm:px-5">
        <GateTrack outcome="waiting" labels={canApprove ? undefined : ["Proposed", "Safety checks", "Waiting for an admin", "Applied to database"]} />
        <div>
          <h3 id="approval-heading" className="font-display text-2xl font-bold leading-tight tracking-tight text-ink">
            {plural(affected_rows, "row")} would be {VERB[operation] ?? "changed"}
          </h3>
          <p className="mt-1.5 text-sm text-ink-secondary">
            <span className={`mr-1.5 rounded px-1.5 py-0.5 font-mono text-xs font-semibold ${OPERATION_STYLE[operation] ?? "bg-surface-sunken text-ink-secondary"}`}>
              {operation}
            </span>
            on <code className="font-mono">{target_table}</code> in {databaseName}. Nothing has been executed.
          </p>
          {meta}
        </div>
      </header>

      <div className="space-y-4 px-4 py-4">
        <div>
          <div className="eyebrow mb-1.5">Statement</div>
          <pre className="max-h-48 overflow-auto rounded-control bg-navy-950 px-3.5 py-3 font-mono text-[0.75rem] leading-relaxed text-navy-100">
            <code className="whitespace-pre-wrap break-words">{sql}</code>
          </pre>
        </div>

        {Object.keys(risk_factors ?? {}).length > 0 && (
          <details className="group rounded-control border border-line">
            <summary className="focus-ring flex cursor-pointer list-none items-center gap-2 rounded-control px-3 py-2 text-sm font-medium text-ink-secondary hover:text-ink [&::-webkit-details-marker]:hidden">
              Why does this need approval?
              <ChevronDown className="ml-auto h-4 w-4 text-ink-muted transition-transform duration-200 group-open:rotate-180" aria-hidden />
            </summary>
            <div className="border-t border-line/70 px-3 pb-3 pt-2.5">
              <div className="mb-2 flex items-center justify-between gap-3">
                <span className="eyebrow">Risk score</span>
                <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold tabular-nums ${
                  high ? "border-danger/30 bg-danger-soft text-danger" : "border-warning/30 bg-surface text-warning"
                }`}>
                  {band.label} · {risk_score}/100
                </span>
              </div>
              <ul className="divide-y divide-line/70 rounded-control border border-line">
                {Object.entries(risk_factors).map(([k, v]) => {
                  const f = explainFactor(k, v, assessment);
                  return (
                    <li key={k} className="flex items-start justify-between gap-3 px-3 py-2">
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-ink">{f.label}</div>
                        {f.detail && <div className="text-xs text-ink-muted">{f.detail}</div>}
                      </div>
                      <div className="shrink-0 text-right text-sm font-semibold tabular-nums text-ink">
                        +{v}
                        {f.max !== undefined && <span className="ml-0.5 text-2xs font-normal text-ink-muted">/ {f.max}</span>}
                      </div>
                    </li>
                  );
                })}
              </ul>
              <p className="mt-1.5 text-2xs text-ink-muted">The risk score is the sum of these points (0–100).</p>
            </div>
          </details>
        )}

        {preview_columns?.length > 0 && (
          <div>
            <div className="eyebrow mb-1.5">Rows that would be affected</div>
            <div className="overflow-hidden rounded-control border border-line">
              <DataTable
                columns={preview_columns}
                rows={preview_rows ?? []}
                initialRows={5}
                maxHeightClass="max-h-64"
                emptyMessage="No existing rows to preview."
              />
            </div>
          </div>
        )}

        {error && (
          <div role="alert" className="rounded-control border border-danger/30 bg-danger-soft px-3 py-2.5 text-sm text-danger">
            {error}
          </div>
        )}
      </div>

      <footer className="sticky bottom-0 flex flex-wrap items-center justify-between gap-3 border-t-2 border-warning bg-surface px-4 py-3 sm:px-5">
        <p className="text-xs text-ink-muted">
          {canApprove
            ? "The database is unchanged until you approve."
            : "An admin needs to approve this change. It waits in the Action Center; the database is unchanged until then."}
        </p>
        <div className="flex gap-2">
          <Button icon={X} onClick={() => onDecide("rejected")} disabled={disabled} aria-busy={submitting === "rejected"}>
            {submitting === "rejected" ? (canApprove ? "Rejecting…" : "Withdrawing…") : canApprove ? "Reject" : "Withdraw request"}
          </Button>
          {canApprove && (
            <Button variant="primary" icon={Check} onClick={() => onDecide("approved")} disabled={disabled} aria-busy={submitting === "approved"}>
              {submitting === "approved" ? "Applying…" : "Approve & apply"}
            </Button>
          )}
        </div>
      </footer>
    </section>
  );
}
