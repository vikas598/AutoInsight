// The end of the homepage: the three-step workflow and the closing
// call-to-action.

import { ArrowRight } from "lucide-react";
import type { RouteId } from "../../navigation";
import { Reveal } from "../ui/Reveal";

const STEPS = [
  { title: "Connect a database", body: "Pick a built-in demo or add any PostgreSQL database. AutoInsight reads it through a read-only connection and learns its tables." },
  { title: "Ask a question", body: "Type what you want to know in plain English." },
  { title: "Review and act", body: "Get charts, forecasts and segments. Any proposed data change waits for your approval." },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" aria-labelledby="how-heading" className="scroll-mt-16 border-t border-graphite/15 px-5 py-20 sm:px-10">
      <div className="mx-auto max-w-6xl">
        <h2 id="how-heading" className="text-center font-hero text-3xl font-bold sm:text-4xl">Up and running in three steps</h2>
        <Reveal as="ol" className="stagger mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
          {STEPS.map(({ title, body }, i) => (
            <li key={title} className="rounded-2xl border border-graphite/15 bg-surface p-6">
              <span aria-hidden className="flex h-10 w-10 items-center justify-center rounded-full bg-primary-hover font-hero text-base font-bold text-white">{i + 1}</span>
              <h3 className="mt-4 text-lg font-semibold">{title}</h3>
              <p className="mt-2 text-base leading-relaxed text-graphite/75">{body}</p>
            </li>
          ))}
        </Reveal>
      </div>
    </section>
  );
}

export function FinalCta({ onOpen }: { onOpen: (route: RouteId) => void }) {
  return (
    <section aria-labelledby="cta-heading" className="border-t border-graphite/15 px-5 py-24 sm:px-10">
      <Reveal className="stagger mx-auto max-w-3xl text-center">
        <h2 id="cta-heading" className="font-hero text-4xl font-bold leading-tight sm:text-5xl">
          Ready to turn your data into decisions?
        </h2>
        <p className="mt-4 text-lg text-graphite/75">Open AutoInsight and see what your data can tell you.</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <button
            type="button"
            onClick={() => onOpen("overview")}
            className="focus-ring-paper group inline-flex h-12 items-center gap-2 rounded-full bg-primary-hover px-6 text-base font-semibold text-white transition-colors hover:bg-graphite"
          >
            Open AutoInsight
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden />
          </button>
          <button
            type="button"
            onClick={() => onOpen("analyst")}
            className="focus-ring-paper inline-flex h-12 items-center rounded-full border border-graphite/30 px-6 text-base font-semibold transition-colors hover:border-graphite"
          >
            Ask the AI Analyst
          </button>
        </div>
      </Reveal>
    </section>
  );
}
