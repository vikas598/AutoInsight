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
    <header className="sticky top-0 z-30 animate-fade-down bg-paper font-herotext text-graphite">
      <div className="mx-auto flex h-16 max-w-[1520px] items-center justify-between gap-4 px-5 sm:px-10">
        <button
          type="button"
          onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
          aria-label="AutoInsight — back to top"
          className="focus-ring-paper -m-1 flex items-center gap-2.5 p-1"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-control bg-primary">
            <Gauge className="h-[18px] w-[18px] text-white" aria-hidden />
          </span>
          <span className="text-lg font-semibold tracking-tight">
            Auto<span className="text-primary-hover">Insight</span>
          </span>
        </button>

        <nav aria-label="Homepage sections" className="hidden flex-1 md:block">
          <ul className="flex items-center justify-evenly">
            {sections.map((s) => (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => onScrollTo(s.id)}
                  className="focus-ring-paper px-3 py-2 text-sm font-semibold underline-offset-4 hover:underline"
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
          className="focus-ring-paper group inline-flex h-11 items-center gap-1.5 text-sm font-semibold text-primary-hover"
        >
          Open AutoInsight
          <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden />
        </button>
      </div>
    </header>
  );
}
