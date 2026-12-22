// ChangeGate — the homepage demo: pick a request and see what the safety
// pipeline does with it. The examples are fixed illustrations of the rules in
// backend/app/services/safety_pipeline.py; nothing is sent anywhere.

import { useState } from "react";
import { ArrowRight } from "lucide-react";
import type { RouteId } from "../../navigation";
import { GateTrack, type GateOutcome } from "../GateTrack";

const EXAMPLES: { ask: string; sql: string; outcome: GateOutcome; verdict: string; detail: string }[] = [
  {
    ask: "Delete all sales older than 2023",
    sql: "DELETE FROM sales\n WHERE sale_date < '2023-01-01';",
    outcome: "waiting",
    verdict: "Held for approval",
    detail: "You see the rows that would be deleted. The database stays as it is until an admin approves.",
  },
  {
    ask: "Raise prices in category A by 5%",
    sql: "UPDATE items\n   SET price = price * 1.05\n WHERE category = 'A';",
    outcome: "waiting",
    verdict: "Held for approval",
    detail: "A change across many rows is scored as risky, so it waits for an admin.",
  },
  {
    ask: "Drop the sales table",
    sql: "DROP TABLE sales;",
    outcome: "blocked",
    verdict: "Blocked",
    detail: "Statements that change the structure of the database are refused. Nobody can approve them.",
  },
];

export function ChangeGate({ onOpen }: { onOpen: (route: RouteId) => void }) {
  const [index, setIndex] = useState(0);
  const example = EXAMPLES[index];

  return (
    <section id="approval" aria-labelledby="gate-heading" className="scroll-mt-16 bg-graphite px-5 py-20 text-paper sm:px-10 lg:py-28">
      <div className="mx-auto max-w-6xl">
        <h2 id="gate-heading" className="max-w-4xl font-hero text-4xl font-bold leading-[1.05] sm:text-6xl">
          Nothing risky changes without a yes.
        </h2>
        <p className="mt-5 max-w-xl text-lg text-paper/75">Try a request and see where it stops.</p>

        <div className="mt-10 grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <fieldset className="space-y-2">
            <legend className="sr-only">Example requests</legend>
            {EXAMPLES.map((e, i) => (
              <label
                key={e.ask}
                className={`flex min-h-[3.25rem] cursor-pointer items-center rounded-control border px-4 py-3 text-base font-semibold transition-colors focus-within:ring-2 focus-within:ring-focus ${
                  i === index ? "border-paper bg-paper text-graphite" : "border-paper/25 hover:border-paper/60"
                }`}
              >
                <input type="radio" name="gate-example" className="sr-only" checked={i === index} onChange={() => setIndex(i)} />
                “{e.ask}”
              </label>
            ))}
          </fieldset>

          <div className="rounded-card bg-surface p-5 text-ink sm:p-7">
            <GateTrack outcome={example.outcome} />
            <div aria-live="polite">
              <p className={`mt-7 font-hero text-3xl font-bold sm:text-4xl ${example.outcome === "blocked" ? "text-danger" : "text-warning"}`}>
                {example.verdict}
              </p>
              <p className="mt-2 text-base text-ink-secondary">{example.detail}</p>
            </div>
            <pre className="mt-5 overflow-x-auto rounded-control bg-navy-950 p-4 font-mono text-xs leading-relaxed text-navy-100">{example.sql}</pre>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-ink-muted">Illustration. Nothing runs from this page.</p>
              <button
                type="button"
                onClick={() => onOpen("actions")}
                className="focus-ring group inline-flex min-h-[2.75rem] items-center gap-2 text-sm font-semibold text-primary-hover underline-offset-4 hover:underline"
              >
                Open the Action Center
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden />
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
