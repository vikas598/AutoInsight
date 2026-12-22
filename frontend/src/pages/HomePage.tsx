// HomePage — the public entry point (#/ and any unknown address). Sits
// outside the app frame and makes no API requests.

import { useEffect } from "react";
import { HomeHeader, type SectionLink } from "../components/home/HomeHeader";
import { Hero } from "../components/home/Hero";
import { ChangeGate } from "../components/home/ChangeGate";
import { DashboardPreview } from "../components/home/DashboardPreview";
import { FeatureRows } from "../components/home/FeatureRows";
import { FinalCta, HowItWorks } from "../components/home/ClosingSections";
import type { AnalysisKind } from "../hooks/useInsights";
import type { RouteId } from "../navigation";

const SECTIONS: SectionLink[] = [
  { id: "approval", label: "Approvals" },
  { id: "features", label: "Features" },
  { id: "how-it-works", label: "How it works" },
];

interface Props {
  onOpen: (route: RouteId) => void;
  onOpenAnalysis: (kind: AnalysisKind) => void;
}

export function HomePage({ onOpen, onOpenAnalysis }: Props) {
  useEffect(() => { window.scrollTo(0, 0); }, []);

  const scrollTo = (id: string) => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(id)?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  };

  return (
    <div className="min-h-dvh bg-paper font-herotext text-graphite">
      <HomeHeader sections={SECTIONS} onScrollTo={scrollTo} onOpenApp={() => onOpen("overview")} />
      <main>
        <Hero />
        <ChangeGate onOpen={onOpen} />
        <DashboardPreview />
        <FeatureRows onOpen={onOpen} onOpenAnalysis={onOpenAnalysis} />
        <HowItWorks />
        <FinalCta onOpen={onOpen} />
      </main>
      <footer className="border-t border-graphite/15 px-4 py-6 text-center text-xs text-graphite/70">
        AutoInsight — AI data analyst for any PostgreSQL database
      </footer>
    </div>
  );
}
