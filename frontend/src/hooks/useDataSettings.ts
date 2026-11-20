// useDataSettings — schema, system status and on-demand table previews for
// the Data & Settings page. Schema and status load on first visit and on
// Refresh (no polling); previews load only when asked for, per table.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, dbApi, errorMessage } from "../api";
import type { SchemaResponse, SystemStatus, TablePreview } from "../types";
import type { Load } from "./useOverview";

export const PREVIEW_LIMIT = 10;

const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";

export function useDataSettings(connectionId: string, enabled: boolean) {
  const db = useMemo(() => dbApi(connectionId), [connectionId]);
  const [schema, setSchema] = useState<Load<SchemaResponse>>({ status: "idle" });
  const [status, setStatus] = useState<Load<SystemStatus>>({ status: "idle" });
  const [health, setHealth] = useState<Load<{ status: string }>>({ status: "idle" });
  const [previews, setPreviews] = useState<Record<string, Load<TablePreview>>>({});
  const [reloadKey, setReloadKey] = useState(0);
  const loadedKey = useRef<number | null>(null);
  const previewCtrl = useRef<AbortController | null>(null);
  const previewTable = useRef<string | null>(null);
  const previewInFlight = useRef(false);

  useEffect(() => {
    if (!enabled || loadedKey.current === reloadKey) return;
    loadedKey.current = reloadKey;
    const ctrl = new AbortController();
    let pending = 3;
    const settle = () => { pending -= 1; };
    const keep = <T,>(prev: Load<T>): Load<T> =>
      prev.status === "ready" ? { ...prev, refreshing: true } : { status: "loading" };

    setSchema(keep);
    db.schema(ctrl.signal)
      .then((data) => setSchema({ status: "ready", data, refreshing: false }))
      .catch((e) => { if (!isAbort(e)) setSchema({ status: "error", message: errorMessage(e) }); })
      .finally(settle);

    setStatus(keep);
    db.systemStatus(ctrl.signal)
      .then((data) => setStatus({ status: "ready", data, refreshing: false }))
      .catch((e) => { if (!isAbort(e)) setStatus({ status: "error", message: errorMessage(e) }); })
      .finally(settle);

    setHealth(keep);
    api.health(ctrl.signal)
      .then((data) => setHealth({ status: "ready", data, refreshing: false }))
      .catch((e) => { if (!isAbort(e)) setHealth({ status: "error", message: errorMessage(e) }); })
      .finally(settle);

    return () => {
      if (pending > 0) {
        ctrl.abort();
        if (loadedKey.current === reloadKey) loadedKey.current = null;
      }
    };
  }, [db, enabled, reloadKey]);

  const refresh = useCallback(() => {
    setPreviews({});                       // previews may be stale too
    setReloadKey((k) => k + 1);
  }, []);

  const loadPreview = useCallback((table: string) => {
    // Same table already loading (e.g. a double click): don't send it twice
    if (previewInFlight.current && previewTable.current === table) return;
    previewCtrl.current?.abort();          // only the latest request counts
    const ctrl = new AbortController();
    previewCtrl.current = ctrl;
    previewTable.current = table;
    previewInFlight.current = true;
    setPreviews((p) => ({ ...p, [table]: { status: "loading" } }));
    db.tablePreview(table, PREVIEW_LIMIT, ctrl.signal)
      .then((data) => setPreviews((p) => ({ ...p, [table]: { status: "ready", data, refreshing: false } })))
      .catch((e) => {
        if (isAbort(e)) {
          // Superseded by a request for another table: go back to idle rather
          // than spinning forever. (If this table was re-requested, the newer
          // request owns its state.)
          if (previewTable.current !== table) setPreviews((p) => ({ ...p, [table]: { status: "idle" } }));
          return;
        }
        setPreviews((p) => ({ ...p, [table]: { status: "error", message: errorMessage(e) } }));
      })
      .finally(() => { if (previewCtrl.current === ctrl) previewInFlight.current = false; });
  }, [db]);

  const busy = schema.status === "loading" || status.status === "loading" ||
    (schema.status === "ready" && schema.refreshing) || (status.status === "ready" && status.refreshing);

  return { schema, status, health, previews, loadPreview, refresh, busy };
}

export type DataSettingsState = ReturnType<typeof useDataSettings>;
