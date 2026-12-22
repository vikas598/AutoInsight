// BreakdownCard — a "top N" table from the database's overview spec (top
// models, revenue by category, appointments by department…), ranked by its
// first measure, with a bar showing each row's share of the leader.

import { formatMeasure, humanize, isNumeric } from "../../lib/format";
import type { OverviewResponse } from "../../types";

type Breakdown = OverviewResponse["breakdowns"][number];

interface Props {
  breakdown: Breakdown;
  periodLabel: string;
  noun: string;
}

/** Category codes like "home_kitchen" read better humanised; names stay as they are. */
const labelText = (v: unknown) => {
  const s = String(v ?? "—");
  return /^[a-z0-9_]+$/.test(s) ? humanize(s) : s;
};

export function BreakdownCard({ breakdown, periodLabel, noun }: Props) {
  const [lead, ...rest] = breakdown.measures;
  const max = Math.max(1e-9, ...breakdown.rows.map((r) => Number(r[lead.id]) || 0));

  return (
    <section className="card h-full p-5" aria-labelledby={`bd-${breakdown.id}`}>
      <header>
        <h2 id={`bd-${breakdown.id}`} className="text-base font-semibold text-ink">{breakdown.title}</h2>
        <p className="text-xs text-ink-muted">Ranked by {lead.label.toLowerCase()} · {periodLabel}</p>
      </header>

      {breakdown.rows.length === 0 ? (
        <p className="mt-6 rounded-control border border-dashed border-line-strong px-4 py-10 text-center text-sm text-ink-muted">
          No {noun} were recorded in this period.
        </p>
      ) : (
        <>
        {/* A picture of the table below it: each row's share of the leader */}
        <div className="mt-4 flex gap-2" aria-hidden>
          {breakdown.rows.slice(0, 6).map((r, i) => {
            const share = ((Number(r[lead.id]) || 0) / max) * 100;
            return (
              <div key={`${r.label}-${i}`} className="min-w-0 flex-1" title={`${labelText(r.label)}: ${formatMeasure(r[lead.id], lead.unit)}`}>
                <div className="hatch relative h-36 overflow-hidden rounded-2xl bg-surface-sunken">
                  <div className={`absolute inset-x-0 bottom-0 origin-bottom animate-grow-y rounded-2xl ${i === 0 ? "bg-primary" : i === 1 ? "bg-graphite" : "bg-[#a9c1f7]"}`}
                       style={{ height: `${Math.max(share, 4)}%`, animationDelay: `${150 + i * 70}ms` }} />
                </div>
                <p className="mt-1.5 text-center text-xs tabular-nums text-ink-muted">
                  <span className="font-semibold text-ink">{i + 1}</span> · {Math.round(share)}%
                </p>
              </div>
            );
          })}
        </div>
        <table className="mt-4 w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-ink-muted">
              <th scope="col" className="w-8 pb-2 font-medium">#</th>
              <th scope="col" className="pb-2 font-medium">{breakdown.group_label}</th>
              <th scope="col" className="pb-2 text-right font-medium">{lead.label}</th>
              {rest.map((m) => (
                <th key={m.id} scope="col" className="hidden pb-2 text-right font-medium sm:table-cell">{m.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {breakdown.rows.map((r, i) => (
              <tr key={`${r.label}-${i}`} className="border-t border-line/70">
                <td className="py-2.5 align-top text-xs tabular-nums text-ink-muted">{i + 1}</td>
                <td className="py-2.5 pr-3">
                  <span className="font-medium text-ink">{labelText(r.label)}</span>
                </td>
                <td className="whitespace-nowrap py-2.5 pl-2 text-right align-top font-semibold tabular-nums text-ink">
                  {isNumeric(r[lead.id]) ? formatMeasure(r[lead.id], lead.unit) : "—"}
                </td>
                {rest.map((m) => (
                  <td key={m.id} className="hidden whitespace-nowrap py-2.5 pl-3 text-right align-top tabular-nums text-ink-secondary sm:table-cell">
                    {isNumeric(r[m.id]) ? formatMeasure(r[m.id], m.unit) : "—"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        </>
      )}
    </section>
  );
}
