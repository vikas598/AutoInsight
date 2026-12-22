// GateTrack — where a data change is in the safety pipeline. The one device
// used wherever a change can be stopped: chat, Action Center, homepage.

import { Check, Pause, X } from "lucide-react";

export type GateOutcome = "waiting" | "blocked" | "passed";

const STEPS = ["Proposed", "Safety checks", "Admin approval", "Applied to database"];

/** Index of the step the change is stopped at; STEPS.length when it went through. */
const STOP: Record<GateOutcome, number> = { waiting: 2, blocked: 1, passed: STEPS.length };

export function GateTrack({ outcome, labels = STEPS }: { outcome: GateOutcome; labels?: string[] }) {
  const stop = STOP[outcome];
  return (
    <ol className="grid grid-cols-4 gap-1.5">
      {labels.map((label, i) => {
        const done = i < stop;
        const here = i === stop;
        const bar = done ? "bg-graphite" : here ? (outcome === "blocked" ? "bg-danger" : "bg-warning") : "bg-line";
        const tone = here ? (outcome === "blocked" ? "font-semibold text-danger" : "font-semibold text-warning")
          : done ? "text-ink" : "text-ink-muted";
        const Icon = done ? Check : here ? (outcome === "blocked" ? X : Pause) : null;
        return (
          <li key={label} aria-current={here ? "step" : undefined} className="min-w-0">
            <span aria-hidden className={`block h-1.5 rounded-full ${bar}`} />
            <span className={`mt-1.5 flex items-start gap-1 text-2xs leading-tight sm:text-xs ${tone}`}>
              {Icon && <Icon className="mt-px hidden h-3 w-3 shrink-0 sm:block" aria-hidden />}
              <span>
                {label}
                <span className="sr-only">{done ? ": done" : here ? ": stopped here" : ": not reached"}</span>
              </span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
