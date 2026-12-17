import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api, fmtDate, fmtInstant } from "../api";
import { useAuth } from "../auth";
import { Badge, Button, Card, Confirm, ErrorBox, Field, inputCls, KV, Loading, Page, Table } from "../components/ui";

type Act = { kind: "approve" | "deny" | "send-back" | "reassign"; step: any };

export function Tasks() {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const [scope, setScope] = useState("mine");
  const q = useQuery({ queryKey: ["tasks", scope], queryFn: () => api(`/tasks?scope=${scope}`) });
  const [act, setAct] = useState<Act | null>(null);
  const [comment, setComment] = useState("");
  const [toStep, setToStep] = useState("");
  const [addWorker, setAddWorker] = useState("");
  const m = useMutation({
    mutationFn: (a: Act) => {
      const id = a.step.step_wid;
      if (a.kind === "send-back") return api(`/tasks/${id}/send-back`, { body: { to_step_wid: toStep, reason: comment } });
      if (a.kind === "reassign") return api(`/tasks/${id}/reassign`, { body: { add_worker_ids: [addWorker.trim()], remove_worker_ids: a.step.assignees.map((x: any) => x.worker_id), reason: comment } });
      return api(`/tasks/${id}/${a.kind}`, { body: { comment, expected_lock_version: a.step.event.lock_version } });
    },
    onSuccess: () => { setAct(null); setComment(""); qc.invalidateQueries(); },
  });
  return (
    <Page title="Tasks" subtitle="Business process steps awaiting action."
      actions={hasRole("HR_ADMIN") ? (
        <select aria-label="Task scope" className={inputCls} value={scope} onChange={(e) => setScope(e.target.value)}>
          <option value="mine">My tasks</option><option value="all">All tasks</option>
        </select>) : undefined}>
      <ErrorBox error={q.error} />
      <Table testId="tasks-table" rows={q.data?.data} rowKey={(r) => r.step_wid} empty="No tasks awaiting you." cols={[
        { key: "name", label: "Step", render: (r) => <span>{r.name}<br /><span className="text-xs text-ink-soft">{r.event.business_process_name}</span></span> },
        { key: "subject", label: "Worker", render: (r) => <Link className="text-brand underline" to={`/business-processes/${r.event.event_wid}`}>{r.event.subject_name} ({r.event.subject_worker_id})</Link> },
        { key: "due_date", label: "Due", hideSm: true, render: (r) => fmtDate(r.due_date) },
        { key: "assignees", label: "Assignees", hideSm: true, render: (r) => r.assignees.map((a: any) => a.display_name).join(", ") || "—" },
        { key: "actions", label: "Actions", render: (r) => r.type === "SERVICE" ? <Badge value={r.status} /> : (
          <div className="flex flex-wrap gap-1">
            <Button onClick={() => setAct({ kind: "approve", step: r })} testId={`approve-${r.event.subject_worker_id}`}>{r.type === "TODO" ? "Done" : "Approve"}</Button>
            {r.type === "APPROVAL" && <Button variant="secondary" onClick={() => setAct({ kind: "deny", step: r })}>Deny</Button>}
            <Button variant="secondary" onClick={() => setAct({ kind: "send-back", step: r })}>Send back</Button>
            {hasRole("HR_ADMIN") && <Button variant="secondary" onClick={() => setAct({ kind: "reassign", step: r })}>Reassign</Button>}
          </div>) },
      ]} />
      {act && (
        <Confirm title={`${act.kind.replace("-", " ")}: ${act.step.name}`} body={`${act.step.event.subject_name} — ${act.step.event.business_process_name}`}
          confirmLabel={act.kind === "approve" ? "Confirm" : act.kind.replace("-", " ")} danger={act.kind === "deny"}
          onCancel={() => setAct(null)} onConfirm={() => m.mutate(act)}>
          {act.kind === "send-back" && <SendBackTarget eventWid={act.step.event.event_wid} value={toStep} onChange={setToStep} />}
          {act.kind === "reassign" && <Field label="Reassign to (worker ID)"><input className={inputCls} value={addWorker} onChange={(e) => setAddWorker(e.target.value)} placeholder="EMP-20002" /></Field>}
          <Field label={act.kind === "approve" ? "Comment (optional)" : "Reason"}><textarea className={inputCls} rows={2} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
          <ErrorBox error={m.error} />
        </Confirm>
      )}
    </Page>
  );
}

function SendBackTarget({ eventWid, value, onChange }: { eventWid: string; value: string; onChange: (v: string) => void }) {
  const q = useQuery({ queryKey: ["bp", eventWid], queryFn: () => api(`/business-processes/${eventWid}`) });
  const done = (q.data?.steps ?? []).filter((s: any) => s.status === "COMPLETED");
  return (
    <Field label="Send back to step">
      <select className={inputCls} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Select…</option>
        {done.map((s: any) => <option key={s.step_wid} value={s.step_wid}>{s.order}. {s.name}</option>)}
      </select>
    </Field>
  );
}

export function BusinessProcesses() {
  const [status, setStatus] = useState("");
  const q = useQuery({ queryKey: ["bps", status], queryFn: () => api(`/business-processes?limit=200${status ? `&status=${status}` : ""}`) });
  return (
    <Page title="Business processes" subtitle="All business process events in the tenant.">
      <select aria-label="Status filter" className={`${inputCls} sm:w-64`} value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option>{["IN_PROGRESS", "SUCCESSFULLY_COMPLETED", "DENIED", "CANCELED", "RESCINDED"].map((s) => <option key={s}>{s}</option>)}
      </select>
      <ErrorBox error={q.error} />
      <Table rows={q.data?.data} rowKey={(r) => r.event_wid} cols={[
        { key: "event_id", label: "Event", render: (r) => <Link className="text-brand underline" to={`/business-processes/${r.event_wid}`}>{r.event_id}</Link> },
        { key: "business_process_name", label: "Type" },
        { key: "subject_name", label: "Worker", render: (r) => `${r.subject_name} (${r.subject_worker_id})` },
        { key: "status", label: "Status", render: (r) => <Badge value={r.status} /> },
        { key: "current_step", label: "Current step", hideSm: true, render: (r) => r.current_step ?? "—" },
        { key: "created_at", label: "Initiated", hideSm: true, render: (r) => fmtInstant(r.created_at) },
      ]} />
    </Page>
  );
}

export function BusinessProcessDetail() {
  const { wid } = useParams();
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["bp", wid], queryFn: () => api(`/business-processes/${wid}`) });
  const retry = useMutation({ mutationFn: () => api(`/business-processes/${wid}/retry-service-step`, { method: "POST" }), onSuccess: () => qc.invalidateQueries() });
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data) return <Loading />;
  const b = q.data;
  const errored = b.steps.some((s: any) => s.status === "ERROR");
  return (
    <Page title={`${b.business_process_name}: ${b.subject_name}`} subtitle={b.event_id}
      actions={errored && hasRole("HR_ADMIN") ? <Button onClick={() => retry.mutate()}>Retry service step</Button> : undefined}>
      <ErrorBox error={retry.error} />
      <Card><KV items={[["Status", <Badge value={b.status} />], ["Awaiting", b.awaiting ?? "—"], ["Effective date", fmtDate(b.effective_date)],
        ["Initiated by", `${b.initiator} (${b.initiator_type})`], ["Initiated", fmtInstant(b.created_at)], ["Completed", fmtInstant(b.completed_at)]]} /></Card>
      <Card title="Steps">
        <Table rows={b.steps} rowKey={(s) => s.step_wid} cols={[
          { key: "order", label: "#" }, { key: "name", label: "Step" }, { key: "type", label: "Type", hideSm: true },
          { key: "status", label: "Status", render: (s) => <Badge value={s.status} /> },
          { key: "assignees", label: "Assignees", hideSm: true, render: (s) => s.assignees.map((a: any) => a.display_name).join(", ") || "—" },
          { key: "completed_by", label: "Completed by", hideSm: true, render: (s) => s.completed_by ?? "—" },
        ]} />
      </Card>
      <Card title="History">
        <Table rows={b.history} rowKey={(h) => `${h.logical_at}-${h.action}-${h.actor}`} cols={[
          { key: "logical_at", label: "When", render: (h) => fmtInstant(h.logical_at) }, { key: "action", label: "Action" },
          { key: "actor", label: "Actor" }, { key: "comment", label: "Comment", hideSm: true, render: (h) => h.comment ?? "—" },
        ]} />
      </Card>
    </Page>
  );
}
