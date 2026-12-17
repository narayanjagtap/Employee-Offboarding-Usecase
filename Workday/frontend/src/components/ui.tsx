import { useState, type ReactNode } from "react";
import { ApiError } from "../api";

export function Page({ title, subtitle, actions, children }: { title: string; subtitle?: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <section className="space-y-4">
      <header className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">{title}</h1>
          {subtitle && <p className="text-sm text-ink-soft">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </header>
      {children}
    </section>
  );
}

export function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>
      {title && <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-ink-soft">{title}</h2>}
      {children}
    </div>
  );
}

type BtnProps = { children: ReactNode; onClick?: () => void; variant?: "primary" | "secondary" | "danger"; type?: "button" | "submit"; disabled?: boolean; testId?: string };
export function Button({ children, onClick, variant = "primary", type = "button", disabled, testId }: BtnProps) {
  const styles = {
    primary: "bg-brand text-white hover:bg-brand-dark",
    secondary: "border border-slate-300 bg-white text-ink hover:bg-slate-50",
    danger: "bg-red-600 text-white hover:bg-red-700",
  }[variant];
  return (
    <button type={type} onClick={onClick} disabled={disabled} data-testid={testId}
      className={`min-h-[40px] rounded-md px-3 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50 ${styles}`}>
      {children}
    </button>
  );
}

const tone: Record<string, string> = {
  ACTIVE: "bg-green-100 text-green-800", ENABLED: "bg-green-100 text-green-800", APPROVED: "bg-blue-100 text-blue-800",
  SUCCESSFULLY_COMPLETED: "bg-green-100 text-green-800", COMPLETED: "bg-green-100 text-green-800", SUCCEEDED: "bg-green-100 text-green-800",
  EFFECTIVE: "bg-slate-200 text-slate-800", ENDED: "bg-slate-200 text-slate-800", EXPIRED: "bg-amber-100 text-amber-800",
  PENDING_END: "bg-amber-100 text-amber-800", PENDING_APPROVAL: "bg-amber-100 text-amber-800", IN_PROGRESS: "bg-amber-100 text-amber-800",
  AWAITING_ACTION: "bg-amber-100 text-amber-800", QUEUED: "bg-amber-100 text-amber-800", PROCESSING: "bg-amber-100 text-amber-800",
  DENIED: "bg-red-100 text-red-800", CANCELED: "bg-red-100 text-red-800", RESCINDED: "bg-purple-100 text-purple-800",
  DISABLED: "bg-red-100 text-red-800", FAILED: "bg-red-100 text-red-800", GAVE_UP: "bg-red-100 text-red-800",
  COMPLETED_WITH_ERRORS: "bg-orange-100 text-orange-800", PAUSED: "bg-orange-100 text-orange-800",
};
export function Badge({ value }: { value?: string | null }) {
  if (!value) return <span className="text-ink-faint">—</span>;
  return <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${tone[value] ?? "bg-slate-100 text-slate-700"}`}>{value.replace(/_/g, " ")}</span>;
}

export type Col<T> = { key: string; label: string; render?: (row: T) => ReactNode; hideSm?: boolean };
export function Table<T extends Record<string, any>>({ cols, rows, empty = "No records.", rowKey, testId }:
  { cols: Col<T>[]; rows: T[] | undefined; empty?: string; rowKey: (r: T) => string; testId?: string }) {
  if (!rows) return <Loading />;
  if (!rows.length) return <p className="py-6 text-center text-sm text-ink-soft">{empty}</p>;
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white" data-testid={testId}>
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50">
          <tr>{cols.map((c) => <th key={c.key} scope="col" className={`px-3 py-2 text-left font-semibold text-ink-soft ${c.hideSm ? "hidden md:table-cell" : ""}`}>{c.label}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r) => (
            <tr key={rowKey(r)} className="hover:bg-slate-50">
              {cols.map((c) => <td key={c.key} className={`px-3 py-2 align-top text-ink ${c.hideSm ? "hidden md:table-cell" : ""}`}>{c.render ? c.render(r) : String(r[c.key] ?? "—")}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-ink">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-ink-soft">{hint}</span>}
    </label>
  );
}
export const inputCls = "block w-full min-h-[40px] rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand";

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  const e = error as ApiError;
  return (
    <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <p className="font-medium">{e.message ?? "Something went wrong."}</p>
      {(e.code || e.requestId) && <p className="mt-1 text-xs">{e.code}{e.field ? ` · field ${e.field}` : ""}{e.requestId ? ` · request ${e.requestId}` : ""}</p>}
    </div>
  );
}

export function Notice({ children }: { children: ReactNode }) {
  return <div role="status" className="rounded-md border border-blue-200 bg-brand-light p-3 text-sm text-brand-dark">{children}</div>;
}

export function Loading() {
  return <p className="py-6 text-center text-sm text-ink-soft" aria-live="polite">Loading…</p>;
}

export function KV({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
      {items.map(([k, v]) => (
        <div key={k} className="flex flex-col border-b border-slate-100 pb-1">
          <dt className="text-xs uppercase tracking-wide text-ink-faint">{k}</dt>
          <dd className="break-words text-ink">{v ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Shows a secret exactly once, with an explicit acknowledgement. Nothing is stored. */
export function SecretOnce({ label, value, onDone }: { label: string; value: string; onDone: () => void }) {
  const [shown, setShown] = useState(false);
  return (
    <div className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm" role="alert">
      <p className="font-medium text-amber-900">{label} — shown once. Store it in your secret manager now; it cannot be retrieved again.</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <code className="break-all rounded bg-white px-2 py-1" data-testid="secret-value">{shown ? value : "•".repeat(24)}</code>
        <Button variant="secondary" onClick={() => setShown((s) => !s)}>{shown ? "Hide" : "Reveal"}</Button>
        <Button variant="secondary" onClick={() => navigator.clipboard?.writeText(value)}>Copy</Button>
        <Button onClick={onDone}>I have stored it</Button>
      </div>
    </div>
  );
}

export function Confirm({ title, body, confirmLabel, danger, onConfirm, onCancel, children }:
  { title: string; body: ReactNode; confirmLabel: string; danger?: boolean; onConfirm: () => void; onCancel: () => void; children?: ReactNode }) {
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center" role="dialog" aria-modal="true" aria-labelledby="confirm-title">
      <div className="w-full max-w-md space-y-3 rounded-lg bg-white p-5 shadow-xl">
        <h2 id="confirm-title" className="text-lg font-semibold text-ink">{title}</h2>
        <div className="text-sm text-ink-soft">{body}</div>
        {children}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel}>Cancel</Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} testId="confirm-action">{confirmLabel}</Button>
        </div>
      </div>
    </div>
  );
}
