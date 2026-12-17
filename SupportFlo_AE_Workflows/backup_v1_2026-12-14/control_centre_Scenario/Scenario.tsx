import { useState } from "react";
import { AlertTriangle, Database, RotateCcw } from "lucide-react";
import { api } from "../api";
import { useLive } from "../live";
import { Button, Card } from "../components";

function Result({ data }: { data: unknown }) {
  if (data == null) return null;
  return <pre className="mt-3 max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 text-[11px] text-slate-100">{JSON.stringify(data, null, 2)}</pre>;
}

export default function Scenario() {
  const { toast } = useLive();
  const [out, setOut] = useState<Record<string, unknown>>({});
  const [notice, setNotice] = useState(true);
  const [confirm, setConfirm] = useState(false);
  const run = (key: string, fn: () => Promise<unknown>, ok: string) => async () => {
    try { const r = await fn(); setOut((o) => ({ ...o, [key]: r })); toast(ok, "ok"); }
    catch (e) { setOut((o) => ({ ...o, [key]: { error: (e as Error).message } })); toast((e as Error).message, "bad"); }
  };
  return (
    <div className="page">
      <div>
        <h1 className="page-title">Demo controls</h1>
        <p className="page-sub">Operator controls for preparing and steering the demo. Shortcuts stand in for people working in each system's own UI.</p>
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title={<span className="flex items-center gap-2"><RotateCcw className="h-4 w-4" /> Reset the whole demo</span>}>
          <p className="text-sm text-slate-600">Resets all five simulators to their baseline, re-creates Rahul's approved exit in Workday (HR initiates, manager and HR approve), closes demo tickets in ServiceNow, re-issues his assets, and clears cases, events and the inbox here.</p>
          <label className="mt-3 flex items-center gap-2 text-sm">
            <input type="checkbox" checked={notice} onChange={(e) => setNotice(e.target.checked)} />
            Notice period completed (untick to demo the Step 2 filter and Template 1)
          </label>
          {!confirm ? <div className="mt-3"><Button tone="danger" onClick={() => setConfirm(true)}>Reset everything...</Button></div> : (
            <div className="mt-3 flex items-center gap-2 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">
              <AlertTriangle className="h-4 w-4" /> This deletes all demo progress.
              <span className="flex-1" />
              <Button size="sm" onClick={() => setConfirm(false)}>Cancel</Button>
              <Button size="sm" tone="danger" onClick={async () => { setConfirm(false); await run("reset", () => api.scenario.reset(notice), "Demo reset complete")(); }}>Confirm reset</Button>
            </div>
          )}
          <Result data={out.reset} />
        </Card>

        <Card title={<span className="flex items-center gap-2"><Database className="h-4 w-4" /> ServiceNow demo setup</span>}>
          <p className="text-sm text-slate-600">One-time and idempotent: four SF-DEMO users (Rahul, Anita, Priya, HR partner), Rahul's five tagged assets and the offboarding catalogue item.</p>
          <div className="mt-3"><Button onClick={run("sn", api.scenario.snSetup, "ServiceNow demo data ready")}>Run setup</Button></div>
          <Result data={out.sn} />
        </Card>

        <Card title="Assets (ServiceNow asset desk)">
          <p className="text-sm text-slate-600">Return devices one by one to show Template 4 listing only what is still outstanding.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {["LAPTOP", "CHARGER", "MONITOR", "MOBILE", "BADGE"].map((a) => (
              <Button key={a} size="sm" onClick={run("assets", () => api.scenario.devices("returned", [`SFD-10482-${a}`]), `${a.toLowerCase()} returned`)}>{a.toLowerCase()} returned</Button>
            ))}
            <Button size="sm" tone="primary" onClick={run("assets", () => api.scenario.devices("returned"), "All devices returned")}>All returned</Button>
            <Button size="sm" tone="ghost" onClick={run("assets", () => api.scenario.devices("issued"), "Devices re-issued")}>Re-issue all</Button>
          </div>
          <Result data={out.assets} />
        </Card>

        <Card title="Intune laptop (offline device scenario)">
          <p className="text-sm text-slate-600">CORP-LAP-10482 starts offline, so the lock command queues as PENDING. Bring it online to deliver the queued command.</p>
          <div className="mt-3 flex gap-2">
            <Button size="sm" onClick={run("intune", () => api.scenario.intune("dev-10482-win", "online"), "Laptop online and checked in")}>Bring online + check in</Button>
            <Button size="sm" tone="ghost" onClick={run("intune", () => api.scenario.intune("dev-10482-win", "offline"), "Laptop offline")}>Take offline</Button>
          </div>
          <Result data={out.intune} />
        </Card>

        <Card title="CyberArk (shared credential consumers)">
          <p className="text-sm text-slate-600">Adds a recent retrieval of svc-monitoring by an AppID that is not registered and not a safe member. Step 8b then blocks the rotation (unknown consumer, T19) until it is turned off and re-checked.</p>
          <div className="mt-3 flex gap-2">
            <Button size="sm" onClick={run("cyberark", () => api.scenario.cyberarkUnknownConsumer(true), "Unknown consumer added")}>Add unknown consumer</Button>
            <Button size="sm" tone="ghost" onClick={run("cyberark", () => api.scenario.cyberarkUnknownConsumer(false), "Unknown consumer removed")}>Remove it</Button>
          </div>
          <Result data={out.cyberark} />
        </Card>

        <Card title="Payroll (finance reviewers and payroll partner)">
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={run("payroll", () => api.scenario.payrollApprove("EMP-10482"), "Finance clearance approved")}>Finance approvals for Rahul</Button>
            <Button size="sm" onClick={run("payroll", () => api.scenario.payrollComplete("EMP-10482"), "Payment confirmed and verified")}>Partner confirms payment</Button>
          </div>
          <p className="mt-2 text-xs text-slate-500">Payroll portal: <a className="text-brand-600 underline" href="http://127.0.0.1:8060/ui/#finalpay/EMP-10482" target="_blank" rel="noreferrer">Final pay screen</a> (operator REV-PAYOPS-01).</p>
          <Result data={out.payroll} />
        </Card>

        <Card title="Workday">
          <p className="text-sm text-slate-600">Re-create Rahul's exit without resetting everything (only needed if it was removed).</p>
          <div className="mt-3 flex gap-2">
            <Button size="sm" onClick={run("wd", () => api.scenario.workdayExit(true), "Exit approved and effective")}>Approved + effective</Button>
            <Button size="sm" tone="ghost" onClick={run("wd", () => api.scenario.workdayExit(false), "Exit approved, notice running")}>Approved, notice running</Button>
          </div>
          <Result data={out.wd} />
        </Card>
      </div>
    </div>
  );
}
