// UsersPage — admins see every account and change roles. The server keeps at
// least one admin and re-checks the role on every request, so a change takes
// effect on that user's next action.

import { useCallback, useEffect, useState } from "react";
import { CircleAlert, RefreshCw, ShieldCheck, UserRound } from "lucide-react";
import { api, errorMessage } from "../api";
import { PageContainer } from "../components/layout/PageContainer";
import { Button } from "../components/ui/Button";
import type { Load } from "../hooks/useOverview";
import type { AppUser, Role, UserRow } from "../types";

const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "Never";

export function UsersPage({ me }: { me: AppUser }) {
  const [users, setUsers] = useState<Load<UserRow[]>>({ status: "loading" });
  const [saving, setSaving] = useState<number | null>(null);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const load = useCallback(() => {
    setUsers((u) => (u.status === "ready" ? { ...u, refreshing: true } : { status: "loading" }));
    api.users()
      .then((r) => setUsers({ status: "ready", data: r.users, refreshing: false }))
      .catch((e) => setUsers({ status: "error", message: errorMessage(e) }));
  }, []);
  useEffect(load, [load]);

  const changeRole = async (u: UserRow, role: Role) => {
    setSaving(u.id);
    setMessage(null);
    try {
      await api.setRole(u.id, role);
      setMessage({ tone: "ok", text: `${u.name} is now ${role === "admin" ? "an admin" : "an analyst"}.` });
      load();
    } catch (e) {
      setMessage({ tone: "error", text: errorMessage(e) });
    } finally {
      setSaving(null);
    }
  };

  return (
    <PageContainer>
      <div className="space-y-5">
        <header className="flex flex-wrap items-start justify-between gap-3">
          <p className="max-w-2xl text-sm text-ink-secondary">
            Admins approve data changes on any database, see every proposal and the full audit log, and manage roles.
            Analysts ask questions and propose changes, which wait for an admin. New sign-ups join as analysts.
          </p>
          <Button size="sm" icon={RefreshCw} onClick={load}>Refresh</Button>
        </header>

        {message && (
          <p role={message.tone === "error" ? "alert" : "status"}
             className={`flex items-start gap-2 rounded-control border px-3 py-2 text-sm ${
               message.tone === "error" ? "border-danger/25 bg-danger-soft text-danger" : "border-success/25 bg-success-soft text-success"}`}>
            {message.tone === "error" && <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />}
            {message.text}
          </p>
        )}

        {users.status === "loading" || users.status === "idle" ? (
          <div className="card h-40 animate-pulse" aria-hidden />
        ) : users.status === "error" ? (
          <p role="alert" className="card px-5 py-4 text-sm text-danger">Users could not be loaded. {users.message}</p>
        ) : (
          <div className="card overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-surface-sunken text-left text-xs text-ink-secondary">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-semibold">Name</th>
                  <th scope="col" className="px-4 py-2.5 font-semibold">Email</th>
                  <th scope="col" className="px-4 py-2.5 font-semibold">Role</th>
                  <th scope="col" className="whitespace-nowrap px-4 py-2.5 font-semibold">Joined</th>
                  <th scope="col" className="whitespace-nowrap px-4 py-2.5 font-semibold">Last login</th>
                </tr>
              </thead>
              <tbody>
                {users.data.map((u) => (
                  <tr key={u.id} className="border-t border-line/70">
                    <td className="px-4 py-2.5">
                      <span className="flex items-center gap-2 font-medium text-ink">
                        {u.role === "admin"
                          ? <ShieldCheck className="h-4 w-4 text-primary" aria-hidden />
                          : <UserRound className="h-4 w-4 text-ink-muted" aria-hidden />}
                        {u.name}
                        {u.id === me.id && <span className="text-2xs font-normal text-ink-muted">(you)</span>}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-ink-secondary">{u.email}</td>
                    <td className="px-4 py-2.5">
                      <label>
                        <span className="sr-only">Role for {u.name}</span>
                        <select
                          value={u.role}
                          disabled={saving === u.id}
                          onChange={(e) => changeRole(u, e.target.value as Role)}
                          className="focus-ring h-8 rounded-control border border-line-strong bg-surface px-2 text-xs text-ink"
                        >
                          <option value="analyst">Analyst</option>
                          <option value="admin">Admin</option>
                        </select>
                      </label>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-xs text-ink-secondary">{when(u.created_at)}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-xs text-ink-secondary">{when(u.last_login_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </PageContainer>
  );
}
