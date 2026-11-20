// DatabaseSwitcher — topbar control showing which database the page is on,
// with a menu to switch to another connected database or manage the list.

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Settings2 } from "lucide-react";
import type { Connection } from "../../types";
import { DbDot } from "./DbBadge";

interface Props {
  current: Connection | null;
  /** Fallback label while the list loads or for an unknown id. */
  currentId: string;
  connected: Connection[];
  onSwitch: (id: string) => void;
  onManage: () => void;
}

export function DatabaseSwitcher({ current, currentId, connected, onSwitch, onManage }: Props) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpen(false); buttonRef.current?.focus(); }
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    rootRef.current?.querySelector<HTMLElement>("[data-current]")?.focus();
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const choose = (id: string) => {
    setOpen(false);
    if (id !== currentId) onSwitch(id);
  };

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="true"
        aria-expanded={open}
        aria-label={`Database: ${current?.name ?? currentId}. Switch database`}
        className="focus-ring flex max-w-[8.5rem] items-center gap-2 rounded-control border border-line-strong bg-surface px-2.5 py-1.5 text-sm font-medium text-ink hover:bg-surface-sunken sm:max-w-[16rem]"
      >
        <DbDot connection={current} className="h-2.5 w-2.5" />
        <span className="truncate">{current?.name ?? currentId}</span>
        <ChevronDown className={`h-4 w-4 shrink-0 text-ink-muted transition-transform ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>

      {open && (
        <div className="absolute right-0 z-30 mt-1.5 w-72 max-w-[calc(100vw-2rem)] animate-fade-down overflow-hidden rounded-card border border-line bg-surface shadow-overlay">
          <p className="border-b border-line px-3 py-2 text-2xs font-semibold uppercase tracking-wider text-ink-muted">
            Connected databases
          </p>
          <ul className="max-h-72 overflow-y-auto py-1">
            {connected.map((c) => {
              const isCurrent = c.id === currentId;
              return (
                <li key={c.id}>
                  <button
                    type="button"
                    onClick={() => choose(c.id)}
                    data-current={isCurrent ? "" : undefined}
                    aria-current={isCurrent ? "true" : undefined}
                    className="focus-ring flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm hover:bg-surface-sunken"
                  >
                    <DbDot connection={c} className="h-2.5 w-2.5" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium text-ink">{c.name}</span>
                      <span className="block truncate text-2xs text-ink-muted">
                        {c.kind === "custom" ? "Added by URI" : "Built-in demo"}
                        {!c.writes_enabled && " · read-only"}
                      </span>
                    </span>
                    {!!c.pending_approvals && (
                      <span className="rounded-full bg-warning-soft px-1.5 text-2xs font-semibold text-warning" title="Changes awaiting approval">
                        {c.pending_approvals}
                      </span>
                    )}
                    {isCurrent && <Check className="h-4 w-4 shrink-0 text-primary" aria-hidden />}
                  </button>
                </li>
              );
            })}
            {connected.length === 0 && (
              <li className="px-3 py-2 text-sm text-ink-muted">No database is connected.</li>
            )}
          </ul>
          <button
            type="button"
            onClick={() => { setOpen(false); onManage(); }}
            className="focus-ring flex w-full items-center gap-2 border-t border-line px-3 py-2.5 text-left text-sm font-medium text-primary hover:bg-surface-sunken"
          >
            <Settings2 className="h-4 w-4" aria-hidden />
            Connect or manage databases…
          </button>
        </div>
      )}
    </div>
  );
}
