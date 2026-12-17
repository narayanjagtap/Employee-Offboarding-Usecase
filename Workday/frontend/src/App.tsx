import { useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, fmtInstant } from "./api";
import { useAuth } from "./auth";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import { WorkerDetail, Workers } from "./pages/Workers";
import { NewTermination, TerminationDetail, Terminations } from "./pages/Terminations";
import { BusinessProcessDetail, BusinessProcesses, Tasks } from "./pages/Tasks";
import Accounts from "./pages/Accounts";
import { Imports, ImportDetail, IntegrationEvents, Reconciliation, Webhooks } from "./pages/Integrations";
import Audit from "./pages/Audit";
import { AdminAccess, AdminScenario, AdminSecurity, AdminSystem } from "./pages/Admin";

type NavItem = { to: string; label: string; roles?: string[] };
const NAV: NavItem[] = [
  { to: "/", label: "Dashboard" },
  { to: "/workers", label: "Workers" },
  { to: "/terminations", label: "Terminations", roles: ["HR_PARTNER", "HR_ADMIN", "AUDITOR"] },
  { to: "/tasks", label: "My tasks", roles: ["HR_PARTNER", "HR_ADMIN", "MANAGER_PROXY"] },
  { to: "/business-processes", label: "Business processes" },
  { to: "/accounts", label: "Workday accounts", roles: ["SECURITY_ADMIN", "HR_ADMIN", "AUDITOR"] },
  { to: "/integration-events", label: "Integration events", roles: ["INTEGRATION_ADMIN", "AUDITOR"] },
  { to: "/webhooks", label: "Webhooks", roles: ["INTEGRATION_ADMIN"] },
  { to: "/imports", label: "Imports", roles: ["HR_ADMIN", "INTEGRATION_ADMIN"] },
  { to: "/reconciliation", label: "Reconciliation", roles: ["INTEGRATION_ADMIN", "AUDITOR"] },
  { to: "/audit", label: "Audit log", roles: ["AUDITOR"] },
  { to: "/admin/scenario", label: "Scenario & clock", roles: ["SCENARIO_ADMIN"] },
  { to: "/admin/access", label: "Clients & ISUs", roles: ["SECURITY_ADMIN"] },
  { to: "/admin/security", label: "Security & users", roles: ["SECURITY_ADMIN"] },
  { to: "/admin/system", label: "System", roles: ["SCENARIO_ADMIN", "SECURITY_ADMIN"] },
];

// Read-only logical (demo) clock for every signed-in role. Changing it stays on Scenario & clock (SCENARIO_ADMIN).
export function DemoClock() {
  const q = useQuery({ queryKey: ["clock"], queryFn: () => api("/admin/clock"), refetchInterval: 15_000 });
  if (!q.data?.logical_now) return null;
  return (
    <span data-testid="demo-clock" title="Logical demo time used for effective dates, events and faults"
      className="rounded bg-slate-100 px-2 py-0.5 text-xs text-ink">
      Demo time {fmtInstant(q.data.logical_now)}{q.data.mode && q.data.mode !== "REAL" ? ` (${q.data.mode.toLowerCase()})` : ""}
    </span>
  );
}

export default function App() {
  const { session, loading } = useAuth();
  if (loading) return <Loading />;
  if (!session) return <Login />;
  return <Shell />;
}

function Shell() {
  const { session, logout, hasRole, tenant, chooseTenant } = useAuth();
  const [open, setOpen] = useState(false);
  const qc = useQueryClient();
  const loc = useLocation();
  const items = NAV.filter((n) => !n.roles || hasRole(...n.roles));
  return (
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only">Skip to content</a>
      <aside className={`${open ? "block" : "hidden"} border-b border-slate-200 bg-white md:block md:min-h-screen md:w-60 md:shrink-0 md:border-b-0 md:border-r`}>
        <nav aria-label="Main" className="p-3">
          <ul className="space-y-1">
            {items.map((n) => (
              <li key={n.to}>
                <NavLink to={n.to} end={n.to === "/"} onClick={() => setOpen(false)}
                  className={({ isActive }) => `block rounded-md px-3 py-2 text-sm ${isActive ? "bg-brand-light font-semibold text-brand-dark" : "text-ink hover:bg-slate-100"}`}>
                  {n.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-10 flex items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2">
          <div className="flex items-center gap-2">
            <button className="rounded-md border border-slate-300 px-2 py-1 text-sm md:hidden" aria-expanded={open} aria-label="Toggle navigation"
              onClick={() => setOpen((o) => !o)}>☰</button>
            <span className="font-semibold text-brand-dark">Workday Simulator</span>
            <span className="hidden rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-900 sm:inline">synthetic data · not Workday</span>
            <DemoClock />
          </div>
          <div className="flex items-center gap-2 text-sm">
            {session!.tenants.length > 1 ? (
              <select aria-label="Tenant" className="rounded border border-slate-300 px-2 py-1" value={tenant ?? ""}
                onChange={(e) => { chooseTenant(e.target.value); qc.invalidateQueries(); }}>
                {session!.tenants.map((t) => <option key={t.tenant_alias} value={t.tenant_alias}>{t.tenant_alias}</option>)}
              </select>
            ) : <span className="hidden text-ink-soft sm:inline">{tenant}</span>}
            <span className="hidden text-ink sm:inline" data-testid="current-user">{session!.display_name}</span>
            <button className="rounded-md border border-slate-300 px-2 py-1" onClick={() => { qc.clear(); logout(); }}>Sign out</button>
          </div>
        </header>
        <main id="main" className="mx-auto max-w-7xl p-4" key={loc.pathname}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/workers" element={<Workers />} />
            <Route path="/workers/:wid" element={<WorkerDetail />} />
            <Route path="/terminations" element={<Terminations />} />
            <Route path="/terminations/new" element={<NewTermination />} />
            <Route path="/terminations/:exitId" element={<TerminationDetail />} />
            <Route path="/tasks" element={<Tasks />} />
            <Route path="/business-processes" element={<BusinessProcesses />} />
            <Route path="/business-processes/:wid" element={<BusinessProcessDetail />} />
            <Route path="/accounts" element={<Accounts />} />
            <Route path="/integration-events" element={<IntegrationEvents />} />
            <Route path="/webhooks" element={<Webhooks />} />
            <Route path="/imports" element={<Imports />} />
            <Route path="/imports/:wid" element={<ImportDetail />} />
            <Route path="/reconciliation" element={<Reconciliation />} />
            <Route path="/audit" element={<Audit />} />
            <Route path="/admin/scenario" element={<AdminScenario />} />
            <Route path="/admin/access" element={<AdminAccess />} />
            <Route path="/admin/security" element={<AdminSecurity />} />
            <Route path="/admin/system" element={<AdminSystem />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
