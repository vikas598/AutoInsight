// TrendChart — the Overview's monthly trend: one or two series from the
// database's overview spec (e.g. revenue and orders), switchable. The server
// returns every month in the period (zero-filled for counts and sums), so
// gaps are real zero months, not missing data.

import { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipProps,
} from "recharts";
import { formatCompact, formatMeasure, isNumeric, kindOfUnit, monthLabel } from "../../lib/format";
import type { OverviewResponse } from "../../types";

type Trend = NonNullable<OverviewResponse["trend"]>;

const PRIMARY = "#2563eb";
const GRID = "#e9eef5";
const AXIS = { fontSize: 13, fill: "#64748b" };

interface Props {
  trend: Trend;
  periodLabel: string;
  /** Plural noun of the records, for the empty state ("orders"). */
  noun: string;
}

export function TrendChart({ trend, periodLabel, noun }: Props) {
  const [active, setActive] = useState(trend.series[0]?.id);
  const series = trend.series.find((s) => s.id === active) ?? trend.series[0];
  const months = trend.months;
  const multiYear = months.length > 12;

  const summary = useMemo(() => {
    if (!series) return null;
    const values = months.map((m) => m[series.id]).filter(isNumeric) as number[];
    if (!values.length) return null;
    const peak = months.reduce((a, b) => (Number(b[series.id] ?? -Infinity) > Number(a[series.id] ?? -Infinity) ? b : a));
    const total = values.reduce((s, v) => s + v, 0);
    return { peak, average: total / values.length, total };
  }, [months, series]);

  if (!series) return null;
  const empty = !summary || (summary.total === 0 && series.unit !== "ratio");
  const fmt = (v: unknown) => formatMeasure(v, series.unit);
  const area = series.unit === "money" || series.unit === "ratio" || series.unit === "number";

  const tooltip = ({ active: on, payload }: TooltipProps<number, string>) => {
    if (!on || !payload?.length) return null;
    const m = payload[0].payload as Trend["months"][number];
    return (
      <div className="rounded-control border border-line bg-surface px-3 py-2 text-xs shadow-raised">
        <div className="mb-1 font-semibold text-ink">{monthLabel(m.month)}</div>
        {trend.series.map((s) => (
          <div key={s.id} className="flex justify-between gap-6">
            <span className="text-ink-secondary">{s.label}</span>
            <span className="font-medium tabular-nums">{formatMeasure(m[s.id], s.unit)}</span>
          </div>
        ))}
      </div>
    );
  };

  const xTick = (v: string) => (multiYear ? monthLabel(v).replace(" 20", " ’") : monthLabel(v, true));
  const yTick = (v: number) => formatCompact(v, kindOfUnit(series.unit));

  return (
    <section className="card p-5" aria-labelledby="trend-heading">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="trend-heading" className="text-base font-semibold text-ink">{trend.title}</h2>
          <p className="text-xs text-ink-muted">Monthly totals · {periodLabel}</p>
        </div>
        {trend.series.length > 1 && (
          <div role="group" aria-label="Trend measure" className="inline-flex rounded-control border border-line bg-surface-sunken p-0.5">
            {trend.series.map((s) => (
              <button
                key={s.id}
                type="button"
                aria-pressed={series.id === s.id}
                onClick={() => setActive(s.id)}
                className={`focus-ring rounded-[6px] px-3 py-1 text-xs font-medium transition-colors ${
                  series.id === s.id ? "bg-surface text-ink shadow-card" : "text-ink-muted hover:text-ink"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        )}
      </header>

      {empty ? (
        <p className="mt-6 rounded-control border border-dashed border-line-strong px-4 py-10 text-center text-sm text-ink-muted">
          No {noun} were recorded in this period.
        </p>
      ) : (
        <>
          <dl className="mt-4 flex flex-wrap gap-x-8 gap-y-2 text-sm">
            <div>
              <dt className="text-xs text-ink-muted">Highest month</dt>
              <dd className="font-semibold text-ink tabular-nums">
                {monthLabel(summary!.peak.month)} · {fmt(summary!.peak[series.id])}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Monthly average</dt>
              <dd className="font-semibold text-ink tabular-nums">{fmt(summary!.average)}</dd>
            </div>
          </dl>

          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              {area ? (
                <AreaChart data={months} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke={GRID} />
                  <XAxis dataKey="month" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} tickFormatter={xTick} minTickGap={16} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={64} tickFormatter={yTick} />
                  <Tooltip content={tooltip} />
                  <Area type="monotone" dataKey={series.id} stroke={PRIMARY} strokeWidth={2} fill={PRIMARY} fillOpacity={0.08}
                        dot={months.length <= 12 ? { r: 2.5, fill: PRIMARY } : false} activeDot={{ r: 4 }} />
                </AreaChart>
              ) : (
                <BarChart data={months} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke={GRID} />
                  <XAxis dataKey="month" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} tickFormatter={xTick} minTickGap={16} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={64} allowDecimals={false} tickFormatter={yTick} />
                  <Tooltip content={tooltip} cursor={{ fill: "rgba(37, 99, 235, 0.06)" }} />
                  <Bar dataKey={series.id} fill={PRIMARY} radius={[3, 3, 0, 0]} maxBarSize={28} />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        </>
      )}
    </section>
  );
}
