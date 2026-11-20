// useInsights — the Insights & Forecasts page for one database.
//
// * The catalog (GET /api/db/{id}/insights) says which analyses this database
//   supports and what they measure (metric names, entities, units): curated
//   for the built-in databases, proposed by the LLM for databases added by URI.
// * Each run is one POST /api/db/{id}/insights/run; the response is checked
//   against the analysis that was asked for before anything is shown.
// * One instance per database, so each keeps its own run history (in memory
//   for this browser tab).

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { dbApi, errorMessage } from "../api";
import type { ChatResponse, InsightsCatalog, MLResult } from "../types";
import type { Load } from "./useOverview";

export type AnalysisKind = "forecast" | "segments" | "anomalies";
export const FORECAST_HORIZONS = [3, 6, 12] as const;
export type ForecastHorizon = (typeof FORECAST_HORIZONS)[number];

export interface ForecastOptions { metric: string | null; horizon: ForecastHorizon }

const TECHNIQUE: Record<AnalysisKind, MLResult["technique"]> = {
  forecast: "forecast",
  segments: "cluster",
  anomalies: "anomaly",
};

export type RunOutcome =
  | { status: "ok"; response: ChatResponse; ml: MLResult }
  | { status: "failed"; message: string; response?: ChatResponse };

export interface AnalysisRun {
  id: string;
  kind: AnalysisKind;
  /** What was run, in words ("Number of orders · next 3 months"). */
  description: string;
  forecast?: ForecastOptions;
  startedAt: number;
  finishedAt: number;
  outcome: RunOutcome;
}

/** Check that the server ran the analysis we asked for and returned its result. */
function interpret(kind: AnalysisKind, res: ChatResponse): RunOutcome {
  if (res.status === "error") {
    return { status: "failed", response: res, message: res.response || res.error || "The analysis could not be completed." };
  }
  const ml = res.ml_result;
  if (!ml || ml.technique !== TECHNIQUE[kind] || !ml.summary) {
    return {
      status: "failed",
      response: res,
      message: "The server did not return the expected analysis result, so nothing is shown. Try running it again.",
    };
  }
  return { status: "ok", response: res, ml };
}

export function isAvailable(catalog: InsightsCatalog | null, kind: AnalysisKind): boolean {
  if (!catalog) return false;
  return kind === "forecast" ? catalog.forecast.length > 0 : catalog[kind] !== null;
}

export function useInsights(connectionId: string, enabled = true) {
  const db = useMemo(() => dbApi(connectionId), [connectionId]);
  const [catalog, setCatalog] = useState<Load<InsightsCatalog>>({ status: "idle" });
  const [selected, setSelected] = useState<AnalysisKind>("forecast");
  const [forecastOptions, setForecastOptions] = useState<ForecastOptions>({ metric: null, horizon: 3 });
  const [inFlight, setInFlight] = useState<{ kind: AnalysisKind } | null>(null);
  const [runs, setRuns] = useState<AnalysisRun[]>([]);         // newest first
  const [viewing, setViewing] = useState<Partial<Record<AnalysisKind, string>>>({});
  const [reloadKey, setReloadKey] = useState(0);
  const loaded = useRef<number | null>(null);

  useEffect(() => {
    if (!enabled || loaded.current === reloadKey) return;
    loaded.current = reloadKey;
    const ctrl = new AbortController();
    let done = false;
    setCatalog({ status: "loading" });
    db.insights(ctrl.signal)
      .then((data) => {
        setCatalog({ status: "ready", data, refreshing: false });
        // Default to the first analysis this database supports, and its first metric
        setForecastOptions((o) => ({ ...o, metric: o.metric && data.forecast.some((m) => m.id === o.metric) ? o.metric : data.forecast[0]?.id ?? null }));
        setSelected((k) => (isAvailable(data, k) ? k : (["forecast", "segments", "anomalies"] as AnalysisKind[]).find((x) => isAvailable(data, x)) ?? k));
      })
      .catch((e) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        loaded.current = null;
        setCatalog({ status: "error", message: errorMessage(e) });
      })
      .finally(() => { done = true; });
    return () => {
      if (!done) { ctrl.abort(); if (loaded.current === reloadKey) loaded.current = null; }
    };
  }, [db, enabled, reloadKey]);

  const cat = catalog.status === "ready" ? catalog.data : null;

  const describe = useCallback((kind: AnalysisKind, f: ForecastOptions): string => {
    if (kind === "forecast") {
      const label = cat?.forecast.find((m) => m.id === f.metric)?.label ?? "Forecast";
      return `${label} · next ${f.horizon} months`;
    }
    const part = kind === "segments" ? cat?.segments : cat?.anomalies;
    return kind === "segments" ? `Group ${part?.entity_plural ?? "records"}` : `Find unusual ${part?.entity_plural ?? "records"}`;
  }, [cat]);

  const run = useCallback(async () => {
    if (inFlight || !isAvailable(cat, selected)) return;       // no duplicate submissions
    const kind = selected;
    const forecast = kind === "forecast" ? forecastOptions : undefined;
    const startedAt = Date.now();
    setInFlight({ kind });

    let outcome: RunOutcome;
    try {
      outcome = interpret(kind, await db.runInsight(kind, forecastOptions.metric, forecastOptions.horizon));
    } catch (e) {
      outcome = { status: "failed", message: errorMessage(e) };
    }

    const entry: AnalysisRun = {
      id: crypto.randomUUID(), kind, description: describe(kind, forecastOptions), forecast,
      startedAt, finishedAt: Date.now(), outcome,
    };
    setRuns((r) => [entry, ...r]);
    setViewing((v) => ({ ...v, [kind]: entry.id }));
    setInFlight(null);
  }, [cat, db, describe, inFlight, selected, forecastOptions]);

  const show = useCallback((id: string) => {
    const r = runs.find((x) => x.id === id);
    if (!r) return;
    setSelected(r.kind);
    setViewing((v) => ({ ...v, [r.kind]: id }));
  }, [runs]);

  const current = runs.find((r) => r.id === viewing[selected]) ?? null;

  return {
    catalog, cat, reloadCatalog: () => setReloadKey((k) => k + 1),
    selected, select: setSelected,
    forecastOptions, setForecastOptions,
    inFlight, run,
    runs, current, show,
  };
}

export type InsightsState = ReturnType<typeof useInsights>;
