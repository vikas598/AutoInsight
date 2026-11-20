// useConnections — the databases AutoInsight knows about (built-in + custom),
// which are connected, and how many writes each has awaiting approval.
//
// Loaded on start, refreshed after every change made here, when the window
// regains focus, and every 30 s (so pending counts from other tabs show up).

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, errorMessage } from "../api";
import type { Connection, NewConnection } from "../types";
import type { Load } from "./useOverview";

const REFRESH_MS = 30_000;

export type ChangeResult = { ok: true; connection?: Connection } | { ok: false; message: string };

export function useConnections() {
  const [list, setList] = useState<Load<Connection[]>>({ status: "loading" });
  const [maxConnected, setMaxConnected] = useState(5);
  /** Id of the connection a change is running for ("new" while adding one). */
  const [changing, setChanging] = useState<string | null>(null);
  const inFlight = useRef<AbortController | null>(null);

  const refresh = useCallback(() => {
    inFlight.current?.abort();
    const ctrl = new AbortController();
    inFlight.current = ctrl;
    api.connections(ctrl.signal)
      .then((r) => {
        setList({ status: "ready", data: r.connections, refreshing: false });
        setMaxConnected(r.max_connected);
      })
      .catch((e) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        // Keep showing the last good list; only an empty start shows the error
        setList((prev) => (prev.status === "ready" ? prev : { status: "error", message: errorMessage(e) }));
      });
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(refresh, REFRESH_MS);
    window.addEventListener("focus", refresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", refresh);
      inFlight.current?.abort();
    };
  }, [refresh]);

  const run = useCallback(async (key: string, action: () => Promise<Connection | void>): Promise<ChangeResult> => {
    setChanging(key);
    try {
      const connection = (await action()) ?? undefined;
      return { ok: true, connection };
    } catch (e) {
      return { ok: false, message: errorMessage(e) };
    } finally {
      setChanging(null);
      refresh();
    }
  }, [refresh]);

  const connect = useCallback((id: string) => run(id, () => api.connect(id)), [run]);
  const disconnect = useCallback((id: string) => run(id, () => api.disconnect(id)), [run]);
  const remove = useCallback((id: string) => run(id, () => api.removeConnection(id)), [run]);
  const reset = useCallback((id: string) => run(id, async () => { await api.resetDemo(id); }), [run]);
  const add = useCallback((body: NewConnection) => run("new", () => api.addConnection(body)), [run]);

  const all = useMemo(() => (list.status === "ready" ? list.data : []), [list]);
  const connected = useMemo(() => all.filter((c) => c.connected), [all]);
  const byId = useCallback((id: string | null) => all.find((c) => c.id === id) ?? null, [all]);

  return { list, all, connected, maxConnected, byId, refresh, connect, disconnect, remove, reset, add, changing };
}

export type ConnectionsState = ReturnType<typeof useConnections>;
