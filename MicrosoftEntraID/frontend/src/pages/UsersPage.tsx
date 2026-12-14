import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Search } from "lucide-react";
import { entraApi } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { CapabilityUnavailablePanel, EmptyState, LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type { AccountSummary } from "../types/entra";

export function UsersPage() {
  const [workerId, setWorkerId] = useState("");
  const [aliasQuery, setAliasQuery] = useState("");
  const [accountType, setAccountType] = useState<"" | "Member" | "Guest">("");
  const [lifecycleState, setLifecycleState] = useState<"active" | "soft_deleted">("active");
  const [cursor, setCursor] = useState<string | null>(null);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [totalCount, setTotalCount] = useState(0);
  const [items, setItems] = useState<AccountSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [capError, setCapError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAccounts = useCallback(
    async (targetCursor: string | null = null) => {
      setLoading(true);
      setError(null);
      setCapError(null);
      try {
        const res = await entraApi.listAccounts({
          worker_id: workerId.trim() || undefined,
          alias: aliasQuery.trim() || undefined,
          account_type: accountType || undefined,
          lifecycle_state: lifecycleState,
          cursor: targetCursor,
          limit: 25,
        });
        setItems(res.items);
        setNextCursor(res.next_cursor);
        setTotalCount(res.total_count);
      } catch (err) {
        if (err instanceof SimulatorApiError && err.envelope?.message_code === "CAPABILITY_DISABLED") {
          setCapError(err.message);
          setItems([]);
        } else {
          setError(err instanceof Error ? err.message : "Failed to load users");
        }
      } finally {
        setLoading(false);
      }
    },
    [workerId, aliasQuery, accountType, lifecycleState],
  );

  useEffect(() => {
    void loadAccounts(cursor);
  }, [cursor, loadAccounts]);

  function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (cursor !== null) {
      setCursor(null);
    } else {
      void loadAccounts(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">All Users</h1>
          <p className="text-sm text-slate-600">
            Microsoft Entra ID directory identities (`ACT-01` – `ACT-03`, `ACT-16` read-only soft-deleted lookup)
          </p>
        </div>
        <div className="text-xs font-medium text-slate-500">
          Total matching records: <span className="font-semibold text-slate-800">{totalCount}</span>
        </div>
      </div>

      {/* Filters */}
      <form
        onSubmit={handleSearch}
        className="grid gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5"
      >
        <div>
          <label htmlFor="filter-worker-id" className="block text-xs font-semibold text-slate-700">
            Worker ID
          </label>
          <input
            id="filter-worker-id"
            type="text"
            value={workerId}
            onChange={(e) => setWorkerId(e.target.value)}
            placeholder="e.g. EMP-10482"
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="filter-alias" className="block text-xs font-semibold text-slate-700">
            Alias / UPN / Mail
          </label>
          <input
            id="filter-alias"
            type="text"
            value={aliasQuery}
            onChange={(e) => setAliasQuery(e.target.value)}
            placeholder="e.g. rahul.mehta"
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="filter-user-type" className="block text-xs font-semibold text-slate-700">
            User Type
          </label>
          <select
            id="filter-user-type"
            value={accountType}
            onChange={(e) => {
              setAccountType(e.target.value as "" | "Member" | "Guest");
              setCursor(null);
            }}
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          >
            <option value="">All Types</option>
            <option value="Member">Member</option>
            <option value="Guest">Guest</option>
          </select>
        </div>
        <div>
          <label htmlFor="filter-lifecycle" className="block text-xs font-semibold text-slate-700">
            Lifecycle Container
          </label>
          <select
            id="filter-lifecycle"
            value={lifecycleState}
            onChange={(e) => {
              setLifecycleState(e.target.value as "active" | "soft_deleted");
              setCursor(null);
            }}
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          >
            <option value="active">Active Users</option>
            <option value="soft_deleted">Deleted Users (Read-Only)</option>
          </select>
        </div>
        <div className="flex items-end gap-2">
          <button
            type="submit"
            data-testid="users-search-btn"
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded bg-sky-700 px-3 py-1.5 text-sm font-semibold text-white hover:bg-sky-800"
          >
            <Search className="h-4 w-4" />
            Search
          </button>
          <button
            type="button"
            onClick={() => {
              setWorkerId("");
              setAliasQuery("");
              setAccountType("");
              setLifecycleState("active");
              setCursor(null);
            }}
            className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Reset
          </button>
        </div>
      </form>

      {capError && <CapabilityUnavailablePanel capabilityName="deleted_account_read" detail={capError} />}

      {error && (
        <div className="rounded border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900">
          {error}
        </div>
      )}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : !capError && items.length === 0 ? (
        <EmptyState
          title="No matching Entra accounts found"
          description="Try clearing filters or verify the active tenant in the header."
        />
      ) : (
        !capError && (
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-4 py-3">Display Name</th>
                  <th className="px-4 py-3">User Principal Name</th>
                  <th className="px-4 py-3">Worker ID</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Identity Source</th>
                  <th className="px-4 py-3">Sign-In Status</th>
                  <th className="px-4 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((acc) => (
                  <tr
                    key={acc.account_id}
                    data-testid={`user-row-${acc.account_id}`}
                    className="hover:bg-slate-50"
                  >
                    <td className="px-4 py-3 font-medium text-slate-900">
                      <Link
                        to={`/users/${acc.account_id}`}
                        className="text-sky-800 hover:underline"
                      >
                        {acc.display_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">
                      {acc.user_principal_name}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">
                      {acc.worker_id || "—"}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={acc.user_type === "Guest" ? "purple" : "blue"}>
                        {acc.user_type}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge tone={acc.on_premises_sync_enabled ? "amber" : "slate"}>
                        {acc.on_premises_sync_enabled ? "Hybrid Synced" : "Cloud Only"}
                      </StatusBadge>
                    </td>
                    <td className="px-4 py-3">
                      {acc.lifecycle_state === "soft_deleted" ? (
                        <StatusBadge tone="slate">Soft Deleted</StatusBadge>
                      ) : (
                        <StatusBadge tone={acc.sign_in_allowed ? "green" : "red"}>
                          {acc.sign_in_allowed ? "Allowed" : "Blocked"}
                        </StatusBadge>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/users/${acc.account_id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:underline"
                      >
                        Inspect <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {nextCursor && (
              <div className="flex justify-end border-t border-slate-200 bg-slate-50 px-4 py-2.5">
                <button
                  type="button"
                  onClick={() => setCursor(nextCursor)}
                  className="rounded border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  Load Next Page →
                </button>
              </div>
            )}
          </div>
        )
      )}
    </div>
  );
}
