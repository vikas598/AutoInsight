// Display helpers for databases (connections).

import type { Connection } from "../types";

/** Accent colour per connection colour name — a dot next to the name, never
 *  the only signal (the name is always shown too). */
const DOT: Record<string, string> = {
  blue: "#2563eb",
  emerald: "#059669",
  rose: "#e11d48",
  amber: "#d97706",
  slate: "#64748b",
};

export function dbColor(c: Pick<Connection, "color"> | null | undefined): string {
  return DOT[c?.color ?? ""] ?? DOT.slate;
}

export function hasFeature(c: Connection | null | undefined, feature: "overview" | "insights"): boolean {
  return !!c && (c.features as string[]).includes(feature);
}

/** Name for an id, falling back to the id itself (e.g. a removed database). */
export function dbName(all: Connection[], id: string): string {
  return all.find((c) => c.id === id)?.name ?? id;
}

const LAST_DB_KEY = "autoinsight:last-db";

export function readLastDb(): string | null {
  try { return window.localStorage.getItem(LAST_DB_KEY); } catch { return null; }
}

export function writeLastDb(id: string): void {
  try { window.localStorage.setItem(LAST_DB_KEY, id); } catch { /* private mode etc. */ }
}
