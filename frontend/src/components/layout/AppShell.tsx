// AppShell — top navigation + content frame. Owns the mobile drawer state
// and the topbar slot that the active page can portal its controls into.

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useBackendHealth } from "../../hooks/useBackendHealth";
import { getNavItem, type RouteId } from "../../navigation";
import type { AppUser, Connection } from "../../types";
import { DatabaseSwitcher } from "../db/DatabaseSwitcher";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

/** The topbar element a page may render controls into (via a portal). */
const TopbarSlot = createContext<HTMLDivElement | null>(null);
export const useTopbarSlot = () => useContext(TopbarSlot);

interface Props {
  route: RouteId;
  onNavigate: (route: RouteId) => void;
  onHome: () => void;
  /** The database being shown, its record (null while loading/unknown) and the connected ones. */
  dbId: string;
  db: Connection | null;
  databases: Connection[];
  onSwitchDb: (id: string) => void;
  onManageDbs: () => void;
  user: AppUser;
  onLogOut: () => void;
  children: ReactNode;
}

export function AppShell({ route, onNavigate, onHome, dbId, db, databases, onSwitchDb, onManageDbs, user, onLogOut, children }: Props) {
  const [navOpen, setNavOpen] = useState(false);
  const [slot, setSlot] = useState<HTMLDivElement | null>(null);
  const drawerRef = useRef<HTMLDivElement>(null);
  const backendStatus = useBackendHealth();
  const { label, description } = getNavItem(route);

  // Drawer: focus the active link on open, close on Escape, and hand focus
  // back to whatever opened it (the menu button) on close.
  useEffect(() => {
    if (!navOpen) return;
    const opener = document.activeElement as HTMLElement | null;
    const drawer = drawerRef.current;
    (drawer?.querySelector<HTMLElement>("a[aria-current]") ?? drawer?.querySelector<HTMLElement>("a"))?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setNavOpen(false);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      opener?.focus();
    };
  }, [navOpen]);

  const navigate = (next: RouteId) => {
    setNavOpen(false);
    onNavigate(next);
  };

  const sidebarProps = {
    active: route,
    onNavigate: navigate,
    backendStatus,
    dbId,
    databases,
    onSwitchDb: (id: string) => { setNavOpen(false); onSwitchDb(id); },
    onManageDbs: () => { setNavOpen(false); onManageDbs(); },
    user,
    onLogOut,
  };

  return (
    <div className="flex h-dvh overflow-hidden bg-canvas text-ink">
      {/* Mobile drawer */}
      {navOpen && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 animate-fade-in bg-navy-950/50" onClick={() => setNavOpen(false)} aria-hidden />
          <div ref={drawerRef} className="relative h-full w-sidebar max-w-[85vw] animate-slide-in-left shadow-overlay">
            <Sidebar
              {...sidebarProps}
              onHome={() => { setNavOpen(false); onHome(); }}
              onClose={() => setNavOpen(false)}
            />
          </div>
        </div>
      )}

      {/* Content column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          active={route}
          onNavigate={navigate}
          onHome={onHome}
          dbId={dbId}
          databases={databases}
          user={user}
          onLogOut={onLogOut}
          backendStatus={backendStatus}
          title={label}
          description={route === "actions" || route === "users" ? description : db ? `${description} · ${db.name}` : description}
          slotRef={setSlot}
          switcher={
            <DatabaseSwitcher
              current={db}
              currentId={dbId}
              connected={databases}
              onSwitch={onSwitchDb}
              onManage={onManageDbs}
            />
          }
          onOpenNav={() => setNavOpen(true)}
        />
        <main className="min-h-0 flex-1">
          {/* Not keyed: children include every open database's workspace,
              whose state must survive navigation. Pages animate themselves. */}
          <TopbarSlot.Provider value={slot}>{children}</TopbarSlot.Provider>
        </main>
      </div>
    </div>
  );
}
