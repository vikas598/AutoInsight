// AnalysisSelector — the three analyses as this database describes them
// (from its insights catalog), plus the options and Run action for the
// selected one. Analyses the database can't support are shown disabled.

import { Play, ScanSearch, TrendingUp, Users, type LucideIcon } from "lucide-react";
import { Button } from "../ui/Button";
import {
  FORECAST_HORIZONS,
  isAvailable,
  type AnalysisKind,
  type ForecastHorizon,
  type InsightsState,
} from "../../hooks/useInsights";
import type { InsightsCatalog } from "../../types";

export interface AnalysisMeta { title: string; icon: LucideIcon; description: string; method: string; action: string }

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Titles and descriptions in this database's own terms. */
export function analysisMeta(kind: AnalysisKind, cat: InsightsCatalog | null): AnalysisMeta {
  if (kind === "forecast") {
    const names = cat?.forecast.map((m) => m.label.toLowerCase()) ?? [];
    return {
      title: "Forecast",
      icon: TrendingUp,
      description: names.length ? `Estimate future ${names.join(" or ")} from monthly history.` : "Estimate future values from monthly history.",
      method: "Seasonal ARIMA, with an ARIMA fallback · needs at least 24 months of history",
      action: "Run forecast",
    };
  }
  if (kind === "segments") {
    const s = cat?.segments;
    return {
      title: s ? `${cap(s.entity)} segmentation` : "Segmentation",
      icon: Users,
      description: s
        ? `Group ${s.entity_plural} with similar ${s.features.map((f) => f.label).join(", ")}.`
        : "Group similar records by their activity.",
      method: `K-Means, choosing 2–8 segments by silhouette score · needs at least 100 ${s?.entity_plural ?? "records"}`,
      action: "Run segmentation",
    };
  }
  const a = cat?.anomalies;
  return {
    title: a ? `Unusual ${a.entity_plural}` : "Anomaly detection",
    icon: ScanSearch,
    description: a
      ? `Find ${a.entity_plural} whose ${a.features.slice(0, 3).map((f) => f.label.toLowerCase()).join(", ")} differ markedly from the rest.`
      : "Find records that differ markedly from the rest.",
    method: `Isolation Forest on ${a?.features.length ?? "several"} measures · needs at least 50 ${a?.entity_plural ?? "records"}`,
    action: "Run anomaly detection",
  };
}

const KINDS: AnalysisKind[] = ["forecast", "segments", "anomalies"];

export function AnalysisSelector({ state }: { state: InsightsState }) {
  const { cat, selected, select, runs, inFlight, run, forecastOptions, setForecastOptions } = state;
  const meta = analysisMeta(selected, cat);
  const busyElsewhere = inFlight && inFlight.kind !== selected;
  const available = isAvailable(cat, selected);

  return (
    <section aria-label="Choose an analysis" className="space-y-4">
      <div role="group" aria-label="Analyses" className="stagger grid grid-cols-1 gap-3 md:grid-cols-3">
        {KINDS.map((k) => {
          const a = analysisMeta(k, cat);
          const last = runs.find((r) => r.kind === k);
          const active = k === selected;
          const ok = isAvailable(cat, k);
          return (
            <button
              key={k}
              type="button"
              aria-pressed={active}
              onClick={() => select(k)}
              className={`focus-ring lift group flex flex-col rounded-card border p-4 text-left ${
                active
                  ? "border-primary bg-surface shadow-raised ring-1 ring-primary"
                  : "border-line bg-surface shadow-card hover:border-line-strong"
              } ${ok ? "" : "opacity-60"}`}
            >
              <span className="flex items-center gap-2.5">
                <span className={`flex h-8 w-8 items-center justify-center rounded-control transition-[background-color,color,transform] duration-300 group-hover:scale-110 ${active ? "bg-primary text-white" : "bg-primary-soft text-primary"}`}>
                  <a.icon className="h-4 w-4" aria-hidden />
                </span>
                <span className="text-sm font-semibold text-ink">{a.title}</span>
              </span>
              <span className="mt-2 text-sm leading-snug text-ink-secondary">{a.description}</span>
              <span className="mt-3 text-2xs text-ink-muted">
                {!ok ? "Not available for this database"
                  : inFlight?.kind === k ? "Running…"
                  : last ? `Last run ${new Date(last.finishedAt).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })} · ${last.outcome.status === "ok" ? "completed" : "failed"}`
                  : "Not run yet"}
              </span>
            </button>
          );
        })}
      </div>

      <div className="card flex flex-wrap items-end justify-between gap-4 px-5 py-4">
        <div className="min-w-0 space-y-3">
          <p className="text-xs text-ink-muted">
            {available ? meta.method : "AutoInsight couldn't find suitable data in this database for this analysis."}
          </p>
          {selected === "forecast" && available && cat && (
            <div className="flex flex-wrap items-end gap-4">
              {cat.forecast.length > 1 && (
                <div>
                  <span id="fc-metric" className="mb-1 block text-xs font-medium text-ink-secondary">Forecast</span>
                  <div role="group" aria-labelledby="fc-metric" className="inline-flex flex-wrap rounded-control border border-line bg-surface-sunken p-0.5">
                    {cat.forecast.map((m) => (
                      <button key={m.id} type="button" aria-pressed={forecastOptions.metric === m.id}
                              onClick={() => setForecastOptions((o) => ({ ...o, metric: m.id }))}
                              className={`focus-ring rounded-[6px] px-3 py-1 text-xs font-medium transition-colors ${
                                forecastOptions.metric === m.id ? "bg-surface text-ink shadow-card" : "text-ink-muted hover:text-ink"
                              }`}>
                        {m.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div>
                <label htmlFor="fc-horizon" className="mb-1 block text-xs font-medium text-ink-secondary">Horizon</label>
                <select id="fc-horizon" value={forecastOptions.horizon}
                        onChange={(e) => setForecastOptions((o) => ({ ...o, horizon: Number(e.target.value) as ForecastHorizon }))}
                        className="focus-ring h-8 rounded-control border border-line-strong bg-surface px-2.5 pr-8 text-xs font-medium text-ink">
                  {FORECAST_HORIZONS.map((h) => <option key={h} value={h}>{h} months</option>)}
                </select>
              </div>
            </div>
          )}
          {busyElsewhere && (
            <p className="text-xs text-ink-muted" aria-live="polite">Another analysis is running. You can run this one when it finishes.</p>
          )}
        </div>
        <Button variant="primary" icon={Play} onClick={run} disabled={!!inFlight || !available} aria-busy={inFlight?.kind === selected}>
          {inFlight?.kind === selected ? "Running…" : meta.action}
        </Button>
      </div>
    </section>
  );
}
