// ManageDatabasesDialog — connect / disconnect built-in demo databases, and
// add, connect, disconnect or remove databases given by URI.
//
// URIs go to the server once, over POST /api/connections; the server tests
// them, stores them encrypted and never sends them back.

import { useEffect, useRef, useState, type FormEvent } from "react";
import { CircleAlert, Database, Plug, PlugZap, Plus, RotateCcw, Trash2, X } from "lucide-react";
import type { ConnectionsState } from "../../hooks/useConnections";
import type { Connection } from "../../types";
import { Button } from "../ui/Button";
import { DbDot } from "./DbBadge";

interface Props {
  open: boolean;
  onClose: () => void;
  connections: ConnectionsState;
  /** Open a database right after connecting or adding it. */
  onOpenDb: (id: string) => void;
  /** Admins may reset the built-in demo databases to their seed data. */
  canReset: boolean;
}

const inputCls =
  "focus-ring h-9 w-full rounded-control border border-line-strong bg-surface px-3 text-sm text-ink placeholder:text-ink-muted";

export function ManageDatabasesDialog({ open, onClose, connections, onOpenDb, canReset }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [message, setMessage] = useState<{ tone: "error" | "ok"; text: string } | null>(null);
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { d.showModal(); setMessage(null); setConfirmRemove(null); setConfirmReset(null); }
    if (!open && d.open) d.close();
  }, [open]);

  const { all, connected, maxConnected, changing } = connections;
  const builtins = all.filter((c) => c.kind === "builtin");
  const custom = all.filter((c) => c.kind === "custom");
  const full = connected.length >= maxConnected;

  const act = async (c: Connection, action: "connect" | "disconnect" | "remove" | "reset") => {
    setMessage(null);
    const r = await connections[action](c.id);
    if (!r.ok) setMessage({ tone: "error", text: r.message });
    else if (action === "connect") setMessage({ tone: "ok", text: `${c.name} is connected.` });
    else if (action === "remove") setMessage({ tone: "ok", text: `${c.name} was removed.` });
    else if (action === "reset") setMessage({ tone: "ok", text: `${c.name} is back to its demo data. Press Refresh on open pages to see it.` });
    setConfirmRemove(null);
    setConfirmReset(null);
  };

  return (
    <dialog
      ref={ref}
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      aria-labelledby="manage-db-title"
      className="w-[min(94vw,40rem)] rounded-card border border-line bg-surface p-0 text-ink shadow-overlay backdrop:bg-navy-950/50"
    >
      <header className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
        <div>
          <h2 id="manage-db-title" className="text-base font-semibold text-ink">Databases</h2>
          <p className="mt-0.5 text-xs text-ink-muted">
            {connected.length} of {maxConnected} connected. Each database keeps its own conversation and results;
            switch between them from the top bar.
          </p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close" className="focus-ring -m-1 rounded p-1 text-ink-muted hover:text-ink">
          <X className="h-5 w-5" aria-hidden />
        </button>
      </header>

      <div className="max-h-[70vh] space-y-6 overflow-y-auto px-5 py-4">
        {message && (
          <p
            role={message.tone === "error" ? "alert" : "status"}
            className={`flex items-start gap-2 rounded-control border px-3 py-2 text-sm ${
              message.tone === "error" ? "border-danger/25 bg-danger-soft text-danger" : "border-success/25 bg-success-soft text-success"
            }`}
          >
            {message.tone === "error" && <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />}
            {message.text}
          </p>
        )}

        {connections.list.status === "error" && (
          <p role="alert" className="text-sm text-danger">The list of databases could not be loaded. {connections.list.message}</p>
        )}

        <section aria-labelledby="builtin-heading">
          <h3 id="builtin-heading" className="eyebrow">Built-in demo databases</h3>
          <ul className="mt-2 divide-y divide-line rounded-card border border-line">
            {builtins.map((c) => (
              <DbRow key={c.id} c={c} busy={changing === c.id} full={full}
                     onConnect={() => act(c, "connect")} onDisconnect={() => act(c, "disconnect")}
                     onOpen={() => { onOpenDb(c.id); onClose(); }}
                     onReset={canReset && c.connected && confirmReset !== c.id ? () => setConfirmReset(c.id) : undefined}
                     confirmReset={confirmReset === c.id
                       ? { onConfirm: () => act(c, "reset"), onCancel: () => setConfirmReset(null) }
                       : undefined} />
            ))}
          </ul>
        </section>

        <section aria-labelledby="custom-heading">
          <h3 id="custom-heading" className="eyebrow">Added by URI</h3>
          {custom.length > 0 ? (
            <ul className="mt-2 divide-y divide-line rounded-card border border-line">
              {custom.map((c) => (
                <DbRow key={c.id} c={c} busy={changing === c.id} full={full}
                       onConnect={() => act(c, "connect")} onDisconnect={() => act(c, "disconnect")}
                       onOpen={() => { onOpenDb(c.id); onClose(); }}
                       onRemove={confirmRemove === c.id ? undefined : () => setConfirmRemove(c.id)}
                       confirmRemove={confirmRemove === c.id
                         ? { onConfirm: () => act(c, "remove"), onCancel: () => setConfirmRemove(null) }
                         : undefined} />
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-sm text-ink-muted">None yet.</p>
          )}
          <AddForm
            connections={connections}
            full={full}
            onAdded={(c) => { setMessage({ tone: "ok", text: `${c.name} was added and connected.` }); }}
            onError={(text) => setMessage({ tone: "error", text })}
          />
        </section>
      </div>
    </dialog>
  );
}

interface RowProps {
  c: Connection;
  busy: boolean;
  full: boolean;
  onConnect: () => void;
  onDisconnect: () => void;
  onOpen: () => void;
  onRemove?: () => void;
  confirmRemove?: { onConfirm: () => void; onCancel: () => void };
  onReset?: () => void;
  confirmReset?: { onConfirm: () => void; onCancel: () => void };
}

function DbRow({ c, busy, full, onConnect, onDisconnect, onOpen, onRemove, confirmRemove, onReset, confirmReset }: RowProps) {
  return (
    <li className="px-3.5 py-3">
      <div className="flex flex-wrap items-start gap-3">
        <DbDot connection={c} className="mt-1.5 h-2.5 w-2.5" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-ink">
            {c.name}
            {c.connected && <span className="ml-2 text-2xs font-medium text-success">Connected</span>}
            {!c.writes_enabled && <span className="ml-2 text-2xs font-medium text-ink-muted">Read-only</span>}
          </p>
          <p className="mt-0.5 text-xs text-ink-muted">
            {c.description} <span className="font-mono">({c.database})</span>
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {c.connected ? (
            <>
              <Button size="sm" variant="ghost" onClick={onOpen}>Open</Button>
              <Button size="sm" icon={Plug} onClick={onDisconnect} disabled={busy} aria-busy={busy}>
                {busy ? "Working…" : "Disconnect"}
              </Button>
            </>
          ) : (
            <Button size="sm" variant="primary" icon={PlugZap} onClick={onConnect} disabled={busy || full} aria-busy={busy}
                    title={full ? "Disconnect another database first" : undefined}>
              {busy ? "Connecting…" : "Connect"}
            </Button>
          )}
          {onReset && (
            <Button size="sm" variant="ghost" icon={RotateCcw} onClick={onReset} disabled={busy}
                    aria-label={`Reset ${c.name} to its demo data`} title="Reset to the demo data" />
          )}
          {onRemove && (
            <Button size="sm" variant="ghost" icon={Trash2} onClick={onRemove} disabled={busy} aria-label={`Remove ${c.name}`} />
          )}
        </div>
      </div>
      {confirmReset && (
        <div role="alert" className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-control bg-warning-soft px-3 py-2 text-sm text-ink">
          <span>Reset {c.name}? Every change made to its data is undone and it goes back to the original demo data. This is recorded in the audit log.</span>
          <span className="flex gap-1.5">
            <Button size="sm" onClick={confirmReset.onCancel} disabled={busy}>Cancel</Button>
            <Button size="sm" variant="primary" onClick={confirmReset.onConfirm} disabled={busy} aria-busy={busy}>
              {busy ? "Resetting…" : "Reset"}
            </Button>
          </span>
        </div>
      )}
      {confirmRemove && (
        <div role="alert" className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-control bg-danger-soft px-3 py-2 text-sm text-danger">
          Remove {c.name}? Its saved address is deleted; the database itself is not touched.
          <span className="flex gap-1.5">
            <Button size="sm" onClick={confirmRemove.onCancel}>Cancel</Button>
            <Button size="sm" variant="primary" onClick={confirmRemove.onConfirm} disabled={busy}>Remove</Button>
          </span>
        </div>
      )}
    </li>
  );
}

interface AddProps {
  connections: ConnectionsState;
  full: boolean;
  onAdded: (c: Connection) => void;
  onError: (message: string) => void;
}

function AddForm({ connections, full, onAdded, onError }: AddProps) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [uri, setUri] = useState("");
  const [writeUri, setWriteUri] = useState("");
  const [allowWrites, setAllowWrites] = useState(false);
  const adding = connections.changing === "new";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const r = await connections.add({
      name: name.trim(), uri: uri.trim(),
      write_uri: writeUri.trim() || null, allow_writes: allowWrites,
    });
    if (r.ok && r.connection) {
      onAdded(r.connection);
      setName(""); setUri(""); setWriteUri(""); setAllowWrites(false); setOpen(false);
    } else if (!r.ok) {
      onError(r.message);
    }
  };

  if (!open) {
    return (
      <Button size="sm" icon={Plus} className="mt-3" onClick={() => setOpen(true)} disabled={full}
              title={full ? "Disconnect another database first" : undefined}>
        Add a PostgreSQL database
      </Button>
    );
  }

  return (
    <form onSubmit={submit} className="mt-3 space-y-3 rounded-card border border-line bg-surface-sunken/50 p-4">
      <p className="flex items-center gap-2 text-sm font-semibold text-ink">
        <Database className="h-4 w-4 text-primary" aria-hidden /> Add a PostgreSQL database
      </p>
      <label className="block text-xs font-medium text-ink-secondary">
        Name
        <input className={`${inputCls} mt-1`} value={name} onChange={(e) => setName(e.target.value)}
               maxLength={60} required placeholder="e.g. Pagila film rentals" />
      </label>
      <label className="block text-xs font-medium text-ink-secondary">
        Database URI (used for reading)
        <input className={`${inputCls} mt-1 font-mono`} value={uri} onChange={(e) => setUri(e.target.value)}
               required type="password" autoComplete="off" spellCheck={false}
               placeholder="postgresql://user:password@localhost:5432/database" />
      </label>
      <p className="text-2xs text-ink-muted">
        Every query runs in a read-only transaction. The URI is tested, stored encrypted on the server and never shown again.
      </p>
      <details className="text-xs text-ink-secondary">
        <summary className="focus-ring cursor-pointer rounded font-medium">Allow approved data changes (optional)</summary>
        <div className="mt-2 space-y-2">
          <label className="block font-medium">
            Separate write URI — a login allowed to change data
            <input className={`${inputCls} mt-1 font-mono`} value={writeUri} onChange={(e) => setWriteUri(e.target.value)}
                   type="password" autoComplete="off" spellCheck={false}
                   placeholder="postgresql://writer:password@localhost:5432/database" />
          </label>
          <label className="flex items-start gap-2">
            <input type="checkbox" checked={allowWrites} onChange={(e) => setAllowWrites(e.target.checked)}
                   disabled={!!writeUri.trim()}
                   className="focus-ring mt-0.5 h-4 w-4 rounded border-line-strong accent-[rgb(var(--color-primary))]" />
            <span>Or allow approved changes through the read URI above. Every change still needs approval when it is risky.</span>
          </label>
          <p className="text-2xs text-ink-muted">Leave both empty to connect read-only.</p>
        </div>
      </details>
      <div className="flex justify-end gap-2">
        <Button size="sm" variant="ghost" onClick={() => setOpen(false)} disabled={adding}>Cancel</Button>
        <Button size="sm" variant="primary" type="submit" disabled={adding || !name.trim() || !uri.trim()} aria-busy={adding}>
          {adding ? "Testing connection…" : "Test and connect"}
        </Button>
      </div>
    </form>
  );
}
