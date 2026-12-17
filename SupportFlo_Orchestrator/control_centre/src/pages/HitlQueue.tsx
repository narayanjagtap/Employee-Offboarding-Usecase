import { useState } from "react";
import { Link } from "react-router-dom";
import { ExternalLink, UserCheck } from "lucide-react";
import { api, fmtDateTime, type Hitl } from "../api";
import { useLiveQuery } from "../live";
import { Badge, Card, Empty } from "../components";

/** Human-readable rendering of nested payload values (no raw JSON for reviewers). */
function fmt(v: unknown): string {
  if (v == null || v === "") return "-";
  if (Array.isArray(v)) return v.length ? v.map(fmt).join(", ") : "none";
  if (typeof v === "object") return Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k.replace(/_/g, " ")}: ${fmt(x)}`).join("; ");
  return String(v);
}

function PayloadView({ p }: { p: Record<string, unknown> }) {
  const entries = Object.entries(p || {});
  if (!entries.length) return null;
  return (
    <div className="grid gap-2 text-sm md:grid-cols-2">
      {entries.map(([k, v]) => (
        <div key={k} className="min-w-0 rounded-lg bg-slate-50 px-3 py-2">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">{k.replace(/_/g, " ")}</div>
          {Array.isArray(v) ? (
            <ul className="mt-1 list-disc pl-4 text-xs text-slate-700">
              {v.map((x, i) => <li key={i}>{typeof x === "object" ? Object.values(x as object).filter(Boolean).join(" - ") : String(x)}</li>)}
            </ul>
          ) : v && typeof v === "object" ? (
            <dl className="mt-1 space-y-0.5 text-xs">
              {Object.entries(v as Record<string, unknown>).map(([a, b]) => (
                <div key={a} className="flex gap-2"><dt className="w-20 shrink-0 font-medium capitalize text-slate-500">{a.replace(/_/g, " ")}</dt>
                  <dd className="min-w-0 text-slate-700">{fmt(b)}</dd></div>
              ))}
            </dl>
          ) : (
            <div className="mt-0.5 break-words text-slate-800">{k.endsWith("url") ? <a className="text-brand-600 underline" href={String(v)} target="_blank" rel="noreferrer">open</a> : String(v ?? "-")}</div>
          )}
        </div>
      ))}
    </div>
  );
}

export function HitlCard({ t, showCase = false }: { t: Hitl; showCase?: boolean }) {
  const meta = useLiveQuery(api.meta);
  const ref = t.external_ref || null;
  const sn = meta.data?.servicenow_url;
  const url = ref?.url || (sn && ref?.task_sys_id ? `${sn}/nav_to.do?uri=sc_task.do?sys_id=${ref.task_sys_id}` : null);
  return (
    <div className="rounded-xl border-2 border-brand-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-500 text-white"><UserCheck className="h-4 w-4" /></span>
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold text-slate-900">HITL #{t.checkpoint} - {t.title}</div>
          <div className="text-xs text-slate-500">
            For {t.role} ({t.reviewer_email}) - waiting since {fmtDateTime(t.created_at)}
            {showCase && <> - <Link className="text-brand-600 hover:underline" to={`/cases/${t.case_id}`}>{t.case?.employee_name} {t.case?.ticket_number ? `(${t.case.ticket_number})` : ""}</Link></>}
          </div>
        </div>
        <Badge status={t.status} />
      </div>
      <PayloadView p={t.payload} />
      {t.status === "PENDING" && (
        <div className="mt-4 flex flex-wrap items-center gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
          <span className="flex-1">Decided in ServiceNow{ref?.approver ? ` by ${ref.approver}` : ""}
            {ref?.task_number ? ` - approval on ${ref.task_number}` : " - AutomationEdge is creating the approval"}. AutomationEdge polls it and continues the workflow.</span>
          {url && <a href={url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-medium text-amber-900 underline">Open in ServiceNow <ExternalLink className="h-3 w-3" /></a>}
        </div>
      )}
      {t.status !== "PENDING" && (
        <p className="mt-3 text-xs text-slate-500">{t.status.toLowerCase()} by {t.decision_by} {t.comment ? `- "${t.comment}"` : ""} at {fmtDateTime(t.decided_at)}</p>
      )}
    </div>
  );
}

export default function HitlQueue() {
  const [status, setStatus] = useState("PENDING");
  const { data } = useLiveQuery(() => api.hitl(status === "ALL" ? "" : status), [status]);
  const tasks = data?.tasks ?? [];
  return (
    <div className="page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="page-title">Human-in-the-loop queue</h1>
          <p className="page-sub">The five checkpoints: ticket review, KT scheduled, device inspection, pre-settlement clearance, shared privileged credential rotation (CyberArk). Rejecting #5 records an exception; it does not fail the case. Approvals are decided in ServiceNow (My Approvals); AutomationEdge reads the decision and resumes the workflow. This page is read-only.</p>
        </div>
        <div className="flex gap-1">
          {["PENDING", "APPROVED", "REJECTED", "ALL"].map((s) => (
            <button key={s} onClick={() => setStatus(s)} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${status === s ? "bg-ink-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"}`}>{s.toLowerCase()}</button>
          ))}
        </div>
      </div>
      {tasks.length === 0 ? <Card><Empty>Nothing {status === "PENDING" ? "waiting for review" : "here"}.</Empty></Card>
        : <div className="space-y-4">{tasks.map((t) => <HitlCard key={t.task_id} t={t} showCase />)}</div>}
    </div>
  );
}
