// InsightsPage — run forecasting, segmentation and anomaly detection on the
// shown database and read the results. What each analysis measures comes from
// the database's insights catalog; every run is a real
// POST /api/db/{id}/insights/run and results are the model's own output.

import { CircleAlert, Database, RotateCcw } from "lucide-react";
import { AgentActivityIndicator } from "../components/AgentActivityIndicator";
import { AnalysisSelector, analysisMeta } from "../components/insights/AnalysisSelector";
import { AnomaliesResult } from "../components/insights/AnomaliesResult";
import { ForecastResult } from "../components/insights/ForecastResult";
import { RunHistory } from "../components/insights/RunHistory";
import { SegmentsResult } from "../components/insights/SegmentsResult";
import { PageContainer } from "../components/layout/PageContainer";
import { RichText } from "../components/RichText";
import { Button } from "../components/ui/Button";
import type { InsightsState } from "../hooks/useInsights";

interface Props {
  state: InsightsState;
  /** Period the database's records cover (from its profile), if known. */
  coverage: string | null;
  onAsk: (question: string) => void;
}

export function InsightsPage({ state, coverage, onAsk }: Props) {
  const { catalog } = state;
  return (
    <PageContainer>
      <div className="space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <p className="max-w-2xl text-sm text-ink-secondary">
            Analyze historical performance and explore predictive patterns in this database.
            Choose an analysis and run it — results come straight from the models.
          </p>
          {coverage && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-xs text-ink-secondary"
                  title="Analyses use all recorded data. These are historical records, not live activity.">
              <Database className="h-3.5 w-3.5 text-ink-muted" aria-hidden />
              Records: {coverage}
            </span>
          )}
        </header>

        {catalog.status === "loading" || catalog.status === "idle" ? (
          <div className="space-y-3" aria-busy="true">
            <p className="text-sm text-ink-muted" role="status">Working out which analyses fit this database…</p>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="card h-32 animate-pulse" />)}</div>
          </div>
        ) : catalog.status === "error" ? (
          <div role="alert" className="card px-5 py-4">
            <p className="text-sm font-semibold text-danger">The available analyses could not be loaded.</p>
            <p className="mt-1 text-sm text-ink-secondary">{catalog.message}</p>
            <Button className="mt-3" icon={RotateCcw} onClick={state.reloadCatalog}>Try again</Button>
          </div>
        ) : (
          <>
            {catalog.data.source === "generated" && (
              <p className="text-xs text-ink-muted">
                These analyses were set up automatically from this database's tables. Check the measures they use before relying on them.
              </p>
            )}
            <AnalysisSelector state={state} />
            <Workspace state={state} onAsk={onAsk} />
            <RunHistory state={state} />
          </>
        )}
      </div>
    </PageContainer>
  );
}

/**
 * The ML service's guard errors read e.g. "Forecast needs ≥24 monthly points,
 * got 10" (ml_service.py). Recognise them so the page can say plainly that
 * the data is insufficient — and only then.
 */
function parseShortfall(message: string): { needed: number; got: number; unit: string } | null {
  const m = /needs\s*≥\s*(\d+)\s+([a-z ]+?),\s*got\s+(\d+)/i.exec(message);
  return m ? { needed: Number(m[1]), unit: m[2].trim(), got: Number(m[3]) } : null;
}

function Workspace({ state, onAsk }: { state: InsightsState; onAsk: (q: string) => void }) {
  const { selected, inFlight, current, run, cat } = state;
  const meta = analysisMeta(selected, cat);

  let body;
  if (inFlight?.kind === selected) {
    body = (
      <div className="px-5 py-10">
        <AgentActivityIndicator variant="panel" label={`Running ${meta.title.toLowerCase()}`} showElapsed />
      </div>
    );
  } else if (!current) {
    body = (
      <div className="px-5 py-12 text-center">
        <meta.icon className="mx-auto h-8 w-8 text-ink-muted" aria-hidden />
        <p className="mt-3 text-sm font-medium text-ink">No {meta.title.toLowerCase()} results yet</p>
        <p className="mt-1 text-sm text-ink-muted">Run the analysis above to see results here.</p>
      </div>
    );
  } else if (current.outcome.status === "failed") {
    const o = current.outcome;
    const shortfall = parseShortfall(o.message);
    body = (
      <div className="px-5 py-6">
        <div role="alert" className="rounded-control border border-danger/25 bg-danger-soft px-4 py-3">
          <p className="flex items-center gap-1.5 text-sm font-semibold text-danger">
            <CircleAlert className="h-4 w-4" aria-hidden />
            The {meta.title.toLowerCase()} could not be completed
          </p>
          <RichText text={o.message} className="mt-1 !text-sm text-ink-secondary" />
          {shortfall && (
            <p className="mt-2 text-sm text-ink">
              There is not enough data for this analysis yet: it needs at least {shortfall.needed} {shortfall.unit},
              and {shortfall.got} {shortfall.got === 1 ? "is" : "are"} available. It will become possible as more records are added.
            </p>
          )}
        </div>
        <div className="mt-4">
          <Button icon={RotateCcw} onClick={run} disabled={!!inFlight}>Try again</Button>
        </div>
      </div>
    );
  } else {
    const { response, ml } = current.outcome;
    body = (
      <div className="px-5 py-5">
        {ml.technique === "forecast" && <ForecastResult response={response} summary={ml.summary} onAsk={onAsk} />}
        {ml.technique === "cluster" && <SegmentsResult response={response} summary={ml.summary} onAsk={onAsk} />}
        {ml.technique === "anomaly" && <AnomaliesResult response={response} summary={ml.summary} onAsk={onAsk} />}
      </div>
    );
  }

  return (
    <section aria-labelledby="workspace-heading" className="card overflow-hidden">
      <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line px-5 py-3">
        <h2 id="workspace-heading" className="text-base font-semibold text-ink">{meta.title} results</h2>
        {current && inFlight?.kind !== selected && (
          <span className="text-xs text-ink-muted">
            Run at {new Date(current.finishedAt).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}
            {" · "}took {Math.max(1, Math.round((current.finishedAt - current.startedAt) / 1000))}s
          </span>
        )}
      </header>
      {/* Keyed by what is shown so each state change fades in */}
      <div key={`${selected}-${inFlight?.kind === selected ? "running" : current?.finishedAt ?? "empty"}`} className="animate-fade-up">
        {body}
      </div>
    </section>
  );
}
