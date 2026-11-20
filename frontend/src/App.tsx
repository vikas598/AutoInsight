// App — wires routing, the shell, the databases and the pages together.
//
// Several databases can be open at once. Each database opened in this tab
// gets a DbWorkspace that stays mounted (hidden when not shown), so its
// conversation and results survive switching. The Action Center is the one
// page that spans every database.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DbWorkspace, type AnalystHandle } from "./components/db/DbWorkspace";
import { ManageDatabasesDialog } from "./components/db/ManageDatabasesDialog";
import { AppShell } from "./components/layout/AppShell";
import { useActionCenter } from "./hooks/useActionCenter";
import { useConnections } from "./hooks/useConnections";
import { useHashRoute } from "./hooks/useHashRoute";
import type { AnalysisKind } from "./hooks/useInsights";
import { readLastDb, writeLastDb } from "./lib/connections";
import { HOME_ROUTE, type RouteId } from "./navigation";
import { ActionCenterPage } from "./pages/ActionCenterPage";
import { HomePage } from "./pages/HomePage";
import type { Decision } from "./types";

const FALLBACK_DB = "dealership";

export default function App() {
  const [{ route, dbId: urlDb }, navigate] = useHashRoute();
  const connections = useConnections();
  const [manageOpen, setManageOpen] = useState(false);
  const [analysisRequest, setAnalysisRequest] = useState<AnalysisKind | null>(null);

  /** The database to open when the URL doesn't name one. */
  const defaultDb = useCallback(() => {
    const last = readLastDb();
    if (last && connections.byId(last)?.connected) return last;
    return connections.connected[0]?.id ?? last ?? FALLBACK_DB;
  }, [connections]);

  // Older links (#/analyst) and the homepage buttons: add a database
  useEffect(() => {
    if (route !== HOME_ROUTE && !urlDb) navigate(route, defaultDb(), true);
  }, [route, urlDb, navigate, defaultDb]);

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
  const switchDb = useCallback((id: string) => navigate(route === HOME_ROUTE ? "analyst" : route, id), [navigate, route]);
  const goHome = useCallback(() => navigate(HOME_ROUTE), [navigate]);
  const clearAnalysis = useCallback(() => setAnalysisRequest(null), []);

  if (route === HOME_ROUTE) {
    return (
      <HomePage
        onOpen={(next) => navigate(next, defaultDb())}
        onOpenAnalysis={(kind) => { setAnalysisRequest(kind); navigate("insights", FALLBACK_DB); }}
      />
    );
  }

  const listReady = connections.list.status === "ready";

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
      >
        {open.map((id) => (
          <DbWorkspace
            key={id}
            connectionId={id}
            connection={connections.byId(id)}
            listReady={listReady}
            active={id === dbId}
            route={route}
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
            <ActionCenterPage state={actions} analystSessionIds={analystSessionIds} databases={connections.all} />
          </div>
        )}
      </AppShell>

      <ManageDatabasesDialog
        open={manageOpen}
        onClose={() => setManageOpen(false)}
        connections={connections}
        onOpenDb={(id) => switchDb(id)}
      />
    </>
  );
}
