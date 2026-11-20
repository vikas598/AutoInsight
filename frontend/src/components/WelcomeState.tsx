// WelcomeState — first screen of an empty conversation. Every suggestion
// submits a real request; nothing here is a pre-baked result.

import { ArrowUpRight } from "lucide-react";
import type { AnalystGuide } from "../analystPrompts";

interface Props {
  onAsk: (question: string) => void;
  disabled: boolean;
  guide: AnalystGuide;
  /** Whether data changes are possible on this database. */
  writesEnabled: boolean;
}

export function WelcomeState({ onAsk, disabled, guide, writesEnabled }: Props) {
  return (
    <section aria-labelledby="welcome-heading" className="stagger mx-auto max-w-3xl py-6 sm:py-10">
      <p className="eyebrow">AI Analyst</p>
      <h2 id="welcome-heading" className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-[1.75rem]">
        What would you like to know about {guide.about}?
      </h2>
      <p className="mt-2 max-w-2xl text-[0.9375rem] leading-relaxed text-ink-secondary">
        {guide.blurb}{" "}
        {writesEnabled
          ? "Proposed data changes always pass safety checks, and risky ones wait for your approval."
          : "This database is connected read-only, so data can't be changed."}
      </p>
      {guide.coverage && <p className="mt-3 text-xs text-ink-muted">Records available: {guide.coverage}</p>}

      {guide.prompts.length > 0 && <h3 className="eyebrow mt-8">Try a question</h3>}
      <ul className="stagger mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {guide.prompts.map(({ category, question, icon: Icon }) => (
          <li key={question}>
            <button
              type="button"
              onClick={() => onAsk(question)}
              disabled={disabled}
              className="focus-ring lift group flex h-full w-full flex-col rounded-card border border-line bg-surface p-4 text-left shadow-card hover:border-primary/40 hover:bg-primary-soft/40 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <span className="flex w-full items-center justify-between">
                <span className="inline-flex items-center gap-2 text-xs font-medium text-ink-muted">
                  <Icon className="h-4 w-4 text-primary" aria-hidden />
                  {category}
                </span>
                <ArrowUpRight
                  className="h-4 w-4 -translate-x-1 translate-y-1 text-primary opacity-0 transition-[opacity,transform] duration-200 group-hover:translate-x-0 group-hover:translate-y-0 group-hover:opacity-100 group-focus-visible:translate-x-0 group-focus-visible:translate-y-0 group-focus-visible:opacity-100"
                  aria-hidden
                />
              </span>
              <span className="mt-2 text-sm font-medium leading-snug text-ink">{question}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
