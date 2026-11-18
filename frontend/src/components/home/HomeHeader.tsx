// HomeHeader — sticky top bar for the public homepage. Section links scroll
// within the page (plain #anchors would be read as routes by the hash
// router); the action opens the application.

import { ArrowRight, Gauge } from "lucide-react";

export interface SectionLink { id: string; label: string }

interface Props {
  sections: SectionLink[];
  onScrollTo: (id: string) => void;
  onOpenApp: () => void;
}

export function HomeHeader({ sections, onScrollTo, onOpenApp }: Props) {
  return (
    <header className="sticky top-0 z-30 animate-fade-down border-b border-white/10 bg-navy-950/85 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <button
          type="button"
          onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
          aria-label="AutoInsight — back to top"
          className="focus-ring-navy -m-1 flex items-center gap-2.5 rounded-control p-1"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-control bg-primary">
            <Gauge className="h-[18px] w-[18px] text-white" aria-hidden />
          </span>
          <span className="font-display text-lg font-semibold tracking-tight text-white">
            Auto<span className="text-[#60a5fa]">Insight</span>
          </span>
        </button>

        <nav aria-label="Homepage sections" className="hidden md:block">
          <ul className="flex items-center gap-1">
            {sections.map((s) => (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => onScrollTo(s.id)}
                  className="focus-ring-navy rounded-control px-3 py-2 text-sm text-navy-100 transition-colors hover:bg-white/5 hover:text-white"
                >
                  {s.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <button
          type="button"
          onClick={onOpenApp}
          className="focus-ring-navy inline-flex h-9 items-center gap-1.5 rounded-control bg-primary px-4 text-sm font-medium text-white shadow-card transition-colors hover:bg-primary-hover"
        >
          Open AutoInsight
          <ArrowRight className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </header>
  );
}
