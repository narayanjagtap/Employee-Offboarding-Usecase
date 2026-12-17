import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api, fmtDate, fmtInstant } from "../api";
import { useAuth } from "../auth";
import { Badge, Button, Card, ErrorBox, inputCls, KV, Loading, Page, Table } from "../components/ui";

export function Workers() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const q = useQuery({
    queryKey: ["workers", search, status],
    queryFn: () => api(`/workers?limit=200${search ? `&search=${encodeURIComponent(search)}` : ""}${status ? `&status=${status}` : ""}`),
  });
  return (
    <Page title="Workers" subtitle="Synthetic worker roster. Search by name, worker ID or email.">
      <div className="flex flex-col gap-2 sm:flex-row">
        <input aria-label="Search workers" placeholder="Search…" className={inputCls} value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Status" className={`${inputCls} sm:w-48`} value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option><option value="active">Active</option><option value="terminated">Terminated</option>
        </select>
      </div>
      <ErrorBox error={q.error} />
      <Table testId="workers-table" rows={q.data?.data} rowKey={(r) => r.wid} cols={[
        { key: "worker_id", label: "Worker ID", render: (r) => <Link className="text-brand underline" to={`/workers/${r.wid}`}>{r.worker_id}</Link> },
        { key: "display_name", label: "Name" },
        { key: "business_title", label: "Title", hideSm: true },
        { key: "supervisory_organization", label: "Organization", hideSm: true },
        { key: "manager_name", label: "Manager", hideSm: true },
        { key: "active", label: "Status", render: (r) => <Badge value={r.active ? "ACTIVE" : "ENDED"} /> },
      ]} />
    </Page>
  );
}

export function WorkerDetail() {
  const { wid } = useParams();
  const { hasRole } = useAuth();
  const q = useQuery({ queryKey: ["worker", wid], queryFn: () => api(`/workers/${wid}`) });
  const terms = useQuery({ queryKey: ["worker-terms", wid], queryFn: () => api(`/workers/${wid}/terminations`), enabled: hasRole("HR_PARTNER", "HR_ADMIN", "AUDITOR") });
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data) return <Loading />;
  const w = q.data;
  return (
    <Page title={`${w.display_name} (${w.worker_id})`} subtitle={`${w.worker_type === "EMPLOYEE" ? "Employee" : "Contingent worker"} · ${w.business_title ?? "no active position"}`}
      actions={hasRole("HR_PARTNER", "HR_ADMIN") && w.active ? <Link to={`/terminations/new?worker=${w.wid}`}><Button testId="start-termination">Start termination</Button></Link> : undefined}>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Profile">
          <KV items={[["Status", <Badge value={w.active ? "ACTIVE" : "ENDED"} />], ["Work email", w.work_email], ["Work phone", w.work_phone],
            ["Hire date", fmtDate(w.hire_date)], ["Original hire", fmtDate(w.original_hire_date)], ["Time zone", w.timezone], ["Country", w.country],
            ["Manager", w.manager_name ? `${w.manager_name} (${w.manager_id})` : "—"], ["Roles", w.roles.join(", ") || "—"], ["WID", <code className="text-xs">{w.wid}</code>]]} />
        </Card>
        <Card title="Workday account">
          {w.workday_account ? (
            <KV items={[["User name", w.workday_account.user_name], ["State", <Badge value={w.workday_account.state} />],
              ["Disabled flag", String(w.workday_account.account_disabled)], ["Expires at", fmtInstant(w.workday_account.account_expires_at)]]} />
          ) : <p className="text-sm text-ink-soft">No Workday account.</p>}
          <p className="mt-2 text-xs text-ink-soft">The Workday account is not the Microsoft Entra ID account; directory disablement is SupportFlo's responsibility.</p>
        </Card>
      </div>
      <Card title="Employments (jobs)">
        <Table rows={w.jobs} rowKey={(j) => j.job_wid} cols={[
          { key: "employment_id", label: "Employment ID" },
          { key: "is_primary", label: "Primary", render: (j) => (j.is_primary ? "Yes" : "No") },
          { key: "business_title", label: "Position" },
          { key: "location", label: "Location", hideSm: true },
          { key: "start_date", label: "Start", hideSm: true },
          { key: "end_effective_at", label: "Ends at", render: (j) => fmtInstant(j.end_effective_at), hideSm: true },
          { key: "status", label: "Status", render: (j) => <Badge value={j.status} /> },
          { key: "open_exit_id", label: "Open exit", render: (j) => (j.open_exit_id ? <Link className="text-brand underline" to={`/terminations/${j.open_exit_id}`}>{j.open_exit_id}</Link> : "—") },
        ]} />
      </Card>
      {terms.data && (
        <Card title="Termination history">
          <Table rows={terms.data.data} rowKey={(t) => t.exit_id} cols={[
            { key: "exit_id", label: "Exit", render: (t) => <Link className="text-brand underline" to={`/terminations/${t.exit_id}`}>{t.exit_id}</Link> },
            { key: "termination_date", label: "Termination date" },
            { key: "status", label: "Status", render: (t) => <Badge value={t.status} /> },
            { key: "reason_name", label: "Reason", hideSm: true },
          ]} />
        </Card>
      )}
      <Card title="Direct reports">
        {w.direct_reports.length ? (
          <ul className="list-inside list-disc text-sm">{w.direct_reports.map((r: any) => <li key={r.wid}><Link className="text-brand underline" to={`/workers/${r.wid}`}>{r.display_name}</Link> ({r.worker_id})</li>)}</ul>
        ) : <p className="text-sm text-ink-soft">None.</p>}
      </Card>
    </Page>
  );
}
