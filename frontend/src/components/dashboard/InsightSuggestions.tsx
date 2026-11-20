// InsightSuggestions — questions to explore next (not findings), from the
// database's profile. Each opens the AI Analyst and asks the question
// through the normal chat request.

import { ArrowRight } from "lucide-react";
import type { SuggestedPrompt } from "../../analystPrompts";
import { Reveal } from "../ui/Reveal";

interface Props {
  prompts: readonly SuggestedPrompt[];
  onAsk: (question: string) => void;
}

export function InsightSuggestions({ prompts, onAsk }: Props) {
  const items = prompts.slice(0, 5);
  if (!items.length) return null;

  return (
    <section aria-labelledby="explore-heading">
      <header className="mb-3">
        <h2 id="explore-heading" className="text-base font-semibold text-ink">Questions to explore</h2>
        <p className="text-xs text-ink-muted">Each opens the AI Analyst and answers the question from this database.</p>
      </header>
      <Reveal as="ul" className="stagger grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {items.map(({ category, question, icon: Icon }) => (
          <li key={question}>
            <button
              type="button"
              onClick={() => onAsk(question)}
              className="focus-ring lift group flex h-full w-full flex-col rounded-card border border-line bg-surface p-4 text-left shadow-card hover:border-primary/40 hover:bg-primary-soft/40"
            >
              <span className="inline-flex items-center gap-2 text-xs font-medium text-ink-muted">
                <Icon className="h-4 w-4 text-primary" aria-hidden />
                {category}
              </span>
              <span className="mt-2 text-sm font-medium leading-snug text-ink">{question}</span>
              <span className="mt-auto inline-flex items-center gap-1 pt-3 text-xs font-medium text-primary">
                Ask the analyst
                <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-1" aria-hidden />
              </span>
            </button>
          </li>
        ))}
      </Reveal>
    </section>
  );
}
