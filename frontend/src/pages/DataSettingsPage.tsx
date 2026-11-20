// DataSettingsPage — Data Explorer (real schema, relationships, on-demand
// read-only samples) and Settings (read-only system status).

import { useState } from "react";
import { CircleAlert, RefreshCw } from "lucide-react";
import { SchemaBrowser } from "../components/data/SchemaBrowser";
import { SettingsPanel } from "../components/data/SettingsPanel";
import { PageContainer } from "../components/layout/PageContainer";
import { Button } from "../components/ui/Button";
import type { DataSettingsState } from "../hooks/useDataSettings";
import type { Load, OverviewState } from "../hooks/useOverview";
import { formatValue, longDate } from "../lib/format";
import type { SystemStatus } from "../types";

type Tab = "data" | "settings";

interface Props {
  state: DataSettingsState;
  /** Shared Overview data — supplies the sales date range. Null for
   *  databases without an Overview yet. */
  dataset: OverviewState | null;
}

export function DataSettingsPage({ state, dataset }: Props) {
  const [tab, setTab] = useState<Tab>("data");

  return (
    <PageContainer>
      <div className="space-y-6">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div role="tablist" aria-label="Data & Settings sections" className="inline-flex rounded-control border border-line bg-surface-sunken p-0.5">
            {([["data", "Data explorer"], ["settings", "Settings"]] as [Tab, string][]).map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                id={`tab-${id}`}
                aria-selected={tab === id}
                aria-controls={`panel-${id}`}
                onClick={() => setTab(id)}
                className={`focus-ring rounded-[6px] px-4 py-1.5 text-sm font-medium transition-colors ${
                  tab === id ? "bg-surface text-ink shadow-card" : "text-ink-muted hover:text-ink"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <Button size="sm" icon={RefreshCw} onClick={state.refresh} disabled={state.busy} aria-label="Refresh data and settings">
            {state.busy ? "Refreshing…" : "Refresh"}
          </Button>
        </header>

        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          {tab === "data" ? <DataExplorer state={state} dataset={dataset} /> : <SettingsTab state={state} />}
        </div>
      </div>
    </PageContainer>
  );
}

function ErrorCard({ title, message, onRetry }: { title: string; message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="card flex flex-wrap items-center justify-between gap-4 border-danger/30 px-5 py-4">
      <div className="flex items-start gap-3">
        <CircleAlert className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden />
        <div>
          <p className="text-sm font-semibold text-ink">{title}</p>
          <p className="text-sm text-ink-secondary">{message}</p>
        </div>
      </div>
      <Button icon={RefreshCw} onClick={onRetry}>Try again</Button>
    </div>
  );
}

function DataExplorer({ state, dataset }: Props) {
  const { schema, status } = state;

  return (
    <div className="space-y-4">
      <Overview schema={schema.status === "ready" ? schema.data : null} status={status} dataset={dataset} />

      {schema.status === "loading" || schema.status === "idle" ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]" aria-hidden>
          <div className="card h-80 animate-pulse" />
          <div className="card h-80 animate-pulse" />
        </div>
      ) : schema.status === "error" ? (
        <ErrorCard title="The database schema could not be loaded" message={schema.message} onRetry={state.refresh} />
      ) : schema.data.tables.length === 0 ? (
        <p className="card px-5 py-8 text-center text-sm text-ink-muted">The connected database has no tables.</p>
      ) : (
        <SchemaBrowser schema={schema.data} state={state} />
      )}
    </div>
  );
}

function Overview({ schema, status, dataset }: {
  schema: { table_count: number; total_rows: number } | null;
  status: Load<SystemStatus>;
  dataset: OverviewState | null;
}) {
  const db = status.status === "ready" ? status.data.database : null;
  const extent = dataset?.overview.status === "ready" ? dataset.overview.data.data_extent : null;

  const tiles: { label: string; value: string; hint: string }[] = [
    {
      label: "Connection",
      value: db ? (db.reachable ? "Connected" : "Not reachable") : status.status === "error" ? "Unknown" : "…",
      hint: db ? db.type : status.status === "error" ? "Status could not be loaded" : "Checking",
    },
    { label: "Tables", value: schema ? String(schema.table_count) : "…", hint: "In the connected schema" },
    {
      label: "Records",
      value: schema ? formatValue(schema.total_rows, "count") : "…",
      hint: "Counted when the server first read the schema",
    },
    dataset && dataset.overview.status !== "error" ? {
      label: "Latest record",
      value: extent ? longDate(extent.last) : dataset.overview.status === "ready" ? "—" : "…",
      hint: extent ? `${extent.noun.charAt(0).toUpperCase()}${extent.noun.slice(1)} from ${longDate(extent.first)} · historical data, not live`
        : dataset.overview.status === "ready" ? "No dated records" : "Loading",
    } : {
      label: "Access",
      value: db ? (db.writes_enabled ? "Read & approved changes" : "Read-only") : "…",
      hint: "Every query runs in a read-only transaction",
    },
  ];

  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-line bg-line md:grid-cols-4">
      {tiles.map((t) => (
        <div key={t.label} className="bg-surface px-4 py-3">
          <dt className="text-xs text-ink-muted">{t.label}</dt>
          <dd className="mt-0.5 text-lg font-semibold tabular-nums text-ink">{t.value}</dd>
          <dd className="text-2xs text-ink-muted">{t.hint}</dd>
        </div>
      ))}
    </dl>
  );
}

function SettingsTab({ state }: { state: DataSettingsState }) {
  const { status } = state;
  if (status.status === "loading" || status.status === "idle") {
    return <div className="grid grid-cols-1 gap-4 xl:grid-cols-2" aria-hidden>{[0, 1, 2, 3].map((i) => <div key={i} className="card h-48 animate-pulse" />)}</div>;
  }
  if (status.status === "error") {
    return <ErrorCard title="System status could not be loaded" message={status.message} onRetry={state.refresh} />;
  }
  return <SettingsPanel status={status.data} health={state.health} />;
}
