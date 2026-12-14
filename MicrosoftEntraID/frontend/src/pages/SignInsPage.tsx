import { useCallback, useEffect, useState } from "react";
import { entraApi } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { CapabilityUnavailablePanel, EmptyState, LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type { SignInEventItem } from "../types/entra";

export function SignInsPage() {
  const [items, setItems] = useState<SignInEventItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [capError, setCapError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setCapError(null);
    try {
      const res = await entraApi.listTenantSignIns(
        statusFilter ? { status_filter: statusFilter } : undefined,
      );
      setItems(res.items);
    } catch (err) {
      if (err instanceof SimulatorApiError && err.envelope?.message_code === "CAPABILITY_DISABLED") {
        setCapError(err.message);
        setItems([]);
      }
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Sign-in Activity Telemetry</h1>
          <p className="text-sm text-slate-600">
            Historical Entra sign-in log inspection (`ACT-25`, gated by `sign_in_telemetry` capability)
          </p>
        </div>
        <select
          aria-label="Filter sign-in status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="success">Success Only</option>
          <option value="failure">Blocked / Failure Only</option>
        </select>
      </div>

      {capError && (
        <CapabilityUnavailablePanel capabilityName="sign_in_telemetry" detail={capError} />
      )}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : !capError && items.length === 0 ? (
        <EmptyState
          title="No historical sign-in telemetry events found"
          description="Use the Demo Admin Console drift injector to test post-T0 blocked sign-in telemetry."
        />
      ) : (
        !capError && (
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3">User Principal</th>
                  <th className="px-4 py-3">Application</th>
                  <th className="px-4 py-3">IP Address</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Failure Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((s) => (
                  <tr key={s.signin_id}>
                    <td className="px-4 py-3 font-mono">{s.created_at}</td>
                    <td className="px-4 py-3 font-mono text-slate-800">{s.principal_name_logged}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{s.app_display_name}</td>
                    <td className="px-4 py-3 font-mono">{s.ip_address}</td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={s.status_error_code === 0 ? "green" : "red"}>
                        {s.status_error_code === 0 ? "Success" : `Failed (${s.status_error_code})`}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{s.failure_reason || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
    </div>
  );
}
