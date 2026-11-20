// DbWorkspace — everything the app holds for ONE database: its AI Analyst
// conversation, Insights runs, Overview and Data & Settings state.
//
// App keeps a workspace mounted for every database opened in this tab and
// renders only the active one, so switching databases never discards work:
// retail → clinic → retail finds the retail conversation where it was left,
// and a request still running on one database finishes in the background.

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Bot, CircleAlert, DatabaseZap, Hourglass, PlugZap } from "lucide-react";
import { analystGuide } from "../../analystPrompts";
import { useAnalystSession, type DecisionResult } from "../../hooks/useAnalystSession";
import type { ChangeResult } from "../../hooks/useConnections";
import { useDataSettings } from "../../hooks/useDataSettings";
import { useInsights, type AnalysisKind } from "../../hooks/useInsights";
import { useOverview } from "../../hooks/useOverview";
import { useProfile } from "../../hooks/useProfile";
import { hasFeature } from "../../lib/connections";
import { setMoneyFormat } from "../../lib/format";
import type { RouteId } from "../../navigation";
import { AnalystActions, AnalystPage } from "../../pages/AnalystPage";
import { DataSettingsPage } from "../../pages/DataSettingsPage";
import { InsightsPage } from "../../pages/InsightsPage";
import { OverviewPage } from "../../pages/OverviewPage";
import type { Connection, Decision } from "../../types";
import { useTopbarSlot } from "../layout/AppShell";
import { PageContainer } from "../layout/PageContainer";
import { Button } from "../ui/Button";

/** What App needs from a workspace's AI Analyst (for the Action Center). */
export interface AnalystHandle {
  sessionId: string | null;
  /** The session id when its conversation has a proposal awaiting a decision. */
  pendingSessionId: string | null;
  decide: (decision: Decision) => Promise<DecisionResult>;
}

interface Props {
  connectionId: string;
  /** Null while the list loads, or for an id that doesn't exist. */
  connection: Connection | null;
  listReady: boolean;
  active: boolean;
  route: RouteId;
  /** Whether the logged-in user may approve changes (admins). */
  canApprove: boolean;
  onNavigate: (route: RouteId) => void;
  onRegister: (connectionId: string, handle: AnalystHandle | null) => void;
  /** This database's pending approvals may have changed. */
  onPendingChange: () => void;
  onConnect: (id: string) => Promise<ChangeResult>;
  onManage: () => void;
  /** An analysis to pre-select on Insights (from the homepage), then cleared. */
  analysisRequest: AnalysisKind | null;
  onAnalysisApplied: () => void;
}

export function DbWorkspace(props: Props) {
  const { connectionId, connection, listReady, active, route, onNavigate, onRegister, onPendingChange } = props;
  const ready = !!connection?.connected;
  const withOverview = hasFeature(connection, "overview");
  const withInsights = hasFeature(connection, "insights");

  const analyst = useAnalystSession(connectionId);
  const insights = useInsights(connectionId);
  const overview = useOverview(
    connectionId,
    active && ready && withOverview && (route === "overview" || route === "insights" || route === "data"),
    active && ready && withOverview && route === "overview",
  );
  const dataSettings = useDataSettings(connectionId, active && ready && route === "data");
  const profile = useProfile(connectionId, active && ready);
  const slot = useTopbarSlot();

  // Let App route Action Center decisions through this conversation
  const pendingSessionId = analyst.pendingApproval ? analyst.sessionId : null;
  useEffect(() => {
    onRegister(connectionId, { sessionId: analyst.sessionId, pendingSessionId, decide: analyst.decide });
  }, [connectionId, onRegister, analyst.sessionId, pendingSessionId, analyst.decide]);
  useEffect(() => () => onRegister(connectionId, null), [connectionId, onRegister]);

  // A proposal appeared or was decided: pending counts elsewhere are stale
  const firstRun = useRef(true);
  useEffect(() => {
    if (firstRun.current) { firstRun.current = false; return; }
    onPendingChange();
  }, [pendingSessionId, onPendingChange]);

  // Homepage "open this analysis" request
  const { analysisRequest, onAnalysisApplied } = props;
  useEffect(() => {
    if (active && analysisRequest) {
      insights.select(analysisRequest);
      onAnalysisApplied();
    }
  }, [active, analysisRequest, insights, onAnalysisApplied]);

  /** Open the AI Analyst with a question: run it now, or — if the analyst
   *  is busy or awaiting an approval — leave it in the input box. */
  const askAnalyst = useCallback((question: string) => {
    onNavigate("analyst");
    if (analyst.inputLocked) analyst.setDraft(question);
    else void analyst.send(question);
  }, [analyst, onNavigate]);

  if (!active || route === "actions") return null;

  // Charts and tables format money for the database on screen. Set during
  // render, before the pages below render; only the active workspace gets here.
  setMoneyFormat(profile ? profile.currency : connectionId === "dealership" ? "INR" : null,
                 profile?.money_style ?? "indian");

  if (!listReady) {
    return <Centered icon={Hourglass} title="Loading databases…" />;
  }
  if (!connection) {
    return (
      <Centered icon={CircleAlert} title={`There is no database called “${connectionId}”`}
                body="It may have been removed. Choose another database, or add one.">
        <Button variant="primary" onClick={props.onManage}>Manage databases</Button>
      </Centered>
    );
  }
  if (!ready) return <ConnectGate connection={connection} onConnect={props.onConnect} onManage={props.onManage} />;

  const guide = analystGuide(profile, connection.name);

  return (
    <div key={route} className="h-full animate-page-in">
      {route === "analyst" ? (
        <>
          <AnalystPage session={analyst} guide={guide} dbName={connection.name} writesEnabled={connection.writes_enabled}
                       canApprove={props.canApprove} />
          {slot && createPortal(<AnalystActions session={analyst} />, slot)}
        </>
      ) : route === "overview" ? (
        withOverview ? <OverviewPage state={overview} onAsk={askAnalyst} />
          : <NotYet connection={connection} what="The Overview dashboard" onAnalyst={() => onNavigate("analyst")} />
      ) : route === "insights" ? (
        withInsights ? <InsightsPage state={insights} dataset={overview} onAsk={askAnalyst} />
          : <NotYet connection={connection} what="Forecasts, customer segments and anomaly checks" onAnalyst={() => onNavigate("analyst")} />
      ) : (
        <DataSettingsPage state={dataSettings} dataset={withOverview ? overview : null} />
      )}
    </div>
  );
}

function Centered({ icon: Icon, title, body, children }: {
  icon: typeof Bot; title: string; body?: string; children?: ReactNode;
}) {
  return (
    <PageContainer>
      <div className="card mx-auto mt-8 max-w-lg px-6 py-10 text-center">
        <Icon className="mx-auto h-8 w-8 text-ink-muted" aria-hidden />
        <h2 className="mt-3 text-base font-semibold text-ink">{title}</h2>
        {body && <p className="mx-auto mt-1.5 max-w-md text-sm text-ink-secondary">{body}</p>}
        {children && <div className="mt-5 flex justify-center gap-2">{children}</div>}
      </div>
    </PageContainer>
  );
}

function ConnectGate({ connection, onConnect, onManage }: {
  connection: Connection;
  onConnect: (id: string) => Promise<ChangeResult>;
  onManage: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const connect = async () => {
    setBusy(true);
    setError(null);
    const r = await onConnect(connection.id);
    setBusy(false);
    if (!r.ok) setError(r.message);
  };

  return (
    <Centered icon={PlugZap} title={`${connection.name} is not connected`} body={connection.description}>
      <div className="flex flex-col items-center gap-3">
        <div className="flex gap-2">
          <Button variant="primary" icon={PlugZap} onClick={connect} disabled={busy} aria-busy={busy}>
            {busy ? "Connecting…" : "Connect"}
          </Button>
          <Button onClick={onManage}>Manage databases</Button>
        </div>
        {error && <p role="alert" className="max-w-sm text-sm text-danger">{error}</p>}
      </div>
    </Centered>
  );
}

function NotYet({ connection, what, onAnalyst }: { connection: Connection; what: string; onAnalyst: () => void }) {
  return (
    <Centered
      icon={DatabaseZap}
      title={`${what} ${what.includes(",") ? "aren’t" : "isn’t"} set up for ${connection.name} yet`}
      body="They currently work with the car dealership database. You can still ask anything about this database in the AI Analyst, and browse its tables on the Data & Settings page."
    >
      <Button variant="primary" icon={Bot} onClick={onAnalyst}>Open the AI Analyst</Button>
    </Centered>
  );
}
