// Sidebar — navy primary navigation. Persistent on desktop (lg+); rendered
// inside a drawer by AppShell on smaller screens.

import { Gauge, LogOut, Settings2, X } from "lucide-react";
import type { BackendStatus } from "../../hooks/useBackendHealth";
import { hrefFor } from "../../hooks/useHashRoute";
import { dbColor } from "../../lib/connections";
import { NAV_ITEMS, type RouteId } from "../../navigation";
import type { AppUser, Connection } from "../../types";

interface Props {
  active: RouteId;
  onNavigate: (route: RouteId) => void;
  backendStatus: BackendStatus;
  /** Open the public homepage. */
  onHome: () => void;
  /** Only passed when shown as a mobile drawer. */
  onClose?: () => void;
  /** The database the app is showing. */
  dbId: string;
  /** Connected databases, in list order. */
  databases: Connection[];
  onSwitchDb: (id: string) => void;
  onManageDbs: () => void;
  user: AppUser;
  onLogOut: () => void;
}

const STATUS_LABEL: Record<BackendStatus, string> = {
  checking: "Checking backend…",
  online:   "Backend connected",
  offline:  "Backend unreachable",
};

const STATUS_DOT: Record<BackendStatus, string> = {
  checking: "bg-navy-300",
  online:   "bg-success",
  offline:  "bg-danger",
};

export function Sidebar({ active, onNavigate, onHome, backendStatus, onClose, dbId, databases, onSwitchDb, onManageDbs, user, onLogOut }: Props) {
  return (
    <div className="flex h-full w-sidebar flex-col bg-navy-950 text-navy-100">
      {/* Brand */}
      <div className="flex h-topbar shrink-0 items-center justify-between gap-3 border-b border-navy-800 px-5">
        <a
          href="#/"
          onClick={(e) => { e.preventDefault(); onHome(); }}
          aria-label="AutoInsight home"
          className="focus-ring-navy -m-1 flex items-center gap-3 rounded-control p-1"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-control bg-primary">
            <Gauge className="h-[18px] w-[18px] text-white" aria-hidden />
          </div>
          <div className="leading-tight">
            <div className="font-display text-[0.9375rem] font-semibold tracking-tight text-white">AutoInsight</div>
            <div className="text-2xs text-navy-300">Data intelligence</div>
          </div>
        </a>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation"
            className="focus-ring-navy rounded-control p-1.5 text-navy-300 hover:bg-navy-900 hover:text-white"
          >
            <X className="h-5 w-5" aria-hidden />
          </button>
        )}
      </div>

      {/* Destinations */}
      <nav aria-label="Primary" className="flex-1 overflow-y-auto px-3 py-4">
        <ul className="space-y-1">
          {NAV_ITEMS.filter((item) => !item.adminOnly || user.role === "admin").map(({ id, label, icon: Icon }) => {
            const isActive = id === active;
            return (
              <li key={id}>
                <a
                  href={hrefFor(id, dbId)}
                  onClick={(e) => {
                    e.preventDefault();
                    onNavigate(id);
                  }}
                  aria-current={isActive ? "page" : undefined}
                  className={`focus-ring-navy group relative flex items-center gap-3 rounded-control px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-navy-800 text-white"
                      : "text-navy-300 hover:bg-navy-900 hover:text-white"
                  }`}
                >
                  {isActive && (
                    <span className="absolute inset-y-2 left-0 w-0.5 animate-grow-y rounded-full bg-primary" aria-hidden />
                  )}
                  <Icon
                    className={`h-[18px] w-[18px] shrink-0 transition-transform duration-200 group-hover:scale-110 ${isActive ? "text-white" : "text-navy-300 group-hover:text-white"}`}
                    aria-hidden
                  />
                  {label}
                </a>
              </li>
            );
          })}
        </ul>

        {/* Connected databases */}
        <div className="mt-6">
          <p className="px-3 text-2xs font-semibold uppercase tracking-wider text-navy-300">Databases</p>
          <ul className="mt-2 space-y-0.5">
            {databases.map((c) => {
              const isActive = c.id === dbId;
              return (
                <li key={c.id}>
                  <a
                    href={hrefFor(active, c.id)}
                    onClick={(e) => { e.preventDefault(); onSwitchDb(c.id); }}
                    aria-current={isActive ? "true" : undefined}
                    className={`focus-ring-navy flex items-center gap-2.5 rounded-control px-3 py-2 text-sm transition-colors ${
                      isActive ? "bg-navy-900 font-medium text-white" : "text-navy-300 hover:bg-navy-900 hover:text-white"
                    }`}
                  >
                    <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: dbColor(c) }} aria-hidden />
                    <span className="min-w-0 flex-1 truncate">{c.name}</span>
                    {!!c.pending_approvals && (
                      <span
                        className="rounded-full bg-warning px-1.5 text-2xs font-semibold text-navy-950"
                        title={`${c.pending_approvals} change${c.pending_approvals === 1 ? "" : "s"} awaiting approval`}
                      >
                        {c.pending_approvals}
                        <span className="sr-only"> awaiting approval</span>
                      </span>
                    )}
                  </a>
                </li>
              );
            })}
          </ul>
          <button
            type="button"
            onClick={onManageDbs}
            className="focus-ring-navy mt-1 flex w-full items-center gap-2.5 rounded-control px-3 py-2 text-left text-xs text-navy-300 hover:bg-navy-900 hover:text-white"
          >
            <Settings2 className="h-4 w-4 shrink-0" aria-hidden />
            Connect or manage…
          </button>
        </div>
      </nav>

      {/* Account */}
      <div className="shrink-0 border-t border-navy-800 px-3 py-3">
        <div className="flex items-center gap-2.5 px-2">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy-800 text-xs font-semibold text-white" aria-hidden>
            {user.name.trim().split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase()}
          </span>
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate text-sm font-medium text-white" title={user.email}>{user.name}</p>
            <p className="text-2xs text-navy-300">{user.role === "admin" ? "Admin" : "Analyst"}</p>
          </div>
          <button
            type="button"
            onClick={onLogOut}
            aria-label="Log out"
            title="Log out"
            className="focus-ring-navy rounded-control p-2 text-navy-300 hover:bg-navy-900 hover:text-white"
          >
            <LogOut className="h-4 w-4" aria-hidden />
          </button>
        </div>
      </div>

      {/* Backend status */}
      <div className="shrink-0 border-t border-navy-800 px-5 py-3">
        <div className="flex items-center gap-2 text-xs text-navy-300" role="status">
          <span className={`h-2 w-2 rounded-full ${STATUS_DOT[backendStatus]}`} aria-hidden />
          {STATUS_LABEL[backendStatus]}
        </div>
      </div>
    </div>
  );
}
