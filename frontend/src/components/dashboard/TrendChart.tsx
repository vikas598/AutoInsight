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
import { HatchPattern, TOOLTIP_CLASS, useSvgId } from "../charts/theme";

type Trend = NonNullable<OverviewResponse["trend"]>;

const AXIS = { fontSize: 13, fill: "rgb(255 255 255 / 0.9)" };
const GRID = "rgb(255 255 255 / 0.16)";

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
  const hatch = useSvgId("trend-hatch");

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
      <div className={TOOLTIP_CLASS}>
        <div className="mb-1 font-semibold">{monthLabel(m.month)}</div>
        {trend.series.map((s) => (
          <div key={s.id} className="flex justify-between gap-6">
            <span className="text-paper/75">{s.label}</span>
            <span className="font-semibold tabular-nums">{formatMeasure(m[s.id], s.unit)}</span>
          </div>
        ))}
      </div>
    );
  };

  const xTick = (v: string) => (multiYear ? monthLabel(v).replace(" 20", " ’") : monthLabel(v, true));
  const yTick = (v: number) => formatCompact(v, kindOfUnit(series.unit));

  return (
    <section className="flex h-full flex-col rounded-card bg-primary-hover p-5 text-white sm:p-6" aria-labelledby="trend-heading">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="trend-heading" className="text-base font-semibold">{trend.title}</h2>
          <p className="text-xs text-white/85">Monthly totals · {periodLabel}</p>
        </div>
        {trend.series.length > 1 && (
          <div role="group" aria-label="Trend measure" className="inline-flex gap-1 rounded-full bg-white/10 p-1">
            {trend.series.map((s) => (
              <button
                key={s.id}
                type="button"
                aria-pressed={series.id === s.id}
                onClick={() => setActive(s.id)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white ${
                  series.id === s.id ? "bg-white text-graphite" : "text-white hover:bg-white/15"
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        )}
      </header>

      {empty ? (
        <p className="mt-6 rounded-2xl border border-dashed border-white/40 px-4 py-10 text-center text-sm">
          No {noun} were recorded in this period.
        </p>
      ) : (
        <>
          <dl className="mt-4 flex flex-wrap items-end gap-x-6 gap-y-2">
            <div>
              <dt className="text-xs text-white/85">Monthly average</dt>
              <dd className="font-display text-4xl font-medium leading-none tracking-tight tabular-nums">{fmt(summary!.average)}</dd>
            </div>
            <div className="rounded-full bg-white px-3 py-1.5 text-xs text-graphite">
              <dt className="inline">Highest </dt>
              <dd className="inline font-semibold tabular-nums">
                {monthLabel(summary!.peak.month)} · {fmt(summary!.peak[series.id])}
              </dd>
            </div>
          </dl>

          <div className="mt-4 min-h-[18rem] flex-1">
            <ResponsiveContainer width="100%" height="100%">
              {area ? (
                <AreaChart data={months} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <defs><HatchPattern id={hatch} color="#ffffff" opacity={0.28} wash={0.07} /></defs>
                  <CartesianGrid vertical={false} stroke={GRID} />
                  <XAxis dataKey="month" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} tickFormatter={xTick} minTickGap={16} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={64} tickFormatter={yTick} />
                  <Tooltip content={tooltip} cursor={{ stroke: "#ffffff", strokeOpacity: 0.5 }} />
                  <Area type="monotone" dataKey={series.id} stroke="#ffffff" strokeWidth={2.5} fill={`url(#${hatch})`} fillOpacity={1}
                        dot={months.length <= 12 ? { r: 3, fill: "#ffffff" } : false} activeDot={{ r: 6, strokeWidth: 3, stroke: "rgb(255 255 255 / 0.4)" }} />
                </AreaChart>
              ) : (
                <BarChart data={months} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <defs><HatchPattern id={hatch} color="#ffffff" opacity={0.16} wash={0.05} /></defs>
                  <CartesianGrid vertical={false} stroke={GRID} />
                  <XAxis dataKey="month" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} tickFormatter={xTick} minTickGap={16} />
                  <YAxis tick={AXIS} tickLine={false} axisLine={false} width={64} allowDecimals={false} tickFormatter={yTick} />
                  <Tooltip content={tooltip} cursor={false} />
                  <Bar dataKey={series.id} fill="#ffffff" radius={8} maxBarSize={34} background={{ fill: `url(#${hatch})`, radius: 8 } as never} />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        </>
      )}
    </section>
  );
}
