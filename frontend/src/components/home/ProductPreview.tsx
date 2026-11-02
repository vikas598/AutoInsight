// ProductPreview — a framed, live preview of the Overview dashboard, built
// from the existing dashboard components and the one aggregated request
// (GET /api/dashboard/overview, deterministic SQL — no LLM). When that data
// isn't available the frame shows no figures at all, never placeholders
// that could pass for real numbers.

import { ArrowRight, CarFront, Database, IndianRupee, ReceiptIndianRupee, RefreshCw } from "lucide-react";
import { MetricCard } from "../dashboard/MetricCard";
import { SalesTrendChart } from "../dashboard/SalesTrendChart";
import { VehiclePerformance } from "../dashboard/VehiclePerformance";
import { Button } from "../ui/Button";
import type { OverviewState } from "../../hooks/useOverview";
import { formatINRShort, formatValue, longDate } from "../../lib/format";
import { NAV_ITEMS, type RouteId } from "../../navigation";

interface Props {
  preview: OverviewState;
  onOpen: (route: RouteId) => void;
}

export function ProductPreview({ preview, onOpen }: Props) {
  const o = preview.overview;
  const data = o.status === "ready" && o.data.period ? o.data : null;
  const loading = o.status === "loading" || o.status === "idle";
  const k = data?.kpis;
  const extent = data?.data_extent;

  return (
    <section id="preview" aria-labelledby="preview-heading" className="scroll-mt-16 border-t border-line bg-canvas">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-primary">Product preview</p>
          <h2 id="preview-heading" className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">See AutoInsight in action</h2>
          <p className="mx-auto mt-3 max-w-2xl text-sm text-ink-secondary">
            {data && extent
              ? <>Live figures from your connected database — historical records from {longDate(extent.first_sale_date)} to {longDate(extent.last_sale_date)}, not current activity.</>
              : "A preview of the Overview dashboard, filled with figures from your connected database."}
          </p>
        </div>

        {/* App window frame */}
        <div className="mt-10 overflow-hidden rounded-card border border-line bg-surface shadow-raised lg:grid lg:grid-cols-[13rem_minmax(0,1fr)]">
          <nav aria-label="Open a page" className="hidden bg-navy-950 p-3 lg:block">
            <ul className="space-y-1">
              {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
                <li key={id}>
                  <button
                    type="button"
                    onClick={() => onOpen(id)}
                    className={`focus-ring-navy flex w-full items-center gap-2.5 rounded-control px-3 py-2 text-left text-sm transition-colors ${
                      id === "overview" ? "bg-navy-800 text-white" : "text-navy-300 hover:bg-navy-900 hover:text-white"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden />
                    {label}
                  </button>
                </li>
              ))}
            </ul>
          </nav>

          <div className="min-w-0 bg-canvas p-4 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold text-ink">Overview</h3>
                {data && (
                  <p className="text-xs text-ink-muted">Reporting period {data.period!.label} · the latest year with sales on record</p>
                )}
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1 text-xs text-ink-secondary">
                <Database className="h-3.5 w-3.5 text-ink-muted" aria-hidden />
                {data ? "Live from your database" : loading ? "Loading live figures…" : "Live figures unavailable"}
              </span>
            </div>

            {data && k ? (
              <div className="mt-4 space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <MetricCard label="Total revenue" icon={IndianRupee}
                              value={k.total_revenue.value != null ? formatINRShort(k.total_revenue.value) : null}
                              caption="Sum of sale prices, net of discounts" />
                  <MetricCard label="Units sold" icon={CarFront}
                              value={k.units_sold.value != null ? formatValue(k.units_sold.value, "count") : null}
                              caption="Number of recorded sales" />
                  <MetricCard label="Average sale value" icon={ReceiptIndianRupee}
                              value={k.average_sale_value.value != null ? formatINRShort(k.average_sale_value.value) : null}
                              caption="Total revenue ÷ units sold" />
                </div>
                <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
                  <div className="min-w-0 xl:col-span-3">
                    <SalesTrendChart monthly={data.monthly} periodLabel={data.period!.label} />
                  </div>
                  <div className="min-w-0 xl:col-span-2">
                    <VehiclePerformance models={data.top_models.slice(0, 5)} periodLabel={data.period!.label} />
                  </div>
                </div>
              </div>
            ) : loading ? (
              <div className="mt-4 space-y-4" aria-hidden>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="card h-32 animate-pulse" />)}</div>
                <div className="card h-72 animate-pulse" />
              </div>
            ) : (
              <div className="mt-4 rounded-card border border-dashed border-line-strong bg-surface px-6 py-12 text-center">
                <p className="text-sm font-medium text-ink">Live figures appear here when the AutoInsight server is running.</p>
                <p className="mx-auto mt-1 max-w-md text-xs text-ink-muted">
                  {o.status === "error" ? o.message : "There are no sales records to preview yet."}
                </p>
                {o.status === "error" && (
                  <div className="mt-4"><Button size="sm" icon={RefreshCw} onClick={preview.refresh}>Try again</Button></div>
                )}
              </div>
            )}

            <div className="mt-5 flex justify-end">
              <Button variant="primary" size="sm" icon={ArrowRight} onClick={() => onOpen("overview")}>
                Open the full Overview
              </Button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
