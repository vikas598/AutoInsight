// SchemaBrowser — searchable list of the real tables from GET /api/schema,
// and the selected table's columns, constraints, relationships and an
// on-demand sample of rows.

import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Eye, KeyRound, Link2, Search, Sparkles, Table2 } from "lucide-react";
import { DataTable } from "../DataTable";
import { Button } from "../ui/Button";
import { formatValue, plural } from "../../lib/format";
import { PREVIEW_LIMIT, type DataSettingsState } from "../../hooks/useDataSettings";
import type { SchemaResponse, SchemaTable } from "../../types";

interface Props {
  schema: SchemaResponse;
  state: DataSettingsState;
}

export function SchemaBrowser({ schema, state }: Props) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string>(schema.tables[0]?.name ?? "");

  const tables = useMemo(() => {
    const q = query.trim().toLowerCase();
    const sorted = [...schema.tables].sort((a, b) => a.name.localeCompare(b.name));
    if (!q) return sorted;
    return sorted.filter((t) =>
      t.name.toLowerCase().includes(q) ||
      t.description?.toLowerCase().includes(q) ||
      t.columns.some((c) => c.name.toLowerCase().includes(q)));
  }, [schema.tables, query]);

  const table = schema.tables.find((t) => t.name === selected) ?? null;

  // On narrow screens the details sit below the list — bring them into view
  // once the newly selected table has rendered
  const scrollPending = useRef(false);
  const select = (name: string) => {
    scrollPending.current = !window.matchMedia("(min-width: 1024px)").matches;
    setSelected(name);
  };
  useEffect(() => {
    if (!scrollPending.current) return;
    scrollPending.current = false;
    document.getElementById("table-heading")?.scrollIntoView({ block: "start" });
  }, [selected]);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <aside aria-label="Tables" className="card self-start p-3">
        <label className="relative block">
          <span className="sr-only">Search tables and columns</span>
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-ink-muted" aria-hidden />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search tables or columns…"
            className="focus-ring h-9 w-full rounded-control border border-line-strong bg-surface pl-8 pr-3 text-sm text-ink placeholder:text-ink-muted"
          />
        </label>
        <ul className="mt-2 space-y-0.5">
          {tables.length === 0 && <li className="px-2 py-4 text-center text-xs text-ink-muted">No tables match “{query}”.</li>}
          {tables.map((t) => {
            const active = t.name === selected;
            return (
              <li key={t.name}>
                <button
                  type="button"
                  aria-current={active ? "true" : undefined}
                  onClick={() => select(t.name)}
                  className={`focus-ring flex w-full items-start gap-2.5 rounded-control px-2.5 py-2 text-left transition-colors ${
                    active ? "bg-primary-soft" : "hover:bg-surface-sunken"
                  }`}
                >
                  <Table2 className={`mt-0.5 h-4 w-4 shrink-0 ${active ? "text-primary" : "text-ink-muted"}`} aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-baseline justify-between gap-2">
                      <span className={`truncate font-mono text-[0.8125rem] ${active ? "font-semibold text-primary" : "text-ink"}`}>{t.name}</span>
                      <span className="shrink-0 text-2xs tabular-nums text-ink-muted">{plural(t.columns.length, "col")}</span>
                    </span>
                    {t.description && <span className="block truncate text-xs text-ink-muted">{t.description}</span>}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </aside>

      <div className="min-w-0">
        {table ? (
          <TableDetails key={table.name} table={table} schema={schema} state={state} onSelect={select} />
        ) : (
          <p className="card px-5 py-8 text-center text-sm text-ink-muted">Select a table to see its structure.</p>
        )}
      </div>
    </div>
  );
}

function TableDetails({ table, schema, state, onSelect }: {
  table: SchemaTable;
  schema: SchemaResponse;
  state: DataSettingsState;
  onSelect: (name: string) => void;
}) {
  const fkByColumn = new Map(table.foreign_keys.map((f) => [f.column, f]));
  // Relationships in both directions, from real foreign keys only
  const referencedBy = schema.tables.flatMap((t) =>
    t.foreign_keys.filter((f) => f.to_table === table.name).map((f) => ({ table: t.name, column: f.column, to_column: f.to_column })));
  const preview = state.previews[table.name] ?? { status: "idle" as const };
  const liveCount = preview.status === "ready" ? preview.data.row_count : null;

  return (
    <section aria-labelledby="table-heading" className="space-y-4">
      <div className="card px-5 py-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 id="table-heading" className="font-mono text-lg font-semibold text-ink">{table.name}</h2>
            {table.description && (
              <p className="mt-1 flex items-start gap-1.5 text-sm text-ink-secondary">
                <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-muted" aria-label="AI-generated description" />
                {table.description}
              </p>
            )}
          </div>
          <dl className="flex gap-6 text-right">
            <div>
              <dt className="text-2xs text-ink-muted">
                {liveCount !== null ? "Rows (live count)"
                  : table.kind === "view" ? "Rows"
                  : table.row_count_estimated ? "Rows (estimated)" : "Rows (when schema was read)"}
              </dt>
              <dd className="text-lg font-semibold tabular-nums text-ink">
                {liveCount === null && table.kind === "view"
                  ? <span className="text-sm font-medium text-ink-muted">View — load a sample</span>
                  : `${table.row_count_estimated && liveCount === null ? "~" : ""}${formatValue(liveCount ?? table.row_count, "count")}`}
              </dd>
            </div>
            <div>
              <dt className="text-2xs text-ink-muted">Columns</dt>
              <dd className="text-lg font-semibold tabular-nums text-ink">{table.columns.length}</dd>
            </div>
          </dl>
        </div>

        {(table.foreign_keys.length > 0 || referencedBy.length > 0) && (
          <div className="mt-4 grid grid-cols-1 gap-3 border-t border-line pt-3 sm:grid-cols-2">
            <Relations
              title="Links to"
              icon={ArrowRight}
              empty="No outgoing links"
              items={table.foreign_keys.map((f) => ({ table: f.to_table, label: `${f.column} → ${f.to_table}.${f.to_column}` }))}
              onSelect={onSelect}
            />
            <Relations
              title="Linked from"
              icon={ArrowLeft}
              empty="No other table links here"
              items={referencedBy.map((r) => ({ table: r.table, label: `${r.table}.${r.column} → ${r.to_column}` }))}
              onSelect={onSelect}
            />
          </div>
        )}
      </div>

      <div className="card overflow-hidden">
        <header className="border-b border-line px-5 py-3">
          <h3 className="text-sm font-semibold text-ink">Columns</h3>
          <p className="text-xs text-ink-muted">
            Types, keys and allowed values come from the database. Descriptions marked <Sparkles className="inline h-3 w-3 align-[-1px]" aria-label="AI" /> were written by the AI from the schema.
          </p>
        </header>
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-surface-sunken text-left text-xs text-ink-secondary">
              <tr>
                <th scope="col" className="px-4 py-2.5 font-semibold">Column</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Type</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Required</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Key</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Allowed values</th>
                <th scope="col" className="min-w-[12rem] px-4 py-2.5 font-semibold">Description</th>
              </tr>
            </thead>
            <tbody>
              {table.columns.map((c) => {
                const fk = fkByColumn.get(c.name);
                return (
                  <tr key={c.name} className="border-t border-line/70 align-top">
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[0.8125rem] text-ink">{c.name}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs text-ink-secondary">{c.type}</td>
                    <td className="px-4 py-2.5 text-xs text-ink-secondary">{c.nullable ? "Optional" : "Required"}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-xs">
                      {c.primary_key && (
                        <span className="inline-flex items-center gap-1 rounded bg-primary-soft px-1.5 py-0.5 font-medium text-primary">
                          <KeyRound className="h-3 w-3" aria-hidden /> Primary key
                        </span>
                      )}
                      {fk && (
                        <button type="button" onClick={() => onSelect(fk.to_table)}
                                className="focus-ring inline-flex items-center gap-1 rounded bg-surface-sunken px-1.5 py-0.5 font-medium text-ink-secondary hover:text-ink"
                                title={`References ${fk.to_table}.${fk.to_column} — open that table`}>
                          <Link2 className="h-3 w-3" aria-hidden /> {fk.to_table}.{fk.to_column}
                        </button>
                      )}
                      {!c.primary_key && !fk && <span className="text-ink-muted">—</span>}
                    </td>
                    <td className="px-4 py-2.5 text-xs">
                      {c.check_values.length ? (
                        <span className="flex flex-wrap gap-1">
                          {c.check_values.map((v) => (
                            <code key={v} className="rounded bg-surface-sunken px-1.5 py-0.5 font-mono text-[0.6875rem] text-ink-secondary">{v}</code>
                          ))}
                        </span>
                      ) : <span className="text-ink-muted">—</span>}
                    </td>
                    <td className="px-4 py-2.5 text-xs text-ink-secondary">{c.description || <span className="text-ink-muted">—</span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card overflow-hidden">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3">
          <div>
            <h3 className="text-sm font-semibold text-ink">Sample rows</h3>
            <p className="text-xs text-ink-muted">
              First {PREVIEW_LIMIT} rows by primary key, read with the read-only database role.
            </p>
          </div>
          <Button size="sm" icon={Eye} onClick={() => state.loadPreview(table.name)} disabled={preview.status === "loading"}>
            {preview.status === "ready" ? "Reload sample" : preview.status === "loading" ? "Loading…" : "Show sample rows"}
          </Button>
        </header>
        {preview.status === "idle" ? (
          <p className="px-5 py-6 text-center text-sm text-ink-muted">Sample rows are loaded only when you ask for them.</p>
        ) : preview.status === "loading" ? (
          <div className="space-y-2 p-5" aria-hidden>{[0, 1, 2].map((i) => <div key={i} className="h-8 animate-pulse rounded bg-surface-sunken" />)}</div>
        ) : preview.status === "error" ? (
          <p role="alert" className="px-5 py-6 text-sm text-danger">Sample rows could not be loaded. {preview.message}</p>
        ) : (
          <>
            <DataTable columns={preview.data.columns} rows={preview.data.rows} initialRows={PREVIEW_LIMIT}
                       maxHeightClass="max-h-[360px]" emptyMessage="This table has no rows." />
            <p className="border-t border-line px-5 py-2.5 text-xs text-ink-muted">
              Showing {preview.data.rows.length} of {formatValue(preview.data.row_count, "count")} rows.
              {preview.data.withheld_columns.length > 0 && (
                <> Contact details ({preview.data.withheld_columns.join(", ")}) are not shown here.</>
              )}
            </p>
          </>
        )}
      </div>
    </section>
  );
}

function Relations({ title, icon: Icon, items, empty, onSelect }: {
  title: string;
  icon: typeof ArrowRight;
  items: { table: string; label: string }[];
  empty: string;
  onSelect: (t: string) => void;
}) {
  return (
    <div>
      <div className="eyebrow mb-1.5 flex items-center gap-1"><Icon className="h-3 w-3" aria-hidden />{title}</div>
      {items.length === 0 ? (
        <p className="text-xs text-ink-muted">{empty}</p>
      ) : (
        <ul className="flex flex-wrap gap-1.5">
          {items.map((i) => (
            <li key={i.label}>
              <button type="button" onClick={() => onSelect(i.table)}
                      className="focus-ring rounded-full border border-line bg-surface px-2.5 py-1 font-mono text-[0.6875rem] text-ink-secondary hover:border-primary/40 hover:text-ink"
                      title={`Open ${i.table}`}>
                {i.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
