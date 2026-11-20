// Shared types mirroring the FastAPI response shapes (backend/app/api/main.py).

export type ChatStatus = "complete" | "needs_approval" | "error";

export type Intent =
  | "sql_read" | "sql_write"
  | "ml_forecast" | "ml_cluster" | "ml_anomaly"
  | "clarification" | "unsupported";

export interface QueryResult {
  columns: string[];
  rows: unknown[][];
  row_count: number;
  truncated: boolean;
  executed_sql: string;
}

export interface ChartConfig {
  chart_type: "line" | "bar" | "grouped_bar" | "pie" | "scatter"
            | "area" | "table" | "kpi" | "forecast_line" | "empty";
  data: Record<string, any>[];
  x_key: string;
  y_keys: string[];
  title: string;
}

export interface Assessment {
  sql: string;
  operation: string;              // INSERT | UPDATE | DELETE
  target_table: string;
  risk_score: number;
  risk_factors: Record<string, number>;
  requires_approval: boolean;
  preview_columns: string[];
  preview_rows: unknown[][];
  affected_rows: number;
  decision?: string;
  error?: string | null;
}

// ---- ML results (backend/app/agents/ml_agent.py) ----

/** How a measure is displayed. */
export type MeasureUnit = "count" | "money" | "number" | "ratio";

/** A measure an analysis uses, as described by the database's insights spec. */
export interface MeasureMeta {
  id: string;
  /** Short lowercase name used in sentences ("total spend"). */
  label: string;
  /** Plain-language question a chart answers ("How much they spend"). */
  title?: string | null;
  unit: MeasureUnit;
}

export interface ForecastSummary {
  model: string;                  // e.g. "SARIMA(1,1,1)(1,1,1,12)" or "ARIMA(1,1,1)"
  metric: string;                 // spec metric id
  metric_label: string;           // "Number of orders"
  unit: MeasureUnit;
  horizon_months: number;
  rmse: number;                   // in-sample RMSE, same unit as the metric
  n_training: number;             // monthly points used to fit
  /** Set when a fallback model was used or the result looks unreliable. */
  note?: string | null;
  follow_ups?: string[];
}

export interface ClusterSummary {
  k: number;
  silhouette_score: number;
  n_customers: number;            // = n_records (kept for older results)
  n_records: number;
  all_scores: Record<string, number>;   // silhouette per k tried
  entity: string;                 // "customer", "patient", …
  entity_plural: string;
  features: MeasureMeta[];
  follow_ups?: string[];
}

export interface AnomalySummary {
  contamination: number;          // expected share of records flagged (model setting)
  anomalies_found: number;
  total_records: number;
  entity: string;                 // "sale", "order", …
  entity_plural: string;
  features: MeasureMeta[];
  /** Measures to draw as bars per flagged record, and an optional warning
   *  when the first named measure is below the second. */
  compare?: { bars: string[]; warn_if_below?: string[]; warn_label?: string } | null;
  follow_ups?: string[];
}

/** GET /api/db/{id}/insights — which analyses a database supports. */
export interface InsightsCatalog {
  forecast: { id: string; label: string; unit: MeasureUnit }[];
  segments: { entity: string; entity_plural: string; features: MeasureMeta[] } | null;
  anomalies: { entity: string; entity_plural: string; features: MeasureMeta[] } | null;
  /** builtin: curated · generated: proposed by the LLM · derived: minimal, from the schema */
  source: "builtin" | "generated" | "derived";
  /** Parts of the spec that were dropped, and why. */
  problems: string[];
}

export type MLResult =
  | { technique: "forecast"; summary: ForecastSummary; chart_data: Record<string, unknown>[]; metrics: Record<string, number> }
  | { technique: "cluster"; summary: ClusterSummary; chart_data: Record<string, unknown>[]; metrics: Record<string, number> }
  | { technique: "anomaly"; summary: AnomalySummary; chart_data: Record<string, unknown>[]; metrics: Record<string, number> };

export interface ChatResponse {
  session_id: string;
  /** The database this conversation works on. */
  connection_id: string;
  status: ChatStatus;
  intent: Intent | string | null;
  response: string | null;
  sql_query: string | null;
  query_result: QueryResult | null;
  chart_config: ChartConfig | null;
  assessment: Assessment | null;
  /** Present for ML intents: the model's own summary and metrics. */
  ml_result?: MLResult | null;
  error: string | null;
}

export interface ReportInfo {
  filename: string;
  url: string;
  size_kb: number;
  entries: number;
}

export type Decision = "approved" | "rejected";

export interface UserMessage {
  id: string;
  role: "user";
  text: string;
  /** Set when the request never got a response (network / HTTP failure). */
  deliveryError?: string;
}

export interface AssistantMessage {
  id: string;
  role: "assistant";
  response: ChatResponse;
  /** For approval proposals: the decision the server confirmed receiving,
   *  or "elsewhere" when the server reports it was decided outside this
   *  conversation (outcome then lives in the audit log). */
  decision?: Decision | "elsewhere";
  /** For the server's reply to a decision: which decision it answers. */
  answersDecision?: Decision;
}

export type Message = UserMessage | AssistantMessage;

// ---------------------------------------------------------------------------
// Overview dashboard — GET /api/dashboard/overview
// (backend/app/services/dashboard_service.py documents every definition)
// ---------------------------------------------------------------------------

export interface ReportingPeriod {
  id: string;                 // "2024" | "all"
  label: string;
  start: string;              // ISO date, inclusive
  end_exclusive: string;      // ISO date, exclusive
  complete?: boolean;         // dataset's sale dates span the whole period
}

export interface MetricValue {
  value: number | null;
  previous: number | null;
}

/** One key figure on the Overview (backend/app/overview.py). */
export interface OverviewKpi extends MetricValue {
  id: string;
  label: string;
  unit: MeasureUnit;
  /** A current snapshot, not tied to the reporting period (no comparison). */
  snapshot: boolean;
  caption?: string | null;
}

export interface OverviewResponse {
  generated_at: string;
  /** builtin: curated · generated: proposed by the LLM · derived: generic, from the schema */
  source: "builtin" | "generated" | "derived";
  problems: string[];
  /** Range of the main date column; `noun` names its records ("orders"). */
  data_extent: { first: string; last: string; total: number; noun: string } | null;
  periods: ReportingPeriod[];
  period: ReportingPeriod | null;
  comparison: ReportingPeriod | null;
  comparison_unavailable_reason: string | null;
  kpis: OverviewKpi[];
  trend: {
    title: string;
    series: { id: string; label: string; unit: MeasureUnit }[];
    /** Every month of the period (zero-filled for counts and sums). */
    months: ({ month: string } & Record<string, number | string | null>)[];
  } | null;
  breakdowns: {
    id: string;
    title: string;
    group_label: string;
    measures: { id: string; label: string; unit: MeasureUnit }[];
    rows: ({ label: string } & Record<string, number | string | null>)[];
  }[];
  status: {
    title: string;
    caption?: string | null;
    snapshot: boolean;
    highlight?: string | null;
    total: number;
    rows: { status: string; count: number }[];
  } | null;
}

// ---------------------------------------------------------------------------
// Audit log — GET /api/audit (backend/app/services/audit_log.py)
// ---------------------------------------------------------------------------

export type AuditDecision = "auto_approved" | "approved" | "rejected" | "blocked" | "error";

export interface AuditEntry {
  timestamp: string;
  /** Email of the user whose request proposed the change (absent on old entries). */
  requested_by?: string | null;
  /** Which database the write was for. */
  connection_id: string;
  session_id: string;
  user_query: string;
  sql: string;
  operation: string;
  target_table: string;
  risk_score: number;
  risk_factors?: Record<string, number>;
  affected_rows: number;
  decision: AuditDecision | string;
  executed: boolean;
  approved_by: string | null;
  error: string | null;
}

// ---------------------------------------------------------------------------
// Approval queue — GET /api/approvals/pending
// (read from the LangGraph checkpointer; persistent, survives a restart)
// ---------------------------------------------------------------------------

export interface PendingApproval {
  session_id: string;
  /** The database the change would be made on. */
  connection_id: string;
  /** Its name, even when it is another user's private database. */
  connection_name?: string;
  /** Email of the user who asked for the change. */
  requested_by?: string | null;
  proposed_at: string | null;
  user_query: string;
  summary: string;
  assessment: Assessment;
}

// ---------------------------------------------------------------------------
// Schema — GET /api/schema (backend/app/api/main.py api_schema)
// ---------------------------------------------------------------------------

export interface SchemaColumn {
  name: string;
  type: string;
  nullable: boolean;
  primary_key: boolean;
  /** Written by the schema service's LLM enrichment step (or a stub). */
  description: string;
  /** Allowed values from a CHECK constraint, if any. */
  check_values: string[];
}

export interface SchemaTable {
  /** "orders", or "schema.table" for tables outside the public schema. */
  name: string;
  kind: "table" | "view";
  /** True when row_count is the planner's estimate (very large tables). */
  row_count_estimated?: boolean;
  description: string;
  /** Counted when the server first read the schema; may be stale. */
  row_count: number;
  columns: SchemaColumn[];
  foreign_keys: { column: string; to_table: string; to_column: string }[];
}

export interface SchemaResponse {
  table_count: number;
  total_rows: number;
  enriched: boolean;
  tables: SchemaTable[];
}

/** GET /api/schema/tables/{table}/preview */
export interface TablePreview {
  table: string;
  columns: string[];
  rows: unknown[][];
  limit: number;
  ordered_by: string[];
  withheld_columns: string[];
  /** Live COUNT(*) at request time. */
  row_count: number;
}

/** GET /api/system/status — non-secret facts only. */
export interface SystemStatus {
  app: { name: string; version: string };
  database: {
    type: string;
    reachable: boolean;
    separate_read_write_roles: boolean;
    writes_enabled: boolean;
    read_only_transactions: boolean;
    read_role_can_modify: boolean | null;
    error?: string;
  };
  llm: {
    provider: string;
    model: string | null;
    fast_model: string | null;
    api_key_configured: boolean;
    custom_endpoint: boolean;
  };
  safety: {
    approval_risk_threshold: number;
    approval_store: string;
    approval_store_persistent: boolean;
  };
  connection: Connection;
}

// ---------------------------------------------------------------------------
// Connections — GET /api/connections (backend/app/connections.py)
// Never contains credentials or host names.
// ---------------------------------------------------------------------------

/** Page-level features that only some databases support yet. */
export type ConnectionFeature = "overview" | "insights";

export interface Connection {
  id: string;
  name: string;
  kind: "builtin" | "custom";
  domain: string;
  subject: string;
  description: string;
  /** Accent colour name (blue, emerald, rose, amber, slate). */
  color: string;
  features: ConnectionFeature[] | string[];
  /** Database name only. */
  database: string;
  writes_enabled: boolean;
  connected: boolean;
  /** Only in GET /api/connections. */
  pending_approvals?: number;
}

// ---------------------------------------------------------------------------
// Accounts — /api/auth/* and /api/users (backend/app/auth.py)
// ---------------------------------------------------------------------------

export type Role = "admin" | "analyst";

export interface AppUser {
  id: number;
  email: string;
  name: string;
  role: Role;
  created_at: string;
}

export interface UserRow extends AppUser {
  last_login_at: string | null;
}

// ---------------------------------------------------------------------------
// Profile — GET /api/db/{id}/profile (backend/app/profiles.py)
// ---------------------------------------------------------------------------

export interface Profile {
  connection_id: string;
  /** builtin: hand-written · generated: by the LLM from the schema · generic: no LLM */
  source: "builtin" | "generated" | "generic";
  domain: string;
  subject: string;
  audience: string;
  /** Finishes "What would you like to know about …?" */
  about: string;
  blurb: string;
  /** ISO 4217 code, or null when unknown. */
  currency: string | null;
  money_style: "indian" | "western";
  date_column: string | null;
  date_range: { from: string; to: string; column: string; label: string } | null;
  glossary: string[];
  suggestions: { category: string; question: string }[];
}

export interface NewConnection {
  name: string;
  uri: string;
  write_uri?: string | null;
  allow_writes?: boolean;
}
