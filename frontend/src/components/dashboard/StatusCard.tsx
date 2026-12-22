// StatusCard — records by a status column from the database's overview spec
// (inventory by status, orders by status, buys and sells…). Statuses allowed
// by a CHECK constraint are listed even at zero, so the list is complete and
// each record is counted exactly once. Colour is never the only signal: every
// status is also named, with its count and share.

import { formatValue, humanize } from "../../lib/format";
import type { OverviewResponse } from "../../types";

type Status = NonNullable<OverviewResponse["status"]>;

// Familiar meanings get familiar colours; anything else cycles a neutral palette
const KNOWN: Record<string, string> = {
  available: "#059669", completed: "#059669", delivered: "#059669", paid: "#059669", active: "#059669", buy: "#2563eb",
  reserved: "#d97706", pending: "#d97706", scheduled: "#d97706", placed: "#d97706", requested: "#d97706", shipped: "#2563eb",
  in_transit: "#2563eb", sell: "#7c3aed",
  cancelled: "#dc2626", no_show: "#dc2626", rejected: "#dc2626", returned: "#dc2626", written_off: "#dc2626",
  sold: "#94a3b8", refunded: "#94a3b8", inactive: "#94a3b8",
};
const PALETTE = ["#2563eb", "#059669", "#d97706", "#7c3aed", "#0891b2", "#db2777", "#64748b"];
const colorOf = (s: string, i: number) => KNOWN[s.toLowerCase()] ?? PALETTE[i % PALETTE.length];

interface Props {
  status: Status;
  periodLabel: string;
}

export function StatusCard({ status, periodLabel }: Props) {
  const { total, rows, title, caption, snapshot, highlight } = status;
  const highlighted = highlight ? rows.find((r) => r.status === highlight) : undefined;

  return (
    <section className="card h-full p-5" aria-labelledby="status-heading">
      <header>
        <h2 id="status-heading" className="text-base font-semibold text-ink">{title}</h2>
        <p className="text-xs text-ink-muted">
          {caption ?? (snapshot ? "Current records" : "Records in the period")}
          {snapshot ? " · not filtered by the reporting period" : ` · ${periodLabel}`}
        </p>
      </header>

      {total === 0 ? (
        <p className="mt-6 rounded-control border border-dashed border-line-strong px-4 py-10 text-center text-sm text-ink-muted">
          There are no records to show.
        </p>
      ) : (
        <>
          <div className="relative mx-auto mt-4 max-w-[18rem]">
            <svg viewBox="0 0 200 112" className="w-full" role="img"
                 aria-label={rows.map((s) => `${humanize(s.status)}: ${s.count}`).join(", ")}>
              <path d="M 16 104 A 84 84 0 0 1 184 104" fill="none" stroke="rgb(39 38 37 / 0.08)" strokeWidth="22" strokeLinecap="round" />
              {rows.map((s, i) => {
                const size = (s.count / total) * 100;
                const start = (rows.slice(0, i).reduce((sum, r) => sum + r.count, 0) / total) * 100;
                return s.count > 0 && (
                  <path key={s.status} d="M 16 104 A 84 84 0 0 1 184 104" fill="none" stroke={colorOf(s.status, i)} strokeWidth="22"
                        pathLength={100} strokeDasharray={`${Math.max(size - 0.8, 0.6)} 200`} strokeDashoffset={-start} />
                );
              })}
            </svg>
            <p className="absolute inset-x-0 bottom-0 text-center leading-tight">
              <span className="block font-display text-3xl font-medium tabular-nums text-ink">{formatValue(total, "count")}</span>
              <span className="text-xs text-ink-muted">records</span>
            </p>
          </div>

          <ul className="mt-4 divide-y divide-line/70">
            {rows.map((s, i) => (
              <li key={s.status} className="flex items-center justify-between gap-3 py-2 text-sm">
                <span className="flex min-w-0 items-center gap-2">
                  <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: colorOf(s.status, i) }} aria-hidden />
                  <span className="font-medium text-ink">{humanize(s.status)}</span>
                </span>
                <span className="shrink-0 tabular-nums text-ink">
                  {formatValue(s.count, "count")}
                  <span className="ml-1.5 text-xs text-ink-muted">{((s.count / total) * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}%</span>
                </span>
              </li>
            ))}
          </ul>

          {highlight && highlighted?.count === 0 && (
            <p className="mt-3 rounded-control bg-surface-sunken px-3 py-2 text-xs text-ink-secondary">
              No record currently has the status “{humanize(highlight).toLowerCase()}”.
            </p>
          )}
        </>
      )}
    </section>
  );
}
