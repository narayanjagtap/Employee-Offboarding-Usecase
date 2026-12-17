import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Pause, Play } from "lucide-react";
import { api, type Ev } from "../api";
import { useLive, useLiveQuery } from "../live";
import { Badge, Button, Card, Empty, EventRow, Pulse } from "../components";

const SYSTEMS = ["All", "Workday", "Entra ID", "M365", "Purview", "Intune", "Payroll", "ServiceNow", "SMTP", "Control Centre"];
const STATUSES = ["All", "Problems", "HITL"];

export default function Execution() {
  const nav = useNavigate();
  const { connected } = useLive();
  const { data } = useLiveQuery(() => api.events(0));
  const cases = useLiveQuery(api.cases);
  const [caseF, setCaseF] = useState("All");
  const [sysF, setSysF] = useState("All");
  const [stF, setStF] = useState("All");
  const [follow, setFollow] = useState(true);
  const list = useRef<HTMLUListElement>(null);

  const events = useMemo(() => (data?.events ?? []).filter((e: Ev) =>
    (caseF === "All" || e.case_id === caseF) &&
    (sysF === "All" || e.system === sysF) &&
    (stF === "All" || (stF === "Problems" ? /FAILED|HALTED|PARTIAL|PENDING|RETAINED|REJECTED/.test(e.status) : !!e.hitl_stage))), [data, caseF, sysF, stF]);

  useEffect(() => { if (follow && list.current) list.current.scrollTop = list.current.scrollHeight; }, [events.length, follow]);

  const running = (cases.data?.cases ?? []).flatMap((c) => c.runs.filter((r) => r.status === "RUNNING").map((r) => ({ c, r })));

  return (
    <div className="page">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="page-title">Live execution</h1>
          <p className="page-sub">Every step of every workflow as it happens: the structured audit log (Timestamp, Workflow, Employee, Ticket, Step, HITL stage, Status, Error).</p>
        </div>
        <div className="flex items-center gap-2 text-sm text-slate-500"><Pulse on={connected} /> {connected ? "streaming" : "offline"}</div>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        {running.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 px-4 py-3 text-sm text-slate-400 md:col-span-3">No stage is running right now.</div>
        ) : running.map(({ c, r }) => (
          <button key={r.run_id} onClick={() => nav(`/cases/${c.case_id}`)} className="rounded-xl border border-brand-200 bg-brand-50/60 px-4 py-3 text-left">
            <div className="flex items-center justify-between"><span className="text-sm font-semibold text-slate-800">{c.employee_name}</span><Badge status="RUNNING" /></div>
            <div className="mt-1 text-xs text-slate-600">{r.stage.replace(/_/g, " ")} - {r.executor}</div>
          </button>
        ))}
      </div>

      <Card pad={false} title={`${events.length} events`} actions={
        <>
          <select className="input py-1 text-xs" value={caseF} onChange={(e) => setCaseF(e.target.value)}>
            <option value="All">All cases</option>
            {(cases.data?.cases ?? []).map((c) => <option key={c.case_id} value={c.case_id}>{c.case_id} - {c.employee_name}</option>)}
          </select>
          <select className="input py-1 text-xs" value={sysF} onChange={(e) => setSysF(e.target.value)}>
            {SYSTEMS.map((s) => <option key={s}>{s}</option>)}
          </select>
          <select className="input py-1 text-xs" value={stF} onChange={(e) => setStF(e.target.value)}>
            {STATUSES.map((s) => <option key={s}>{s}</option>)}
          </select>
          <Button size="sm" tone="ghost" onClick={() => setFollow(!follow)}>{follow ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}{follow ? "Following" : "Paused"}</Button>
        </>
      }>
        {events.length === 0 ? <Empty>No events yet.</Empty> : (
          <ul ref={list} className="max-h-[calc(100vh-330px)] overflow-y-auto">
            {events.map((e) => <EventRow key={e.id} e={e} showCase onCase={(id) => nav(`/cases/${id}`)} />)}
          </ul>
        )}
      </Card>
    </div>
  );
}
