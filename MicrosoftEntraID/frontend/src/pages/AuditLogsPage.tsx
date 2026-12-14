import { useCallback, useEffect, useState } from "react";
import { entraApi } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { CapabilityUnavailablePanel, EmptyState, LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type { AuditEventItem } from "../types/entra";

export function AuditLogsPage() {
  const [items, setItems] = useState<AuditEventItem[]>([]);
  const [accountFilter, setAccountFilter] = useState("");
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [capError, setCapError] = useState<string | null>(null);

  const load = useCallback(
    async (cursor: string | null = null) => {
      setLoading(true);
      setCapError(null);
      try {
        const res = await entraApi.listAuditEvents({
          account_id: accountFilter.trim() || undefined,
          limit: 50,
          cursor,
        });
        setItems(res.items);
        setNextCursor(res.next_cursor);
      } catch (err) {
        if (err instanceof SimulatorApiError && err.envelope?.message_code === "CAPABILITY_DISABLED") {
          setCapError(err.message);
          setItems([]);
        }
      } finally {
        setLoading(false);
      }
    },
    [accountFilter],
  );

  useEffect(() => {
    void load(null);
  }, [load]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Directory Audit Logs</h1>
          <p className="text-sm text-slate-600">
            Immutable correlated offboarding activity log (`ACT-25`, gated by `audit_read` capability)
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={accountFilter}
            onChange={(e) => setAccountFilter(e.target.value)}
            placeholder="Filter by target account ID"
            className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono"
          />
          <button
            type="button"
            onClick={() => void load(null)}
            className="rounded bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800"
          >
            Refresh
          </button>
        </div>
      </div>

      {capError && <CapabilityUnavailablePanel capabilityName="audit_read" detail={capError} />}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : !capError && items.length === 0 ? (
        <EmptyState
          title="No audit events match this filter"
          description="Execute a canonical mutation or clear the account filter to see immutable audit logs."
        />
      ) : (
        !capError && (
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Scenario Time</th>
                  <th className="px-4 py-3">Category / Activity</th>
                  <th className="px-4 py-3">Target Account</th>
                  <th className="px-4 py-3">Actor / Case / Op</th>
                  <th className="px-4 py-3">Result</th>
                  <th className="px-4 py-3">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((ev) => (
                  <tr key={ev.audit_event_id}>
                    <td className="px-4 py-3 font-mono">{ev.scenario_timestamp}</td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{ev.activity_name}</div>
                      <div className="text-slate-500">{ev.category}</div>
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-700">{ev.target_id}</td>
                    <td className="px-4 py-3 font-mono text-slate-600">
                      <div>{ev.actor_client_id || "system"}</div>
                      <div>{ev.case_id || "—"}</div>
                      <div className="text-slate-400">{ev.operation_id || "—"}</div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={ev.result === "success" ? "green" : "amber"}>
                        {ev.result}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{ev.result_reason || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {nextCursor && (
              <div className="flex justify-end border-t border-slate-200 bg-slate-50 px-4 py-2">
                <button
                  type="button"
                  onClick={() => void load(nextCursor)}
                  className="rounded border border-slate-300 bg-white px-3 py-1 text-xs font-semibold"
                >
                  Next Page →
                </button>
              </div>
            )}
          </div>
        )
      )}
    </div>
  );
}
