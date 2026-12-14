import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { entraApi } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { CapabilityUnavailablePanel, EmptyState, LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type { UiRoleItem } from "../types/entra";

export function RolesPage() {
  const [kindFilter, setKindFilter] = useState("");
  const [items, setItems] = useState<UiRoleItem[]>([]);
  const [pimEnabled, setPimEnabled] = useState(true);
  const [loading, setLoading] = useState(true);
  const [capError, setCapError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setCapError(null);
    setError(null);
    try {
      const res = await entraApi.listAllRoles(kindFilter ? { assignment_kind: kindFilter } : undefined);
      setItems(res.items);
      setPimEnabled(res.pim_directory_roles_enabled);
    } catch (err) {
      if (err instanceof SimulatorApiError && err.envelope?.message_code === "CAPABILITY_DISABLED") {
        setCapError(err.message);
        setItems([]);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load directory roles");
      }
    } finally {
      setLoading(false);
    }
  }, [kindFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Roles & Limited P0 PIM</h1>
          <p className="text-sm text-slate-600">
            Standing directory role assignments, active PIM activations, and eligible PIM schedules (`ACT-07`–`ACT-12`)
          </p>
        </div>
        <select
          aria-label="Filter assignment kind"
          value={kindFilter}
          onChange={(e) => setKindFilter(e.target.value)}
          className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
        >
          <option value="">All Visible Assignments</option>
          <option value="standing_directory_role">Standing Directory Roles</option>
          <option value="active_pim_directory_role">Active PIM Roles</option>
          <option value="eligible_pim_directory_role">Eligible PIM Roles</option>
        </select>
      </div>

      {(!pimEnabled || capError) && (
        <CapabilityUnavailablePanel
          capabilityName="pim_directory_roles"
          detail={
            capError ||
            "PIM directory role discovery/removal is disabled in this tenant capability profile (DEC-03). Standing directory roles remain inspectable."
          }
        />
      )}

      {error && (
        <div className="rounded border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900">
          {error}
        </div>
      )}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : !capError && items.length === 0 ? (
        <EmptyState
          title="No matching directory role or PIM assignments"
          description="No active or eligible directory role entitlements match the current filter."
        />
      ) : (
        !capError && (
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Principal</th>
                  <th className="px-4 py-3">Role Display Name</th>
                  <th className="px-4 py-3">Kind</th>
                  <th className="px-4 py-3">Membership Origin</th>
                  <th className="px-4 py-3">Scope</th>
                  <th className="px-4 py-3 text-right">Manage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((r) => (
                  <tr key={r.entitlement_id}>
                    <td className="px-4 py-3">
                      <Link
                        to={`/users/${r.account_id}`}
                        className="font-medium text-sky-800 hover:underline"
                      >
                        {r.display_name}
                      </Link>
                      <div className="font-mono text-xs text-slate-500">{r.user_principal_name}</div>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">{r.role_display_name}</td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        tone={
                          r.assignment_kind === "standing_directory_role"
                            ? "blue"
                            : r.assignment_kind === "active_pim_directory_role"
                              ? "indigo"
                              : "purple"
                        }
                      >
                        {r.assignment_kind}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={r.member_type === "Group" ? "amber" : "green"}>
                        {r.member_type}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">{r.directory_scope_id}</td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/users/${r.account_id}`}
                        className="text-xs font-semibold text-sky-700 hover:underline"
                      >
                        Open User Blade →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}

      <p className="text-xs text-slate-500">
        Scope note (`DEC-03` / `DEC-04`): Cloud group membership mutations (`ACT-19`, `ACT-20`), Enterprise Application role mutations (`ACT-21`, `ACT-22`), and PIM for Groups remain outside confirmed P0 scope.
      </p>
    </div>
  );
}
