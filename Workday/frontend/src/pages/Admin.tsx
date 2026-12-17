import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, fmtInstant } from "../api";
import { Badge, Button, Card, Confirm, ErrorBox, Field, inputCls, KV, Loading, Notice, Page, SecretOnce, Table } from "../components/ui";

const SCOPES = ["supportflo.exits.read", "supportflo.workers.read", "supportflo.events.read", "supportflo.tasks.write", "supportflo.sensitive.read"];
const ROLES = ["HR_PARTNER", "HR_ADMIN", "MANAGER_PROXY", "VIEWER", "AUDITOR", "INTEGRATION_ADMIN", "SECURITY_ADMIN", "SCENARIO_ADMIN"];

function Secrets({ items, onDone }: { items: { label: string; value: string }[]; onDone: () => void }) {
  const [i, setI] = useState(0);
  if (i >= items.length) return null;
  return <SecretOnce label={items[i].label} value={items[i].value} onDone={() => (i + 1 >= items.length ? onDone() : setI(i + 1))} />;
}

// ------------------------------------------------------------------ scenario, clock, faults, profile
export function AdminScenario() {
  const qc = useQueryClient();
  const sc = useQuery({ queryKey: ["scenarios"], queryFn: () => api("/admin/scenarios") });
  const clock = useQuery({ queryKey: ["clock"], queryFn: () => api("/admin/clock"), refetchInterval: 10_000 });
  const rules = useQuery({ queryKey: ["faults"], queryFn: () => api("/admin/fault-rules") });
  const defs = useQuery({ queryKey: ["defs"], queryFn: () => api("/admin/bp-definitions") });
  const profile = useQuery({ queryKey: ["profile"], queryFn: () => api("/admin/tenant-profile") });
  const [duration, setDuration] = useState("P1D");
  const [instant, setInstant] = useState("");
  const [secrets, setSecrets] = useState<{ label: string; value: string }[]>([]);
  const [reset, setReset] = useState<null | { token: string; warning: string; fixture: string }>(null);
  const [profileText, setProfileText] = useState<string | null>(null);
  const done = () => qc.invalidateQueries();
  const collect = (r: any) => setSecrets([...(r.new_credentials ?? []).map((c: any) => ({ label: c.type === "ISU" ? `ISU password ${c.soap_username}` : `Client secret ${c.client_id}`, value: c.password ?? c.client_secret })),
    ...(r.new_console_users ?? []).map((u: any) => ({ label: `Console password ${u.username}`, value: u.password }))]);
  const adv = useMutation({ mutationFn: () => api("/admin/clock/advance", { body: { duration, reason: "console" } }), onSuccess: done });
  const set = useMutation({ mutationFn: () => api("/admin/clock/set", { body: { instant: new Date(instant).toISOString(), reason: "console" } }), onSuccess: done });
  const mode = useMutation({ mutationFn: (m: string) => api("/admin/clock/mode", { body: { mode: m } }), onSuccess: done });
  const seed = useMutation({ mutationFn: (f: string) => api(`/admin/scenarios/${f}/seed`, { body: {} }), onSuccess: (r) => { collect(r); done(); } });
  const askReset = useMutation({ mutationFn: (fixture: string) => api("/admin/reset", { body: {} }).then((r) => ({ ...r, fixture })),
    onSuccess: (r) => setReset({ token: r.confirm_token, warning: r.warning, fixture: r.fixture }) });
  const doReset = useMutation({ mutationFn: () => api("/admin/reset", { body: { confirm_token: reset!.token, fixture_id: reset!.fixture } }),
    onSuccess: (r) => { setReset(null); collect(r); qc.invalidateQueries(); } });
  const toggle = useMutation({ mutationFn: (r: any) => api(`/admin/fault-rules/${r.id}`, { method: "PATCH", body: { enabled: !r.enabled } }), onSuccess: done });
  const saveProfile = useMutation({ mutationFn: () => api("/admin/tenant-profile", { method: "PUT", body: { profile: JSON.parse(profileText!), expected_active_version: profile.data.active_version } }),
    onSuccess: () => { setProfileText(null); done(); } });
  const err = adv.error ?? set.error ?? mode.error ?? seed.error ?? askReset.error ?? doReset.error ?? toggle.error ?? saveProfile.error;
  return (
    <Page title="Scenario & clock" subtitle="Scenario fixtures, the per-tenant logical clock, fault injection and simulated tenant configuration.">
      {secrets.length > 0 && <Secrets items={secrets} onDone={() => setSecrets([])} />}
      <ErrorBox error={err} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Logical clock">
          {clock.data ? <KV items={[["Now", <span data-testid="logical-now">{fmtInstant(clock.data.logical_now)}</span>], ["Mode", clock.data.mode], ["Changeable", String(clock.data.changeable)]]} /> : <Loading />}
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <Field label="Advance by (ISO-8601 duration)"><input className={inputCls} value={duration} onChange={(e) => setDuration(e.target.value)} /></Field>
            <Button onClick={() => adv.mutate()} testId="advance-clock">Advance</Button>
          </div>
          <div className="mt-2 flex flex-wrap items-end gap-2">
            <Field label="Set to (your local time)"><input type="datetime-local" className={inputCls} value={instant} onChange={(e) => setInstant(e.target.value)} /></Field>
            <Button variant="secondary" disabled={!instant} onClick={() => set.mutate()}>Set</Button>
          </div>
          <div className="mt-2 flex gap-2">{["FROZEN", "OFFSET", "REAL"].map((m) => <Button key={m} variant="secondary" onClick={() => mode.mutate(m)}>{m.toLowerCase()}</Button>)}</div>
        </Card>
        <Card title="Scenario fixtures">
          <Table rows={sc.data?.fixtures} rowKey={(f) => f.fixture_id} cols={[
            { key: "fixture_id", label: "Fixture" }, { key: "workers", label: "Workers" },
            { key: "x", label: "", render: (f) => <div className="flex gap-1"><Button variant="danger" onClick={() => askReset.mutate(f.fixture_id)}>Reset to this</Button></div> },
          ]} />
          <h3 className="mt-3 text-sm font-semibold">Recent runs</h3>
          <Table rows={sc.data?.runs} rowKey={(r) => r.run_key} cols={[{ key: "run_key", label: "Run" }, { key: "fixture_id", label: "Fixture" }, { key: "started_at", label: "Started", render: (r) => fmtInstant(r.started_at) }]} />
        </Card>
      </div>
      <Card title="Fault injection">
        <Table rows={rules.data?.data} rowKey={(r) => String(r.id)} empty="No fault rules." cols={[
          { key: "scenario_key", label: "Scenario", render: (r) => r.scenario_key ?? `#${r.id}` }, { key: "surface", label: "Surface" },
          { key: "operation", label: "Operation", hideSm: true }, { key: "mode", label: "Mode" }, { key: "fired_count", label: "Fired", hideSm: true },
          { key: "enabled", label: "Enabled", render: (r) => <Button variant={r.enabled ? "danger" : "secondary"} onClick={() => toggle.mutate(r)}>{r.enabled ? "On – disable" : "Off – enable"}</Button> },
        ]} />
      </Card>
      <Card title="Business process definitions (simulated tenant configuration)">
        {(defs.data?.data ?? []).map((d: any) => (
          <div key={d.bp_type} className="mb-2 text-sm"><span className="font-medium">{d.name}</span> v{d.version}: {d.steps.map((s: any) => `${s.order}. ${s.name}`).join(" → ")}</div>
        ))}
      </Card>
      <Card title={`Tenant profile (version ${profile.data?.active_version ?? "…"})`}>
        {profileText === null ? (
          <><pre className="max-h-72 overflow-auto text-xs">{JSON.stringify(profile.data?.profile, null, 2)}</pre>
            <Button variant="secondary" onClick={() => setProfileText(JSON.stringify(profile.data?.profile, null, 2))}>Edit</Button></>
        ) : (
          <><textarea aria-label="Profile JSON" className={`${inputCls} font-mono text-xs`} rows={16} value={profileText} onChange={(e) => setProfileText(e.target.value)} />
            <div className="mt-2 flex gap-2"><Button onClick={() => saveProfile.mutate()}>Save new version</Button><Button variant="secondary" onClick={() => setProfileText(null)}>Cancel</Button></div></>
        )}
      </Card>
      {reset && (
        <Confirm title={`Reset tenant to ${reset.fixture}?`} body={reset.warning} confirmLabel="Reset now" danger onCancel={() => setReset(null)} onConfirm={() => doReset.mutate()}>
          {doReset.isPending && <Notice>Resetting…</Notice>}
        </Confirm>
      )}
    </Page>
  );
}

// ------------------------------------------------------------------ OAuth clients & ISUs
export function AdminAccess() {
  const qc = useQueryClient();
  const clients = useQuery({ queryKey: ["clients"], queryFn: () => api("/admin/oauth-clients") });
  const isus = useQuery({ queryKey: ["isus"], queryFn: () => api("/admin/isus") });
  const groups = useQuery({ queryKey: ["groups"], queryFn: () => api("/admin/security-groups") });
  const [secret, setSecret] = useState<{ label: string; value: string } | null>(null);
  const [c, setC] = useState({ client_id: "", isu: "", scopes: ["supportflo.exits.read"] as string[] });
  const [i, setI] = useState({ user_name: "", groups: [] as string[] });
  const done = () => qc.invalidateQueries();
  const createC = useMutation({ mutationFn: () => api("/admin/oauth-clients", { body: c }), onSuccess: (r) => { setSecret({ label: `Client secret ${r.client_id}`, value: r.client_secret }); done(); } });
  const rotateC = useMutation({ mutationFn: (id: string) => api(`/admin/oauth-clients/${id}/rotate-secret`, { body: { revoke_tokens: true } }), onSuccess: (r) => { setSecret({ label: `Client secret ${r.client_id}`, value: r.client_secret }); done(); } });
  const toggleC = useMutation({ mutationFn: (x: any) => api(`/admin/oauth-clients/${x.client_id}`, { method: "PATCH", body: { disabled: !x.disabled } }), onSuccess: done });
  const createI = useMutation({ mutationFn: () => api("/admin/isus", { body: i }), onSuccess: (r) => { setSecret({ label: `ISU password ${r.soap_username}`, value: r.password }); done(); } });
  const pwI = useMutation({ mutationFn: (id: number) => api(`/admin/isus/${id}/password`, { body: {} }), onSuccess: (r) => { setSecret({ label: `ISU password ${r.user_name}`, value: r.password }); done(); } });
  const toggleI = useMutation({ mutationFn: (x: any) => api(`/admin/isus/${x.id}`, { method: "PATCH", body: { disabled: !x.disabled, unlock: true } }), onSuccess: done });
  const err = createC.error ?? rotateC.error ?? toggleC.error ?? createI.error ?? pwI.error ?? toggleI.error;
  return (
    <Page title="OAuth clients & integration system users" subtitle="Synthetic integration credentials. Secrets are hashed at rest and shown once.">
      {secret && <SecretOnce label={secret.label} value={secret.value} onDone={() => setSecret(null)} />}
      <ErrorBox error={err} />
      <Card title="OAuth clients (client credentials)">
        <Table testId="clients-table" rows={clients.data?.data} rowKey={(r) => r.client_id} cols={[
          { key: "client_id", label: "Client ID" }, { key: "isu", label: "ISU", hideSm: true }, { key: "scopes", label: "Scopes", hideSm: true, render: (r) => r.scopes.join(" ") },
          { key: "disabled", label: "State", render: (r) => <Badge value={r.disabled ? "DISABLED" : "ENABLED"} /> },
          { key: "x", label: "", render: (r) => <div className="flex flex-wrap gap-1"><Button variant="secondary" onClick={() => rotateC.mutate(r.client_id)}>Rotate secret</Button><Button variant="secondary" onClick={() => toggleC.mutate(r)}>{r.disabled ? "Enable" : "Disable"}</Button></div> },
        ]} />
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          <Field label="Client ID"><input className={inputCls} value={c.client_id} onChange={(e) => setC({ ...c, client_id: e.target.value })} /></Field>
          <Field label="ISU"><select aria-label="ISU" className={inputCls} value={c.isu} onChange={(e) => setC({ ...c, isu: e.target.value })}><option value="">Select…</option>{(isus.data?.data ?? []).map((x: any) => <option key={x.id}>{x.user_name}</option>)}</select></Field>
          <div className="self-end"><Button disabled={!c.client_id || !c.isu} onClick={() => createC.mutate()}>Create client</Button></div>
        </div>
        <fieldset className="mt-2 flex flex-wrap gap-3 text-sm"><legend className="sr-only">Scopes</legend>
          {SCOPES.map((s) => <label key={s} className="flex items-center gap-1"><input type="checkbox" checked={c.scopes.includes(s)} onChange={(e) => setC({ ...c, scopes: e.target.checked ? [...c.scopes, s] : c.scopes.filter((x) => x !== s) })} />{s}</label>)}
        </fieldset>
      </Card>
      <Card title="Integration system users (SOAP WS-Security; OAuth subject)">
        <Table rows={isus.data?.data} rowKey={(r) => String(r.id)} cols={[
          { key: "user_name", label: "User name" }, { key: "groups", label: "Security groups", hideSm: true, render: (r) => r.groups.join(", ") },
          { key: "disabled", label: "State", render: (r) => <Badge value={r.disabled ? "DISABLED" : r.locked_until ? "PAUSED" : "ENABLED"} /> },
          { key: "x", label: "", render: (r) => <div className="flex flex-wrap gap-1"><Button variant="secondary" onClick={() => pwI.mutate(r.id)}>New password</Button><Button variant="secondary" onClick={() => toggleI.mutate(r)}>{r.disabled ? "Enable" : "Disable"}</Button></div> },
        ]} />
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          <Field label="ISU user name"><input className={inputCls} value={i.user_name} onChange={(e) => setI({ ...i, user_name: e.target.value })} /></Field>
          <Field label="Security groups"><select multiple className={inputCls} value={i.groups} onChange={(e) => setI({ ...i, groups: Array.from(e.target.selectedOptions).map((o) => o.value) })}>{(groups.data?.data ?? []).map((g: any) => <option key={g.id}>{g.name}</option>)}</select></Field>
          <div className="self-end"><Button disabled={!i.user_name} onClick={() => createI.mutate()}>Create ISU</Button></div>
        </div>
      </Card>
    </Page>
  );
}

// ------------------------------------------------------------------ security groups & console users
export function AdminSecurity() {
  const qc = useQueryClient();
  const groups = useQuery({ queryKey: ["groups"], queryFn: () => api("/admin/security-groups") });
  const users = useQuery({ queryKey: ["users"], queryFn: () => api("/admin/users") });
  const [secret, setSecret] = useState<{ label: string; value: string } | null>(null);
  const [u, setU] = useState({ username: "", display_name: "", roles: ["VIEWER"] as string[], worker_number: "" });
  const create = useMutation({ mutationFn: () => api("/admin/users", { body: { ...u, worker_number: u.worker_number || null } }), onSuccess: (r) => { setSecret({ label: `Temporary password ${r.username}`, value: r.password }); qc.invalidateQueries(); } });
  const upd = useMutation({ mutationFn: (b: { id: number; body: any }) => api(`/admin/users/${b.id}`, { method: "PATCH", body: b.body }),
    onSuccess: (r) => { if (r.password) setSecret({ label: `Temporary password ${r.username}`, value: r.password }); qc.invalidateQueries(); } });
  return (
    <Page title="Security groups & console users" subtitle="Simulated Workday security groups (domain and business process policies) and console operator accounts.">
      {secret && <SecretOnce label={secret.label} value={secret.value} onDone={() => setSecret(null)} />}
      <ErrorBox error={create.error ?? upd.error} />
      <Card title="Security groups">
        {(groups.data?.data ?? []).map((g: any) => (
          <details key={g.id} className="mb-2 rounded border border-slate-200 p-2 text-sm">
            <summary className="cursor-pointer font-medium">{g.name} <span className="text-ink-faint">({g.type})</span></summary>
            <p className="mt-1 text-xs">Domains: {g.domains.map((d: any) => `${d.domain} [${["rest_view", "rest_modify", "soap_get", "soap_put"].filter((k) => d[k]).join(",")}]`).join("; ")}</p>
            <p className="mt-1 text-xs">BP policies: {g.bp_permissions.map((b: any) => `${b.bp_type}:${b.action}`).join(", ")}</p>
          </details>
        ))}
      </Card>
      <Card title="Console users">
        <Table rows={users.data?.data} rowKey={(r) => String(r.id)} cols={[
          { key: "username", label: "User" }, { key: "roles", label: "Roles", hideSm: true, render: (r) => r.roles.join(", ") },
          { key: "worker_number", label: "Worker", hideSm: true, render: (r) => r.worker_number ?? "—" },
          { key: "disabled", label: "State", render: (r) => <Badge value={r.disabled ? "DISABLED" : "ENABLED"} /> },
          { key: "x", label: "", render: (r) => <div className="flex flex-wrap gap-1">
            <Button variant="secondary" onClick={() => upd.mutate({ id: r.id, body: { reset_password: true } })}>Reset password</Button>
            <Button variant="secondary" onClick={() => upd.mutate({ id: r.id, body: { disabled: !r.disabled } })}>{r.disabled ? "Enable" : "Disable"}</Button></div> },
        ]} />
        <div className="mt-3 grid gap-2 sm:grid-cols-4">
          <Field label="Username"><input className={inputCls} value={u.username} onChange={(e) => setU({ ...u, username: e.target.value })} /></Field>
          <Field label="Display name"><input className={inputCls} value={u.display_name} onChange={(e) => setU({ ...u, display_name: e.target.value })} /></Field>
          <Field label="Linked worker (optional)"><input className={inputCls} value={u.worker_number} onChange={(e) => setU({ ...u, worker_number: e.target.value })} placeholder="EMP-…" /></Field>
          <div className="self-end"><Button disabled={!u.username || !u.roles.length} onClick={() => create.mutate()}>Create user</Button></div>
        </div>
        <fieldset className="mt-2 flex flex-wrap gap-3 text-sm"><legend className="sr-only">Roles</legend>
          {ROLES.map((r) => <label key={r} className="flex items-center gap-1"><input type="checkbox" checked={u.roles.includes(r)} onChange={(e) => setU({ ...u, roles: e.target.checked ? [...u.roles, r] : u.roles.filter((x) => x !== r) })} />{r}</label>)}
        </fieldset>
      </Card>
    </Page>
  );
}

// ------------------------------------------------------------------ system
export function AdminSystem() {
  const qc = useQueryClient();
  const h = useQuery({ queryKey: ["sys-health"], queryFn: () => api("/admin/system/health"), refetchInterval: 10_000 });
  const d = useQuery({ queryKey: ["sys-db"], queryFn: () => api("/admin/system/database") });
  const b = useMutation({ mutationFn: () => api("/admin/system/backups", { body: { label: "console" } }), onSuccess: () => qc.invalidateQueries() });
  return (
    <Page title="System" subtitle="Service health, database migration state and backups.">
      <ErrorBox error={h.error ?? d.error ?? b.error} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Health">{h.data ? <KV items={[["Database", h.data.database], ["Mode", h.data.mode], ["QA API", String(h.data.qa_api_enabled)],
          ["Queue depth", JSON.stringify(h.data.queue_depth)], ["Failed jobs", h.data.failed_jobs], ["Last job completed", fmtInstant(h.data.last_job_completed_at)]]} /> : <Loading />}</Card>
        <Card title="Database">{d.data ? <KV items={[["Migration head", d.data.migration_head], ["Expected head", d.data.expected_head],
          ["Size", `${Math.round(d.data.size_bytes / 1024 / 1024)} MiB`], ["pg_dump available", String(d.data.pg_dump_available)],
          ["Last backup", d.data.last_backup ? `${d.data.last_backup.name} (${d.data.last_backup.size_bytes} bytes)` : "none"]]} /> : <Loading />}
          <div className="mt-3"><Button disabled={!d.data?.pg_dump_available || b.isPending} onClick={() => b.mutate()}>Queue backup</Button></div>
          {b.data && <Notice>Backup job {b.data.job_id} queued.</Notice>}
        </Card>
      </div>
    </Page>
  );
}
