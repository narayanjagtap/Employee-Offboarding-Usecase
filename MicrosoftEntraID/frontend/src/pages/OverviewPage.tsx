import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Clock, Shield, Users } from "lucide-react";
import { entraApi } from "../api/client";
import { LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type { UiOverviewResponse } from "../types/entra";

export function OverviewPage() {
  const [data, setData] = useState<UiOverviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    entraApi
      .getOverview()
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load overview");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error || !data) {
    return (
      <div className="rounded border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900">
        {error || "Unable to load tenant overview."}
      </div>
    );
  }

  const metricCards = [
    { label: "Active Users", value: data.counts.active_accounts, to: "/users" },
    { label: "Sign-in Blocked", value: data.counts.disabled_accounts, to: "/users" },
    { label: "B2B Guests", value: data.counts.guest_accounts, to: "/users" },
    { label: "Hybrid Synced", value: data.counts.hybrid_accounts, to: "/users" },
    { label: "Standing Roles", value: data.counts.standing_roles, to: "/roles" },
    {
      label: "Active PIM Roles",
      value: data.counts.active_pim_roles === null ? "Capability Off" : data.counts.active_pim_roles,
      to: "/roles",
    },
    {
      label: "Eligible PIM Roles",
      value:
        data.counts.eligible_pim_roles === null ? "Capability Off" : data.counts.eligible_pim_roles,
      to: "/roles",
    },
    {
      label: "Registered Auth Methods",
      value: data.counts.registered_auth_methods,
      to: "/authentication-methods",
    },
    { label: "Open Exceptions (DEC-02)", value: data.counts.open_exceptions, to: "/operations" },
    { label: "Canonical Operations", value: data.counts.total_operations, to: "/operations" },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Tenant Overview</h1>
          <p className="text-sm text-slate-600">
            Active synthetic directory posture for <span className="font-mono font-medium">{data.tenant_slug}</span>
          </p>
        </div>
        <Link
          to="/users"
          className="inline-flex items-center gap-2 rounded bg-sky-700 px-3.5 py-2 text-sm font-semibold text-white hover:bg-sky-800"
        >
          <Users className="h-4 w-4" />
          Browse Users
        </Link>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {metricCards.map((m) => (
          <Link
            key={m.label}
            to={m.to}
            className="rounded-lg border border-slate-200 bg-white p-4 transition-colors hover:border-sky-400"
          >
            <div className="text-xs font-medium text-slate-500">{m.label}</div>
            <div className="mt-1.5 text-2xl font-semibold text-slate-900">{m.value}</div>
          </Link>
        ))}
      </div>

      {/* Scenario Metadata & Capabilities */}
      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Clock className="h-4 w-4 text-sky-700" />
            <span>Scenario Clock & Baseline</span>
          </div>
          <dl className="grid grid-cols-2 gap-2 text-xs">
            <dt className="text-slate-500">Tenant ID</dt>
            <dd className="font-mono text-slate-800">{data.tenant_id}</dd>
            <dt className="text-slate-500">Logical Now</dt>
            <dd className="font-mono text-slate-800">{data.logical_now}</dd>
            <dt className="text-slate-500">Clock Mode</dt>
            <dd className="font-mono text-slate-800">{data.clock_mode}</dd>
            <dt className="text-slate-500">Fixture Version</dt>
            <dd className="font-mono text-slate-800">{data.seed_version || "unseeded"}</dd>
            <dt className="text-slate-500">Soft-Deleted Accounts</dt>
            <dd className="font-mono text-slate-800">
              {data.counts.soft_deleted_accounts === null
                ? "Restricted (deleted_account_read=false)"
                : data.counts.soft_deleted_accounts}
            </dd>
          </dl>
        </section>

        <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Shield className="h-4 w-4 text-sky-700" />
            <span>Tenant Capability Profile (`DEC-03`)</span>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {(
              [
                ["pim_directory_roles", data.capabilities.pim_directory_roles],
                ["sign_in_telemetry", data.capabilities.sign_in_telemetry],
                ["audit_read", data.capabilities.audit_read],
                ["deleted_account_read", data.capabilities.deleted_account_read],
              ] as const
            ).map(([cap, enabled]) => (
              <div
                key={cap}
                className="flex items-center justify-between rounded border border-slate-100 bg-slate-50 px-2.5 py-2"
              >
                <span className="font-mono text-slate-700">{cap}</span>
                <StatusBadge tone={enabled ? "green" : "amber"}>
                  {enabled ? "Enabled" : "Disabled"}
                </StatusBadge>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-slate-500">
            Capability flags simulate tenant feature availability boundaries without emulating full Microsoft subscription SKUs.
          </p>
        </section>
      </div>

      {/* P0 Scope Boundary Notice */}
      <section className="rounded-lg border border-slate-200 bg-white p-4">
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div className="space-y-1 text-xs text-slate-600">
            <div className="font-semibold text-slate-800">P0 Scope & Platform Fidelity Guardrails</div>
            <p>
              Individual live sessions remain <code className="font-mono">unknown</code> (Microsoft Graph v1.0 provides session revocation watermarks via{" "}
              <code className="font-mono">signInSessionsValidFrom</code>, not live session tables). S4 account deletion/restoration, Microsoft 365 group mutations, and beta SOA controls remain excluded from confirmed P0 actions.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
