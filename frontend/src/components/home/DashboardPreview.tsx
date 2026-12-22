// DashboardPreview — a generic copy of the app's Overview page.

import { useState } from "react";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Reveal } from "../ui/Reveal";
import { MockWindow } from "./MockWindow";
import { KPIS, MONTHS, RANKING, SERIES } from "./sampleData";

const integer = new Intl.NumberFormat("en-US");
const compact = new Intl.NumberFormat("en-US", { notation: "compact" });

function Change({ change }: { change?: number }) {
  if (change === undefined) return <p className="mt-2 text-xs text-graphite/70">Current snapshot</p>;
  const up = change >= 0;
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  return (
    <p className="mt-2 flex flex-wrap items-center gap-x-1.5 text-xs text-graphite/70">
      <span className={`inline-flex items-center gap-0.5 font-semibold ${up ? "text-[#047857]" : "text-[#b91c1c]"}`}>
        <Icon className="h-3.5 w-3.5" aria-hidden />
        {up ? "+" : "−"}{Math.abs(change).toFixed(1)}%
      </span>
      vs last year
    </p>
  );
}

const tab = "focus-ring-paper min-h-[2.25rem] rounded-lg px-3 text-sm font-semibold transition-colors";

export function DashboardPreview() {
  const [seriesIndex, setSeriesIndex] = useState(0);
  const series = SERIES[seriesIndex];
  const data = series.values.map((value, i) => ({ month: MONTHS[i], value }));
  const largest = Math.max(...RANKING.map((r) => r.count));

  return (
    <section aria-labelledby="preview-heading" className="px-5 pb-16 pt-20 sm:px-10">
      <Reveal className="reveal mx-auto max-w-6xl">
        <h2 id="preview-heading" className="mx-auto max-w-2xl text-center font-hero text-3xl font-bold leading-tight sm:text-4xl">
          One overview for any database
        </h2>
        <p className="mx-auto mt-3 max-w-xl text-center text-base leading-relaxed text-graphite/75">
          Your key figures, trends and top performers in one place, shaped by whatever data you connect.
        </p>

        <MockWindow title="AutoInsight · Overview" className="mt-8">
          <dl className="grid grid-cols-2 gap-px bg-graphite/10 lg:grid-cols-4">
            {KPIS.map((kpi) => (
              <div key={kpi.label} className="bg-surface p-4 sm:p-5">
                <dt className="text-xs font-semibold text-graphite/70">{kpi.label}</dt>
                <dd>
                  <p className="mt-1 font-hero text-2xl font-bold tabular-nums sm:text-3xl">{kpi.value}</p>
                  <Change change={kpi.change} />
                </dd>
              </div>
            ))}
          </dl>

          <div className="grid grid-cols-1 border-t border-graphite/10 lg:grid-cols-[1.7fr_1fr]">
            <div className="min-w-0 p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-semibold">{series.label} by month</h3>
                <div role="group" aria-label="Chart measure" className="flex gap-1 rounded-xl bg-graphite/[0.06] p-1">
                  {SERIES.map((s, i) => (
                    <button
                      key={s.label}
                      type="button"
                      aria-pressed={i === seriesIndex}
                      onClick={() => setSeriesIndex(i)}
                      className={`${tab} text-xs ${i === seriesIndex ? "bg-surface shadow-card" : "text-graphite/70 hover:text-graphite"}`}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} accessibilityLayer>
                    <CartesianGrid vertical={false} stroke="rgb(39 38 37 / 0.08)" />
                    <XAxis dataKey="month" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#5f5e5b" }} />
                    <YAxis width={64} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#5f5e5b" }}
                           tickFormatter={(v: number) => compact.format(v)} />
                    <Tooltip formatter={(v: number) => [integer.format(v), series.label]} />
                    <Area type="monotone" dataKey="value" stroke="#2563eb" strokeWidth={2.5} fill="#2563eb" fillOpacity={0.1}
                          dot={{ r: 3, fill: "#2563eb" }} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="border-t border-graphite/10 p-4 sm:p-5 lg:border-l lg:border-t-0">
              <h3 className="text-sm font-semibold">Top items</h3>
              <table className="mt-3 w-full text-sm">
                <thead className="text-xs text-graphite/70">
                  <tr>
                    <th scope="col" className="pb-2 text-left font-semibold">Name</th>
                    <th scope="col" className="pb-2 text-right font-semibold">Count</th>
                    <th scope="col" className="pb-2 text-right font-semibold">Value</th>
                  </tr>
                </thead>
                <tbody>
                  {RANKING.map((row) => (
                    <tr key={row.name} className="border-t border-graphite/10">
                      <th scope="row" className="py-2 pr-2 text-left font-medium">
                        {row.name}
                        <span aria-hidden className="mt-1 block h-1 rounded-full bg-primary" style={{ width: `${(row.count / largest) * 100}%` }} />
                      </th>
                      <td className="py-2 text-right font-semibold tabular-nums">{integer.format(row.count)}</td>
                      <td className="whitespace-nowrap py-2 pl-3 text-right tabular-nums text-graphite/70">{row.value}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </MockWindow>
        <p className="mt-3 text-center text-xs text-graphite/70">
          Sample data. Switch the measure or hover the chart.
        </p>
      </Reveal>
    </section>
  );
}
