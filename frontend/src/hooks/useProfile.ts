// useProfile — the database's profile (GET /api/db/{id}/profile): subject,
// currency, period covered and suggested questions. Loaded once per database
// when it is first shown connected; a failure leaves the neutral defaults.
// For a database added by URI the first load may take a few seconds (the
// server reads the schema and asks the LLM to describe it); after that the
// server serves it from its cache.

import { useEffect, useMemo, useRef, useState } from "react";
import { dbApi, errorMessage } from "../api";
import type { Profile } from "../types";
import type { Load } from "./useOverview";

export function useProfile(connectionId: string, enabled: boolean) {
  const db = useMemo(() => dbApi(connectionId), [connectionId]);
  const [profile, setProfile] = useState<Load<Profile>>({ status: "idle" });
  const started = useRef(false);

  useEffect(() => {
    if (!enabled || started.current) return;
    started.current = true;
    const ctrl = new AbortController();
    let done = false;
    setProfile({ status: "loading" });
    db.profile(ctrl.signal)
      .then((data) => setProfile({ status: "ready", data, refreshing: false }))
      .catch((e) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        started.current = false;                     // try again next time it's shown
        setProfile({ status: "error", message: errorMessage(e) });
      })
      .finally(() => { done = true; });
    // Cut short (StrictMode remount, disabled mid-load): let the next run fetch
    return () => {
      if (!done) { ctrl.abort(); started.current = false; }
    };
  }, [db, enabled]);

  return profile.status === "ready" ? profile.data : null;
}
