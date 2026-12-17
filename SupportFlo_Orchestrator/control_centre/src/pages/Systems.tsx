import { CheckCircle2, XCircle } from "lucide-react";
import { api } from "../api";
import { useLiveQuery } from "../live";
import { Badge, Card, KV, OpenIn } from "../components";

const ROLE: Record<string, string> = {
  Workday: "HR source of truth: approved exits, manager, successor, Offboarding_Status",
  "Entra ID": "Identity: sessions, sign-in block, roles, MFA",
  "M365 + Purview": "Mailbox, OneDrive, Teams, licences; legal holds and preservation",
  Intune: "Corporate device lock, BYOD selective retire",
  Payroll: "Finance clearance and final settlement (portal + API)",
  ServiceNow: "Real instance: offboarding RITM, manager approval, HITL approvals, assets",
  "Active Directory": "On-prem accounts: disable, groups, Disabled Users OU",
  CyberArk: "Vault users, PSM sessions, safe access, credential rotation (CPM)",
};

export default function Systems() {
  const sys = useLiveQuery(api.systems);
  const ae = useLiveQuery(api.automationedge);
  const meta = useLiveQuery(api.meta);
  const aeData = ae.data as { configured?: boolean; authenticated?: boolean; url?: string; org?: string; agents?: { name: string; state: string }[]; error?: string } | null;
  return (
    <div className="page">
      <div>
        <h1 className="page-title">Systems</h1>
        <p className="page-sub">The seven simulators, the real ServiceNow instance and AutomationEdge (the only execution engine). Open any portal to show the effect of a step in that system's own UI.</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {(sys.data?.systems ?? []).map((s) => {
          const portal = (meta.data?.portals ?? []).find((p) => p.name === s.name);
          return (
          <Card key={s.name}>
            <div className="flex items-start gap-3">
              {s.ok ? <CheckCircle2 className="h-6 w-6 text-emerald-600" /> : <XCircle className="h-6 w-6 text-rose-600" />}
              <div className="min-w-0">
                <div className="font-semibold text-slate-900">{s.name}</div>
                <div className="text-xs text-slate-500">{ROLE[s.name]}</div>
                <div className="mt-2 truncate font-mono text-xs text-slate-400">API {s.url || "not configured"} ({String(s.status)})</div>
                {portal && (
                  <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-3 text-xs">
                    <OpenIn link={{ label: `Open ${s.name} portal`, url: portal.url }} compact={false} />
                    <div className="text-slate-500"><span className="font-semibold text-slate-600">Sign in:</span> {portal.login}</div>
                    <div className="text-slate-500"><span className="font-semibold text-slate-600">Show:</span> {portal.shows}</div>
                  </div>
                )}
              </div>
            </div>
          </Card>
          );
        })}
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="AutomationEdge">
          {!aeData ? <p className="text-sm text-slate-400">Checking...</p> : (
            <KV items={[
              ["Server", `${aeData.url ?? ""} (tenant ${aeData.org ?? ""})`],
              ["Credentials", aeData.configured ? "configured" : "missing"],
              ["Login", aeData.authenticated ? <Badge status="OK" label="authenticated" /> : <Badge status="FAILED" label={aeData.error ?? "not authenticated"} />],
              ["Agents", (aeData.agents ?? []).length ? (aeData.agents ?? []).map((a) => <div key={a.name}>{a.name} <Badge status={a.state === "RUNNING" ? "OK" : "PENDING"} label={a.state} /></div>) : "none reported"],
            ]} />
          )}
        </Card>
        <Card title="Execution and approvals">
          <KV items={[
            ["Execution engine", meta.data?.monitoring_only ? <Badge status="OK" label="AutomationEdge only" /> : <Badge status="PENDING" label={String(meta.data?.execution_engine ?? "")} />],
            ["ServiceNow", meta.data?.servicenow_url ?? ""],
            ["Ticket table", meta.data?.ticket_table ?? ""],
            ["HITL approvals", "ServiceNow - My Approvals (sc_task approvals created by AutomationEdge)"],
            ["Demo data", "scripts\demo_data.ps1 (outside the monitor)"],
          ]} />
        </Card>
      </div>
    </div>
  );
}
