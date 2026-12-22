// Topbar — brand, pill navigation, database switcher and account across the
// top, then the page's title and its controls. Below `md` the navigation lives
// in the drawer (Sidebar), opened from the menu button.

import type { ReactNode, Ref } from "react";
import { Gauge, LogOut, Menu } from "lucide-react";
import type { BackendStatus } from "../../hooks/useBackendHealth";
import { hrefFor } from "../../hooks/useHashRoute";
import { NAV_ITEMS, type RouteId } from "../../navigation";
import type { AppUser, Connection } from "../../types";

interface Props {
  active: RouteId;
  onNavigate: (route: RouteId) => void;
  onHome: () => void;
  dbId: string;
  databases: Connection[];
  user: AppUser;
  onLogOut: () => void;
  backendStatus: BackendStatus;
  title: string;
  description: string;
  /** Database switcher. */
  switcher?: ReactNode;
  /** Element pages can portal their own controls into. */
  slotRef?: Ref<HTMLDivElement>;
  onOpenNav: () => void;
}

const STATUS: Record<BackendStatus, { dot: string; label: string }> = {
  checking: { dot: "bg-graphite/30", label: "Checking backend…" },
  online:   { dot: "bg-success", label: "Backend connected" },
  offline:  { dot: "bg-danger", label: "Backend unreachable" },
};

const pill = "rounded-full border border-line bg-surface";

export function Topbar({
  active, onNavigate, onHome, dbId, databases, user, onLogOut, backendStatus,
  title, description, switcher, slotRef, onOpenNav,
}: Props) {
  const pending = databases.reduce((sum, c) => sum + (c.pending_approvals ?? 0), 0);
  const status = STATUS[backendStatus];
  const initials = user.name.trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();

  return (
    <header className="relative shrink-0 px-4 pt-3 sm:px-6 lg:px-8">
      <div className="mx-auto flex w-full max-w-[calc(var(--layout-content-max)-4rem)] flex-wrap items-center gap-x-3 gap-y-2 min-[1100px]:flex-nowrap">
        <button
          type="button"
          onClick={onOpenNav}
          aria-label="Open navigation"
          className={`focus-ring ${pill} p-2.5 text-ink-secondary hover:text-ink md:hidden`}
        >
          <Menu className="h-5 w-5" aria-hidden />
        </button>

        <a
          href="#/"
          onClick={(e) => { e.preventDefault(); onHome(); }}
          aria-label="AutoInsight home"
          className={`focus-ring ${pill} flex h-12 shrink-0 items-center gap-2.5 px-2 min-[1500px]:pr-4`}
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary">
            <Gauge className="h-[18px] w-[18px] text-white" aria-hidden />
          </span>
          <span className="hidden font-display text-base font-bold tracking-tight text-ink sm:inline min-[1100px]:hidden min-[1500px]:inline">
            Auto<span className="text-primary-hover">Insight</span>
          </span>
        </a>

        {/* Its own row until there is room beside the brand and account */}
        <nav aria-label="Primary" className="order-last hidden w-full md:block min-[1100px]:order-none min-[1100px]:w-auto min-[1100px]:min-w-0">
          <ul className={`scrollbar-none flex w-fit max-w-full gap-1 overflow-x-auto p-1 ${pill}`}>
            {NAV_ITEMS.filter((item) => !item.adminOnly || user.role === "admin").map(({ id, label }) => {
              const isActive = id === active;
              return (
                <li key={id}>
                  <a
                    href={hrefFor(id, dbId)}
                    onClick={(e) => { e.preventDefault(); onNavigate(id); }}
                    aria-current={isActive ? "page" : undefined}
                    className={`focus-ring flex h-10 items-center gap-2 whitespace-nowrap rounded-full px-3 text-sm font-medium transition-colors min-[1500px]:px-4 ${
                      isActive ? "bg-graphite text-paper" : "text-ink-secondary hover:bg-surface-sunken hover:text-ink"
                    }`}
                  >
                    {label}
                    {id === "actions" && pending > 0 && (
                      <span className="rounded-full bg-warning px-1.5 text-2xs font-semibold text-white">
                        {pending}<span className="sr-only"> awaiting approval</span>
                      </span>
                    )}
                  </a>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="ml-auto flex min-w-0 items-center gap-2">
          {switcher}
          <div className={`${pill} flex h-12 items-center gap-2 pl-1.5 pr-1.5`}>
            <span className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-graphite text-xs font-semibold text-paper" title={`${status.label} · ${user.email}`}>
              <span aria-hidden>{initials}</span>
              <span className={`absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-surface ${status.dot}`} aria-hidden />
              <span className="sr-only" role="status">{status.label}</span>
            </span>
            <span className="hidden min-w-0 leading-tight min-[1500px]:block">
              <span className="block max-w-[10rem] truncate text-sm font-semibold text-ink">{user.name}</span>
              <span className="block text-2xs text-ink-muted">{user.role === "admin" ? "Admin" : "Analyst"}</span>
            </span>
            <button
              type="button"
              onClick={onLogOut}
              aria-label="Log out"
              title="Log out"
              className="focus-ring hidden rounded-full p-2 text-ink-muted hover:bg-surface-sunken hover:text-ink sm:block"
            >
              <LogOut className="h-4 w-4" aria-hidden />
            </button>
          </div>
        </div>
      </div>

      <div className="mx-auto flex w-full max-w-[calc(var(--layout-content-max)-4rem)] flex-wrap items-center justify-between gap-3 pb-1 pt-3">
        <div className="flex min-w-0 flex-1 items-baseline gap-3">
          <h1 className="shrink-0 font-display text-xl font-bold tracking-tight text-ink">{title}</h1>
          <p className="hidden truncate text-xs text-ink-muted sm:block">{description}</p>
        </div>
        <div ref={slotRef} className="flex shrink-0 items-center gap-2 empty:hidden" />
      </div>
      {backendStatus === "offline" && (
        <p className="mx-auto w-full max-w-[calc(var(--layout-content-max)-4rem)] text-xs font-medium text-danger">{status.label}</p>
      )}
    </header>
  );
}
