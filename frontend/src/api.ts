// API client — thin wrapper over fetch. Endpoints and payloads mirror
// backend/app/api/main.py exactly; this layer only adds readable errors.
//
// Two groups:
//   * `api`          — routes that span every database (connections,
//                      approvals, audit, reports, health)
//   * `dbApi(id)`    — routes for one database, under /api/db/{id}/…

import type {
  AuditEntry, ChatResponse, Connection, NewConnection, OverviewResponse, PendingApproval,
  ReportInfo, SchemaResponse, SystemStatus, TablePreview,
} from "./types";

/** A failed request. `status` is 0 when the server could not be reached. */
export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError("Can't reach the AutoInsight server. Check that the backend is running.", 0);
  }
  if (!res.ok) {
    // FastAPI errors arrive as {"detail": "..."}; fall back to the status line
    let detail = "";
    try {
      const body = await res.json();
      detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? "");
    } catch { /* non-JSON body */ }
    throw new ApiError(detail || `${res.status} ${res.statusText}`, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

const post = <T>(url: string, body: unknown) =>
  request<T>(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

const withDb = (path: string, connectionId?: string | null) =>
  connectionId ? `${path}${path.includes("?") ? "&" : "?"}connection_id=${encodeURIComponent(connectionId)}` : path;

export const api = {
  health: (signal?: AbortSignal) => request<{ status: string }>("/api/health", { signal }),

  // ---- Connections ----
  connections: (signal?: AbortSignal) =>
    request<{ connections: Connection[]; max_connected: number }>("/api/connections", { signal }),
  addConnection: (body: NewConnection) => post<Connection>("/api/connections", body),
  connect: (id: string) => post<Connection>(`/api/connections/${encodeURIComponent(id)}/connect`, {}),
  disconnect: (id: string) => post<Connection>(`/api/connections/${encodeURIComponent(id)}/disconnect`, {}),
  removeConnection: (id: string) =>
    request<void>(`/api/connections/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // ---- Across databases ----
  /** Decide a paused write. It runs on the database its session belongs to. */
  approve: (sessionId: string, decision: "approved" | "rejected", approvedBy = "user") =>
    post<ChatResponse>(`/api/approve/${sessionId}`, {
      decision,
      approved_by: approvedBy,
    }),

  buildReport: (sessionId: string) => post<ReportInfo>(`/api/report/${sessionId}`, {}),

  /** Recent audit entries, newest first; optionally one database's only. */
  audit: (limit: number, connectionId?: string | null, signal?: AbortSignal) =>
    request<{ entries: AuditEntry[]; count: number }>(withDb(`/api/audit?limit=${limit}`, connectionId), { signal }),

  /** Writes currently paused for a decision, on every database (or one). */
  pendingApprovals: (connectionId?: string | null, signal?: AbortSignal) =>
    request<{ pending: PendingApproval[]; count: number }>(withDb("/api/approvals/pending", connectionId), { signal }),
};

/** Routes for one database. */
export function dbApi(connectionId: string) {
  const base = `/api/db/${encodeURIComponent(connectionId)}`;
  return {
    chat: (sessionId: string | null, userQuery: string) =>
      post<ChatResponse>(`${base}/chat`, {
        session_id: sessionId,
        user_query: userQuery,
      }),

    /** Deterministic dashboard aggregates; `period` is a year or "all". */
    overview: (period: string | null, signal?: AbortSignal) =>
      request<OverviewResponse>(
        period ? `${base}/dashboard/overview?period=${encodeURIComponent(period)}` : `${base}/dashboard/overview`,
        { signal },
      ),

    schema: (signal?: AbortSignal) => request<SchemaResponse>(`${base}/schema`, { signal }),

    /** First rows of one discovered table (read-only role, contact fields withheld). */
    tablePreview: (table: string, limit: number, signal?: AbortSignal) =>
      request<TablePreview>(`${base}/schema/tables/${encodeURIComponent(table)}/preview?limit=${limit}`, { signal }),

    systemStatus: (signal?: AbortSignal) => request<SystemStatus>(`${base}/system/status`, { signal }),
  };
}

export type DbApi = ReturnType<typeof dbApi>;

export function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
