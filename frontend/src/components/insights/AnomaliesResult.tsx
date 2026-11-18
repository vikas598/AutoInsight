// AnomaliesResult — Isolation Forest output as returned: flagged sales with
// every feature the model used, so a reviewer can see why each stood out.
// "Price vs cost" is arithmetic on returned fields, labelled as such.
// Flagged records are statistical outliers for review — not errors or fraud.

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatINRShort, formatValue, isNumeric } from "../../lib/format";
import type { AnomalySummary, ChatResponse } from "../../types";
import { FollowUps, Interpretation, KeyFindings, SectionTitle, StatStrip } from "./ResultParts";

interface Row {
  sale_id: number | string;
  sale_price: number;
  listed_price: number;
  discount: number;
  discount_pct: number;
  cost_price: number;
  score: number;
}

interface Props {
  response: ChatResponse;
  summary: AnomalySummary;
  onAsk: (q: string) => void;
}

const inr = (v: unknown) => formatValue(v, "currency");
const pct = (v: number) => `${(v * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}%`;

const TOP_N = 10;
const COLOR = { listed: "#cbd5e1", sold: "#2563eb", below: "#d97706" } as const;

/** Solid tooltip with the plain facts about one flagged sale. */
function SaleTooltip({ active, payload }: { active?: boolean; payload?: { payload?: Row & { name: string } }[] }) {
  const r = active ? payload?.[0]?.payload : undefined;
  if (!r) return null;
  const below = isNumeric(r.cost_price) && r.sale_price < r.cost_price;
  return (
    <div className="rounded-control border border-line bg-white px-3 py-2 shadow-lg">
      <div className="text-xs font-semibold text-ink">{r.name}</div>
      <dl className="mt-1 space-y-0.5 whitespace-nowrap text-xs text-ink-secondary">
        <div className="flex justify-between gap-4"><dt>Listed price</dt><dd className="font-medium text-ink">{formatINRShort(r.listed_price)}</dd></div>
        <div className="flex justify-between gap-4"><dt>Sold for</dt><dd className="font-medium text-ink">{formatINRShort(r.sale_price)}</dd></div>
        <div className="flex justify-between gap-4"><dt>Discount</dt><dd className="font-medium text-ink">{pct(r.discount_pct)}</dd></div>
        {isNumeric(r.cost_price) && (
          <div className="flex justify-between gap-4"><dt>Dealer cost</dt><dd className="font-medium text-ink">{formatINRShort(r.cost_price)}</dd></div>
        )}
      </dl>
      {below && <div className="mt-1.5 text-xs font-medium text-warning">Sold below the dealer’s cost</div>}
    </div>
  );
}

const valueLabel = (p: { x?: unknown; y?: unknown; width?: unknown; height?: unknown; value?: unknown }) => (
  <text x={Number(p.x ?? 0) + Number(p.width ?? 0) + 8} y={Number(p.y ?? 0) + Number(p.height ?? 0) / 2} dy={4.5}
        fontSize={12} fill="#0f172a">
    {formatINRShort(Number(p.value))}
  </text>
);

function Swatch({ color, children }: { color: string; children: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="h-2.5 w-2.5 rounded-sm" style={{ background: color }} aria-hidden />
      {children}
    </span>
  );
}

export function AnomaliesResult({ response, summary, onAsk }: Props) {
  const rows = (response.chart_config?.data ?? []) as unknown as Row[];
  const hasCost = rows.some((r) => isNumeric(r.cost_price));
  const belowCost = hasCost ? rows.filter((r) => r.sale_price < r.cost_price).length : null;
  const rate = summary.total_records ? summary.anomalies_found / summary.total_records : 0;
  const top = rows[0];
  const chartRows = rows.slice(0, TOP_N).map((r) => ({ ...r, name: `Sale #${r.sale_id}` }));

  return (
    <div className="space-y-6">
      {response.response && <KeyFindings text={response.response} />}

      <StatStrip stats={[
        { label: "Sales flagged for review", value: formatValue(summary.anomalies_found, "count"), hint: `of ${formatValue(summary.total_records, "count")} sales analysed` },
        { label: "Share flagged", value: pct(rate), hint: `Target: about ${pct(summary.contamination)}` },
        { label: "Sold below cost", value: belowCost === null ? "—" : formatValue(belowCost, "count"), hint: "Among flagged sales" },
        { label: "Measures compared", value: "5", hint: "Prices and discounts" },
      ]} />

      <section className="card p-5" aria-label="Most unusual sales">
        <SectionTitle sub="What each car was listed at, compared with what it actually sold for">
          {`The ${Math.min(TOP_N, rows.length)} most unusual sales`}
        </SectionTitle>
        <div className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-secondary">
          <Swatch color={COLOR.listed}>Listed price</Swatch>
          <Swatch color={COLOR.sold}>Sold for</Swatch>
          <Swatch color={COLOR.below}>Sold for (below dealer cost)</Swatch>
        </div>
        <div style={{ height: chartRows.length * 56 + 8 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartRows} layout="vertical" margin={{ top: 0, right: 90, left: 0, bottom: 0 }} barCategoryGap={10} barGap={2}>
              <CartesianGrid horizontal={false} stroke="#e9eef5" />
              <XAxis type="number" hide domain={[0, "dataMax"]} />
              <YAxis type="category" dataKey="name" width={84} tickLine={false} axisLine={false} tick={{ fontSize: 13, fill: "#475569" }} />
              <Tooltip content={<SaleTooltip />} cursor={{ fill: "rgba(37, 99, 235, 0.06)" }}
                       wrapperStyle={{ zIndex: 50, outline: "none" }} />
              <Bar dataKey="listed_price" fill={COLOR.listed} radius={[0, 3, 3, 0]} maxBarSize={14}>
                <LabelList dataKey="listed_price" content={valueLabel} />
              </Bar>
              <Bar dataKey="sale_price" radius={[0, 3, 3, 0]} maxBarSize={14}>
                {chartRows.map((r) => (
                  <Cell key={String(r.sale_id)} fill={isNumeric(r.cost_price) && r.sale_price < r.cost_price ? COLOR.below : COLOR.sold} />
                ))}
                <LabelList dataKey="sale_price" content={valueLabel} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      <section aria-label="Flagged sales table">
        <SectionTitle sub="Most unusual first">Sales to review</SectionTitle>
        <div className="card max-h-[480px] overflow-auto">
          <table className="min-w-full border-separate border-spacing-0 text-sm">
            <thead className="text-xs text-ink-secondary">
              <tr>
                {["Sale #", "Sale price", "Listed price", "Discount", "Discount %", "Cost price", "Price vs cost", "Anomaly score"].map((h, i) => (
                  <th key={h} scope="col"
                      className={`sticky top-0 z-10 whitespace-nowrap border-b border-line bg-surface-sunken px-4 py-2.5 font-semibold ${i === 0 ? "text-left" : "text-right"}`}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const vsCost = isNumeric(r.cost_price) && r.cost_price ? (r.sale_price - r.cost_price) / r.cost_price : null;
                return (
                  <tr key={String(r.sale_id)} className="hover:bg-surface-sunken/60">
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 font-medium text-ink">{String(r.sale_id)}</td>
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink">{inr(r.sale_price)}</td>
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink-secondary">{inr(r.listed_price)}</td>
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink-secondary">{inr(r.discount)}</td>
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink-secondary">{isNumeric(r.discount_pct) ? pct(r.discount_pct) : "—"}</td>
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink-secondary">{inr(r.cost_price)}</td>
                    <td className={`whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums ${vsCost !== null && vsCost < 0 ? "font-medium text-warning" : "text-ink-secondary"}`}>
                      {vsCost === null ? "—" : `${vsCost >= 0 ? "+" : ""}${pct(vsCost)}`}
                    </td>
                    <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink-secondary">{isNumeric(r.score) ? r.score.toFixed(3) : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <Interpretation points={[
        <>Flagged means unusual — <strong className="font-semibold text-ink">not</strong> proof of an error or fraud.</>,
        <>About {pct(summary.contamination)} of sales are always flagged, even in clean data.</>,
        <>Check each one against the paperwork; promotions or fleet deals can explain it.</>,
        <>Lower anomaly score = more unusual. Scores aren’t probabilities.</>,
      ]} />

      <FollowUps onAsk={onAsk} questions={[
        ...(top ? [`Show the full details of sale ${top.sale_id}, including the vehicle and salesperson.`] : []),
        "Which sales were made below the vehicle's cost price?",
        "List sales with a discount above 20% of the listed price.",
      ]} />
    </div>
  );
}
