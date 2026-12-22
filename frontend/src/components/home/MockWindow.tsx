// MockWindow — the app-window frame around each homepage preview.

import type { ReactNode } from "react";

export function MockWindow({ title, children, className = "" }: { title: string; children: ReactNode; className?: string }) {
  return (
    <div className={`overflow-hidden rounded-2xl border border-graphite/15 bg-surface shadow-[0_24px_60px_-32px_rgb(39_38_37/0.35)] ${className}`}>
      <div className="flex items-center gap-3 border-b border-graphite/10 bg-paper/50 px-4 py-2.5">
        <span aria-hidden className="flex gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-graphite/20" />
          <span className="h-2.5 w-2.5 rounded-full bg-graphite/20" />
          <span className="h-2.5 w-2.5 rounded-full bg-primary" />
        </span>
        <span className="truncate rounded-md bg-graphite/[0.06] px-2.5 py-1 text-xs font-medium text-graphite/70">{title}</span>
      </div>
      {children}
    </div>
  );
}
