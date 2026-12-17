import { useState, type ReactNode } from "react";
import {
  AlertTriangle, CheckCircle2, Circle, CircleDashed, Clock, ExternalLink, Loader2, MinusCircle, PauseCircle, ShieldCheck, UserCheck, XCircle,
} from "lucide-react";
import { STEP_MAP, fmtTime, latestRuns, type Case, type Ev, type Hitl, type Run, type Tracks, type UiLink } from "./api";

// ------------------------------------------------------------------ status semantics
export type Tone = "ok" | "bad" | "warn" | "info" | "run" | "mute";

export function toneOf(status: string | null | undefined): Tone {
  const s = (status || "").toUpperCase();
  if (!s) return "mute";
  if (/RUNNING/.test(s)) return "run";
  if (/FAILED|REJECTED|ERROR|ATTENTION/.test(s)) return "bad";
  if (/HALTED|WAITING|PENDING|PARTIAL|RETAINED|AWAITING|REVIEW|NOT_CONFIGURED|NOT_APPROVED|SUBMITTED/.test(s)) return "warn";
  if (/SUCCESS|COMPLETED|APPROVED|CLOSED|CONTAINED|VERIFIED|PAID|RETURNED|DONE|OK|NEXT/.test(s)) return "ok";
  return "info";
}

const TONE_CLS: Record<Tone, string> = {
  ok: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  bad: "bg-rose-50 text-rose-700 ring-rose-600/20",
  warn: "bg-amber-50 text-amber-800 ring-amber-600/25",
  info: "bg-sky-50 text-sky-700 ring-sky-600/20",
  run: "bg-brand-50 text-brand-700 ring-brand-600/25",
  mute: "bg-slate-100 text-slate-500 ring-slate-400/20",
};

export function Badge({ status, label, className = "" }: { status: string | null | undefined; label?: string; className?: string }) {
  const t = toneOf(status);
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${TONE_CLS[t]} ${className}`}>
      {t === "run" && <Loader2 className="h-3 w-3 animate-spin" />}
      {(label ?? status ?? "-").replace(/_/g, " ")}
    </span>
  );
}

export function StatusIcon({ status, className = "h-4 w-4" }: { status: string | null | undefined; className?: string }) {
  const s = (status || "").toUpperCase();
  const t = toneOf(s);
  if (s === "NOT_CONFIGURED") return <MinusCircle className={`${className} text-slate-400`} />;
  if (t === "run") return <Loader2 className={`${className} animate-spin text-brand-600`} />;
  if (t === "ok") return <CheckCircle2 className={`${className} text-emerald-600`} />;
  if (t === "bad") return <XCircle className={`${className} text-rose-600`} />;
  if (t === "warn") return <PauseCircle className={`${className} text-amber-500`} />;
  if (t === "info") return <Circle className={`${className} text-sky-500`} />;
  return <CircleDashed className={`${className} text-slate-300`} />;
}

// ------------------------------------------------------------------ layout bits
export function Card({ title, actions, children, className = "", pad = true }: {
  title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; pad?: boolean;
}) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
          <div className="flex items-center gap-2">{actions}</div>
        </header>
      )}
      <div className={pad ? "p-4" : ""}>{children}</div>
    </section>
  );
}

export function Button({ children, onClick, tone = "default", disabled, size = "md", title, type = "button" }: {
  children: ReactNode; onClick?: () => void | Promise<void>; tone?: "default" | "primary" | "danger" | "ghost";
  disabled?: boolean; size?: "sm" | "md"; title?: string; type?: "button" | "submit";
}) {
  const [busy, setBusy] = useState(false);
  const cls = {
    default: "bg-white text-slate-700 ring-1 ring-inset ring-slate-300 hover:bg-slate-50",
    primary: "bg-brand-500 text-white hover:bg-brand-600 shadow-sm",
    danger: "bg-white text-rose-700 ring-1 ring-inset ring-rose-300 hover:bg-rose-50",
    ghost: "text-slate-600 hover:bg-slate-100",
  }[tone];
  const sz = size === "sm" ? "px-2.5 py-1 text-xs" : "px-3.5 py-2 text-sm";
  return (
    <button
      type={type}
      title={title}
      disabled={disabled || busy}
      onClick={async () => {
        if (!onClick) return;
        setBusy(true);
        try { await onClick(); } finally { setBusy(false); }
      }}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${cls} ${sz}`}
    >
      {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {children}
    </button>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-8 text-center text-sm text-slate-400">{children}</p>;
}

export function KV({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1.5 text-sm">
      {items.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-slate-500">{k}</dt>
          <dd className="min-w-0 break-words text-slate-800">{v ?? <span className="text-slate-300">-</span>}</dd>
        </div>
      ))}
    </dl>
  );
}

// ------------------------------------------------------------------ tracks
const TRACK_LABELS: [keyof Tracks, string][] = [
  ["security", "Security"], ["continuity", "Continuity / KT"], ["devices", "Devices"],
  ["identity", "Identity / AD"], ["pam", "CyberArk / PAM"], ["finance", "Finance"], ["closure", "Closure"],
];

export function TrackChips({ tracks, compact = false }: { tracks: Tracks; compact?: boolean }) {
  return (
    <div className={`grid gap-2 ${compact ? "grid-cols-4 lg:grid-cols-7" : "grid-cols-2 md:grid-cols-4 xl:grid-cols-7"}`}>
      {TRACK_LABELS.map(([k, label]) => {
        const v = tracks?.[k] || "PENDING";
        const t = toneOf(v === "PENDING" ? "" : v);
        const bar = { ok: "bg-emerald-500", bad: "bg-rose-500", warn: "bg-amber-400", info: "bg-sky-400", run: "bg-brand-500", mute: "bg-slate-200" }[t];
        return (
          <div key={k} className="min-w-0 rounded-lg border border-slate-200 bg-white px-2.5 py-2">
            <div className={`mb-1.5 h-1 rounded-full ${bar}`} />
            <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">{label}</div>
            {!compact && <div className="truncate text-xs font-medium text-slate-700" title={v}>{v.replace(/_/g, " ").toLowerCase()}</div>}
          </div>
        );
      })}
    </div>
  );
}

// ------------------------------------------------------------------ 12-step tracker
function stageStatus(run: Run | undefined): string {
  if (!run) return "";
  if (run.status === "COMPLETED") return "COMPLETED";
  return run.status === "HALTED" ? (run.outcome || "HALTED") : run.status;
}

export function StepTracker({ c }: { c: Case }) {
  const runs = latestRuns(c.runs);
  const hitl: Record<number, Hitl | undefined> = {};
  for (const h of c.hitl) if (!hitl[h.checkpoint] || h.status !== "REJECTED") hitl[h.checkpoint] = h;
  const col = (wf: 1 | 2) => STEP_MAP.filter((s) => s.workflow === wf);
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {([1, 2] as const).map((wf) => (
        <div key={wf}>
          <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Workflow {wf} - {wf === 1 ? "Intake, ticket & KT" : "Revocation, assets & settlement"}
          </div>
          <ol className="space-y-1">
            {col(wf).map((s) => {
              const st = stageStatus(runs[s.stage]);
              const h = s.hitlAfter ? hitl[s.hitlAfter] : undefined;
              const notConfigured = s.step === 10 && runs[s.stage] && c.tracks?.identity === "VERIFIED_AD_NOT_CONFIGURED";
              return (
                <li key={s.step}>
                  <div className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 hover:bg-slate-50">
                    <StatusIcon status={notConfigured && st === "COMPLETED" ? "NOT_CONFIGURED" : st} />
                    <span className="w-6 text-xs font-semibold text-slate-400">{s.step}</span>
                    <span className="flex-1 text-sm text-slate-700">{s.label}</span>
                    {st && st !== "COMPLETED" && <Badge status={st} />}
                    {notConfigured && <Badge status="NOT_CONFIGURED" label="AD not configured" />}
                  </div>
                  {s.hitlAfter && (
                    <div className="ml-7 flex items-center gap-2 border-l-2 border-dashed border-slate-200 py-1 pl-4 text-xs">
                      <UserCheck className={`h-3.5 w-3.5 ${h?.status === "APPROVED" ? "text-emerald-600" : h?.status === "PENDING" ? "text-amber-500" : h?.status === "REJECTED" ? "text-rose-600" : "text-slate-300"}`} />
                      <span className="text-slate-500">HITL #{s.hitlAfter}</span>
                      {h ? <Badge status={h.status} /> : <span className="text-slate-300">not reached</span>}
                      {h?.decision_by && <span className="truncate text-slate-400">by {h.decision_by}</span>}
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        </div>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ event timeline
const SYSTEM_CLS: Record<string, string> = {
  Workday: "bg-orange-100 text-orange-800", "Entra ID": "bg-blue-100 text-blue-800", M365: "bg-red-100 text-red-800",
  Purview: "bg-purple-100 text-purple-800", Intune: "bg-cyan-100 text-cyan-800", Payroll: "bg-green-100 text-green-800",
  ServiceNow: "bg-emerald-100 text-emerald-900", SMTP: "bg-slate-200 text-slate-700", "Control Centre": "bg-brand-100 text-brand-700",
  "Active Directory": "bg-indigo-100 text-indigo-800", CyberArk: "bg-sky-100 text-sky-900", AutomationEdge: "bg-amber-100 text-amber-800",
};

export function SystemTag({ system }: { system: string | null }) {
  if (!system) return null;
  return <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${SYSTEM_CLS[system] || "bg-slate-100 text-slate-600"}`}>{system}</span>;
}

export function EventRow({ e, showCase = false, onCase }: { e: Ev; showCase?: boolean; onCase?: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  const stageEdge = (e.step || "").startsWith("Stage ");
  return (
    <li className={`group border-b border-slate-100 last:border-0 ${stageEdge ? "bg-slate-50/70" : ""}`}>
      <button className="flex w-full items-start gap-3 px-4 py-2 text-left" onClick={() => setOpen(!open)}>
        <span className="mt-0.5 w-16 shrink-0 font-mono text-[11px] text-slate-400">{fmtTime(e.ts)}</span>
        <StatusIcon status={e.status} className="mt-0.5 h-4 w-4 shrink-0" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className={`text-sm ${stageEdge ? "font-semibold text-slate-800" : "text-slate-800"}`}>{e.step}</span>
            <SystemTag system={e.system} />
            {e.hitl_stage && <span className="rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700">{e.hitl_stage.replace("_", " #")}</span>}
            {e.link && <OpenIn link={e.link} />}
            {showCase && e.case_id && (
              <span role="link" onClick={(ev) => { ev.stopPropagation(); onCase?.(e.case_id!); }}
                className="cursor-pointer rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600 hover:bg-slate-200">{e.case_id}</span>
            )}
          </div>
          {e.detail && <p className={`mt-0.5 text-xs text-slate-500 ${open ? "" : "line-clamp-1"}`}>{e.detail}</p>}
          {e.error && <p className={`mt-0.5 font-mono text-xs text-rose-600 ${open ? "" : "line-clamp-2"}`}>{e.error}</p>}
          {open && (
            <div className="mt-2 grid gap-1 rounded-md bg-slate-50 p-2 font-mono text-[11px] text-slate-600">
              <div>Timestamp: {e.ts}</div>
              <div>Workflow_Name: {e.workflow || "-"} | Stage: {e.stage || "-"}</div>
              <div>Employee_ID: {e.employee_id || "-"} | Ticket_Number: {e.ticket_number || "-"} | HITL_Stage: {e.hitl_stage || "-"}</div>
              <div>Status: {e.status}{e.error ? ` | Error_Details: ${e.error}` : ""}</div>
              {e.data != null && <pre className="whitespace-pre-wrap break-all">{JSON.stringify(e.data, null, 1)}</pre>}
            </div>
          )}
        </div>
        <Badge status={e.status} className="shrink-0" />
      </button>
    </li>
  );
}

/** "Open in <system>" deep link into the system's own UI (navigation only; it never changes anything). */
export function OpenIn({ link, compact = true }: { link: UiLink; compact?: boolean }) {
  const external = /^https?:/.test(link.url);
  const cls = `inline-flex cursor-pointer items-center gap-1 rounded px-1.5 py-0.5 font-medium text-brand-700 ring-1 ring-inset ring-brand-200 hover:bg-brand-50 ${compact ? "text-[10px] opacity-70 group-hover:opacity-100" : "text-xs"}`;
  if (!compact) {
    return <a href={link.url} target={external ? "_blank" : undefined} rel="noreferrer" title={link.url} className={cls}>{link.label} <ExternalLink className="h-3 w-3" /></a>;
  }
  // inside an event row (a <button>): a span, not a nested <a>, like the case-id chip
  return (
    <span role="link" tabIndex={0} title={link.url} className={cls}
      onClick={(ev) => { ev.stopPropagation(); if (external) window.open(link.url, "_blank", "noopener"); else window.location.assign(link.url); }}>
      {link.label} <ExternalLink className="h-3 w-3" />
    </span>
  );
}

export function Pulse({ on }: { on: boolean }) {
  return (
    <span className="relative inline-flex h-2.5 w-2.5">
      {on && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />}
      <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${on ? "bg-emerald-500" : "bg-rose-500"}`} />
    </span>
  );
}

export function PolicyNote() {
  return (
    <div className="flex items-start gap-2 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-800">
      <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
      <span>
        Design-safe gating: access is revoked as soon as the exit is effective and the ticket exists (C1), never waiting for KT.
        Legal hold keeps licences (C3). Devices gate only settlement and closure (C4).
      </span>
    </div>
  );
}

export function ErrorBox({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <div className="flex items-center gap-2 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
      <AlertTriangle className="h-4 w-4" /> {error}
    </div>
  );
}

export function Since({ ts }: { ts: string }) {
  return <span className="inline-flex items-center gap-1 text-xs text-slate-400"><Clock className="h-3 w-3" />{fmtTime(ts)}</span>;
}
