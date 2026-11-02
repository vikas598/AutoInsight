// HomePage — the public entry point (#/ and any unknown address). Sits
// outside the app frame. Its only API request is the Overview aggregates
// used by the live preview, shared with (and cached for) the Overview page.

import { useEffect } from "react";
import { ArrowRight } from "lucide-react";
import { HomeHeader, type SectionLink } from "../components/home/HomeHeader";
import { Hero } from "../components/home/Hero";
import { HOME_IMAGES } from "../components/home/homeImages";
import { ChallengeSection, FeatureGrid, HowItWorks } from "../components/home/InfoSections";
import { ProductPreview } from "../components/home/ProductPreview";
import type { AnalysisKind } from "../hooks/useInsights";
import type { OverviewState } from "../hooks/useOverview";
import type { RouteId } from "../navigation";

const SECTIONS: SectionLink[] = [
  { id: "features", label: "Features" },
  { id: "how-it-works", label: "How it works" },
  { id: "preview", label: "Preview" },
];

interface Props {
  preview: OverviewState;
  onOpen: (route: RouteId) => void;
  onOpenAnalysis: (kind: AnalysisKind) => void;
}

export function HomePage({ preview, onOpen, onOpenAnalysis }: Props) {
  useEffect(() => { window.scrollTo(0, 0); }, []);

  const scrollTo = (id: string) => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    document.getElementById(id)?.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
  };

  return (
    <div className="min-h-dvh bg-canvas">
      <HomeHeader sections={SECTIONS} onScrollTo={scrollTo} onOpenApp={() => onOpen("overview")} />
      <main>
        <Hero onExplore={() => onOpen("overview")} onHowItWorks={() => scrollTo("how-it-works")} />
        <ChallengeSection />
        <HowItWorks />
        <FeatureGrid onOpen={onOpen} onOpenAnalysis={onOpenAnalysis} />
        <ProductPreview preview={preview} onOpen={onOpen} />
        <FinalCta onOpen={onOpen} />
      </main>
      <footer className="bg-navy-950 px-4 py-6 text-center text-xs text-navy-300">
        AutoInsight — AI data analyst for automobile dealerships
      </footer>
    </div>
  );
}

function FinalCta({ onOpen }: { onOpen: (route: RouteId) => void }) {
  const photo = HOME_IMAGES.cta;
  return (
    <section aria-labelledby="cta-heading" className="relative isolate overflow-hidden border-b border-white/10 bg-navy-950 text-white">
      {photo && <img src={photo.src} alt={photo.alt} className="absolute inset-0 -z-20 h-full w-full object-cover object-right" />}
      <div aria-hidden className={`absolute inset-0 -z-10 ${photo
        ? "bg-gradient-to-r from-navy-950 via-navy-950/85 to-navy-950/20"
        : "bg-[radial-gradient(ellipse_at_85%_50%,rgb(37_99_235/0.3),transparent_55%)]"}`} />
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-4 py-14 sm:px-6">
        <div className="max-w-xl">
          <h2 id="cta-heading" className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Ready to turn your dealership data into decisions?
          </h2>
          <p className="mt-2 text-navy-100">Open AutoInsight and see what your data can tell you.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => onOpen("overview")}
            className="focus-ring-navy inline-flex h-11 items-center gap-2 rounded-control bg-primary px-5 text-sm font-semibold text-white shadow-raised transition-colors hover:bg-primary-hover"
          >
            Open AutoInsight
            <ArrowRight className="h-4 w-4" aria-hidden />
          </button>
          <button
            type="button"
            onClick={() => onOpen("analyst")}
            className="focus-ring-navy inline-flex h-11 items-center rounded-control border border-white/25 px-5 text-sm font-semibold text-white transition-colors hover:bg-white/5"
          >
            Ask the AI Analyst
          </button>
        </div>
      </div>
    </section>
  );
}
