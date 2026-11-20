// DbBadge — a database's colour dot and name, used wherever something
// belongs to one database (approvals, audit rows, the switcher).

import { dbColor } from "../../lib/connections";
import type { Connection } from "../../types";

interface Props {
  connection: Pick<Connection, "name" | "color"> | null;
  /** Shown when the connection is unknown (e.g. it was removed). */
  fallback?: string;
  size?: "sm" | "md";
  className?: string;
}

export function DbDot({ connection, className = "" }: { connection: Pick<Connection, "color"> | null; className?: string }) {
  return (
    <span
      className={`inline-block h-2 w-2 shrink-0 rounded-full ${className}`}
      style={{ backgroundColor: dbColor(connection) }}
      aria-hidden
    />
  );
}

export function DbBadge({ connection, fallback = "Unknown database", size = "sm", className = "" }: Props) {
  return (
    <span
      className={`inline-flex max-w-full items-center gap-1.5 rounded-full border border-line bg-surface-sunken font-medium text-ink-secondary ${
        size === "sm" ? "px-2 py-0.5 text-2xs" : "px-2.5 py-1 text-xs"
      } ${className}`}
    >
      <DbDot connection={connection} />
      <span className="truncate">{connection?.name ?? fallback}</span>
    </span>
  );
}
