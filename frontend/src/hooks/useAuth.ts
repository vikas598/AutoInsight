// useAuth — who is logged in. Asks the server once on start (GET
// /api/auth/me); the session itself is an HttpOnly cookie the page can't
// read. Any API call that gets a 401 (session expired, logged out in another
// tab) flips the state back to logged out, which shows the login page.

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, AUTH_REQUIRED_EVENT, errorMessage } from "../api";
import type { AppUser } from "../types";

export type AuthState =
  | { status: "loading" }
  | { status: "anonymous"; message?: string }
  | { status: "signed-in"; user: AppUser };

export function useAuth() {
  const [state, setState] = useState<AuthState>({ status: "loading" });

  useEffect(() => {
    const ctrl = new AbortController();
    api.me(ctrl.signal)
      .then((r) => setState({ status: "signed-in", user: r.user }))
      .catch((e) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setState({
          status: "anonymous",
          message: e instanceof ApiError && e.status === 401 ? undefined : errorMessage(e),
        });
      });
    const onExpired = () => setState((s) =>
      s.status === "signed-in" ? { status: "anonymous", message: "Your session has ended. Log in again to continue." } : s);
    window.addEventListener(AUTH_REQUIRED_EVENT, onExpired);
    return () => {
      ctrl.abort();
      window.removeEventListener(AUTH_REQUIRED_EVENT, onExpired);
    };
  }, []);

  const logIn = useCallback(async (email: string, password: string) => {
    const r = await api.logIn(email, password);
    setState({ status: "signed-in", user: r.user });
    return r.user;
  }, []);

  const signUp = useCallback(async (name: string, email: string, password: string) => {
    const r = await api.signUp(name, email, password);
    setState({ status: "signed-in", user: r.user });
    return r.user;
  }, []);

  /** Log out and reload, so nothing of this user's work stays in memory. */
  const logOut = useCallback(async () => {
    try { await api.logOut(); } catch { /* the cookie is cleared server-side when reachable */ }
    window.location.hash = "#/";
    window.location.reload();
  }, []);

  return { state, logIn, signUp, logOut };
}

export type Auth = ReturnType<typeof useAuth>;
