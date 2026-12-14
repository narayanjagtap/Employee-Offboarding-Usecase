import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Activity,
  Clock,
  FileSearch,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Radio,
  Settings,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { StatusBadge } from "./StatusBadge";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview", icon: LayoutDashboard },
  { to: "/users", label: "Users", icon: Users },
  { to: "/roles", label: "Roles & PIM", icon: ShieldCheck },
  { to: "/authentication-methods", label: "Authentication Methods", icon: KeyRound },
  { to: "/sessions", label: "Sessions & Tokens", icon: Radio },
  { to: "/audit-logs", label: "Audit Logs", icon: FileSearch },
  { to: "/sign-in-activity", label: "Sign-in Activity", icon: Activity },
  { to: "/operations", label: "Operations & Exceptions", icon: Clock },
];

export function AppShell() {
  const { runtimeSession, logoutRuntime } = useAuth();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const location = useLocation();

  const breadcrumb = location.pathname.split("/").filter(Boolean);

  const navList = (
    <nav aria-label="Entra simulator navigation" className="space-y-1 p-3">
      <div className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
        Microsoft Entra ID
      </div>
      {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          onClick={() => setMobileNavOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
              isActive
                ? "bg-sky-50 text-sky-800 border-l-2 border-sky-700"
                : "text-slate-700 hover:bg-slate-100"
            }`
          }
        >
          <Icon className="h-4 w-4 shrink-0" />
          <span>{label}</span>
        </NavLink>
      ))}
      <div className="mt-4 border-t border-slate-200 pt-3">
        <Link
          to="/admin"
          onClick={() => setMobileNavOpen(false)}
          className="flex items-center gap-2.5 rounded-md px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 hover:text-slate-900"
        >
          <Settings className="h-4 w-4 shrink-0" />
          <span>Demo Scenario Admin Console</span>
        </Link>
      </div>
    </nav>
  );

  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      {/* Persistent Simulator Banner */}
      <div
        data-testid="simulator-banner"
        className="flex flex-wrap items-center justify-between gap-2 bg-amber-400 px-4 py-1 text-xs font-semibold text-slate-950"
      >
        <div className="flex items-center gap-2">
          <span className="rounded bg-slate-950 px-1.5 py-0.5 text-[10px] tracking-wide text-amber-300">
            SIMULATOR
          </span>
          <span>
            SupportFlo Microsoft Entra ID Canonical Simulator — Synthetic Environment (Zero Real Microsoft Connections)
          </span>
        </div>
        {runtimeSession && (
          <div className="flex items-center gap-3 font-mono text-[11px]">
            <span>Tenant: {runtimeSession.tenant_slug}</span>
            {runtimeSession.logical_now && <span>Clock: {runtimeSession.logical_now}</span>}
          </div>
        )}
      </div>

      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="flex h-12 items-center justify-between px-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Toggle navigation menu"
              onClick={() => setMobileNavOpen((prev) => !prev)}
              className="rounded p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              {mobileNavOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="flex items-center gap-2">
              <div className="flex h-7 w-7 items-center justify-center rounded bg-sky-700 text-xs font-bold text-white">
                E
              </div>
              <div>
                <div className="text-sm font-semibold leading-tight text-slate-900">
                  Microsoft Entra Simulator
                </div>
                <div className="text-[11px] text-slate-500">SupportFlo Canonical Control Plane</div>
              </div>
            </div>
          </div>

          {runtimeSession && (
            <div className="flex items-center gap-2">
              <div className="hidden items-center gap-1.5 sm:flex">
                <StatusBadge tone="blue" testId="header-tenant-badge">
                  {runtimeSession.tenant_slug}
                </StatusBadge>
                <StatusBadge tone="slate">{runtimeSession.client_id}</StatusBadge>
              </div>
              <button
                type="button"
                data-testid="runtime-signout-btn"
                onClick={() => void logoutRuntime()}
                className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>Sign Out</span>
              </button>
            </div>
          )}
        </div>
      </header>

      <div className="flex flex-1">
        {/* Desktop Sidebar */}
        <aside className="hidden w-60 shrink-0 border-r border-slate-200 bg-white lg:block">
          {navList}
        </aside>

        {/* Mobile Drawer */}
        {mobileNavOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div
              className="fixed inset-0 bg-slate-900/40"
              onClick={() => setMobileNavOpen(false)}
            />
            <aside className="relative z-10 w-64 bg-white shadow-xl">{navList}</aside>
          </div>
        )}

        {/* Main Content */}
        <main className="min-w-0 flex-1 p-4 md:p-6">
          <div className="mx-auto max-w-7xl space-y-4">
            <nav aria-label="Breadcrumb" className="text-xs text-slate-500">
              <span>Entra Simulator</span>
              {breadcrumb.map((part, idx) => (
                <span key={idx}>
                  <span className="mx-1.5">/</span>
                  <span className="font-medium text-slate-700">{part}</span>
                </span>
              ))}
            </nav>
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
