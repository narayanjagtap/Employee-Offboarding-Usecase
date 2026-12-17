import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, fmtDate, fmtInstant } from "../api";
import { useAuth } from "../auth";
import { Badge, Button, Card, Confirm, ErrorBox, Field, inputCls, KV, Loading, Notice, Page, Table } from "../components/ui";

export function Terminations() {
  const { hasRole } = useAuth();
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const q = useQuery({ queryKey: ["terminations", status, search], queryFn: () => api(`/terminations?limit=200${status ? `&status=${status}` : ""}${search ? `&search=${encodeURIComponent(search)}` : ""}`) });
  return (
    <Page title="Terminations" subtitle="Termination business processes and their canonical exit status."
      actions={hasRole("HR_PARTNER", "HR_ADMIN") ? <Link to="/terminations/new"><Button testId="new-termination">New termination</Button></Link> : undefined}>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input aria-label="Search terminations" placeholder="Worker, ID or exit…" className={inputCls} value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Status filter" className={`${inputCls} sm:w-56`} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {["PENDING_APPROVAL", "APPROVED", "EFFECTIVE", "DENIED", "CANCELED", "RESCINDED"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
        </select>
      </div>
      <ErrorBox error={q.error} />
      <Table testId="terminations-table" rows={q.data?.data} rowKey={(r) => r.exit_id} cols={[
        { key: "exit_id", label: "Exit", render: (r) => <Link className="text-brand underline" to={`/terminations/${r.exit_id}`}>{r.exit_id}</Link> },
        { key: "worker_name", label: "Worker", render: (r) => `${r.worker_name} (${r.worker_id})` },
        { key: "termination_date", label: "Termination date", hideSm: true },
        { key: "effective_at", label: "Effective (UTC)", render: (r) => fmtInstant(r.effective_at), hideSm: true },
        { key: "status", label: "Status", render: (r) => <Badge value={r.status} /> },
        { key: "awaiting", label: "Awaiting", hideSm: true, render: (r) => r.awaiting ?? "—" },
        { key: "supportflo_offboarding_status", label: "SupportFlo", render: (r) => <Badge value={r.supportflo_offboarding_status} /> },
      ]} />
    </Page>
  );
}

// Must match the values the backend accepts (services/terminations.py initiate()).
export const RISK_FLAGS: [string, string][] = [["STANDARD", "Standard"], ["ELEVATED", "Elevated"], ["HIGH", "High"]];
export const CONFIDENTIALITY: [string, string][] = [["STANDARD", "Standard"], ["RESTRICTED", "Restricted"]];

export function NewTermination() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [workerWid, setWorkerWid] = useState(params.get("worker") ?? "");
  const [search, setSearch] = useState("");
  const [form, setForm] = useState({ termination_date: "", last_day_of_work: "", exact_effective_local: "", primary_reason: "", urgency: "STANDARD",
    risk_flag: "STANDARD", confidentiality: "STANDARD", comment: "", acknowledge_warnings: false });
  const workers = useQuery({ queryKey: ["workers-active", search], queryFn: () => api(`/workers?status=active&limit=50${search ? `&search=${encodeURIComponent(search)}` : ""}`) });
  const worker = useQuery({ queryKey: ["worker", workerWid], queryFn: () => api(`/workers/${workerWid}`), enabled: !!workerWid });
  const reasons = useQuery({ queryKey: ["reasons"], queryFn: () => api("/termination-reasons") });
  const m = useMutation({
    mutationFn: () => api("/terminations", { body: { worker_wid: workerWid, ...form, last_day_of_work: form.last_day_of_work || null,
      exact_effective_local: form.exact_effective_local || null } }),
    onSuccess: (t) => { qc.invalidateQueries(); nav(`/terminations/${t.exit_id}`); },
  });
  const w = worker.data;
  const applicable = (reasons.data?.data ?? []).filter((r: any) => r.active && (!w || r.applies_to === "BOTH" || r.applies_to === w.worker_type) && r.exit_type !== "ADDITIONAL_JOB_END");
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const submit = (e: FormEvent) => { e.preventDefault(); m.mutate(); };
  return (
    <Page title="New termination" subtitle="Starts a Termination business process. Approvals follow the tenant's BP definition; nothing is effective until approved and the effective instant passes.">
      <form onSubmit={submit} className="space-y-4">
        <Card title="Worker">
          {!workerWid ? (
            <div className="space-y-2">
              <input aria-label="Find worker" placeholder="Search active workers…" className={inputCls} value={search} onChange={(e) => setSearch(e.target.value)} />
              <ul className="max-h-64 divide-y overflow-auto rounded border">
                {(workers.data?.data ?? []).map((x: any) => (
                  <li key={x.wid}><button type="button" className="w-full px-3 py-2 text-left text-sm hover:bg-slate-50" onClick={() => setWorkerWid(x.wid)}>
                    {x.display_name} · {x.worker_id} · {x.business_title ?? "—"} · {x.work_email}</button></li>
                ))}
              </ul>
            </div>
          ) : w ? (
            <div className="space-y-2">
              <KV items={[["Worker", `${w.display_name} (${w.worker_id})`], ["Email", w.work_email], ["Time zone", w.timezone], ["Primary position", w.business_title]]} />
              <Button variant="secondary" onClick={() => setWorkerWid("")}>Change worker</Button>
            </div>
          ) : <Loading />}
        </Card>
        <Card title="Termination details">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Termination date (worker-local date)" hint="Workday ends employment at 00:00:01 on the next local day.">
              <input type="date" required className={inputCls} value={form.termination_date} onChange={(e) => set("termination_date", e.target.value)} />
            </Field>
            <Field label="Last day of work"><input type="date" className={inputCls} value={form.last_day_of_work} onChange={(e) => set("last_day_of_work", e.target.value)} /></Field>
            <Field label="Exact effective local time (optional)" hint={`Wall time in ${w?.timezone ?? "the worker's zone"}; DST gaps and folds are rejected.`}>
              <input type="datetime-local" className={inputCls} value={form.exact_effective_local} onChange={(e) => set("exact_effective_local", e.target.value)} />
            </Field>
            <Field label="Primary reason">
              <select required className={inputCls} value={form.primary_reason} onChange={(e) => set("primary_reason", e.target.value)}>
                <option value="">Select…</option>
                {applicable.map((r: any) => <option key={r.id} value={r.id}>{r.name} ({r.category.toLowerCase()})</option>)}
              </select>
            </Field>
            <Field label="Urgency">
              <select className={inputCls} value={form.urgency} onChange={(e) => set("urgency", e.target.value)}>
                <option value="STANDARD">Standard</option><option value="EMERGENCY">Emergency</option>
              </select>
            </Field>
            <Field label="Risk flag">
              <select className={inputCls} value={form.risk_flag} onChange={(e) => set("risk_flag", e.target.value)}>
                {RISK_FLAGS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
            <Field label="Confidentiality" hint="Passed to SupportFlo on the exit event.">
              <select className={inputCls} value={form.confidentiality} onChange={(e) => set("confidentiality", e.target.value)}>
                {CONFIDENTIALITY.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Comment"><textarea className={inputCls} rows={2} value={form.comment} onChange={(e) => set("comment", e.target.value)} /></Field>
          <label className="mt-2 flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.acknowledge_warnings} onChange={(e) => set("acknowledge_warnings", e.target.checked)} />
            Acknowledge warnings (for example a back-dated termination)
          </label>
        </Card>
        <ErrorBox error={m.error} />
        <div className="flex gap-2">
          <Button type="submit" disabled={!workerWid || !form.termination_date || !form.primary_reason || m.isPending} testId="submit-termination">
            {m.isPending ? "Submitting…" : "Submit for approval"}</Button>
          <Button variant="secondary" onClick={() => nav(-1)}>Cancel</Button>
        </div>
      </form>
    </Page>
  );
}

const yesNo = (v?: boolean | null) => (v === true ? "Yes" : v === false ? "No" : "—");
const person = (name?: string | null, id?: string | null, email?: string | null) =>
  name ? <span>{name}{id ? ` (${id})` : ""}{email && <span className="block text-xs text-ink-soft">{email}</span>}</span> : "—";

// Read-only: what SupportFlo reads from Workday (Step 1) and the Offboarding_Status it writes back (Steps 3 and 12).
export function SupportFloOffboardingCard({ exitId }: { exitId: string }) {
  const q = useQuery({ queryKey: ["termination-supportflo", exitId], queryFn: () => api(`/terminations/${exitId}/supportflo-offboarding`) });
  if (q.error) return <Card title="SupportFlo offboarding"><ErrorBox error={q.error} /></Card>;
  if (!q.data) return <Card title="SupportFlo offboarding"><Loading /></Card>;
  const s = q.data;
  return (
    <div data-testid="supportflo-offboarding">
      <Card title="SupportFlo offboarding">
        {!s.is_offboarding_request && (
          <Notice>This exit is not approved yet, so SupportFlo does not see it as an offboarding request.</Notice>
        )}
        <div className="grid gap-4 lg:grid-cols-2">
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">Status written by SupportFlo (Steps 3 and 12)</h3>
            <KV items={[["Offboarding_Status", <span data-testid="supportflo-status"><Badge value={s.offboarding_status} /></span>],
              ["ServiceNow ticket", <span data-testid="supportflo-ticket">{s.offboarding_ticket_number ?? "—"}</span>],
              ["Last updated (logical time)", fmtInstant(s.offboarding_status_updated_at)],
              ["Updated by", s.offboarding_updated_by ?? "—"], ["Note", s.offboarding_note ?? "—"]]} />
            {s.history?.length > 0 && (
              <ol className="mt-3 space-y-1 text-sm" aria-label="Offboarding status history">
                {s.history.map((h: any, i: number) => (
                  <li key={i} className="flex flex-wrap items-center gap-2 rounded border border-slate-100 p-2">
                    <span className="text-xs text-ink-soft">{fmtInstant(h.logical_at)}</span>
                    <Badge value={h.from_status} /><span aria-hidden>→</span><Badge value={h.to_status} />
                    {h.ticket_number && <span className="text-xs text-ink-soft">{h.ticket_number}</span>}
                  </li>
                ))}
              </ol>
            )}
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">Data SupportFlo reads (Step 1)</h3>
            <KV items={[["Employee", person(s.employee_name, s.employee_id, s.employee_email)],
              ["Manager", person(s.manager_name, s.manager_id, s.manager_email)],
              ["New employee (successor)", person(s.new_employee_name, s.new_employee_id, s.new_employee_email)],
              ["HR contact", person(s.hr_name, null, s.hr_email)], ["Personal email", s.personal_email ?? "—"],
              ["Last working day", fmtDate(s.last_working_day)],
              ["Notice period completed", <span data-testid="supportflo-notice">{yesNo(s.notice_period_completed)}</span>],
              ["Personal email verified", <span data-testid="supportflo-personal-verified">{yesNo(s.personal_email_verified)}
                {s.personal_email_verified_at && <span className="block text-xs text-ink-soft">{fmtInstant(s.personal_email_verified_at)}</span>}</span>]]} />
          </div>
        </div>
        {s.exit_documents?.length > 0 && (
          <div className="mt-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">Exit documents (offboarding to-do)</h3>
            <ul className="space-y-1 text-sm" aria-label="Exit documents">
              {s.exit_documents.map((d: any) => (
                <li key={d.code} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-100 p-2">
                  <span>{d.name}{d.source !== "WORKDAY" && <span className="ml-1 text-xs text-ink-soft">(reference, from {d.source === "PAYROLL_SIMULATOR" ? "Payroll" : d.source})</span>}</span>
                  <span className="flex items-center gap-2">{d.document_ref && <span className="text-xs text-ink-soft">{d.document_ref}</span>}<Badge value={d.status} /></span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>
    </div>
  );
}

export function TerminationDetail() {
  const { exitId } = useParams();
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["termination", exitId], queryFn: () => api(`/terminations/${exitId}`) });
  const [action, setAction] = useState<null | "cancel" | "rescind" | "correct">(null);
  const [comment, setComment] = useState("");
  const [newDate, setNewDate] = useState("");
  const m = useMutation({
    mutationFn: (a: string) => a === "correct"
      ? api(`/terminations/${exitId}/correct`, { body: { expected_source_version: q.data.source_version, termination_date: newDate, comment } })
      : api(`/terminations/${exitId}/${a}`, { body: { comment } }),
    onSuccess: () => { setAction(null); setComment(""); qc.invalidateQueries(); },
  });
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data) return <Loading />;
  const t = q.data;
  const bp = t.business_process;
  const canCancel = hasRole("HR_PARTNER", "HR_ADMIN") && bp.status === "IN_PROGRESS";
  const canRescind = hasRole("HR_ADMIN") && bp.status === "SUCCESSFULLY_COMPLETED";
  return (
    <Page title={`${t.exit_id} · ${t.worker_name}`} subtitle={`${t.approval_ref} · ${t.kind.replace(/_/g, " ").toLowerCase()}`}
      actions={<>
        {canCancel && <Button variant="secondary" onClick={() => setAction("cancel")} testId="cancel-termination">Cancel BP</Button>}
        {canRescind && <Button variant="secondary" onClick={() => setAction("correct")} testId="correct-termination">Correct</Button>}
        {canRescind && <Button variant="danger" onClick={() => setAction("rescind")} testId="rescind-termination">Rescind</Button>}
      </>}>
      <ErrorBox error={m.error} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Exit (canonical view used by SupportFlo)">
          <KV items={[["Status", <Badge value={t.status} />], ["BP status", <Badge value={t.bp_status} />], ["Employment", t.employment_id],
            ["Termination date", fmtDate(t.termination_date)], ["Last day of work", fmtDate(t.last_day_of_work)],
            ["Effective (UTC)", fmtInstant(t.effective_at)], ["Native Workday effective", fmtInstant(t.native_effective_at)],
            ["Time zone", t.effective_timezone], ["Reason", t.reason_name], ["Urgency", t.urgency], ["Source version", t.source_version],
            ["Effective basis", t.canonical.effective_basis]]} />
        </Card>
        <Card title="Business process">
          <KV items={[["Event", bp.event_id], ["Status", <Badge value={bp.status} />], ["Awaiting", bp.awaiting ?? "—"], ["Initiated", fmtInstant(bp.created_at)]]} />
          <ol className="mt-3 space-y-2">
            {bp.steps.map((s: any) => (
              <li key={s.step_wid} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-100 p-2 text-sm">
                <span>{s.order}. {s.name} <span className="text-ink-faint">({s.type.toLowerCase()})</span></span>
                <span className="flex items-center gap-2"><Badge value={s.status} />{s.assignees.length > 0 && <span className="text-xs text-ink-soft">{s.assignees.map((a: any) => a.display_name).join(", ")}</span>}</span>
              </li>
            ))}
          </ol>
          <Link className="mt-2 inline-block text-sm text-brand underline" to={`/business-processes/${bp.event_wid}`}>Full process history</Link>
        </Card>
      </div>
      <SupportFloOffboardingCard exitId={exitId!} />
      <Card title="Versions">
        <Table rows={t.versions} rowKey={(v) => `${v.source_version}-${v.change_kind}`} cols={[
          { key: "source_version", label: "Version" }, { key: "change_kind", label: "Change" },
          { key: "termination_date", label: "Termination date" }, { key: "effective_at", label: "Effective", render: (v) => fmtInstant(v.effective_at) },
        ]} />
      </Card>
      <Card title="Integration events">
        <Table rows={t.outbox_events} rowKey={(e) => e.event_id} empty="No integration events yet (events are emitted on approval, correction and rescission)." cols={[
          { key: "sequence", label: "Seq" }, { key: "event_type", label: "Type" }, { key: "source_version", label: "Version" },
          { key: "available_at", label: "Available at", render: (e) => fmtInstant(e.available_at) },
        ]} />
      </Card>
      {action && (
        <Confirm title={{ cancel: "Cancel this business process?", rescind: "Rescind this termination?", correct: "Correct the termination date" }[action]}
          body={{ cancel: "The in-progress termination will be canceled. No integration event is emitted.",
            rescind: "The completed termination is reversed and an EXIT_RESCINDED event is emitted. This is audited.",
            correct: "Creates a corrected version and emits EXIT_UPDATED." }[action]}
          confirmLabel={action === "correct" ? "Save correction" : action === "rescind" ? "Rescind" : "Cancel BP"} danger={action !== "correct"}
          onCancel={() => setAction(null)} onConfirm={() => m.mutate(action)}>
          {action === "correct" && <Field label="New termination date"><input type="date" className={inputCls} value={newDate} onChange={(e) => setNewDate(e.target.value)} /></Field>}
          <Field label="Comment (required)"><textarea className={inputCls} rows={2} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
          {m.isPending && <Notice>Working…</Notice>}
        </Confirm>
      )}
    </Page>
  );
}
