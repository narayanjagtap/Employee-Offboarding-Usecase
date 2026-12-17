import { useNavigate } from "react-router-dom";
import { Bot, RefreshCw } from "lucide-react";
import { api, fmtDateTime } from "../api";
import { useLiveQuery } from "../live";
import { Badge, Button, Card, Empty, ErrorBox, PolicyNote, SystemTag, TrackChips } from "../components";

export default function Dashboard() {
  const nav = useNavigate();
  const cases = useLiveQuery(api.cases);
  const sys = useLiveQuery(api.systems);
  const hitl = useLiveQuery(() => api.hitl("PENDING"));

  const list = cases.data?.cases ?? [];
  const count = (pred: (s: string) => boolean) => list.filter((c) => pred(c.status)).length;
  const kpis = [
    { label: "Active cases", value: count((s) => s !== "CLOSED"), tone: "text-slate-900" },
    { label: "Awaiting review", value: hitl.data?.tasks.length ?? 0, tone: "text-brand-600" },
    { label: "Halted / waiting", value: count((s) => s === "HALTED" || s === "WAITING_NOTICE_PERIOD"), tone: "text-amber-600" },
    { label: "Needs attention", value: count((s) => s === "ATTENTION"), tone: "text-rose-600" },
    { label: "Closed", value: count((s) => s === "CLOSED"), tone: "text-emerald-600" },
  ];

  return (
    <div className="page">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="page-title">Employee offboarding</h1>
          <p className="page-sub">Monitoring only. AutomationEdge executes every step in Workday, ServiceNow, Active Directory, Entra ID, M365 + Purview, Intune, Payroll and CyberArk; this page shows what it reports.</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(sys.data?.systems ?? []).map((s) => (
            <span key={s.name} title={`${s.url} (${s.status})`}
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${s.ok ? "bg-white text-slate-700 ring-slate-200" : "bg-rose-50 text-rose-700 ring-rose-200"}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${s.ok ? "bg-emerald-500" : "bg-rose-500"}`} />{s.name}
            </span>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {kpis.map((k) => (
          <div key={k.label} className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
            <div className="text-xs text-slate-500">{k.label}</div>
            <div className={`mt-1 text-2xl font-semibold ${k.tone}`}>{k.value}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
        <Card title="Cases" actions={<Button size="sm" tone="ghost" onClick={cases.reload}><RefreshCw className="h-3.5 w-3.5" /></Button>} pad={false}>
          <ErrorBox error={cases.error} />
          {!cases.data ? <Empty>Loading...</Empty> : list.length === 0 ? <Empty>No cases yet. AutomationEdge registers a case when it picks up an approved Workday exit.</Empty> : (
            <ul className="divide-y divide-slate-100">
              {list.map((c) => (
                <li key={c.case_id} className="cursor-pointer px-4 py-3 hover:bg-slate-50" onClick={() => nav(`/cases/${c.case_id}`)}>
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900">{c.employee_name}</span>
                    <span className="text-sm text-slate-500">{c.employee_id}</span>
                    <span className="font-mono text-xs text-slate-400">{c.case_id}</span>
                    {c.ticket_number && <SystemTag system="ServiceNow" />}
                    {c.ticket_number && <span className="font-mono text-xs text-slate-600">{c.ticket_number}</span>}
                    <span className="flex-1" />
                    <span className="text-xs text-slate-400">{c.executor}</span>
                    <Badge status={c.status} />
                  </div>
                  <TrackChips tracks={c.tracks} compact={false} />
                  <div className="mt-1.5 text-xs text-slate-400">Current: {c.phase.replace(/_/g, " ")} - updated {fmtDateTime(c.updated_at)}</div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <div className="space-y-5">
          <Card title="How a case runs">
            <div className="space-y-2 text-sm text-slate-600">
              <p className="flex items-start gap-2"><Bot className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                Cases are started in AutomationEdge (workflow <span className="font-mono text-xs">Offboarding_E2E_Orchestrator</span>,
                run mode STAGE or E2E). AutomationEdge discovers the approved exit in Workday and registers the case here.</p>
              <p>Approvals (HITL #1-#5) are decided in ServiceNow - My Approvals. People act in each system's own portal
                (Systems page). This Control Centre has no controls: it only shows progress, results, waits and evidence.</p>
              <PolicyNote />
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
