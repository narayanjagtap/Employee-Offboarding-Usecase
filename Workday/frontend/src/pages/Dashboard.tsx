import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, fmtInstant } from "../api";
import { Card, ErrorBox, Loading, Page } from "../components/ui";

export default function Dashboard() {
  const q = useQuery({ queryKey: ["dashboard"], queryFn: () => api("/dashboard/summary"), refetchInterval: 15_000 });
  if (q.error) return <ErrorBox error={q.error} />;
  if (!q.data) return <Loading />;
  const d = q.data;
  const tiles: [string, number, string][] = [
    ["Active workers", d.workers_active, "/workers"],
    ["Pending terminations", d.pending_terminations, "/terminations"],
    ["Approved, future-effective", d.approved_future_terminations, "/terminations"],
    ["Business processes in progress", d.bp_in_progress, "/business-processes"],
    ["Events awaiting delivery", d.events_pending_delivery, "/integration-events"],
    ["Imports running", d.imports_running, "/imports"],
  ];
  return (
    <Page title="Dashboard" subtitle={`Tenant ${d.tenant_alias} · logical time ${fmtInstant(d.clock.logical_now)} (${d.clock.mode})`}>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {tiles.map(([label, n, to]) => (
          <Link key={label} to={to} className="block">
            <Card className="h-full transition hover:border-brand">
              <p className="text-sm text-ink-soft">{label}</p>
              <p className="mt-1 text-3xl font-semibold text-ink" data-testid={`tile-${label}`}>{n}</p>
            </Card>
          </Link>
        ))}
      </div>
      <p className="text-xs text-ink-soft">Workers in tenant: {d.workers_total}. An approved termination is not effective until its effective instant passes on the logical clock.</p>
    </Page>
  );
}
