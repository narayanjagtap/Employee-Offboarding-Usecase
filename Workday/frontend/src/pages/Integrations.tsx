import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { api, fmtInstant } from "../api";
import { useAuth } from "../auth";
import { Badge, Button, Card, ErrorBox, Field, inputCls, KV, Loading, Notice, Page, SecretOnce, Table } from "../components/ui";

const EVENT_TYPES = ["EXIT_APPROVED", "EXIT_UPDATED", "EXIT_RESCINDED", "EMPLOYMENT_REACTIVATED", "CONTRACT_END_APPROVED", "EMERGENCY_EXIT_APPROVED"];

export function IntegrationEvents() {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["events"], queryFn: () => api("/integration-events?limit=200"), refetchInterval: 10_000 });
  const [open, setOpen] = useState<string | null>(null);
  const redeliver = useMutation({ mutationFn: (id: string) => api(`/integration-events/${id}/redeliver`, { body: {} }), onSuccess: () => qc.invalidateQueries() });
  return (
    <Page title="Integration events" subtitle="Outbox events consumed by SupportFlo via webhook push or the /v1/workday/events poll feed.">
      <ErrorBox error={q.error ?? redeliver.error} />
      <Table rows={q.data?.data} rowKey={(r) => r.event_id} cols={[
        { key: "sequence", label: "Seq" }, { key: "event_type", label: "Type" },
        { key: "exit_id", label: "Exit", render: (r) => r.exit_id ? <Link className="text-brand underline" to={`/terminations/${r.exit_id}`}>{r.exit_id}</Link> : "—" },
        { key: "worker_id", label: "Worker", hideSm: true },
        { key: "available_at", label: "Available", hideSm: true, render: (r) => `${fmtInstant(r.available_at)}${r.available ? "" : " (scheduled)"}` },
        { key: "deliveries", label: "Deliveries", render: (r) => r.deliveries.length ? r.deliveries.map((d: any) => <Badge key={d.id} value={d.status} />) : "poll only" },
        { key: "x", label: "", render: (r) => (
          <div className="flex gap-1">
            <Button variant="secondary" onClick={() => setOpen(open === r.event_id ? null : r.event_id)}>{open === r.event_id ? "Hide" : "Payload"}</Button>
            {hasRole("INTEGRATION_ADMIN") && <Button variant="secondary" onClick={() => redeliver.mutate(r.event_id)}>Redeliver</Button>}
          </div>) },
      ]} />
      {open && <Card title={`Payload ${open}`}><pre className="overflow-auto text-xs">{JSON.stringify(q.data?.data.find((e: any) => e.event_id === open)?.payload, null, 2)}</pre></Card>}
    </Page>
  );
}

export function Webhooks() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["webhooks"], queryFn: () => api("/webhook-subscriptions") });
  const [form, setForm] = useState({ name: "", url: "", event_types: ["EXIT_APPROVED", "EXIT_UPDATED", "EXIT_RESCINDED"] });
  const [secret, setSecret] = useState<string | null>(null);
  const create = useMutation({ mutationFn: () => api("/webhook-subscriptions", { body: form }), onSuccess: (r) => { setSecret(r.secret); qc.invalidateQueries(); } });
  const rotate = useMutation({ mutationFn: (id: number) => api(`/webhook-subscriptions/${id}/rotate-secret`, { body: {} }), onSuccess: (r) => { setSecret(r.secret); qc.invalidateQueries(); } });
  const toggle = useMutation({ mutationFn: (s: any) => api(`/webhook-subscriptions/${s.id}`, { method: "PATCH", body: { enabled: !s.enabled } }), onSuccess: () => qc.invalidateQueries() });
  const remove = useMutation({ mutationFn: (id: number) => api(`/webhook-subscriptions/${id}`, { method: "DELETE" }), onSuccess: () => qc.invalidateQueries() });
  const submit = (e: FormEvent) => { e.preventDefault(); create.mutate(); };
  return (
    <Page title="Webhook subscriptions" subtitle="Signed (HMAC-SHA256) push delivery with retries; ordering is preserved per exit.">
      {secret && <SecretOnce label="Webhook signing secret" value={secret} onDone={() => setSecret(null)} />}
      <ErrorBox error={create.error ?? rotate.error ?? toggle.error ?? remove.error} />
      <Table rows={q.data?.data} rowKey={(r) => String(r.id)} cols={[
        { key: "name", label: "Name" }, { key: "url", label: "URL", render: (r) => <span className="break-all">{r.url}</span> },
        { key: "event_types", label: "Events", hideSm: true, render: (r) => r.event_types.join(", ") },
        { key: "enabled", label: "Enabled", render: (r) => <Badge value={r.enabled ? "ENABLED" : "DISABLED"} /> },
        { key: "x", label: "", render: (r) => (
          <div className="flex flex-wrap gap-1">
            <Button variant="secondary" onClick={() => toggle.mutate(r)}>{r.enabled ? "Disable" : "Enable"}</Button>
            <Button variant="secondary" onClick={() => rotate.mutate(r.id)}>Rotate secret</Button>
            <Button variant="danger" onClick={() => window.confirm(`Delete subscription ${r.name}?`) && remove.mutate(r.id)}>Delete</Button>
          </div>) },
      ]} />
      <Card title="New subscription">
        <form onSubmit={submit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Name"><input className={inputCls} required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
            <Field label="URL"><input className={inputCls} required type="url" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} placeholder="https://supportflo.example/hooks/workday" /></Field>
          </div>
          <fieldset className="flex flex-wrap gap-3 text-sm"><legend className="mb-1 font-medium">Event types</legend>
            {EVENT_TYPES.map((t) => (
              <label key={t} className="flex items-center gap-1">
                <input type="checkbox" checked={form.event_types.includes(t)}
                  onChange={(e) => setForm({ ...form, event_types: e.target.checked ? [...form.event_types, t] : form.event_types.filter((x) => x !== t) })} />{t}
              </label>))}
          </fieldset>
          <Button type="submit" disabled={create.isPending}>Create subscription</Button>
        </form>
      </Card>
    </Page>
  );
}

export function Imports() {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["imports"], queryFn: () => api("/imports?limit=200"), refetchInterval: 5_000 });
  const [file, setFile] = useState<File | null>(null);
  const up = useMutation({
    mutationFn: () => { const f = new FormData(); f.append("file", file!); return api("/imports", { form: f }); },
    onSuccess: () => { setFile(null); qc.invalidateQueries(); },
  });
  return (
    <Page title="Bulk termination imports" subtitle="Imports are processed asynchronously in chunks. Accepted ≠ completed: each item starts its own business process.">
      {hasRole("HR_ADMIN") && (
        <Card title="Upload CSV">
          <p className="mb-2 text-xs text-ink-soft">Columns: worker_id, termination_date (YYYY-MM-DD), primary_reason_ref_id. UTF-8, at most 5 MiB.</p>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <input aria-label="CSV file" type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <Button disabled={!file || up.isPending} onClick={() => up.mutate()}>Upload</Button>
          </div>
          {up.data && <Notice>{up.data.notice}</Notice>}
          <ErrorBox error={up.error} />
        </Card>
      )}
      <ErrorBox error={q.error} />
      <Table rows={q.data?.data} rowKey={(r) => r.wid} cols={[
        { key: "background_process_id", label: "Process", render: (r) => <Link className="text-brand underline" to={`/imports/${r.wid}`}>{r.background_process_id}</Link> },
        { key: "source", label: "Source", hideSm: true }, { key: "status", label: "Status", render: (r) => <Badge value={r.status} /> },
        { key: "progress", label: "Progress", render: (r) => `${r.processed_items}/${r.total_items} (${r.failed_items} failed)` },
        { key: "submitted_at", label: "Submitted", hideSm: true, render: (r) => fmtInstant(r.submitted_at) },
      ]} />
    </Page>
  );
}

export function ImportDetail() {
  const { wid } = useParams();
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["import", wid], queryFn: () => api(`/imports/${wid}/items`), refetchInterval: 5_000 });
  const resume = useMutation({ mutationFn: () => api(`/imports/${wid}/resume`, { body: {} }), onSuccess: () => qc.invalidateQueries() });
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data) return <Loading />;
  const i = q.data.import;
  return (
    <Page title={`Import ${i.background_process_id}`} subtitle={`${i.source} · ${i.total_items} items`}
      actions={i.status === "PAUSED" && hasRole("HR_ADMIN") ? <Button onClick={() => resume.mutate()}>Resume</Button> : undefined}>
      <ErrorBox error={resume.error} />
      <Card><KV items={[["Status", <Badge value={i.status} />], ["Processed", `${i.processed_items}/${i.total_items}`], ["Failed", i.failed_items],
        ["Pause reason", i.pause_reason ?? "—"], ["Completed", fmtInstant(i.completed_at)], ["Manifest SHA-256", <code className="text-xs">{i.manifest_sha256}</code>]]} /></Card>
      <Card title="Items">
        <Table rows={q.data.items} rowKey={(r) => String(r.seq)} cols={[
          { key: "seq", label: "#" }, { key: "worker_ref", label: "Worker" }, { key: "status", label: "Item", render: (r) => <Badge value={r.status} /> },
          { key: "bp_status", label: "BP", render: (r) => r.event_wid ? <Link to={`/business-processes/${r.event_wid}`}><Badge value={r.bp_status} /></Link> : "—" },
          { key: "error_code", label: "Error", hideSm: true, render: (r) => r.error_code ?? "—" },
        ]} />
      </Card>
      <Card title="Messages">
        <Table rows={q.data.messages} rowKey={(m) => `${m.logical_at}-${m.line_number}-${m.code}`} empty="No messages." cols={[
          { key: "severity", label: "Severity" }, { key: "line_number", label: "Line" }, { key: "code", label: "Code", hideSm: true }, { key: "message", label: "Message" },
        ]} />
      </Card>
    </Page>
  );
}

export function Reconciliation() {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["recon"], queryFn: () => api("/reconciliation-runs"), refetchInterval: 5_000 });
  const [sel, setSel] = useState<number | null>(null);
  const one = useQuery({ queryKey: ["recon", sel], queryFn: () => api(`/reconciliation-runs/${sel}`), enabled: sel !== null });
  const start = useMutation({ mutationFn: (rt: string) => api("/reconciliation-runs", { body: { run_type: rt } }), onSuccess: () => qc.invalidateQueries() });
  return (
    <Page title="Reconciliation" subtitle="Checks event delivery, status consistency and roster snapshots."
      actions={hasRole("INTEGRATION_ADMIN") ? <>{["EVENT_DELIVERY", "STATUS_CONSISTENCY", "ROSTER_SNAPSHOT"].map((rt) => <Button key={rt} variant="secondary" onClick={() => start.mutate(rt)}>Run {rt.replace("_", " ").toLowerCase()}</Button>)}</> : undefined}>
      <ErrorBox error={q.error ?? start.error} />
      <Table rows={q.data?.data} rowKey={(r) => String(r.id)} cols={[
        { key: "id", label: "Run", render: (r) => <button className="text-brand underline" onClick={() => setSel(r.id)}>#{r.id}</button> },
        { key: "run_type", label: "Type" }, { key: "status", label: "Status", render: (r) => <Badge value={r.status} /> },
        { key: "summary", label: "Summary", hideSm: true, render: (r) => <code className="text-xs">{JSON.stringify(r.summary)}</code> },
        { key: "created_at", label: "Requested", hideSm: true, render: (r) => fmtInstant(r.created_at) },
      ]} />
      {one.data && (
        <Card title={`Findings for run #${one.data.id}`}>
          <Table rows={one.data.findings} rowKey={(f) => `${f.type}-${f.target}`} empty="No findings - consistent." cols={[
            { key: "severity", label: "Severity" }, { key: "type", label: "Finding" }, { key: "target", label: "Target" },
            { key: "observed", label: "Observed", hideSm: true, render: (f) => <code className="text-xs">{JSON.stringify(f.observed)}</code> },
          ]} />
        </Card>
      )}
    </Page>
  );
}
