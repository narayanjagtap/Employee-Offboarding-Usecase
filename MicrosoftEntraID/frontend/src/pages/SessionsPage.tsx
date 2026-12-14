import { useCallback, useEffect, useState } from "react";
import { LogOut, RefreshCw } from "lucide-react";
import { entraApi, makeCorrelationPayload } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { LoadingSkeleton, OperationResultBanner } from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type {
  AccountSummary,
  OperationResponseEnvelope,
  SessionInspectionResponse,
} from "../types/entra";

export function SessionsPage() {
  const [accounts, setAccounts] = useState<AccountSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [sessionState, setSessionState] = useState<SessionInspectionResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [opResult, setOpResult] = useState<OperationResponseEnvelope | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadAccountsAndSession = useCallback(async (targetId?: string) => {
    setLoading(true);
    try {
      const list = await entraApi.listAccounts({ lifecycle_state: "active", limit: 50 });
      setAccounts(list.items);
      const chosen = targetId || list.items[0]?.account_id || "";
      setSelectedId(chosen);
      if (chosen) {
        const s = await entraApi.inspectAccountSessions(chosen);
        setSessionState(s);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAccountsAndSession();
  }, [loadAccountsAndSession]);

  async function selectAccount(id: string) {
    setSelectedId(id);
    if (!id) return;
    const s = await entraApi.inspectAccountSessions(id);
    setSessionState(s);
  }

  async function handleRevoke() {
    const acc = accounts.find((a) => a.account_id === selectedId);
    if (!acc) return;
    setBusy(true);
    const corr = makeCorrelationPayload("sessions");
    try {
      const res = await entraApi.revokeSessions(acc.account_id, {
        ...corr,
        expected_owner: acc.user_principal_name,
        expected_worker_id: acc.worker_id,
      });
      setOpResult(res);
      setConfirmOpen(false);
      await selectAccount(acc.account_id);
    } catch (err) {
      if (err instanceof SimulatorApiError && err.envelope) {
        setOpResult(err.envelope as OperationResponseEnvelope);
      }
      setConfirmOpen(false);
    } finally {
      setBusy(false);
    }
  }

  if (loading && accounts.length === 0) return <LoadingSkeleton rows={4} />;

  const selectedAcc = accounts.find((a) => a.account_id === selectedId);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Sessions & Token Cutoffs</h1>
          <p className="text-sm text-slate-600">
            Session revocation watermark inspection (`ACT-05`, `ACT-06`) aligned with Microsoft Graph v1.0 limits
          </p>
        </div>
        <select
          aria-label="Select account for session watermark inspection"
          value={selectedId}
          onChange={(e) => void selectAccount(e.target.value)}
          className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm"
        >
          {accounts.map((a) => (
            <option key={a.account_id} value={a.account_id}>
              {a.display_name} ({a.user_principal_name})
            </option>
          ))}
        </select>
      </div>

      {opResult && (
        <OperationResultBanner result={opResult} onDismiss={() => setOpResult(null)} />
      )}

      {sessionState && selectedAcc && (
        <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="text-base font-semibold text-slate-900">{selectedAcc.display_name}</div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge tone="amber" testId="sessions-page-unknown-badge">
                  Live Sessions: {sessionState.live_sessions_status.toUpperCase()} (observable={String(sessionState.observable)})
                </StatusBadge>
                <StatusBadge tone={selectedAcc.sign_in_allowed ? "green" : "red"}>
                  {selectedAcc.sign_in_allowed ? "Sign-In Allowed" : "Sign-In Blocked"}
                </StatusBadge>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void selectAccount(selectedAcc.account_id)}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </button>
              <button
                type="button"
                data-testid="sessions-revoke-btn"
                onClick={() => setConfirmOpen(true)}
                className="inline-flex items-center gap-1.5 rounded bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800"
              >
                <LogOut className="h-3.5 w-3.5" />
                Revoke Refresh Sessions
              </button>
            </div>
          </div>

          <dl className="grid gap-3 sm:grid-cols-2 text-xs">
            <div className="rounded border border-slate-100 bg-slate-50 p-3">
              <dt className="text-slate-500">signInSessionsValidFrom Watermark</dt>
              <dd className="mt-1 font-mono text-sm font-semibold text-slate-900">
                {sessionState.sign_in_sessions_valid_from}
              </dd>
            </div>
            <div className="rounded border border-slate-100 bg-slate-50 p-3">
              <dt className="text-slate-500">Observed Individual Live Session IDs</dt>
              <dd className="mt-1 font-semibold text-slate-900">
                Unknown — individual live sessions are not observable through the supported simulator interface.
              </dd>
            </div>
          </dl>

          <div className="rounded border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950 space-y-1">
            <div className="font-semibold">Microsoft Behavioural Fidelity Notes</div>
            <p>
              `revokeSignInSessions` invalidates refresh tokens by resetting `signInSessionsValidFromDateTime`. Existing non-CAE access tokens remain valid until expiration (variable <strong>60–90 minutes</strong>, average ~75 min); CAE long-lived tokens are evaluated separately. Blocking sign-in (`disable`) and revoking sessions are separate actions.
            </p>
          </div>
        </section>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="Revoke Supported Refresh Sessions (`ACT-05`)"
        description={`Resets signInSessionsValidFrom watermark for ${selectedAcc?.display_name || "selected account"}.`}
        confirmLabel="Revoke Sessions"
        busy={busy}
        onCancel={() => setConfirmOpen(false)}
        onConfirm={() => void handleRevoke()}
      />
    </div>
  );
}
