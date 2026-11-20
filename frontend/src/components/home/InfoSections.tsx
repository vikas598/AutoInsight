// Static homepage sections: the problem, the three-step workflow and the
// capability cards. Copy describes what AutoInsight actually does; every
// card opens the page that implements it.

import {
  ArrowRight, Bot, Clock, Database, HelpCircle, Layers, MessageSquareText,
  ScanSearch, ShieldCheck, TrendingDown, TrendingUp, Users, type LucideIcon,
} from "lucide-react";
import type { AnalysisKind } from "../../hooks/useInsights";
import { Reveal } from "../ui/Reveal";
import type { RouteId } from "../../navigation";

function SectionHeading({ eyebrow, title, id, center = false }: { eyebrow: string; title: string; id: string; center?: boolean }) {
  return (
    <div className={center ? "text-center" : ""}>
      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-primary">{eyebrow}</p>
      <h2 id={id} className="mt-2 text-2xl font-semibold tracking-tight text-ink sm:text-3xl">{title}</h2>
    </div>
  );
}

// ---------------------------------------------------------------------------

const CHALLENGES: { icon: LucideIcon; label: string }[] = [
  { icon: Layers, label: "Data spread across many tables and systems" },
  { icon: Clock, label: "Reports that take hours to put together" },
  { icon: TrendingDown, label: "Opportunities noticed too late" },
  { icon: HelpCircle, label: "Patterns that are hard to spot by eye" },
];

export function ChallengeSection() {
  return (
    <section aria-labelledby="challenge-heading" className="bg-surface">
      <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2">
        <Reveal className="reveal">
          <SectionHeading eyebrow="The challenge" id="challenge-heading" title="Plenty of data, not enough answers" />
          <p className="mt-4 max-w-lg text-base leading-relaxed text-ink-secondary">
            Every order, visit and transaction is recorded — but turning those records into clear answers usually
            means spreadsheets, manual queries and waiting on someone technical.
          </p>
        </Reveal>
        <Reveal as="ul" className="stagger grid grid-cols-1 gap-3 sm:grid-cols-2">
          {CHALLENGES.map(({ icon: Icon, label }) => (
            <li key={label} className="card lift group flex items-center gap-3 p-4">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-card bg-primary-soft transition-transform duration-300 group-hover:rotate-[-6deg] group-hover:scale-110">
                <Icon className="h-5 w-5 text-primary" aria-hidden />
              </span>
              <span className="text-sm font-medium text-ink">{label}</span>
            </li>
          ))}
        </Reveal>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

const STEPS: { icon: LucideIcon; title: string; body: string }[] = [
  {
    icon: Database,
    title: "Connect a database",
    body: "Pick a built-in demo or add any PostgreSQL database. AutoInsight reads it through a read-only connection and learns its tables.",
  },
  {
    icon: MessageSquareText,
    title: "Ask a question",
    body: "Type what you want to know in plain English — no SQL, no report builders.",
  },
  {
    icon: TrendingUp,
    title: "Review and act",
    body: "Get charts, forecasts and segments. Any proposed data change waits for your approval.",
  },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" aria-labelledby="how-heading" className="scroll-mt-16 border-y border-line bg-canvas">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <Reveal className="reveal">
          <SectionHeading center eyebrow="How AutoInsight works" id="how-heading" title="From your data to clear answers" />
        </Reveal>
        <Reveal as="ol" className="stagger mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
          {STEPS.map(({ icon: Icon, title, body }, i) => (
            <li key={title} className="group relative flex gap-4">
              <span className="relative flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-surface shadow-card ring-1 ring-line transition-[box-shadow,transform] duration-300 group-hover:scale-105 group-hover:ring-primary/40">
                <span aria-hidden className="absolute inset-0 animate-ping-soft rounded-full ring-2 ring-primary/30" style={{ animationDelay: `${i * 0.8}s` }} />
                <Icon className="h-5 w-5 text-primary" aria-hidden />
              </span>
              <div>
                <p className="text-xs font-semibold text-primary">Step {i + 1}</p>
                <h3 className="mt-0.5 text-base font-semibold text-ink">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-ink-secondary">{body}</p>
              </div>
            </li>
          ))}
        </Reveal>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

type Destination = { route: Exclude<RouteId, "insights"> } | { analysis: AnalysisKind };

const FEATURES: { icon: LucideIcon; title: string; body: string; to: Destination; action: string }[] = [
  { icon: Bot, title: "AI Analyst", body: "Ask questions about your business data in plain English and get answers with charts.", to: { route: "analyst" }, action: "Open the AI Analyst" },
  { icon: TrendingUp, title: "Forecasting", body: "Project the measures that matter — orders, revenue, appointments — from monthly history.", to: { analysis: "forecast" }, action: "Run a forecast" },
  { icon: Users, title: "Segmentation", body: "Group customers, patients or investors by how they behave.", to: { analysis: "segments" }, action: "Run a segmentation" },
  { icon: ScanSearch, title: "Anomaly detection", body: "Surface records with unusual values — prices, discounts, bills — for review.", to: { analysis: "anomalies" }, action: "Find unusual records" },
  { icon: ShieldCheck, title: "Controlled operations", body: "Review, approve or reject proposed data changes, with a full audit trail.", to: { route: "actions" }, action: "Open the Action Center" },
];

interface FeatureProps {
  onOpen: (route: RouteId) => void;
  onOpenAnalysis: (kind: AnalysisKind) => void;
}

export function FeatureGrid({ onOpen, onOpenAnalysis }: FeatureProps) {
  return (
    <section id="features" aria-labelledby="features-heading" className="scroll-mt-16 bg-surface">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <Reveal className="reveal">
          <SectionHeading center eyebrow="Key features" id="features-heading" title="Everything you need to make smarter decisions" />
        </Reveal>
        <Reveal as="ul" className="stagger mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {FEATURES.map(({ icon: Icon, title, body, to, action }) => (
            <li key={title}>
              <button
                type="button"
                onClick={() => ("route" in to ? onOpen(to.route) : onOpenAnalysis(to.analysis))}
                className="focus-ring lift group flex h-full w-full flex-col rounded-card border border-line bg-surface p-5 text-left shadow-card hover:border-primary/40 hover:bg-primary-soft/40"
              >
                <span className="flex h-10 w-10 items-center justify-center rounded-card bg-primary-soft transition-[transform,background-color] duration-300 group-hover:scale-110 group-hover:bg-primary/15">
                  <Icon className="h-5 w-5 text-primary" aria-hidden />
                </span>
                <span className="mt-4 text-base font-semibold text-ink">{title}</span>
                <span className="mt-1 text-sm leading-relaxed text-ink-secondary">{body}</span>
                <span className="mt-auto inline-flex items-center gap-1 pt-4 text-xs font-medium text-primary">
                  {action}
                  <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-1" aria-hidden />
                </span>
              </button>
            </li>
          ))}
        </Reveal>
      </div>
    </section>
  );
}
