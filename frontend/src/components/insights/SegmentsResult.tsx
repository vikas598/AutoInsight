// SegmentsResult — K-Means customer segments exactly as returned. Segments
// are identified by the model's cluster number; no names or personas are
// invented. Values per cluster are the cluster centre (the average customer).

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatINRShort, formatValue, humanize, isNumeric } from "../../lib/format";
import type { ChatResponse, ClusterSummary } from "../../types";
import { Caveat, FollowUps, Interpretation, KeyFindings, SectionTitle, StatStrip } from "./ResultParts";

interface Props {
  response: ChatResponse;
  summary: ClusterSummary;
  onAsk: (q: string) => void;
}

const money = (k: string) => /spend|price/.test(k);

// Readable names for the clustering features (ml_agent: num_purchases,
// total_spend, avg_sale_price); anything else falls back to humanize()
const FEATURE_LABEL: Record<string, string> = {
  num_purchases: "purchases",
  total_spend: "total spend",
  avg_sale_price: "sale price",
};
const label = (f: string) => FEATURE_LABEL[f] ?? humanize(f).toLowerCase();

// Plain-language question each bar chart answers
const FEATURE_TITLE: Record<string, { title: string; sub: string }> = {
  total_spend: { title: "How much they spend", sub: "Average total spend per customer" },
  num_purchases: { title: "How often they buy", sub: "Average number of purchases per customer" },
  avg_sale_price: { title: "What kind of car they buy", sub: "Average price of the cars they bought" },
};

interface BarRow { name: string; value: number }

/** Solid, opaque tooltip so it stays readable over neighbouring charts. */
function BarTooltip({ active, payload, label, title, format }: {
  active?: boolean; payload?: { value?: number }[]; label?: string; title: string; format: (v: number) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-control border border-line bg-white px-3 py-2 shadow-lg">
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
            <CartesianGrid horizontal={false} stroke="#e9eef5" />
            <XAxis type="number" hide domain={[0, max || 1]} />
            <YAxis type="category" dataKey="name" width={76} tickLine={false} axisLine={false}
                   tick={{ fontSize: 13, fill: "#475569" }} />
            <Tooltip
              content={<BarTooltip title={title} format={format} />}
              cursor={{ fill: "rgba(37, 99, 235, 0.06)" }}
              wrapperStyle={{ zIndex: 50, outline: "none" }}
              allowEscapeViewBox={{ x: false, y: false }}
            />
            <Bar dataKey="value" radius={[0, 4, 4, 0]} maxBarSize={20} fill="#2563eb">
              <LabelList
                dataKey="value"
                content={(p) => (
                  <text x={Number(p.x ?? 0) + Number(p.width ?? 0) + 8} y={Number(p.y ?? 0) + Number(p.height ?? 0) / 2} dy={4.5}
                        fontSize={13} fontWeight={500} fill="#0f172a">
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
        { label: "Customers grouped", value: formatValue(summary.n_customers, "count"), hint: "With at least one purchase" },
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
            title="How many customers"
            sub="Customers in each segment"
            data={chartOrder.map((r) => ({ name: `Segment ${r.cluster}`, value: Number(r.size) }))}
            format={(v) => formatValue(v, "count")}
          />
          {features.map((f) => (
            <SegmentBars
              key={f}
              title={FEATURE_TITLE[f]?.title ?? `Average ${label(f)}`}
              sub={FEATURE_TITLE[f]?.sub ?? `Average ${label(f)} per customer`}
              data={chartOrder.map((r) => ({ name: `Segment ${r.cluster}`, value: Number(r[f]) }))}
              format={(v) => (money(f) ? formatINRShort(v) : formatValue(v, "number"))}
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
                  <CartesianGrid vertical={false} stroke="#e9eef5" />
                  <XAxis dataKey="k" tick={{ fontSize: 13, fill: "#64748b" }} tickLine={false} axisLine={{ stroke: "#e9eef5" }}
                         label={{ value: "Number of segments", position: "insideBottom", offset: -2, fontSize: 13, fill: "#64748b" }} height={36} />
                  <YAxis tick={{ fontSize: 13, fill: "#64748b" }} tickLine={false} axisLine={false} width={44}
                         domain={[0, "auto"]} tickFormatter={(v) => Number(v).toFixed(2)} />
                  <Tooltip formatter={(v) => [Number(v).toFixed(3), "Separation score"]} labelFormatter={(k) => `${k} segments`}
                           cursor={{ fill: "rgba(37, 99, 235, 0.06)" }} />
                  <Bar dataKey="score" radius={[3, 3, 0, 0]} maxBarSize={28}>
                    {scores.map((s) => <Cell key={s.k} fill={s.k === summary.k ? "#2563eb" : "#cbd5e1"} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </details>
      )}

      <section aria-label="Segment details">
        <SectionTitle sub="Values are each segment’s average customer">Segment details</SectionTitle>
        <div className="card overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-surface-sunken text-xs text-ink-secondary">
              <tr>
                <th scope="col" className="px-4 py-2.5 text-left font-semibold">Segment</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">Customers</th>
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
                      {isNumeric(r[f]) ? (money(f) ? formatINRShort(r[f] as number) : formatValue(r[f], "number")) : "—"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Interpretation points={[
        <>Groups customers only by {features.map(label).join(", ")} — not location or vehicle bought.</>,
        <>Segment figures are averages; individual customers vary.</>,
        <>Segment numbers are just labels, with no order or meaning.</>,
        <>Customers with no purchases are left out.</>,
      ]} />

      <FollowUps onAsk={onAsk} questions={[
        "Which 10 customers have the highest total spend?",
        "How many customers have made more than one purchase?",
        "What is the average sale price by vehicle make?",
      ]} />
    </div>
  );
}
