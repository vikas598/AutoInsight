// API client — thin wrapper over fetch. Endpoints and payloads mirror
// backend/app/api/main.py exactly; this layer only adds readable errors.
//
// Two groups:
//   * `api`          — routes that span every database (connections,
//                      approvals, audit, reports, health)
//   * `dbApi(id)`    — routes for one database, under /api/db/{id}/…
//
// Auth: the session lives in an HttpOnly cookie the browser sends itself.
// Changing requests carry `X-AutoInsight: 1` (the server's CSRF guard). A 401
// from any call dispatches the "autoinsight:auth-required" event, so the app
// can show the login page instead of an error.

import type {
  AppUser, AuditEntry, ChatResponse, Connection, InsightsCatalog, NewConnection, OverviewResponse, PendingApproval,
  Profile, ReportInfo, SchemaResponse, SystemStatus, TablePreview, UserRow,
} from "./types";

/** A failed request. `status` is 0 when the server could not be reached. */
export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export const AUTH_REQUIRED_EVENT = "autoinsight:auth-required";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response;
  const method = (init?.method ?? "GET").toUpperCase();
  const headers = new Headers(init?.headers);
  if (method !== "GET" && method !== "HEAD") headers.set("X-AutoInsight", "1");
  try {
    res = await fetch(url, { ...init, headers, credentials: "same-origin" });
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
    if (res.status === 401 && !url.startsWith("/api/auth/")) {
      window.dispatchEvent(new Event(AUTH_REQUIRED_EVENT));
    }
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

const patch = <T>(url: string, body: unknown) =>
  request<T>(url, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export const api = {
  health: (signal?: AbortSignal) => request<{ status: string }>("/api/health", { signal }),

  // ---- Accounts ----
  me: (signal?: AbortSignal) => request<{ user: AppUser }>("/api/auth/me", { signal }),
  signUp: (name: string, email: string, password: string) =>
    post<{ user: AppUser }>("/api/auth/signup", { name, email, password }),
  logIn: (email: string, password: string) => post<{ user: AppUser }>("/api/auth/login", { email, password }),
  logOut: () => post<{ ok: boolean }>("/api/auth/logout", {}),
  users: (signal?: AbortSignal) => request<{ users: UserRow[] }>("/api/users", { signal }),
  setRole: (userId: number, role: "admin" | "analyst") => patch<{ user: AppUser }>(`/api/users/${userId}`, { role }),

  // ---- Connections ----
  connections: (signal?: AbortSignal) =>
    request<{ connections: Connection[]; max_connected: number }>("/api/connections", { signal }),
  addConnection: (body: NewConnection) => post<Connection>("/api/connections", body),
  connect: (id: string) => post<Connection>(`/api/connections/${encodeURIComponent(id)}/connect`, {}),
  disconnect: (id: string) => post<Connection>(`/api/connections/${encodeURIComponent(id)}/disconnect`, {}),
  /** Admins: put a built-in demo database back to its seed data. */
  resetDemo: (id: string) =>
    post<{ connection_id: string; tables: Record<string, number>; seconds: number }>(`/api/connections/${encodeURIComponent(id)}/reset`, {}),
  removeConnection: (id: string) =>
    request<void>(`/api/connections/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // ---- Across databases ----
  /** Decide a paused write (admins approve; analysts may reject their own).
   *  It runs on the database its session belongs to; the server records the
   *  logged-in user as the decider. */
  approve: (sessionId: string, decision: "approved" | "rejected") =>
    post<ChatResponse>(`/api/approve/${sessionId}`, { decision }),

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

    /** What the AI Analyst knows about this database (subject, currency, period, suggestions). */
    profile: (signal?: AbortSignal) => request<Profile>(`${base}/profile`, { signal }),

    /** Which analyses this database supports. */
    insights: (signal?: AbortSignal) => request<InsightsCatalog>(`${base}/insights`, { signal }),

    /** Run a forecast / segmentation / anomaly check directly. */
    runInsight: (kind: "forecast" | "segments" | "anomalies", metric: string | null, horizon: number) =>
      post<ChatResponse>(`${base}/insights/run`, { kind, metric, horizon }),
  };
}

export type DbApi = ReturnType<typeof dbApi>;

export function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
