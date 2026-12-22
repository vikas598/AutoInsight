// AnomaliesResult — Isolation Forest output as returned: flagged records with
// every measure the model used, so a reviewer can see why each stood out.
// What a record is (a sale, an order, an invoice…), the measures and which
// of them to compare in the chart come from the database's insights spec.
// Flagged records are statistical outliers for review — not errors or fraud.

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatMeasure, formatValue, humanize, isNumeric } from "../../lib/format";
import type { AnomalySummary, ChatResponse, MeasureMeta } from "../../types";
import { FollowUps, Interpretation, KeyFindings, SectionTitle, StatStrip } from "./ResultParts";

type Row = Record<string, unknown> & { record_id?: number | string; sale_id?: number | string; score?: number };

interface Props {
  response: ChatResponse;
  summary: AnomalySummary;
  onAsk: (q: string) => void;
}

const pct = (v: number) => `${(v * 100).toLocaleString("en-IN", { maximumFractionDigits: 1 })}%`;
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

const TOP_N = 10;
const BAR_COLORS = ["#c9c6bd", "#2563eb"];          // first bar muted, second primary
const WARN = "#d97706";

/** Older results used sale_id; newer ones record_id. */
const idOf = (r: Row) => r.record_id ?? r.sale_id ?? "?";

function Swatch({ color, children }: { color: string; children: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="h-2.5 w-2.5 rounded-sm" style={{ background: color }} aria-hidden />
      {children}
    </span>
  );
}

export function AnomaliesResult({ response, summary, onAsk }: Props) {
  const rows = (response.chart_config?.data ?? []) as Row[];
  const features: MeasureMeta[] = summary.features?.length
    ? summary.features
    : Object.keys(rows[0] ?? {}).filter((k) => !["record_id", "sale_id", "score"].includes(k))
        .map((k) => ({ id: k, label: humanize(k), unit: /price|amount|discount$|cost/.test(k) ? "money" : /pct/.test(k) ? "ratio" : "number" }));
  const meta = (id: string) => features.find((f) => f.id === id);
  const fmt = (id: string, v: unknown) => formatMeasure(v, meta(id)?.unit ?? "number");

  const entity = summary.entity ?? "record";
  const plural = summary.entity_plural ?? "records";
  const rate = summary.total_records ? summary.anomalies_found / summary.total_records : 0;

  // Chart: the spec's comparison bars, else the first money (or first) measure
  const bars = (summary.compare?.bars?.length ? summary.compare.bars : [(features.find((f) => f.unit === "money") ?? features[0])?.id])
    .filter((b): b is string => !!b && !!meta(b));
  const warn = summary.compare?.warn_if_below?.length === 2 ? summary.compare.warn_if_below : null;
  const isWarn = (r: Row) => !!warn && isNumeric(r[warn[0]]) && isNumeric(r[warn[1]]) && (r[warn[0]] as number) < (r[warn[1]] as number);
  const warnCount = warn ? rows.filter(isWarn).length : null;
  const warnLabel = summary.compare?.warn_label ?? (warn ? `${meta(warn[0])?.label} below ${meta(warn[1])?.label?.toLowerCase()}` : "");
  const chartRows = rows.slice(0, TOP_N).map((r) => ({ ...r, name: `${cap(entity)} #${idOf(r)}` }));

  const valueLabel = (id: string) => (p: { x?: unknown; y?: unknown; width?: unknown; height?: unknown; value?: unknown }) => (
    <text x={Number(p.x ?? 0) + Number(p.width ?? 0) + 8} y={Number(p.y ?? 0) + Number(p.height ?? 0) / 2} dy={4.5}
          fontSize={12} fill="#272625">
      {fmt(id, Number(p.value))}
    </text>
  );

  function RecordTooltip({ active, payload }: { active?: boolean; payload?: { payload?: Row & { name: string } }[] }) {
    const r = active ? payload?.[0]?.payload : undefined;
    if (!r) return null;
    return (
      <div className="rounded-2xl border border-line bg-white px-3.5 py-2.5 shadow-overlay">
        <div className="text-xs font-semibold text-ink">{r.name}</div>
        <dl className="mt-1 space-y-0.5 whitespace-nowrap text-xs text-ink-secondary">
          {features.map((f) => (
            <div key={f.id} className="flex justify-between gap-4"><dt>{f.label}</dt><dd className="font-medium text-ink">{fmt(f.id, r[f.id])}</dd></div>
          ))}
        </dl>
        {isWarn(r) && <div className="mt-1.5 text-xs font-medium text-warning">{warnLabel}</div>}
      </div>
    );
  }

  const top = rows[0];

  return (
    <div className="space-y-6">
      {response.response && <KeyFindings text={response.response} />}

      <StatStrip stats={[
        { label: `${cap(plural)} flagged for review`, value: formatValue(summary.anomalies_found, "count"), hint: `of ${formatValue(summary.total_records, "count")} ${plural} analysed` },
        { label: "Share flagged", value: pct(rate), hint: `Target: about ${pct(summary.contamination)}` },
        warn
          ? { label: cap(warnLabel), value: formatValue(warnCount, "count"), hint: `Among flagged ${plural}` }
          : { label: "Most unusual", value: top ? `#${idOf(top)}` : "—", hint: `The ${entity} that stands out most` },
        { label: "Measures compared", value: String(features.length), hint: features.map((f) => f.label).join(", ") },
      ]} />

      {bars.length > 0 && chartRows.length > 0 && (
        <section className="card p-5" aria-label={`Most unusual ${plural}`}>
          <SectionTitle sub={bars.map((b) => meta(b)!.label).join(" compared with ")}>
            {`The ${Math.min(TOP_N, rows.length)} most unusual ${plural}`}
          </SectionTitle>
          <div className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-secondary">
            {bars.map((b, i) => <Swatch key={b} color={BAR_COLORS[bars.length === 1 ? 1 : i]}>{meta(b)!.label}</Swatch>)}
            {warn && <Swatch color={WARN}>{`${meta(bars[bars.length - 1])!.label} (${warnLabel.toLowerCase()})`}</Swatch>}
          </div>
          <div style={{ height: chartRows.length * (bars.length > 1 ? 56 : 40) + 8 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartRows} layout="vertical" margin={{ top: 0, right: 90, left: 0, bottom: 0 }} barCategoryGap={10} barGap={2}>
                <CartesianGrid horizontal={false} stroke="rgb(39 38 37 / 0.09)" />
                <XAxis type="number" hide domain={[0, "dataMax"]} />
                <YAxis type="category" dataKey="name" width={104} tickLine={false} axisLine={false} tick={{ fontSize: 13, fill: "#5e5d58" }} />
                <Tooltip content={<RecordTooltip />} cursor={{ fill: "rgb(37 99 235 / 0.07)" }}
                         wrapperStyle={{ zIndex: 50, outline: "none" }} />
                {bars.map((b, i) => {
                  const last = i === bars.length - 1;
                  const color = BAR_COLORS[bars.length === 1 ? 1 : i];
                  return (
                    <Bar key={b} dataKey={b} fill={color} radius={7} maxBarSize={14}>
                      {last && warn && chartRows.map((r) => <Cell key={String(idOf(r))} fill={isWarn(r) ? WARN : color} />)}
                      <LabelList dataKey={b} content={valueLabel(b)} />
                    </Bar>
                  );
                })}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      <section aria-label={`Flagged ${plural} table`}>
        <SectionTitle sub="Most unusual first">{`${cap(plural)} to review`}</SectionTitle>
        <div className="card max-h-[480px] overflow-auto">
          <table className="min-w-full border-separate border-spacing-0 text-sm">
            <thead className="text-xs text-ink-secondary">
              <tr>
                {[`${cap(entity)} #`, ...features.map((f) => f.label), "Anomaly score"].map((h, i) => (
                  <th key={`${h}-${i}`} scope="col"
                      className={`sticky top-0 z-10 whitespace-nowrap border-b border-line bg-surface-sunken px-4 py-2.5 font-semibold ${i === 0 ? "text-left" : "text-right"}`}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={String(idOf(r))} className="hover:bg-surface-sunken/60">
                  <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 font-medium text-ink">{String(idOf(r))}</td>
                  {features.map((f) => (
                    <td key={f.id} className={`whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums ${
                      warn && f.id === warn[0] && isWarn(r) ? "font-medium text-warning" : "text-ink-secondary"}`}>
                      {isNumeric(r[f.id]) ? fmt(f.id, r[f.id]) : "—"}
                    </td>
                  ))}
                  <td className="whitespace-nowrap border-b border-line/70 px-4 py-2.5 text-right tabular-nums text-ink-secondary">
                    {isNumeric(r.score) ? r.score.toFixed(3) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Interpretation points={[
        <>Flagged means unusual — <strong className="font-semibold text-ink">not</strong> proof of an error or fraud.</>,
        <>About {pct(summary.contamination)} of {plural} are always flagged, even in clean data.</>,
        <>Check each one against the source records; there is often an ordinary explanation.</>,
        <>Lower anomaly score = more unusual. Scores aren't probabilities.</>,
      ]} />

      <FollowUps onAsk={onAsk} questions={[
        ...(top ? [`Show the full details of ${entity} ${idOf(top)}.`] : []),
        ...(summary.follow_ups ?? []),
      ].slice(0, 3)} />
    </div>
  );
}
