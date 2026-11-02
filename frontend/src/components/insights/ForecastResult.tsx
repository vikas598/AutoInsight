// ForecastResult — SARIMA/ARIMA forecast exactly as returned. Negative
// predictions or bounds are shown as-is and called out, never clipped.

import { ChartRenderer, chartCaption } from "../ChartRenderer";
import { formatINRShort, formatValue, isNumeric, monthLabel, type ValueKind } from "../../lib/format";
import type { ChatResponse, ForecastSummary } from "../../types";
import { Caveat, FollowUps, Interpretation, KeyFindings, SectionTitle, StatStrip } from "./ResultParts";

interface Row { month: string; actual: number | null; forecast: number | null; lower: number | null; upper: number | null }

interface Props {
  response: ChatResponse;
  summary: ForecastSummary;
  onAsk: (q: string) => void;
}

export function ForecastResult({ response, summary, onAsk }: Props) {
  const revenue = summary.metric === "revenue";
  const kind: ValueKind = revenue ? "currency" : "number";
  const fmt = (v: number) => (revenue ? formatINRShort(v) : formatValue(v, "number"));
  const unit = revenue ? "Revenue (₹)" : "Units sold";

  const rows = (response.chart_config?.data ?? []) as unknown as Row[];
  const history = rows.filter((r) => isNumeric(r.actual));
  const future = rows.filter((r) => isNumeric(r.forecast));
  const negative = future.filter((r) => (r.forecast ?? 0) < 0 || (r.lower ?? 0) < 0);

  const span = (rs: Row[]) => (rs.length ? `${monthLabel(rs[0].month)} – ${monthLabel(rs[rs.length - 1].month)}` : "—");

  return (
    <div className="space-y-6">
      {response.response && <KeyFindings text={response.response} />}

      <StatStrip stats={[
        { label: "Forecasting", value: unit, hint: span(future) },
        { label: "Model", value: summary.model.startsWith("SARIMA") ? "Seasonal ARIMA" : "ARIMA", hint: summary.model },
        { label: "History used", value: `${summary.n_training} months`, hint: span(history) },
        {
          label: "Typical error",
          value: revenue ? formatINRShort(summary.rmse) : `${formatValue(summary.rmse, "number")} units`,
          hint: "RMSE on past months",
        },
      ]} />

      {negative.length > 0 && (
        <Caveat>
          <p>
            <span className="font-medium">Below-zero lows in {negative.map((r) => monthLabel(r.month)).join(", ")}</span>
            <span className="text-ink-secondary"> — read these as “very low”; the model is uncertain with only {summary.n_training} months of history.</span>
          </p>
        </Caveat>
      )}

      <section className="card px-2 pb-3 pt-4 sm:px-3" aria-label="Forecast chart">
        <div className="px-3 pb-2"><SectionTitle sub={chartCaption(response.chart_config!) ?? undefined}>{unit}: recorded and forecast</SectionTitle></div>
        <ChartRenderer config={response.chart_config} forecastKind={kind} />
      </section>

      <section aria-label="Forecast values">
        <SectionTitle sub="With the likely (80%) range">Forecast by month</SectionTitle>
        <div className="card overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-surface-sunken text-xs text-ink-secondary">
              <tr>
                <th scope="col" className="px-4 py-2.5 text-left font-semibold">Month</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">Forecast</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">80% range — low</th>
                <th scope="col" className="px-4 py-2.5 text-right font-semibold">80% range — high</th>
              </tr>
            </thead>
            <tbody>
              {future.map((r) => (
                <tr key={r.month} className="border-t border-line/70">
                  <td className="whitespace-nowrap px-4 py-2.5 text-ink">{monthLabel(r.month)}</td>
                  <td className="whitespace-nowrap px-4 py-2.5 text-right font-medium tabular-nums text-ink">{fmt(r.forecast!)}</td>
                  {[r.lower, r.upper].map((v, i) => (
                    <td key={i} className={`whitespace-nowrap px-4 py-2.5 text-right tabular-nums ${isNumeric(v) && v < 0 ? "text-warning" : "text-ink-secondary"}`}>
                      {isNumeric(v) ? fmt(v) : "—"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Interpretation points={[
        <>Projects the past trend and yearly seasonality forward.</>,
        <>The actual value should land in the 80% range about 8 times in 10.</>,
        <>Typical error is measured on past months, so it isn’t a guarantee of accuracy.</>,
        <>Starts after {history.length ? monthLabel(history[history.length - 1].month) : "the last recorded month"}, not today; can’t foresee promotions or market changes.</>,
      ]} />

      <FollowUps onAsk={onAsk} questions={revenue
        ? ["Show monthly revenue for 2024 compared with 2023.", "Which months had the highest revenue in each year?", "Which vehicle models brought in the most revenue in 2024?"]
        : ["Show me the monthly sales trend.", "Which months had the most sales in each year?", "Which vehicle models sold the most in 2024?"]} />
    </div>
  );
}
