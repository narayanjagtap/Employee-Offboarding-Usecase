import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { KeyRound } from "lucide-react";
import { entraApi } from "../api/client";
import { EmptyState, ExceptionPanel, LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type { ExceptionRecordItem, UiAuthMethodItem } from "../types/entra";

export function AuthMethodsPage() {
  const [methods, setMethods] = useState<UiAuthMethodItem[]>([]);
  const [exceptions, setExceptions] = useState<ExceptionRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [mRes, eRes] = await Promise.all([
        entraApi.listAllAuthMethods(),
        entraApi.listExceptions(),
      ]);
      setMethods(mRes.items);
      setExceptions(eRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load authentication methods");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Authentication Methods Overview</h1>
        <p className="text-sm text-slate-600">
          Current per-user Entra authentication methods (`ACT-13`–`ACT-15`) without revealing hidden default Azure MFA flags (`GAP-06`)
        </p>
      </div>

      {exceptions.map((exc) => (
        <ExceptionPanel
          key={exc.exception_id}
          exceptionRecordId={exc.exception_id}
          messageCode={exc.exception_code}
          detail={`${exc.user_display_name || exc.account_id}: ${exc.detail}`}
        />
      ))}

      {error && (
        <div className="rounded border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900">
          {error}
        </div>
      )}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : methods.length === 0 ? (
        <EmptyState
          title="No registered authentication methods remain"
          description="All tenant authentication methods inspected here have been removed."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Method Type</th>
                <th className="px-4 py-3">Phone / Device</th>
                <th className="px-4 py-3">Method ID</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {methods.map((m) => (
                <tr key={m.method_id}>
                  <td className="px-4 py-3">
                    <Link
                      to={`/users/${m.account_id}`}
                      className="font-medium text-sky-800 hover:underline"
                    >
                      {m.user_display_name}
                    </Link>
                    <div className="font-mono text-xs text-slate-500">{m.user_principal_name}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <KeyRound className="h-4 w-4 text-slate-400" />
                      <span>{m.method_type}</span>
                      {m.phone_type && <StatusBadge tone="indigo">{m.phone_type}</StatusBadge>}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-700">
                    {m.phone_number || m.display_name || m.model || "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">{m.method_id}</td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/users/${m.account_id}`}
                      className="text-xs font-semibold text-sky-700 hover:underline"
                    >
                      Manage on User Blade →
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
