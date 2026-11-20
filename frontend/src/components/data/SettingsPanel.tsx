// SettingsPanel — read-only view of the running configuration from
// GET /api/system/status and GET /api/health. Nothing here is editable:
// configuration lives in the server's environment. No secrets are sent to
// the browser — only configured / not-configured flags.

import type { ReactNode } from "react";
import { CircleAlert, CircleCheck, CircleMinus } from "lucide-react";
import type { Load } from "../../hooks/useOverview";
import type { SystemStatus } from "../../types";

type Tone = "ok" | "warn" | "off";

function State({ tone, children }: { tone: Tone; children: ReactNode }) {
  const Icon = tone === "ok" ? CircleCheck : tone === "warn" ? CircleAlert : CircleMinus;
  const cls = tone === "ok" ? "text-success" : tone === "warn" ? "text-warning" : "text-ink-muted";
  return (
    <span className="inline-flex items-center gap-1.5">
      <Icon className={`h-4 w-4 shrink-0 ${cls}`} aria-hidden />
      <span className="text-ink">{children}</span>
    </span>
  );
}

function Group({ title, note, rows }: { title: string; note?: ReactNode; rows: [string, ReactNode][] }) {
  return (
    <section className="card overflow-hidden" aria-label={title}>
      <header className="border-b border-line px-5 py-3">
        <h3 className="text-sm font-semibold text-ink">{title}</h3>
      </header>
      <dl className="divide-y divide-line/70">
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-1 gap-1 px-5 py-2.5 text-sm sm:grid-cols-[13rem_minmax(0,1fr)] sm:gap-4">
            <dt className="text-ink-muted">{k}</dt>
            <dd className="min-w-0 break-words text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      {note && <p className="border-t border-line bg-surface-sunken/60 px-5 py-2.5 text-xs text-ink-secondary">{note}</p>}
    </section>
  );
}

export function SettingsPanel({ status, health }: { status: SystemStatus; health: Load<{ status: string }> }) {
  const { app, database: db, llm, safety } = status;
  const aiReady = llm.api_key_configured && !!llm.model;

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <Group title="Application" rows={[
        ["Name", app.name],
        ["Version", <span className="font-mono">{app.version}</span>],
        ["API health check", health.status === "ready"
          ? <State tone={health.data.status === "ok" ? "ok" : "warn"}>{health.data.status === "ok" ? "Responding (GET /api/health)" : `Reported “${health.data.status}”`}</State>
          : health.status === "error"
            ? <State tone="warn">Not responding — {health.message}</State>
            : <State tone="off">Checking…</State>],
        ["AI Analyst & Insights", <State tone={aiReady ? "ok" : "warn"}>
          {aiReady ? "Available" : "Unavailable — no language model is configured"}
        </State>],
      ]} />

      <Group
        title="Database connection"
        rows={[
          ["Database", `${status.connection.name} · ${db.type}`],
          ["Connection", <State tone={db.reachable ? "ok" : "warn"}>{db.reachable ? "Connected" : db.error ?? "Not reachable"}</State>],
          ["Read and write access", !db.writes_enabled
            ? <State tone="ok">Read login only — no login that can change data</State>
            : <State tone={db.separate_read_write_roles ? "ok" : "warn"}>
                {db.separate_read_write_roles ? "Separate database roles for reading and for changes" : "Reads and changes use the same database role"}
              </State>],
          ["Data changes", <State tone={db.writes_enabled ? "ok" : "off"}>
            {db.writes_enabled ? "Allowed after the safety checks, and approval when risky" : "Not allowed — connected read-only"}
          </State>],
          ["Read-only role", db.read_role_can_modify === null
            ? <State tone="off">Not checked</State>
            : <State tone={db.read_role_can_modify ? "warn" : "ok"}>
                {db.read_role_can_modify ? "Has write privileges — queries are not protected by the database" : "Cannot modify any table (checked live)"}
              </State>],
        ]}
        note={<>Built-in databases use the logins in the server’s environment configuration; databases added by URI are stored
          encrypted on the server. Neither is ever shown here. Connect, disconnect or add databases from “Connect or manage” in the sidebar.</>}
      />

      <Group title="Language model" rows={[
        ["Provider", <span className="capitalize">{llm.provider}</span>],
        ["Main model", <span className="font-mono text-[0.8125rem]">{llm.model ?? "—"}</span>],
        ["Fast model", <span className="font-mono text-[0.8125rem]">{llm.fast_model ?? "—"}</span>],
        ["API key", <State tone={llm.api_key_configured ? "ok" : "warn"}>{llm.api_key_configured ? "Configured" : "Not configured"}</State>],
        ["Endpoint", llm.custom_endpoint ? "Custom endpoint" : "Provider default"],
      ]} />

      <Group
        title="Safety & approvals"
        rows={[
          ["Approval threshold", `Changes with a risk score of ${safety.approval_risk_threshold} or more wait for approval`],
          ["Pending approvals", <State tone={safety.approval_store_persistent ? "ok" : "warn"}>
            {safety.approval_store_persistent ? "Kept across server restarts" : "Held in memory — lost if the server restarts"}
          </State>],
          ["Audit log", "Every decided change is appended to the server’s audit log"],
        ]}
        note="These are set in the server’s configuration and are read-only here."
      />
    </div>
  );
}
