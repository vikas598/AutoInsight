// App — wires accounts, routing, the shell, the databases and the pages.
//
// * The homepage is public. Every app page needs a logged-in user: until then
//   the login / sign-up page is shown, and afterwards the app continues to
//   the page that was asked for. Logging out reloads the page so nothing of
//   that user's work stays in memory.
// * Several databases can be open at once. Each database opened in this tab
//   gets a DbWorkspace that stays mounted (hidden when not shown), so its
//   conversation and results survive switching. The Action Center and the
//   Users page span every database.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DbWorkspace, type AnalystHandle } from "./components/db/DbWorkspace";
import { ManageDatabasesDialog } from "./components/db/ManageDatabasesDialog";
import { AppShell } from "./components/layout/AppShell";
import { useActionCenter } from "./hooks/useActionCenter";
import { useAuth, type Auth } from "./hooks/useAuth";
import { useConnections } from "./hooks/useConnections";
import { useHashRoute, type Location } from "./hooks/useHashRoute";
import type { AnalysisKind } from "./hooks/useInsights";
import { readLastDb, writeLastDb } from "./lib/connections";
import { HOME_ROUTE, isAuthRoute, type AppRoute, type RouteId } from "./navigation";
import { ActionCenterPage } from "./pages/ActionCenterPage";
import { AuthPage } from "./pages/AuthPage";
import { HomePage } from "./pages/HomePage";
import { UsersPage } from "./pages/UsersPage";
import type { AppUser, Decision } from "./types";

const FALLBACK_DB = "dealership";
const AFTER_LOGIN_KEY = "autoinsight:after-login";

export default function App() {
  const [location, navigate] = useHashRoute();
  const auth = useAuth();
  const [analysisRequest, setAnalysisRequest] = useState<AnalysisKind | null>(null);
  const { route } = location;

  // Remember which app page was asked for while logged out
  useEffect(() => {
    if (auth.state.status === "anonymous" && !isAuthRoute(route) && route !== HOME_ROUTE) {
      try { sessionStorage.setItem(AFTER_LOGIN_KEY, window.location.hash); } catch { /* ignore */ }
    }
  }, [auth.state.status, route]);

  // Logged in on an account page: continue to where they were going
  useEffect(() => {
    if (auth.state.status === "signed-in" && isAuthRoute(route)) {
      let next: string | null = null;
      try { next = sessionStorage.getItem(AFTER_LOGIN_KEY); sessionStorage.removeItem(AFTER_LOGIN_KEY); } catch { /* ignore */ }
      if (next) window.location.hash = next;
      else navigate("analyst", readLastDb() ?? FALLBACK_DB, true);
    }
  }, [auth.state.status, route, navigate]);

  if (route === HOME_ROUTE) {
    return (
      <HomePage
        onOpen={(next) => navigate(next, readLastDb() ?? FALLBACK_DB)}
        onOpenAnalysis={(kind) => { setAnalysisRequest(kind); navigate("insights", FALLBACK_DB); }}
      />
    );
  }

  if (auth.state.status === "loading") {
    return <div className="flex min-h-dvh items-center justify-center bg-canvas text-sm text-ink-muted" role="status">Loading…</div>;
  }

  if (auth.state.status === "anonymous") {
    return (
      <AuthPage
        mode={route === "signup" ? "signup" : "login"}
        auth={auth}
        notice={auth.state.message}
        onSwitch={(mode) => navigate(mode, undefined, isAuthRoute(route))}
        onHome={() => navigate(HOME_ROUTE)}
      />
    );
  }

  if (isAuthRoute(route)) return null;              // redirecting (effect above)

  return (
    <MainApp
      user={auth.state.user}
      auth={auth}
      location={location}
      navigate={navigate}
      analysisRequest={analysisRequest}
      clearAnalysis={() => setAnalysisRequest(null)}
    />
  );
}

interface MainProps {
  user: AppUser;
  auth: Auth;
  location: Location;
  navigate: (route: AppRoute, dbId?: string, replace?: boolean) => void;
  analysisRequest: AnalysisKind | null;
  clearAnalysis: () => void;
}

/** The logged-in application. Its hooks only run once someone is logged in. */
function MainApp({ user, auth, location, navigate, analysisRequest, clearAnalysis }: MainProps) {
  const { route: anyRoute, dbId: urlDb } = location;
  const route = anyRoute as RouteId;
  const isAdmin = user.role === "admin";
  const connections = useConnections();
  const [manageOpen, setManageOpen] = useState(false);

  /** The database to open when the URL doesn't name one. */
  const defaultDb = useCallback(() => {
    const last = readLastDb();
    if (last && connections.byId(last)?.connected) return last;
    return connections.connected[0]?.id ?? last ?? FALLBACK_DB;
  }, [connections]);

  // Older links (#/analyst): add a database. Non-admins can't open Users.
  useEffect(() => {
    if (!urlDb) navigate(route, defaultDb(), true);
    else if (route === "users" && !isAdmin) navigate("analyst", urlDb, true);
  }, [route, urlDb, navigate, defaultDb, isAdmin]);

  const dbId = urlDb ?? FALLBACK_DB;
  useEffect(() => { if (urlDb) writeLastDb(urlDb); }, [urlDb]);

  // Databases opened in this tab, each with a live workspace
  const [open, setOpen] = useState<string[]>([]);
  useEffect(() => {
    if (urlDb) setOpen((o) => (o.includes(urlDb) ? o : [...o, urlDb]));
  }, [urlDb]);
  // A database disconnected elsewhere drops its workspace (unless on screen)
  useEffect(() => {
    if (connections.list.status !== "ready") return;
    setOpen((o) => {
      const keep = o.filter((id) => id === urlDb || connections.byId(id)?.connected);
      return keep.length === o.length ? o : keep;
    });
  }, [connections.list, connections.byId, urlDb]);

  // ---- AI Analyst conversations, for the Action Center ----
  const handles = useRef(new Map<string, AnalystHandle>());
  const [analystSessions, setAnalystSessions] = useState<Record<string, string | null>>({});
  const register = useCallback((id: string, handle: AnalystHandle | null) => {
    if (handle) handles.current.set(id, handle);
    else handles.current.delete(id);
    const sid = handle?.sessionId ?? null;
    setAnalystSessions((s) => (s[id] === sid ? s : { ...s, [id]: sid }));
  }, []);
  const analystSessionIds = useMemo(
    () => new Set(Object.values(analystSessions).filter((s): s is string => !!s)),
    [analystSessions],
  );

  /** A proposal in one of this tab's conversations is decided through that
   *  conversation, so it and the Action Center stay in step. */
  const analystDecide = useCallback((sessionId: string, decision: Decision) => {
    for (const h of handles.current.values()) {
      if (h.pendingSessionId === sessionId) return h.decide(decision);
    }
    return null;
  }, []);

  const actions = useActionCenter({
    enabled: route === "actions",
    analystDecide,
    onDecided: connections.refresh,
  });

  const goTo = useCallback((next: RouteId) => navigate(next, dbId), [navigate, dbId]);
  const switchDb = useCallback((id: string) => navigate(route, id), [navigate, route]);
  const goHome = useCallback(() => navigate(HOME_ROUTE), [navigate]);

  const listReady = connections.list.status === "ready";
  const globalPage = route === "actions" || route === "users";

  return (
    <>
      <AppShell
        route={route}
        onNavigate={goTo}
        onHome={goHome}
        dbId={dbId}
        db={connections.byId(dbId)}
        databases={connections.connected}
        onSwitchDb={switchDb}
        onManageDbs={() => setManageOpen(true)}
        user={user}
        onLogOut={auth.logOut}
      >
        {open.map((id) => (
          <DbWorkspace
            key={id}
            connectionId={id}
            connection={connections.byId(id)}
            listReady={listReady}
            active={id === dbId && !globalPage}
            route={route}
            canApprove={isAdmin}
            onNavigate={goTo}
            onRegister={register}
            onPendingChange={connections.refresh}
            onConnect={connections.connect}
            onManage={() => setManageOpen(true)}
            analysisRequest={id === dbId ? analysisRequest : null}
            onAnalysisApplied={clearAnalysis}
          />
        ))}
        {route === "actions" && (
          <div className="h-full animate-page-in">
            <ActionCenterPage state={actions} analystSessionIds={analystSessionIds} databases={connections.all} canApprove={isAdmin} />
          </div>
        )}
        {route === "users" && isAdmin && (
          <div className="h-full animate-page-in"><UsersPage me={user} /></div>
        )}
      </AppShell>

      <ManageDatabasesDialog
        open={manageOpen}
        onClose={() => setManageOpen(false)}
        connections={connections}
        onOpenDb={(id) => switchDb(id)}
        canReset={isAdmin}
      />
    </>
  );
}
