// SegmentsResult — K-Means segments exactly as returned. What is grouped
// (customers, patients, investors…) and the measures used come from the
// database's insights spec. Segments are identified by the model's cluster
// number; no names or personas are invented. Values per cluster are the
// cluster centre (the average member).

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatMeasure, formatValue, humanize, isNumeric } from "../../lib/format";
import type { ChatResponse, ClusterSummary, MeasureMeta } from "../../types";
import { Caveat, FollowUps, Interpretation, KeyFindings, SectionTitle, StatStrip } from "./ResultParts";

interface Props {
  response: ChatResponse;
  summary: ClusterSummary;
  onAsk: (q: string) => void;
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

interface BarRow { name: string; value: number }

/** Solid, opaque tooltip so it stays readable over neighbouring charts. */
function BarTooltip({ active, payload, label, title, format }: {
  active?: boolean; payload?: { value?: number }[]; label?: string; title: string; format: (v: number) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-2xl border border-line bg-white px-3.5 py-2.5 shadow-overlay">
      <div className="text-xs font-semibold text-ink">{label}</div>
      <div className="mt-0.5 whitespace-nowrap text-xs text-ink-secondary">
        {title}: <span className="font-semibold text-primary">{format(Number(payload[0].value))}</span>
      </div>
    </div>
  );
}

/** One simple horizontal bar chart: a bar per segment, value written at the end. */
function SegmentBars({ title, sub, data, format }: {
  title: string; sub: string; data: BarRow[]; format: (v: number) => string;
}) {
  const max = Math.max(...data.map((d) => d.value), 0);
  return (
    <div>
      <SectionTitle sub={sub}>{title}</SectionTitle>
      <div style={{ height: data.length * 36 + 8 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 0, right: 80, left: 0, bottom: 0 }} barCategoryGap={8}>
            <CartesianGrid horizontal={false} stroke="rgb(39 38 37 / 0.09)" />
            <XAxis type="number" hide domain={[0, max || 1]} />
            <YAxis type="category" dataKey="name" width={76} tickLine={false} axisLine={false}
                   tick={{ fontSize: 13, fill: "#5e5d58" }} />
            <Tooltip
              content={<BarTooltip title={title} format={format} />}
              cursor={{ fill: "rgb(37 99 235 / 0.07)" }}
              wrapperStyle={{ zIndex: 50, outline: "none" }}
              allowEscapeViewBox={{ x: false, y: false }}
            />
            <Bar dataKey="value" radius={8} maxBarSize={20} fill="#2563eb">
              <LabelList
                dataKey="value"
                content={(p) => (
                  <text x={Number(p.x ?? 0) + Number(p.width ?? 0) + 8} y={Number(p.y ?? 0) + Number(p.height ?? 0) / 2} dy={4.5}
                        fontSize={13} fontWeight={500} fill="#272625">
                    {format(Number(p.value))}
                  </text>
                )}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function SegmentsResult({ response, summary, onAsk }: Props) {
  const rows = (response.chart_config?.data ?? []) as Record<string, unknown>[];
  const features = rows.length ? Object.keys(rows[0]).filter((k) => k !== "cluster" && k !== "size") : [];
  // Names, chart titles and units from the spec (older results: from the key)
  const metaOf = (f: string): MeasureMeta =>
    summary.features?.find((m) => m.id === f) ?? { id: f, label: humanize(f).toLowerCase(), unit: /spend|price|amount/.test(f) ? "money" : "number" };
  const label = (f: string) => metaOf(f).label;
  const fmt = (f: string, v: unknown) => formatMeasure(v, metaOf(f).unit);
  const entity = summary.entity ?? "customer";
  const plural = summary.entity_plural ?? "customers";
  const n = summary.n_records ?? summary.n_customers;
  // Segment-number order. Charts list top-down, so descending puts Segment 0 at
  // the bottom and the highest number at the top; the table reads 0 → n.
  const chartOrder = [...rows].sort((a, b) => Number(b.cluster) - Number(a.cluster));
  const tableOrder = [...rows].sort((a, b) => Number(a.cluster) - Number(b.cluster));
  const total = rows.reduce((s, r) => s + (isNumeric(r.size) ? r.size : 0), 0);

  const scores = Object.entries(summary.all_scores ?? {})
    .map(([k, v]) => ({ k: Number(k), score: v }))
    .sort((a, b) => a.k - b.k);
  const runnerUp = [...scores].sort((a, b) => b.score - a.score)[1];
  const closeCall = runnerUp && summary.silhouette_score - runnerUp.score < 0.02;

  return (
    <div className="space-y-6">
      {response.response && <KeyFindings text={response.response} />}

      <StatStrip stats={[
        { label: "Segments found", value: String(summary.k), hint: `Best of k = ${scores[0]?.k ?? "?"}–${scores[scores.length - 1]?.k ?? "?"} tried` },
        { label: `${cap(plural)} grouped`, value: formatValue(n, "count"), hint: "With any recorded activity" },
        { label: "Separation score", value: summary.silhouette_score.toFixed(2), hint: "Higher = clearer groups" },
        { label: "Based on", value: `${features.length} measures`, hint: features.map(label).join(", ") },
      ]} />

      {closeCall && (
        <Caveat>
          <p>
            <span className="font-medium">The number of segments is a close call</span>
            <span className="text-ink-secondary"> — {runnerUp.k} segments would fit almost as well as {summary.k}.</span>
          </p>
        </Caveat>
      )}

      <section className="card p-5" aria-label="Segment comparison">
        <SectionTitle sub="Each bar is one segment, numbered from Segment 0 at the bottom upwards">Compare the segments</SectionTitle>
        <div className="grid grid-cols-1 gap-x-10 gap-y-8 md:grid-cols-2">
          <SegmentBars
            title={`How many ${plural}`}
            sub={`${cap(plural)} in each segment`}
            data={chartOrder.map((r) => ({ name: `Segment ${r.cluster}`, value: Number(r.size) }))}
            format={(v) => formatValue(v, "count")}
          />
          {features.map((f) => (
            <SegmentBars
              key={f}
              title={metaOf(f).title ?? `Average ${label(f)}`}
              sub={`Average ${label(f)} per ${entity}`}
              data={chartOrder.map((r) => ({ name: `Segment ${r.cluster}`, value: Number(r[f]) }))}
              format={(v) => fmt(f, v)}
            />
          ))}
        </div>
      </section>

      {scores.length > 0 && (
        <details className="group rounded-card border border-line bg-surface" aria-label="How the number of segments was chosen">
          <summary className="focus-ring cursor-pointer list-none rounded-card px-5 py-3 text-sm font-semibold text-ink [&::-webkit-details-marker]:hidden">
            How the number of segments was chosen
            <span className="ml-2 text-xs font-normal text-ink-muted">Technical detail</span>
          </summary>
          <div className="px-5 pb-4">
            <p className="mb-3 text-xs text-ink-muted">
              The model tried several group counts and scored how clearly separated the groups were. Higher is better; blue is the one it picked.
            </p>
            <div className="h-56 max-w-xl">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scores} margin={{ top: 4, right: 4, left: -8, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke="rgb(39 38 37 / 0.09)" />
                  <XAxis dataKey="k" tick={{ fontSize: 13, fill: "#5e5d58" }} tickLine={false} axisLine={{ stroke: "rgb(39 38 37 / 0.09)" }}
                         label={{ value: "Number of segments", position: "insideBottom", offset: -2, fontSize: 13, fill: "#5e5d58" }} height={36} />
                  <YAxis tick={{ fontSize: 13, fill: "#5e5d58" }} tickLine={false} axisLine={false} width={44}
                         domain={[0, "auto"]} tickFormatter={(v) => Number(v).toFixed(2)} />
                  <Tooltip formatter={(v) => [Number(v).toFixed(3), "Separation score"]} labelFormatter={(k) => `${k} segments`}
                           cursor={{ fill: "rgb(37 99 235 / 0.07)" }} />
                  <Bar dataKey="score" radius={6} maxBarSize={28}>
                    {scores.map((s) => <Cell key={s.k} fill={s.k === summary.k ? "#2563eb" : "#c9c6bd"} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </details>
      )}

      <section aria-label="Segment details">
        <SectionTitle sub={`Values are each segment's average ${entity}`}>Segment details</SectionTitle>
        <div className="card overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-surface-sunken text-xs text-ink-secondary">
              <tr>
                <th scope="col" className="px-4 py-2.5 text-left font-semibold">Segment</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">{cap(plural)}</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">Share</th>
                {features.map((f) => (
                  <th key={f} scope="col" className="whitespace-nowrap px-4 py-2.5 text-right font-semibold">Avg. {label(f)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {tableOrder.map((r) => (
                <tr key={String(r.cluster)} className="border-t border-line/70">
                  <td className="whitespace-nowrap px-4 py-2.5 font-medium text-ink">Segment {String(r.cluster)}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-ink">{formatValue(r.size, "count")}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-ink-secondary">
                    {total && isNumeric(r.size) ? `${((r.size / total) * 100).toFixed(1)}%` : "—"}
                  </td>
                  {features.map((f) => (
                    <td key={f} className="whitespace-nowrap px-4 py-2.5 text-right tabular-nums text-ink-secondary">
                      {isNumeric(r[f]) ? fmt(f, r[f]) : "—"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Interpretation points={[
        <>Groups {plural} only by {features.map(label).join(", ")} — nothing else about them.</>,
        <>Segment figures are averages; individual {plural} vary.</>,
        <>Segment numbers are just labels, with no order or meaning.</>,
        <>{cap(plural)} with no recorded activity are left out.</>,
      ]} />

      <FollowUps onAsk={onAsk} questions={summary.follow_ups?.length ? summary.follow_ups : [
        `Which 10 ${plural} have the highest ${features[1] ? label(features[1]) : "activity"}?`,
        `How many ${plural} are there in total?`,
      ]} />
    </div>
  );
}
