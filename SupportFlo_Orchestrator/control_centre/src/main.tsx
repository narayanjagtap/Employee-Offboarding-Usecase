import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { Activity, Gauge, Inbox, LayoutDashboard, ServerCog, UserCheck } from "lucide-react";
import "./index.css";
import { LiveProvider, useLive, useLiveQuery } from "./live";
import { api } from "./api";
import { Pulse } from "./components";
import Dashboard from "./pages/Dashboard";
import Execution from "./pages/Execution";
import CaseDetail from "./pages/CaseDetail";
import HitlQueue from "./pages/HitlQueue";
import InboxPage from "./pages/Inbox";
import Systems from "./pages/Systems";

function Shell() {
  const { connected, toasts } = useLive();
  const { data: hitl } = useLiveQuery(() => api.hitl("PENDING"));
  const pendingN = hitl?.tasks.length ?? 0;
  const nav = [
    { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/execution", label: "Live execution", icon: Activity },
    { to: "/hitl", label: "HITL queue", icon: UserCheck, badge: pendingN },
    { to: "/inbox", label: "Inbox", icon: Inbox },
    { to: "/systems", label: "Systems", icon: ServerCog },
  ];
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col bg-ink-900 text-slate-300">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <div className="grid h-9 w-9 place-items-center rounded-lg bg-brand-500 text-white"><Gauge className="h-5 w-5" /></div>
          <div>
            <div className="text-sm font-semibold text-white">SupportFlo</div>
            <div className="text-[11px] text-slate-400">Offboarding Control Centre</div>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 px-3">
          {nav.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${isActive ? "bg-ink-700 text-white" : "hover:bg-ink-800 hover:text-white"}`}>
              <n.icon className="h-4 w-4" />
              <span className="flex-1">{n.label}</span>
              {!!n.badge && <span className="rounded-full bg-brand-500 px-1.5 text-[11px] font-semibold text-white">{n.badge}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="space-y-1 border-t border-ink-700 px-5 py-4 text-[11px] text-slate-400">
          <div className="flex items-center gap-2"><Pulse on={connected} /> {connected ? "Live stream connected" : "Reconnecting..."}</div>
          <div>Demo V1 - synthetic data only</div>
        </div>
      </aside>
      <main className="min-w-0 flex-1">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/execution" element={<Execution />} />
          <Route path="/cases/:id" element={<CaseDetail />} />
          <Route path="/hitl" element={<HitlQueue />} />
          <Route path="/inbox" element={<InboxPage />} />
          <Route path="/systems" element={<Systems />} />
        </Routes>
      </main>
      <div className="fixed bottom-4 right-4 z-50 space-y-2">
        {toasts.map((t) => (
          <div key={t.id} className={`max-w-sm rounded-lg px-4 py-2.5 text-sm shadow-lg ring-1 ${t.tone === "bad" ? "bg-rose-600 text-white ring-rose-700" : t.tone === "ok" ? "bg-emerald-600 text-white ring-emerald-700" : "bg-ink-900 text-white ring-ink-700"}`}>
            {t.text}
          </div>
        ))}
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <LiveProvider>
        <Shell />
      </LiveProvider>
    </BrowserRouter>
  </StrictMode>,
);
