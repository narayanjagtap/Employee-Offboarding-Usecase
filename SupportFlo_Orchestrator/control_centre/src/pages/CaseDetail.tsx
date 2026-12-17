import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ExternalLink, Mail } from "lucide-react";
import { api, fmtDateTime } from "../api";
import { useLiveQuery } from "../live";
import { Badge, Card, Empty, ErrorBox, EventRow, KV, OpenIn, PolicyNote, StepTracker, SystemTag, TrackChips } from "../components";
import { HitlCard } from "./HitlQueue";

export default function CaseDetail() {
  const { id = "" } = useParams();
  const { data: c, error } = useLiveQuery(() => api.case(id), [id]);
  const meta = useLiveQuery(api.meta);
  const [tab, setTab] = useState<"timeline" | "emails" | "context">("timeline");
  const list = useRef<HTMLUListElement>(null);
  // keep the timeline pinned to the newest event without scrolling the page itself
  useEffect(() => { if (tab === "timeline" && list.current) list.current.scrollTop = list.current.scrollHeight; }, [c?.events.length, tab]);

  if (error) return <div className="page"><ErrorBox error={error} /></div>;
  if (!c) return <div className="page text-sm text-slate-400">Loading...</div>;
  const ctx = c.context as Record<string, string | number | boolean | null>;
  const snUrl = meta.data?.servicenow_url && c.ticket_sys_id
    ? `${meta.data.servicenow_url}/nav_to.do?uri=${meta.data.ticket_table}.do?sys_id=${c.ticket_sys_id}` : null;
  const pending = c.hitl.filter((h) => h.status === "PENDING");

  return (
    <div className="page">
      <Link to="/" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><ArrowLeft className="h-4 w-4" /> All cases</Link>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="page-title">{c.employee_name}</h1>
            <Badge status={c.status} />
          </div>
          <p className="page-sub">
            {c.employee_id} - {String(ctx.Designation ?? "")} - {String(ctx.Department ?? "")} - last working day {String(ctx.Last_Working_Day ?? "-")}
          </p>
          <p className="mt-1 font-mono text-xs text-slate-400">{c.case_id} - exit {c.exit_id} - executor {c.executor} - opened {fmtDateTime(c.created_at)}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {c.ticket_number && (snUrl
            ? <a href={snUrl} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-2 text-sm font-medium text-emerald-800 ring-1 ring-inset ring-emerald-200 hover:bg-emerald-100">
                ServiceNow {c.ticket_number} <ExternalLink className="h-3.5 w-3.5" /></a>
            : <span className="font-mono text-sm">{c.ticket_number}</span>)}
        </div>
      </div>

      <TrackChips tracks={c.tracks} />

      {pending.length > 0 && (
        <div className="space-y-3">{pending.map((h) => <HitlCard key={h.task_id} t={h} />)}</div>
      )}

      <div className="grid gap-5 xl:grid-cols-[1fr_400px]">
        <div className="space-y-5">
          <Card title="Offboarding steps (prompt Steps 1-12)"><StepTracker c={c} /></Card>

          <Card pad={false} title={
            <div className="flex gap-1">
              {(["timeline", "emails", "context"] as const).map((t) => (
                <button key={t} onClick={() => setTab(t)}
                  className={`rounded-md px-2.5 py-1 text-xs font-semibold ${tab === t ? "bg-ink-900 text-white" : "text-slate-500 hover:bg-slate-100"}`}>
                  {t === "timeline" ? `Timeline (${c.events.length})` : t === "emails" ? `Emails (${c.emails.length})` : "Context"}
                </button>
              ))}
            </div>
          }>
            {tab === "timeline" && (c.events.length === 0 ? <Empty>No events.</Empty> : (
              <ul ref={list} className="max-h-[640px] overflow-y-auto">{c.events.map((e) => <EventRow key={e.id} e={e} />)}</ul>
            ))}
            {tab === "emails" && (c.emails.length === 0 ? <Empty>No emails sent yet.</Empty> : (
              <ul className="divide-y divide-slate-100">
                {c.emails.map((m) => (
                  <li key={m.id} className="px-4 py-3">
                    <div className="flex items-center gap-2"><Mail className="h-4 w-4 text-slate-400" />
                      <span className="text-sm font-medium">{m.subject}</span><span className="flex-1" />
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px]">{m.template?.split("_")[0]}</span>
                      <span className="text-xs text-slate-400">{fmtDateTime(m.ts)}</span></div>
                    <div className="mt-1 text-xs text-slate-500">To {m.recipients.join(", ")}{m.cc.length ? ` | CC ${m.cc.join(", ")}` : ""}</div>
                    <pre className="mt-2 whitespace-pre-wrap rounded-md bg-slate-50 p-3 font-sans text-xs text-slate-700">{m.body}</pre>
                  </li>
                ))}
              </ul>
            ))}
            {tab === "context" && (
              <div className="p-4">
                <KV items={Object.entries(ctx).filter(([, v]) => typeof v !== "object" || v === null).map(([k, v]) => [k, String(v ?? "")])} />
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-5">
          {(c.links?.length ?? 0) > 0 && (
            <Card title="See it in each system">
              <p className="mb-3 text-xs text-slate-500">Open the record each step changed, in that system's own UI. Navigation only; nothing is changed from here.</p>
              <ul className="space-y-1.5">
                {c.links!.map((l) => (
                  <li key={`${l.system}-${l.label}`} className="flex items-center gap-2">
                    <span className="w-24 shrink-0"><SystemTag system={l.system} /></span>
                    <OpenIn link={{ label: l.label, url: l.url }} compact={false} />
                  </li>
                ))}
              </ul>
            </Card>
          )}
          <Card title="People">
            <KV items={[
              ["Employee", `${ctx.Employee_Name ?? ""} (${ctx.Employee_Email ?? ""})`],
              ["Personal email", String(ctx.Personal_Email ?? "")],
              ["Manager", `${ctx.Manager_Name ?? ""} (${ctx.Manager_Email ?? ""})`],
              ["New employee", `${ctx.New_Employee_Name ?? ""} (${ctx.New_Employee_Email ?? ""})`],
              ["HR", String(ctx.HR_Email ?? "")],
            ]} />
          </Card>
          <Card title="Key results">
            <KV items={[
              ["Ticket", c.ticket_number ?? "-"],
              ["KT status", String(ctx.KT_Status ?? "-")],
              ["Devices", String(ctx.Device_Handover_Status ?? "-")],
              ["Pending devices", String(ctx.Pending_Devices || "-")],
              ["Clearance", String(ctx.Clearance_ID ?? "-")],
              ["Final payment", String(ctx.Final_Payment_Status ?? "-")],
              ["Amount", String(ctx.Pending_Amount ?? "-")],
              ["Transaction", String(ctx.Payment_Transaction_ID ?? "-")],
            ]} />
          </Card>
          <Card title="Where people act">
            <ul className="list-disc space-y-1 pl-4 text-xs text-slate-600">
              <li>HITL #1-#5 and the manager KT approval: ServiceNow, My Approvals</li>
              <li>Returned devices: ServiceNow hardware assets</li>
              <li>Finance, payroll and HR clearance, partner payment confirmation: Payroll portal</li>
              <li>Device check-in: Intune portal</li>
            </ul>
            <p className="pt-2 text-[11px] text-slate-400">AutomationEdge re-checks waiting steps by itself and reports every result here.</p>
          </Card>
          <PolicyNote />
        </div>
      </div>
    </div>
  );
}
