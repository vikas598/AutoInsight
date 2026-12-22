// FeatureRows — one row per capability: what it does, and a preview of it.
// Each row's link opens the page that implements it. The previews are
// pictures built from made-up data; they call no API and change nothing.

import type { ReactNode } from "react";
import { ArrowRight, Check, ShieldAlert } from "lucide-react";
import type { AnalysisKind } from "../../hooks/useInsights";
import type { RouteId } from "../../navigation";
import { Reveal } from "../ui/Reveal";
import { MockWindow } from "./MockWindow";
import { RANKING, SERIES } from "./sampleData";

const integer = new Intl.NumberFormat("en-US");

// ---------------------------------------------------------------------------
// Previews

function AnalystPreview() {
  const rows = RANKING.slice(0, 4);
  return (
    <MockWindow title="AutoInsight · AI Analyst">
      <div className="space-y-4 p-5">
        <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-primary-hover px-4 py-2.5 text-sm font-medium text-white">
          Which items ranked highest last year?
        </p>
        <p className="text-sm leading-relaxed">
          <strong>{rows[0].name}</strong> ranked first, with a count of {integer.format(rows[0].count)} and a value of {rows[0].value}.
        </p>
        <ul className="space-y-2.5">
          {rows.map((row, i) => (
            <li key={row.name} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_2.5rem] sm:grid-cols-[9.5rem_1fr_2.5rem] items-center gap-3 text-xs font-medium">
              <span className="truncate">{row.name}</span>
              <span aria-hidden className="h-4 origin-left animate-grow-x rounded bg-primary"
                    style={{ width: `${(row.count / rows[0].count) * 100}%`, animationDelay: `${i * 90}ms` }} />
              <span className="text-right tabular-nums">{integer.format(row.count)}</span>
            </li>
          ))}
        </ul>
      </div>
    </MockWindow>
  );
}

// Twelve months of history, then three forecast months: value, lower, upper
const HISTORY = SERIES[1].values;
const FORECAST = [[880, 800, 960], [950, 850, 1050], [1020, 900, 1140]];

function ForecastPreview() {
  const count = HISTORY.length + FORECAST.length;
  const x = (i: number) => 8 + (i * 404) / (count - 1);
  const y = (v: number) => 168 - (v - 400) * 0.19;
  const last = `${x(11)},${y(HISTORY[11])}`;
  const points = (column: number) => FORECAST.map((f, i) => `${x(12 + i)},${y(f[column])}`);
  return (
    <MockWindow title="AutoInsight · Forecast">
      <div className="p-5">
        <svg viewBox="0 0 420 190" className="w-full" role="img"
             aria-label="Twelve months of history followed by a three month forecast that keeps rising">
          {[500, 700, 900, 1100].map((v) => <line key={v} x1="8" x2="412" y1={y(v)} y2={y(v)} stroke="rgb(39 38 37 / 0.08)" />)}
          <polygon points={[last, ...points(2), ...points(1).reverse()].join(" ")} fill="#2563eb" opacity="0.14" />
          <polyline points={HISTORY.map((v, i) => `${x(i)},${y(v)}`).join(" ")} fill="none" stroke="#272625" strokeWidth="2.5"
                    strokeLinejoin="round" pathLength={400} strokeDasharray="400" className="animate-draw" />
          <polyline points={[last, ...points(0)].join(" ")} fill="none" stroke="#2563eb" strokeWidth="2.5" strokeDasharray="6 5" />
          {["Jan", "Jul", "Next Jan"].map((label, i) => (
            <text key={label} x={x(i * 6)} y="186" fontSize="11" fill="#5f5e5b" textAnchor={i === 0 ? "start" : "middle"}>{label}</text>
          ))}
        </svg>
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs font-medium">
          <span className="flex items-center gap-2"><span aria-hidden className="h-0.5 w-5 bg-graphite" />Recorded</span>
          <span className="flex items-center gap-2"><span aria-hidden className="w-5 border-t-2 border-dashed border-primary" />Forecast</span>
          <span className="flex items-center gap-2"><span aria-hidden className="h-3 w-5 bg-primary/15" />Likely range</span>
        </p>
      </div>
    </MockWindow>
  );
}

const SEGMENTS = [
  { name: "Group A", records: 520, average: "210", dot: "bg-primary/35" },
  { name: "Group B", records: 310, average: "480", dot: "bg-primary" },
  { name: "Group C", records: 170, average: "1,150", dot: "bg-graphite" },
];

function SegmentsPreview() {
  const total = SEGMENTS.reduce((sum, s) => sum + s.records, 0);
  return (
    <MockWindow title="AutoInsight · Segmentation">
      <div className="p-5">
        <div aria-hidden className="flex h-24 origin-left animate-grow-x gap-1">
          {SEGMENTS.map((s) => <span key={s.name} className={`rounded-lg ${s.dot}`} style={{ flexGrow: s.records }} />)}
        </div>
        <ul className="mt-4 divide-y divide-graphite/10 text-sm">
          {SEGMENTS.map((s) => (
            <li key={s.name} className="flex items-center gap-3 py-3">
              <span aria-hidden className={`h-3 w-3 shrink-0 rounded-sm ${s.dot}`} />
              <span className="flex-1 font-semibold">{s.name}</span>
              <span className="tabular-nums text-graphite/70">{s.records} of {integer.format(total)}</span>
              <span className="w-24 text-right font-semibold tabular-nums">{s.average}</span>
            </li>
          ))}
        </ul>
        <p className="text-xs text-graphite/70">Right-hand column: average value per record.</p>
      </div>
    </MockWindow>
  );
}

const UNUSUAL = [
  { record: "Record #1042", note: "Value is far below similar records", flag: "Value 1" },
  { record: "Record #2318", note: "Much larger adjustment than usual", flag: "Adjustment 940" },
  { record: "Record #3771", note: "Value is far above similar records", flag: "Value 9,850" },
];

function AnomalyPreview() {
  return (
    <MockWindow title="AutoInsight · Anomaly detection">
      <div className="p-5">
        <p className="text-sm">Typical value across all records: <strong>287</strong></p>
        <ul className="mt-4 space-y-2.5">
          {UNUSUAL.map((row) => (
            <li key={row.record} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-xl border border-[#b45309]/30 bg-warning-soft px-4 py-3">
              <span>
                <span className="block text-sm font-semibold">{row.record}</span>
                <span className="text-xs text-graphite/70">{row.note}</span>
              </span>
              <span className="text-sm font-semibold text-warning">{row.flag}</span>
            </li>
          ))}
        </ul>
      </div>
    </MockWindow>
  );
}

function ControlPreview() {
  return (
    <MockWindow title="AutoInsight · Action Center">
      <div className="p-5">
        <p className="flex items-center gap-2 text-sm font-semibold text-warning">
          <ShieldAlert className="h-4 w-4" aria-hidden />
          Example proposal, not yet executed
        </p>
        <p className="mt-3 text-sm">
          <span className="mr-2 rounded bg-warning-soft px-1.5 py-0.5 font-mono text-xs font-semibold text-warning">UPDATE</span>
          on <code className="font-mono">items</code>
        </p>
        <pre className="mt-3 overflow-x-auto rounded-xl bg-graphite p-4 font-mono text-xs leading-relaxed text-paper">
{`UPDATE items
   SET price = price * 1.05
 WHERE category = 'A'
   AND status = 'active';`}
        </pre>
        <ol className="mt-4 space-y-2 text-sm">
          {["Checked by the safety pipeline", "Preview of affected rows shown", "Waiting for an admin to approve or reject"].map((step, i) => (
            <li key={step} className="flex items-center gap-2.5">
              <span aria-hidden className={`flex h-5 w-5 items-center justify-center rounded-full ${i < 2 ? "bg-primary text-white" : "border-2 border-[#b45309]"}`}>
                {i < 2 && <Check className="h-3 w-3" />}
              </span>
              <span className={i < 2 ? "" : "font-semibold"}>{step}</span>
            </li>
          ))}
        </ol>
      </div>
    </MockWindow>
  );
}

// ---------------------------------------------------------------------------

type Destination = { route: Exclude<RouteId, "insights"> } | { analysis: AnalysisKind };

interface Feature {
  name: string;
  title: string;
  body: string;
  points: string[];
  action: string;
  to: Destination;
  preview: ReactNode;
}

const FEATURES: Feature[] = [
  {
    name: "AI Analyst",
    title: "Ask in plain English, get the answer",
    body: "Type a question the way you would say it. AutoInsight writes the SQL, runs it read-only and replies with figures and charts.",
    points: ["No SQL or report builders", "Answers with tables and charts", "Save the session as a PDF report"],
    action: "Open the AI Analyst", to: { route: "analyst" }, preview: <AnalystPreview />,
  },
  {
    name: "Forecasting",
    title: "See where the numbers are heading",
    body: "Project the measures that matter from your monthly history.",
    points: ["Look 3, 6 or 12 months ahead", "A likely range around each estimate", "Built from your own monthly history"],
    action: "Run a forecast", to: { analysis: "forecast" }, preview: <ForecastPreview />,
  },
  {
    name: "Segmentation",
    title: "Find the groups inside your data",
    body: "Group similar records by how they behave, so each group can be treated differently.",
    points: ["Groups built from real behaviour", "Size and typical values of each group", "Works from your own tables"],
    action: "Run a segmentation", to: { analysis: "segments" }, preview: <SegmentsPreview />,
  },
  {
    name: "Anomaly detection",
    title: "Catch the records that look wrong",
    body: "Surface unusual values for review before they turn into a bigger problem.",
    points: ["Compares several measures together", "Lists the records to check", "Read-only: nothing is altered"],
    action: "Find unusual records", to: { analysis: "anomalies" }, preview: <AnomalyPreview />,
  },
  {
    name: "Controlled operations",
    title: "No risky change without approval",
    body: "Proposed data changes pass a safety pipeline. Risky ones wait until an admin approves or rejects them.",
    points: ["Preview before anything runs", "Approve or reject in one place", "Full audit trail"],
    action: "Open the Action Center", to: { route: "actions" }, preview: <ControlPreview />,
  },
];

interface Props {
  onOpen: (route: RouteId) => void;
  onOpenAnalysis: (kind: AnalysisKind) => void;
}

export function FeatureRows({ onOpen, onOpenAnalysis }: Props) {
  return (
    <section id="features" aria-label="Features" className="scroll-mt-16 px-5 sm:px-10">
      <div className="mx-auto max-w-6xl divide-y divide-graphite/15">
        {FEATURES.map((f, i) => (
          <Reveal key={f.name} className="reveal grid grid-cols-1 items-center gap-10 py-16 lg:grid-cols-2 lg:gap-16 lg:py-24">
            <div className={i % 2 ? "lg:order-2" : ""}>
              <p className="text-sm font-semibold text-primary-hover">{f.name}</p>
              <h2 className="mt-2 font-hero text-3xl font-bold leading-tight sm:text-4xl">{f.title}</h2>
              <p className="mt-4 text-lg leading-relaxed text-graphite/75">{f.body}</p>
              <ul className="mt-5 space-y-2 text-base">
                {f.points.map((p) => (
                  <li key={p} className="flex items-start gap-2.5">
                    <Check className="mt-1 h-4 w-4 shrink-0 text-primary" aria-hidden />
                    {p}
                  </li>
                ))}
              </ul>
              <button
                type="button"
                onClick={() => ("route" in f.to ? onOpen(f.to.route) : onOpenAnalysis(f.to.analysis))}
                className="focus-ring-paper group mt-5 inline-flex min-h-[2.75rem] items-center gap-2 text-base font-semibold text-primary-hover underline-offset-4 hover:underline"
              >
                {f.action}
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden />
              </button>
            </div>
            <div className="min-w-0">{f.preview}</div>
          </Reveal>
        ))}
      </div>
    </section>
  );
}
