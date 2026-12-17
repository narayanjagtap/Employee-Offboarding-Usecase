import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Clock,
  Database,
  LogOut,
  RefreshCw,
  Shield,
  Sliders,
  Zap,
} from "lucide-react";
import { entraApi } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { LoadingSkeleton } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { AdminStateResponse } from "../types/entra";

const DEFAULT_RAHUL_ID = "87d349ed-0001-4000-8000-000000010482";

export function AdminConsolePage() {
  const { logoutAdmin } = useAuth();
  const [state, setState] = useState<AdminStateResponse | null>(null);
  const [health, setHealth] = useState<{ status: string } | null>(null);
  const [ready, setReady] = useState<{
    status: string;
    foreign_keys_on?: boolean;
    alembic_revision?: string;
  } | null>(null);
  const [selectedTenantId, setSelectedTenantId] = useState(
    "11111111-1111-1111-1111-111111111111",
  );
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ tone: "ok" | "err"; text: string } | null>(null);

  // Scenario controls
  const [forceOverride, setForceOverride] = useState(true);
  const [activeLock, setActiveLock] = useState(false);

  // Custom clock
  const [customClockIso, setCustomClockIso] = useState("");

  // Fault rule builder
  const [faultOp, setFaultOp] = useState("disableAccount");
  const [faultMode, setFaultMode] = useState("HTTP_503");
  const [faultOccurrence, setFaultOccurrence] = useState(1);
  const [faultRetryAfter, setFaultRetryAfter] = useState(5);
  const [faultDelaySec, setFaultDelaySec] = useState(60);

  // Drift builder
  const [driftMode, setDriftMode] = useState("ad_sync_reenable");
  const [driftAccountId, setDriftAccountId] = useState(DEFAULT_RAHUL_ID);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [sRes, hRes, rRes] = await Promise.all([
        entraApi.getAdminState(),
        entraApi.getHealth(),
        entraApi.getReady(),
      ]);
      setState(sRes);
      setHealth(hRes);
      setReady(rRes);
      if (sRes.tenants.length > 0 && !sRes.tenants.some((t) => t.tenant_id === selectedTenantId)) {
        setSelectedTenantId(sRes.tenants[0].tenant_id);
      }
    } catch (err) {
      setNotice({
        tone: "err",
        text: err instanceof Error ? err.message : "Failed to load admin state",
      });
    } finally {
      setLoading(false);
    }
  }, [selectedTenantId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function runAdminAction(label: string, fn: () => Promise<unknown>) {
    setNotice(null);
    try {
      const res = await fn();
      setNotice({ tone: "ok", text: `${label}: ${JSON.stringify(res)}` });
      await loadAll();
    } catch (err) {
      const msg =
        err instanceof SimulatorApiError
          ? `${err.envelope?.message_code || err.httpStatus}: ${err.message}`
          : err instanceof Error
            ? err.message
            : "Operation failed";
      setNotice({ tone: "err", text: msg });
    }
  }

  const activeTenant = state?.tenants.find((t) => t.tenant_id === selectedTenantId);
  const tenantFaults = (state?.fault_rules || []).filter((f) => f.tenant_id === selectedTenantId);

  function handleInjectFault(e: FormEvent) {
    e.preventDefault();
    void runAdminAction("Fault rule configured", () =>
      entraApi.adminConfigureFaults({
        tenant_id: selectedTenantId,
        scenario_id: "default",
        replace_existing: false,
        rules: [
          {
            operation_name: faultOp,
            target_account_id: null,
            occurrence_no: faultOccurrence,
            fault_mode: faultMode,
            retry_after_seconds:
              faultMode === "HTTP_429" || faultMode === "HTTP_503" ? faultRetryAfter : null,
            delay_seconds: faultMode === "DELAY_PROPAGATION" ? faultDelaySec : null,
            is_active: true,
          },
        ],
      }),
    );
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <div
        data-testid="admin-console-banner"
        className="flex flex-wrap items-center justify-between gap-2 bg-slate-900 px-4 py-2 text-xs text-slate-100"
      >
        <div className="flex items-center gap-2">
          <span className="rounded bg-rose-600 px-2 py-0.5 font-bold text-white">
            DEMO ADMIN CONSOLE
          </span>
          <span>
            Isolated Scenario, Clock, Capability & Fault Control Plane (QA Oracle remains separately locked)
          </span>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/overview" className="font-semibold text-sky-400 hover:underline">
            Open Runtime Portal →
          </Link>
          <button
            type="button"
            data-testid="admin-logout-btn"
            onClick={() => void logoutAdmin()}
            className="inline-flex items-center gap-1 rounded border border-slate-600 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            <LogOut className="h-3.5 w-3.5" />
            Lock Admin Plane
          </button>
        </div>
      </div>

      <div className="mx-auto max-w-7xl space-y-5 p-4 md:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold text-slate-900">
              Demo Scenario & Fault Control Plane
            </h1>
            <p className="text-sm text-slate-600">
              Directly operates `/_admin/*` state transitions sharing persistent SQLite database state
            </p>
          </div>
          <div className="flex items-center gap-2">
            <select
              aria-label="Select Admin Tenant"
              value={selectedTenantId}
              onChange={(e) => setSelectedTenantId(e.target.value)}
              className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              {(state?.tenants || []).map((t) => (
                <option key={t.tenant_id} value={t.tenant_id}>
                  {t.display_name} ({t.slug})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => void loadAll()}
              className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
          </div>
        </div>

        {notice && (
          <div
            data-testid="admin-action-notice"
            role="status"
            className={`rounded-lg border p-3 text-xs font-mono ${
              notice.tone === "ok"
                ? "border-emerald-300 bg-emerald-50 text-emerald-950"
                : "border-rose-300 bg-rose-50 text-rose-950"
            }`}
          >
            {notice.text}
          </div>
        )}

        {loading && !state ? (
          <LoadingSkeleton rows={6} />
        ) : (
          <div className="grid gap-5 lg:grid-cols-2">
            {/* 1. Scenario Seed / Reset */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-semibold text-slate-900">
                  <Database className="h-4 w-4 text-rose-700" />
                  <span>Scenario Lifecycle & Reset Guard</span>
                </div>
                {activeTenant?.fixture && (
                  <StatusBadge tone={activeTenant.fixture.active_lock ? "red" : "green"}>
                    {activeTenant.fixture.active_lock ? "Active Lock ON" : "Unlocked"}
                  </StatusBadge>
                )}
              </div>

              {activeTenant?.fixture && (
                <dl className="grid grid-cols-2 gap-2 rounded border border-slate-100 bg-slate-50 p-3 text-xs">
                  <dt className="text-slate-500">Seed Version</dt>
                  <dd className="font-mono">{activeTenant.fixture.seed_version}</dd>
                  <dt className="text-slate-500">Seeded At</dt>
                  <dd className="font-mono">{activeTenant.fixture.seeded_at}</dd>
                </dl>
              )}

              <div className="flex flex-wrap items-center gap-4 text-xs">
                <label className="inline-flex items-center gap-1.5 font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={forceOverride}
                    onChange={(e) => setForceOverride(e.target.checked)}
                  />
                  Force override active lock
                </label>
                <label className="inline-flex items-center gap-1.5 font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={activeLock}
                    onChange={(e) => setActiveLock(e.target.checked)}
                  />
                  Set active lock on seed
                </label>
              </div>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  data-testid="admin-seed-btn"
                  onClick={() =>
                    void runAdminAction("Scenario Seeded", () =>
                      entraApi.adminSeedScenario({
                        scenario_id: "default",
                        force: forceOverride,
                        active_lock: activeLock,
                      }),
                    )
                  }
                  className="rounded bg-sky-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-sky-800"
                >
                  Seed Baseline (EMP-10482)
                </button>
                <button
                  type="button"
                  data-testid="admin-reset-btn"
                  onClick={() =>
                    void runAdminAction("Scenario Reset", () =>
                      entraApi.adminResetScenario({
                        scenario_id: "default",
                        force: forceOverride,
                      }),
                    )
                  }
                  className="rounded border border-rose-300 bg-rose-50 px-3.5 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100"
                >
                  Reset Scenario
                </button>
              </div>
            </section>

            {/* 2. Logical Scenario Clock */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Clock className="h-4 w-4 text-sky-700" />
                <span>Logical Scenario Clock (`+24h` / `+7d` / `+30d`)</span>
              </div>

              {activeTenant?.clock && (
                <div className="rounded border border-slate-100 bg-slate-50 p-3 text-xs space-y-1">
                  <div>
                    Logical Now:{" "}
                    <span data-testid="admin-logical-now" className="font-mono font-semibold">
                      {activeTenant.clock.logical_now}
                    </span>
                  </div>
                  <div>
                    Mode: <span className="font-mono">{activeTenant.clock.clock_mode}</span>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                {[
                  { label: "+5 min (Propagation)", payload: { advance_seconds: 300 } },
                  { label: "+24 Hours", payload: { advance_hours: 24 } },
                  { label: "+7 Days", payload: { advance_days: 7 } },
                  { label: "+30 Days", payload: { advance_days: 30 } },
                ].map((btn) => (
                  <button
                    key={btn.label}
                    type="button"
                    onClick={() =>
                      void runAdminAction(`Clock ${btn.label}`, () =>
                        entraApi.adminUpdateClock({
                          tenant_id: selectedTenantId,
                          clock_mode: "scenario",
                          ...btn.payload,
                        }),
                      )
                    }
                    className="rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    {btn.label}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={customClockIso}
                  onChange={(e) => setCustomClockIso(e.target.value)}
                  placeholder="2026-12-14T09:00:00Z"
                  className="flex-1 rounded border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
                />
                <button
                  type="button"
                  onClick={() =>
                    customClockIso.trim() &&
                    void runAdminAction("Set Custom Clock", () =>
                      entraApi.adminUpdateClock({
                        tenant_id: selectedTenantId,
                        logical_now: customClockIso.trim(),
                        clock_mode: "scenario",
                      }),
                    )
                  }
                  className="rounded bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
                >
                  Set ISO
                </button>
              </div>
            </section>

            {/* 3. DEC-03 Capability Profile */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Sliders className="h-4 w-4 text-sky-700" />
                <span>Tenant Capability Flags (`DEC-03`)</span>
              </div>

              {activeTenant?.capabilities && (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {(
                    [
                      "pim_directory_roles",
                      "sign_in_telemetry",
                      "audit_read",
                      "deleted_account_read",
                    ] as const
                  ).map((capKey) => {
                    const currentVal = activeTenant.capabilities![capKey];
                    return (
                      <div
                        key={capKey}
                        className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs"
                      >
                        <span className="font-mono text-slate-800">{capKey}</span>
                        <button
                          type="button"
                          data-testid={`toggle-cap-${capKey}`}
                          onClick={() =>
                            void runAdminAction(`Capability ${capKey}=${!currentVal}`, () =>
                              entraApi.adminUpdateCapabilities({
                                tenant_id: selectedTenantId,
                                [capKey]: !currentVal,
                              }),
                            )
                          }
                          className={`rounded px-2.5 py-1 text-xs font-semibold ${
                            currentVal
                              ? "bg-emerald-100 text-emerald-900 hover:bg-emerald-200"
                              : "bg-amber-100 text-amber-900 hover:bg-amber-200"
                          }`}
                        >
                          {currentVal ? "Enabled → Disable" : "Disabled → Enable"}
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            {/* 4. Fault Injection §14.5 */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-semibold text-slate-900">
                  <Zap className="h-4 w-4 text-amber-600" />
                  <span>Deterministic Fault Injection (§14.5)</span>
                </div>
                <button
                  type="button"
                  data-testid="clear-faults-btn"
                  onClick={() =>
                    void runAdminAction("Cleared Faults", () =>
                      entraApi.adminConfigureFaults({
                        tenant_id: selectedTenantId,
                        scenario_id: "default",
                        replace_existing: true,
                        rules: [],
                      }),
                    )
                  }
                  className="text-xs font-semibold text-rose-700 hover:underline"
                >
                  Clear All Rules ({tenantFaults.length})
                </button>
              </div>

              <form onSubmit={handleInjectFault} className="grid gap-2 sm:grid-cols-2 text-xs">
                <div>
                  <label className="block font-semibold text-slate-700">Operation</label>
                  <select
                    value={faultOp}
                    onChange={(e) => setFaultOp(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
                  >
                    <option value="disableAccount">disableAccount</option>
                    <option value="revokeAccountSessions">revokeAccountSessions</option>
                    <option value="removeAccountEntitlement">removeAccountEntitlement</option>
                    <option value="updateMobileAuthMethod">updateMobileAuthMethod</option>
                    <option value="removeAccountAuthMethod">removeAccountAuthMethod</option>
                    <option value="removeAccountGroupMembership">removeAccountGroupMembership</option>
                    <option value="removeAccountAppAssignment">removeAccountAppAssignment</option>
                    <option value="updateAccountSponsors">updateAccountSponsors</option>
                    <option value="listAccounts">listAccounts</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700">Fault Mode</label>
                  <select
                    data-testid="fault-mode-select"
                    value={faultMode}
                    onChange={(e) => setFaultMode(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
                  >
                    <option value="HTTP_429">HTTP_429</option>
                    <option value="HTTP_503">HTTP_503</option>
                    <option value="TIMEOUT_AFTER_MUTATION">TIMEOUT_AFTER_MUTATION</option>
                    <option value="DELAY_PROPAGATION">DELAY_PROPAGATION</option>
                    <option value="SUCCESS_NO_MUTATION">SUCCESS_NO_MUTATION</option>
                    <option value="CONFLICT">CONFLICT</option>
                    <option value="PERMISSION_DENIED">PERMISSION_DENIED</option>
                    <option value="HTTP_500">HTTP_500</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700">Occurrence #</label>
                  <input
                    type="number"
                    min={1}
                    value={faultOccurrence}
                    onChange={(e) => setFaultOccurrence(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700">
                    {faultMode === "DELAY_PROPAGATION" ? "Delay Sec" : "Retry-After Sec"}
                  </label>
                  {faultMode === "DELAY_PROPAGATION" ? (
                    <input
                      type="number"
                      min={1}
                      value={faultDelaySec}
                      onChange={(e) => setFaultDelaySec(Number(e.target.value))}
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
                    />
                  ) : (
                    <input
                      type="number"
                      min={1}
                      value={faultRetryAfter}
                      onChange={(e) => setFaultRetryAfter(Number(e.target.value))}
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
                    />
                  )}
                </div>
                <div className="sm:col-span-2 pt-1">
                  <button
                    type="submit"
                    data-testid="add-fault-rule-btn"
                    className="rounded bg-amber-600 px-3.5 py-1.5 font-semibold text-white hover:bg-amber-700"
                  >
                    Add Fault Rule
                  </button>
                </div>
              </form>

              {tenantFaults.length > 0 && (
                <div className="space-y-1 text-xs font-mono">
                  {tenantFaults.map((r) => (
                    <div
                      key={r.rule_id}
                      className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5"
                    >
                      <span>
                        {r.operation_name} #{r.occurrence_no} → {r.fault_mode}
                      </span>
                      <span className="text-slate-500">triggers={r.trigger_count}</span>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 5. Drift Injection */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Shield className="h-4 w-4 text-purple-700" />
                <span>Reconciliation Drift Injection (`+24h/+7d/+30d`)</span>
              </div>
              <div className="grid gap-2 text-xs sm:grid-cols-2">
                <div>
                  <label className="block font-semibold text-slate-700">Drift Mode</label>
                  <select
                    value={driftMode}
                    onChange={(e) => setDriftMode(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5"
                  >
                    <option value="ad_sync_reenable">ad_sync_reenable</option>
                    <option value="recreated_account">recreated_account</option>
                    <option value="post_t0_signin">post_t0_signin</option>
                  </select>
                </div>
                <div>
                  <label className="block font-semibold text-slate-700">Target Account ID</label>
                  <input
                    type="text"
                    value={driftAccountId}
                    onChange={(e) => setDriftAccountId(e.target.value)}
                    className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 font-mono"
                  />
                </div>
              </div>
              <button
                type="button"
                data-testid="inject-drift-btn"
                onClick={() =>
                  void runAdminAction(`Drift ${driftMode}`, () =>
                    entraApi.adminInjectDrift({
                      tenant_id: selectedTenantId,
                      account_id: driftAccountId.trim(),
                      mode: driftMode,
                    }),
                  )
                }
                className="rounded bg-purple-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-purple-800"
              >
                Inject Reconciliation Drift
              </button>
            </section>

            {/* 6. Operational Health & Boundary Proof */}
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Activity className="h-4 w-4 text-emerald-700" />
                <span>Runtime Health, DB Integrity & Plane Boundary</span>
              </div>
              <dl className="grid grid-cols-2 gap-2 text-xs">
                <dt className="text-slate-500">Liveness (/health)</dt>
                <dd className="font-mono font-semibold text-emerald-700">
                  {health?.status || "unknown"}
                </dd>
                <dt className="text-slate-500">Readiness (/ready)</dt>
                <dd className="font-mono font-semibold text-emerald-700">
                  {ready?.status || "unknown"}
                </dd>
                <dt className="text-slate-500">SQLite PRAGMA foreign_keys</dt>
                <dd className="font-mono">{ready?.foreign_keys_on ? "ON (1)" : "OFF"}</dd>
                <dt className="text-slate-500">Alembic Revision</dt>
                <dd className="font-mono">{ready?.alembic_revision || "unknown"}</dd>
              </dl>
              <p className="rounded border border-slate-200 bg-slate-50 p-2.5 text-[11px] text-slate-600">
                QA Oracle endpoints (`/_qa/*`) require `X-QA-Oracle-Key` and remain strictly unreachable from both this Admin Console and Runtime Portal sessions.
              </p>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
