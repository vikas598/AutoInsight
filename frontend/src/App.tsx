// App — wires routing, the shell and the pages together.

import { useCallback } from "react";
import { AppShell } from "./components/layout/AppShell";
import { useActionCenter } from "./hooks/useActionCenter";
import { useAnalystSession } from "./hooks/useAnalystSession";
import { useDataSettings } from "./hooks/useDataSettings";
import { useHashRoute } from "./hooks/useHashRoute";
import { useInsights } from "./hooks/useInsights";
import { useOverview } from "./hooks/useOverview";
import { HOME_ROUTE } from "./navigation";
import type { Decision } from "./types";
import { ActionCenterPage } from "./pages/ActionCenterPage";
import { AnalystActions, AnalystPage } from "./pages/AnalystPage";
import { DataSettingsPage } from "./pages/DataSettingsPage";
import { HomePage } from "./pages/HomePage";
import { InsightsPage } from "./pages/InsightsPage";
import { OverviewPage } from "./pages/OverviewPage";


export default function App() {
  const [route, navigate] = useHashRoute();
  const analyst = useAnalystSession();
  // Loads on first visit to Overview or Insights (which shows the dataset's
  // date range), then keeps its data across navigation
  // The homepage's live preview reads the same aggregates (one request) but
  // not the audit log, which only the Overview page shows.
  const overview = useOverview(
    route === "overview" || route === "insights" || route === "data" || route === HOME_ROUTE,
    route === "overview",
  );
  const insights = useInsights();

  // A proposal from this tab's AI Analyst conversation is decided through the
  // Analyst session, so the conversation and the Action Center stay in step.
  const { pendingApproval, sessionId: analystSessionId, decide: analystDecideFn } = analyst;
  const analystDecide = useCallback(
    (sessionId: string, decision: Decision) =>
      pendingApproval && analystSessionId === sessionId ? analystDecideFn(decision) : null,
    [pendingApproval, analystSessionId, analystDecideFn],
  );
  const actions = useActionCenter({ enabled: route === "actions", analystDecide });
  const dataSettings = useDataSettings(route === "data");

  /** Open the AI Analyst with a question: run it now, or — if the analyst
   *  is busy or awaiting an approval — leave it in the input box. */
  const askAnalyst = useCallback((question: string) => {
    navigate("analyst");
    if (analyst.inputLocked) analyst.setDraft(question);
    else void analyst.send(question);
  }, [analyst, navigate]);

  const goHome = useCallback(() => navigate(HOME_ROUTE), [navigate]);

  if (route === HOME_ROUTE) {
    return (
      <HomePage
        preview={overview}
        onOpen={navigate}
        onOpenAnalysis={(kind) => { insights.select(kind); navigate("insights"); }}
      />
    );
  }

  return (
    <AppShell
      route={route}
      onNavigate={navigate}
      onHome={goHome}
      actions={route === "analyst" ? <AnalystActions session={analyst} /> : undefined}
    >
      {route === "analyst" ? (
        <AnalystPage session={analyst} />
      ) : route === "overview" ? (
        <OverviewPage state={overview} onAsk={askAnalyst} />
      ) : route === "insights" ? (
        <InsightsPage state={insights} dataset={overview} onAsk={askAnalyst} />
      ) : route === "actions" ? (
        <ActionCenterPage state={actions} analystSessionId={analyst.sessionId} />
      ) : (
        <DataSettingsPage state={dataSettings} dataset={overview} />
      )}
    </AppShell>
  );
}
