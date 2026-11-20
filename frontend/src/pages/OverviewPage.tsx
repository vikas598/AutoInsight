// OverviewPage — a database at a glance. Every figure comes from
// GET /api/db/{id}/dashboard/overview (deterministic SQL from the database's
// overview spec, no LLM; see backend/app/overview.py); recent activity from
// GET /api/audit. Key figures, trend, breakdowns and status are whatever the
// spec defines — sales and inventory for the dealership, orders and
// categories for the retailer, appointments and departments for the clinic…

import { BarChart3, CalendarRange, CircleAlert, Coins, Hash, History, Percent, RefreshCw, Users } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { SuggestedPrompt } from "../analystPrompts";
import { BreakdownCard } from "../components/dashboard/BreakdownCard";
import { InsightSuggestions } from "../components/dashboard/InsightSuggestions";
import { MetricCard, type MetricDelta } from "../components/dashboard/MetricCard";
import { RecentActivity } from "../components/dashboard/RecentActivity";
import { StatusCard } from "../components/dashboard/StatusCard";
import { TrendChart } from "../components/dashboard/TrendChart";
import { PageContainer } from "../components/layout/PageContainer";
import { Button } from "../components/ui/Button";
import type { OverviewState } from "../hooks/useOverview";
import { formatMeasure, formatValue, kindOfUnit, longDate } from "../lib/format";
import type { OverviewKpi, OverviewResponse, ReportingPeriod } from "../types";

/** Data whose latest record is older than this is labelled historical. */
const HISTORICAL_AFTER_DAYS = 60;

interface Props {
  state: OverviewState;
  /** Questions from the database's profile, for "Questions to explore". */
  prompts: readonly SuggestedPrompt[];
  onAsk: (question: string) => void;
}

export function OverviewPage({ state, prompts, onAsk }: Props) {
  const { overview, activity, busy, refresh, choosePeriod, shownPeriod } = state;
  const data = overview.status === "ready" ? overview.data : null;
  const loading = overview.status === "loading" || overview.status === "idle";
  const noun = data?.data_extent?.noun ?? "records";
  const periodLabel = data?.period ? periodText(data.period) : "";

  return (
    <PageContainer>
      <div className="space-y-6">
        <DashboardHeader data={data} busy={busy} shownPeriod={shownPeriod} onPeriod={choosePeriod} onRefresh={refresh} />

        {overview.status === "error" ? (
          <div role="alert" className="card flex flex-wrap items-center justify-between gap-4 border-danger/30 px-5 py-4">
            <div className="flex items-start gap-3">
              <CircleAlert className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden />
              <div>
                <p className="text-sm font-semibold text-ink">The dashboard could not be loaded</p>
                <p className="text-sm text-ink-secondary">{overview.message}</p>
              </div>
            </div>
            <Button icon={RefreshCw} onClick={refresh}>Try again</Button>
          </div>
        ) : (
          <>
            {data?.source === "derived" && (
              <p className="text-xs text-ink-muted">
                This is a basic overview worked out from the database's tables: record counts by period and month.
              </p>
            )}
            {data?.source === "generated" && (
              <p className="text-xs text-ink-muted">
                These figures were chosen automatically from this database's tables. Check their definitions (under each figure) before relying on them.
              </p>
            )}

            <KpiGrid data={data} loading={loading} />

            {loading ? (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3" aria-hidden>
                <div className="card h-[420px] animate-pulse bg-surface lg:col-span-2" />
                <div className="card h-[420px] animate-pulse bg-surface" />
              </div>
            ) : data && data.period ? (
              <div className="stagger grid grid-cols-1 gap-6 lg:grid-cols-3">
                {data.trend && (
                  <div className={`min-w-0 ${data.breakdowns.length ? "lg:col-span-2" : "lg:col-span-3"}`}>
                    <TrendChart trend={data.trend} periodLabel={periodLabel} noun={noun} />
                  </div>
                )}
                {data.breakdowns[0] && <BreakdownCard breakdown={data.breakdowns[0]} periodLabel={periodLabel} noun={noun} />}
              </div>
            ) : data ? (
              <p className="card px-5 py-8 text-center text-sm text-ink-muted">
                There are no {noun} yet, so trends and rankings are not available.
              </p>
            ) : null}

            <div className="stagger grid grid-cols-1 gap-6 lg:grid-cols-3">
              {data?.status ? <StatusCard status={data.status} periodLabel={periodLabel} />
                : data?.breakdowns[1] ? <BreakdownCard breakdown={data.breakdowns[1]} periodLabel={periodLabel} noun={noun} />
                : loading ? <div className="card h-72 animate-pulse" aria-hidden /> : null}
              <div className="min-w-0 lg:col-span-2">
                <RecentActivity activity={activity} />
              </div>
            </div>

            {data?.status && data.breakdowns[1] && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <BreakdownCard breakdown={data.breakdowns[1]} periodLabel={periodLabel} noun={noun} />
                {data.breakdowns[2] && <BreakdownCard breakdown={data.breakdowns[2]} periodLabel={periodLabel} noun={noun} />}
              </div>
            )}
          </>
        )}

        <InsightSuggestions prompts={prompts} onAsk={onAsk} />
      </div>
    </PageContainer>
  );
}

// ---------------------------------------------------------------------------

function periodText(p: ReportingPeriod): string {
  // end_exclusive is a calendar date; step back one day in UTC (timezone-safe)
  const [y, m, d] = p.end_exclusive.split("-").map(Number);
  const lastDay = new Date(Date.UTC(y, m - 1, d - 1)).toISOString().slice(0, 10);
  return `${longDate(p.start)} – ${longDate(lastDay)}`;
}

function DashboardHeader({ data, busy, shownPeriod, onPeriod, onRefresh }: {
  data: OverviewResponse | null;
  busy: boolean;
  shownPeriod: string | null;
  onPeriod: (id: string) => void;
  onRefresh: () => void;
}) {
  const last = data?.data_extent?.last;
  const historical = last ? (Date.now() - new Date(last).getTime()) / 86_400_000 > HISTORICAL_AFTER_DAYS : false;

  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
          <label htmlFor="period" className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-muted">
            <CalendarRange className="h-4 w-4" aria-hidden />
            Reporting period
          </label>
          <select
            id="period"
            value={shownPeriod ?? ""}
            onChange={(e) => onPeriod(e.target.value)}
            disabled={!data?.periods.length}
            className="focus-ring h-9 rounded-control border border-line-strong bg-surface px-3 pr-8 text-sm font-medium text-ink disabled:opacity-60"
          >
            {!data?.periods.length && <option value="">—</option>}
            {data?.periods.map((p) => (
              <option key={p.id} value={p.id}>{p.id === "all" ? `All data (${p.label})` : p.label}</option>
            ))}
          </select>
          {data?.period && (
            <span className="text-sm text-ink-secondary">
              {periodText(data.period)}
              {data.comparison && <span className="text-ink-muted"> · compared with {data.comparison.label}</span>}
            </span>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {historical && last && (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-warning/30 bg-warning-soft px-2.5 py-1 text-xs font-medium text-warning"
                title="These figures come from historical records, not live activity.">
            <History className="h-3.5 w-3.5" aria-hidden />
            Historical data · latest record {longDate(last)}
          </span>
        )}
        {data && (
          <span className="text-xs text-ink-muted" aria-live="polite">
            {busy ? "Refreshing…" : `Updated ${new Date(data.generated_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}`}
          </span>
        )}
        <Button size="sm" icon={RefreshCw} onClick={onRefresh} disabled={busy} aria-label="Refresh dashboard">
          Refresh
        </Button>
      </div>
    </header>
  );
}

// ---------------------------------------------------------------------------

function iconOf(k: OverviewKpi): LucideIcon {
  if (k.unit === "money") return Coins;
  if (k.unit === "ratio") return Percent;
  if (/customer|patient|investor|user|people|member/i.test(k.id + k.label)) return Users;
  return k.unit === "count" ? Hash : BarChart3;
}

function delta(k: OverviewKpi, comparison: ReportingPeriod | null): MetricDelta | null {
  if (!comparison || k.snapshot || k.value === null || k.previous === null || k.previous === 0) return null;
  return {
    pct: ((k.value - k.previous) / k.previous) * 100,
    against: `vs ${comparison.label} (${formatMeasure(k.previous, k.unit)})`,
    // A rising rate (e.g. no-shows) isn't necessarily good news
    polarity: k.unit === "ratio" ? "neutral" : "higher-is-better",
  };
}

function KpiGrid({ data, loading }: { data: OverviewResponse | null; loading: boolean }) {
  const kpis = data?.kpis ?? [];
  const cmp = data?.comparison ?? null;
  const noRecords = data && !data.period ? `No ${data.data_extent?.noun ?? "records"} yet` : null;
  const note = data?.comparison_unavailable_reason ?? null;

  if (loading) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => <MetricCard key={i} label="Loading" icon={Hash} value={null} loading />)}
      </div>
    );
  }
  return (
    <div className={`stagger grid grid-cols-1 gap-4 sm:grid-cols-2 ${kpis.length >= 5 ? "xl:grid-cols-5" : kpis.length === 3 ? "xl:grid-cols-3" : "xl:grid-cols-4"}`}>
      {kpis.map((k) => (
        <MetricCard
          key={k.id}
          label={k.label}
          icon={iconOf(k)}
          unavailable={k.snapshot ? null : noRecords}
          value={k.value != null ? formatMeasure(k.value, k.unit) : null}
          caption={[
            k.unit === "money" && k.value != null ? formatValue(k.value, kindOfUnit(k.unit)) : null,
            k.caption,
          ].filter(Boolean).join(" · ") || undefined}
          delta={delta(k, cmp)}
          deltaNote={k.snapshot ? "Current snapshot — not tied to the reporting period" : note}
        />
      ))}
    </div>
  );
}
