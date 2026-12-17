import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Ban,
  KeyRound,
  LogOut,
  Pencil,
  RefreshCw,
  Trash2,
  UserCheck,
} from "lucide-react";
import { entraApi, makeCorrelationPayload } from "../api/client";
import { SimulatorApiError } from "../api/http";
import { ConfirmDialog } from "../components/ConfirmDialog";
import {
  CapabilityUnavailablePanel,
  EmptyState,
  ExceptionPanel,
  LoadingSkeleton,
  OperationResultBanner,
} from "../components/FeedbackPanels";
import { StatusBadge } from "../components/StatusBadge";
import type {
  AccountDetail,
  AppAssignmentItem,
  AuditEventItem,
  AuthMethodItem,
  EntitlementItem,
  GroupMembershipItem,
  OperationResponseEnvelope,
  SessionInspectionResponse,
  SignInEventItem,
  SponsoredGuestItem,
  SponsorItem,
} from "../types/entra";

type TabId =
  | "overview"
  | "roles"
  | "pim"
  | "mfa"
  | "sessions"
  | "groups"
  | "apps"
  | "sponsored"
  | "audit"
  | "signins";

export function UserDetailPage() {
  const { accountId = "" } = useParams();
  const [tab, setTab] = useState<TabId>("overview");

  const [account, setAccount] = useState<AccountDetail | null>(null);
  const [entitlements, setEntitlements] = useState<EntitlementItem[]>([]);
  const [pimDisabledMsg, setPimDisabledMsg] = useState<string | null>(null);
  const [authMethods, setAuthMethods] = useState<AuthMethodItem[]>([]);
  const [sessions, setSessions] = useState<SessionInspectionResponse | null>(null);
  const [groups, setGroups] = useState<GroupMembershipItem[]>([]);
  const [appAssignments, setAppAssignments] = useState<AppAssignmentItem[]>([]);
  const [appNote, setAppNote] = useState<string | null>(null);
  const [sponsoredGuests, setSponsoredGuests] = useState<SponsoredGuestItem[]>([]);
  const [sponsors, setSponsors] = useState<SponsorItem[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEventItem[]>([]);
  const [auditDisabledMsg, setAuditDisabledMsg] = useState<string | null>(null);
  const [signIns, setSignIns] = useState<SignInEventItem[]>([]);
  const [signInDisabledMsg, setSignInDisabledMsg] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);
  const [opResult, setOpResult] = useState<OperationResponseEnvelope | null>(null);
  const [dec02Exception, setDec02Exception] = useState<{
    id?: string | null;
    code?: string;
    detail: string;
  } | null>(null);
  const [polling, setPolling] = useState(false);

  // Confirm Dialog State
  const [dialogMode, setDialogMode] = useState<
    | null
    | { kind: "disable" }
    | { kind: "revoke" }
    | { kind: "remove_role"; item: EntitlementItem }
    | { kind: "patch_mobile"; item: AuthMethodItem }
    | { kind: "remove_mfa"; item: AuthMethodItem }
    | { kind: "remove_group"; item: GroupMembershipItem }
    | { kind: "remove_app"; item: AppAssignmentItem }
    | { kind: "block_guest"; guest: SponsoredGuestItem }
    | { kind: "replace_sponsor"; guest: SponsoredGuestItem }
  >(null);
  const [caseId, setCaseId] = useState("CASE-OFFBOARD-10482");
  const [taskId, setTaskId] = useState("TASK-UI-ACTION");
  const [exitAuthRef, setExitAuthRef] = useState("HR-EXIT-10482");
  const [justification, setJustification] = useState("SupportFlo offboarding containment");
  const [newPhoneNumber, setNewPhoneNumber] = useState("+1-555-0199");
  const [successorWorkerId, setSuccessorWorkerId] = useState("EMP-20002");
  const [busy, setBusy] = useState(false);

  const loadAll = useCallback(async () => {
    if (!accountId) return;
    setLoading(true);
    setPageError(null);
    setPimDisabledMsg(null);
    setAuditDisabledMsg(null);
    setSignInDisabledMsg(null);
    try {
      const detail = await entraApi.getAccountDetail(accountId);
      setAccount(detail);

      const isActive = detail.lifecycle_state === "active";
      if (isActive) {
        const [entRes, pimRes, mfaRes, sessRes, grpRes, appRes, sgRes, spRes] = await Promise.allSettled([
          entraApi.getAccountEntitlements(accountId),
          entraApi.getAccountEntitlements(accountId, "active_pim_directory_role"),
          entraApi.getAccountAuthMethods(accountId),
          entraApi.inspectAccountSessions(accountId),
          entraApi.getAccountGroups(accountId),
          entraApi.getAccountAppAssignments(accountId),
          entraApi.getSponsoredGuests(accountId),
          entraApi.getAccountSponsors(accountId),
        ]);
        setGroups(grpRes.status === "fulfilled" ? grpRes.value.items : []);
        if (appRes.status === "fulfilled") {
          setAppAssignments(appRes.value.items);
          setAppNote(appRes.value.note);
        } else {
          setAppAssignments([]);
        }
        setSponsoredGuests(sgRes.status === "fulfilled" ? sgRes.value.items : []);
        setSponsors(spRes.status === "fulfilled" ? spRes.value.items : []);

        if (entRes.status === "fulfilled") {
          setEntitlements(entRes.value.items);
        }
        if (
          pimRes.status === "rejected" &&
          pimRes.reason instanceof SimulatorApiError &&
          pimRes.reason.envelope?.message_code === "CAPABILITY_DISABLED"
        ) {
          setPimDisabledMsg(pimRes.reason.message);
        }
        if (mfaRes.status === "fulfilled") {
          setAuthMethods(mfaRes.value.items);
        }
        if (sessRes.status === "fulfilled") {
          setSessions(sessRes.value);
        }
      } else {
        setEntitlements([]);
        setAuthMethods([]);
        setSessions(null);
        setGroups([]);
        setAppAssignments([]);
        setSponsoredGuests([]);
        setSponsors([]);
      }

      const [audRes, sigRes] = await Promise.allSettled([
        entraApi.listAuditEvents({ account_id: accountId, limit: 50 }),
        entraApi.listAccountSignIns(accountId),
      ]);
      if (audRes.status === "fulfilled") {
        setAuditEvents(audRes.value.items);
      } else if (
        audRes.reason instanceof SimulatorApiError &&
        audRes.reason.envelope?.message_code === "CAPABILITY_DISABLED"
      ) {
        setAuditDisabledMsg(audRes.reason.message);
      }
      if (sigRes.status === "fulfilled") {
        setSignIns(sigRes.value.items);
      } else if (
        sigRes.reason instanceof SimulatorApiError &&
        sigRes.reason.envelope?.message_code === "CAPABILITY_DISABLED"
      ) {
        setSignInDisabledMsg(sigRes.reason.message);
      }
    } catch (err) {
      setPageError(err instanceof Error ? err.message : "Failed to load user profile");
    } finally {
      setLoading(false);
    }
  }, [accountId]);

  useEffect(() => {
    setTab("overview");
    setOpResult(null);
    setDec02Exception(null);
    void loadAll();
  }, [accountId, loadAll]);

  async function handlePollOperation(opId: string) {
    setPolling(true);
    try {
      const updated = await entraApi.getOperationStatus(opId);
      setOpResult(updated);
      await loadAll();
    } catch (err) {
      if (err instanceof SimulatorApiError && err.envelope) {
        setOpResult(err.envelope as OperationResponseEnvelope);
      }
    } finally {
      setPolling(false);
    }
  }

  async function executeDialogAction() {
    if (!dialogMode || !account) return;
    setBusy(true);
    setDec02Exception(null);
    const corr = makeCorrelationPayload(dialogMode.kind);
    try {
      let res: OperationResponseEnvelope;
      if (dialogMode.kind === "disable") {
        res = await entraApi.disableAccount(account.account_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          expected_owner: account.user_principal_name,
          expected_worker_id: account.worker_id,
          exit_authority_ref: exitAuthRef,
        });
      } else if (dialogMode.kind === "revoke") {
        res = await entraApi.revokeSessions(account.account_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          expected_owner: account.user_principal_name,
          expected_worker_id: account.worker_id,
        });
      } else if (dialogMode.kind === "remove_role") {
        res = await entraApi.removeEntitlement(account.account_id, dialogMode.item.entitlement_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          expected_assignment_kind: dialogMode.item.assignment_kind,
          justification,
        });
      } else if (dialogMode.kind === "remove_group") {
        res = await entraApi.removeGroupMembership(account.account_id, dialogMode.item.group_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          expected_owner: account.user_principal_name,
          expected_worker_id: account.worker_id,
          justification,
        });
      } else if (dialogMode.kind === "remove_app") {
        const appRes = await entraApi.removeAppAssignment(account.account_id, dialogMode.item.assignment_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          expected_owner: account.user_principal_name,
          expected_worker_id: account.worker_id,
          justification,
        });
        res = appRes.note && !appRes.limitations.includes(appRes.note)
          ? { ...appRes, limitations: [appRes.note, ...appRes.limitations] }
          : appRes;
      } else if (dialogMode.kind === "block_guest") {
        res = await entraApi.disableAccount(dialogMode.guest.account_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          expected_owner: dialogMode.guest.user_principal_name,
          expected_worker_id: dialogMode.guest.worker_id,
          exit_authority_ref: exitAuthRef,
        });
      } else if (dialogMode.kind === "replace_sponsor") {
        res = await entraApi.updateSponsors(dialogMode.guest.account_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          successor_worker_id: successorWorkerId.trim(),
          replace_sponsor_worker_id: account.worker_id,
        });
      } else if (dialogMode.kind === "patch_mobile") {
        res = await entraApi.patchMobilePhone(account.account_id, dialogMode.item.method_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          method_type: "phone",
          phone_type: "mobile",
          phone_number: newPhoneNumber,
        });
      } else {
        res = await entraApi.removeAuthMethod(account.account_id, dialogMode.item.method_id, {
          ...corr,
          case_id: caseId,
          task_id: taskId,
          method_type: dialogMode.item.method_type,
        });
      }
      setOpResult(res);
      setDialogMode(null);
      await loadAll();
    } catch (err) {
      if (err instanceof SimulatorApiError) {
        const env = err.envelope as OperationResponseEnvelope | undefined;
        if (env && env.message_code === "DEFAULT_MFA_PHONE_PROTECTED") {
          setDec02Exception({
            id: env.exception_record_id,
            code: env.message_code,
            detail: env.detail || err.message,
          });
        }
        if (env && env.operation_id) {
          setOpResult(env);
        } else {
          setOpResult({
            execution_id: corr.execution_id,
            operation_id: "err-http",
            status: "CONFLICT",
            outcome: "exception",
            request_id: "-",
            observed_at: new Date().toISOString(),
            message_code: env?.message_code || `HTTP_${err.httpStatus}`,
            detail: err.message,
            error_provenance: env?.error_provenance || "SIM-FAULT",
            exception_record_id: env?.exception_record_id || null,
            limitations: env?.limitations || [],
          });
        }
        setDialogMode(null);
        await loadAll();
      }
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <LoadingSkeleton rows={7} />;
  if (pageError || !account) {
    return (
      <div className="space-y-3">
        <div className="rounded border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900">
          {pageError || "Account not found."}
        </div>
        <Link to="/users" className="text-sm font-semibold text-sky-700 hover:underline">
          ← Back to All Users
        </Link>
      </div>
    );
  }

  const standingRoles = entitlements.filter((e) => e.assignment_kind === "standing_directory_role");
  const pimRoles = entitlements.filter((e) => e.assignment_kind !== "standing_directory_role");
  const isSoftDeleted = account.lifecycle_state === "soft_deleted";

  const tabs: Array<{ id: TabId; label: string }> = [
    { id: "overview", label: "Overview" },
    { id: "roles", label: `Assigned Roles (${standingRoles.length})` },
    { id: "pim", label: `PIM Assignments (${pimRoles.length})` },
    { id: "mfa", label: `Authentication Methods (${authMethods.length})` },
    { id: "sessions", label: "Sessions" },
    { id: "groups", label: `Groups (${groups.length})` },
    { id: "apps", label: `App assignments (${appAssignments.length})` },
    account.user_type === "Guest"
      ? { id: "sponsored", label: `Sponsors (${sponsors.length})` }
      : { id: "sponsored", label: `Sponsored guests (${sponsoredGuests.length})` },
    { id: "audit", label: `Audit Activity (${auditEvents.length})` },
    { id: "signins", label: `Sign-in Activity (${signIns.length})` },
  ];

  return (
    <div className="space-y-4">
      {/* Header Blade */}
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-lg border border-slate-200 bg-white p-5">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold text-slate-900">{account.display_name}</h1>
            <StatusBadge tone={account.user_type === "Guest" ? "purple" : "blue"}>
              {account.user_type}
            </StatusBadge>
            {isSoftDeleted ? (
              <StatusBadge tone="slate">Soft Deleted</StatusBadge>
            ) : (
              <StatusBadge tone={account.sign_in_allowed ? "green" : "red"} testId="user-signin-badge">
                {account.sign_in_allowed ? "Sign-In Allowed" : "Sign-In Blocked"}
              </StatusBadge>
            )}
            {account.on_premises_sync_enabled && <StatusBadge tone="amber">Hybrid Synced</StatusBadge>}
            {account.external_user_state && (
              <StatusBadge tone="indigo">External: {account.external_user_state}</StatusBadge>
            )}
          </div>
          <div className="font-mono text-xs text-slate-600">
            UPN: {account.user_principal_name} • Worker ID: {account.worker_id || "none"} • Account ID:{" "}
            {account.account_id}
          </div>
        </div>

        {!isSoftDeleted && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              data-testid="btn-block-signin"
              onClick={() => {
                setTaskId("TASK-BLOCK-SIGNIN");
                setDialogMode({ kind: "disable" });
              }}
              className="inline-flex items-center gap-1.5 rounded bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-800"
            >
              <Ban className="h-3.5 w-3.5" />
              Block Sign-In
            </button>
            <button
              type="button"
              data-testid="btn-revoke-sessions"
              onClick={() => {
                setTaskId("TASK-REVOKE-SESSIONS");
                setDialogMode({ kind: "revoke" });
              }}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Revoke Sessions
            </button>
            <button
              type="button"
              onClick={() => void loadAll()}
              className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
          </div>
        )}
      </div>

      {opResult && (
        <OperationResultBanner
          result={opResult}
          polling={polling}
          onPoll={(opId) => void handlePollOperation(opId)}
          onDismiss={() => setOpResult(null)}
        />
      )}

      {dec02Exception && (
        <ExceptionPanel
          exceptionRecordId={dec02Exception.id}
          messageCode={dec02Exception.code}
          detail={dec02Exception.detail}
        />
      )}

      {/* Tabs */}
      <div className="border-b border-slate-200 bg-white px-2">
        <div className="flex flex-wrap gap-1" role="tablist">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              data-testid={`tab-${t.id}`}
              onClick={() => setTab(t.id)}
              className={`border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
                tab === t.id
                  ? "border-sky-700 text-sky-800"
                  : "border-transparent text-slate-600 hover:text-slate-900"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* Tab Content */}
      {tab === "overview" && (
        <div className="grid gap-4 md:grid-cols-2">
          <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Identity Profile</h2>
            <dl className="grid grid-cols-2 gap-2 text-xs">
              <dt className="text-slate-500">Display Name</dt>
              <dd className="text-slate-900 font-medium">{account.display_name}</dd>
              <dt className="text-slate-500">UPN</dt>
              <dd className="font-mono text-slate-800">{account.user_principal_name}</dd>
              <dt className="text-slate-500">Mail</dt>
              <dd className="font-mono text-slate-800">{account.mail || "—"}</dd>
              <dt className="text-slate-500">Worker ID</dt>
              <dd className="font-mono text-slate-800">{account.worker_id || "—"}</dd>
              <dt className="text-slate-500">On-Premises Immutable ID</dt>
              <dd className="font-mono text-slate-800">
                {account.on_premises_immutable_id || "—"}
              </dd>
              <dt className="text-slate-500">Sessions Valid From</dt>
              <dd className="font-mono text-slate-800">{account.sign_in_sessions_valid_from}</dd>
              <dt className="text-slate-500">Deleted At</dt>
              <dd className="font-mono text-slate-800">{account.deleted_at || "Active"}</dd>
            </dl>
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Correlated Aliases & Authority Notes</h2>
            {account.aliases.length > 0 ? (
              <div className="space-y-1.5">
                {account.aliases.map((al, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between rounded border border-slate-100 bg-slate-50 px-2.5 py-1.5 text-xs"
                  >
                    <span className="font-semibold text-slate-600">{al.alias_type}</span>
                    <span className="font-mono text-slate-900">{al.alias_value}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">No secondary aliases indexed.</p>
            )}

            {account.on_premises_sync_enabled && (
              <div className="rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
                <strong>Hybrid Identity Warning (`ACT-04`):</strong> Cloud sign-in disablement blocks immediate Entra access, while on-premises Active Directory synchronization can overwrite <code className="font-mono">accountEnabled</code> if on-premises AD remains enabled. Source of Authority transfer remains out of P0 scope (`ACT-23`).
              </div>
            )}

            {(account.user_type === "Guest" || account.external_home_authority_managed) && (
              <div
                data-testid="guest-authority-notice"
                className="rounded border border-purple-200 bg-purple-50 p-3 text-xs text-purple-950"
              >
                <strong>B2B External Guest Authority (`ACT-17`):</strong> Non-destructive resource-tenant sign-in block stops access to local Contoso resources only. Home-tenant credentials and home-tenant sessions are outside resource-tenant control; guest deletion (`ACT-18`) is policy-gated (`S4`).
              </div>
            )}

            {isSoftDeleted && (
              <div className="rounded border border-slate-300 bg-slate-100 p-3 text-xs text-slate-800">
                <strong>Deleted Users Container (`ACT-16`):</strong> Inspectable read-only within the 30-day soft-deletion retention window. Permanent deletion and restoration (`ACT-24`) require S4 policy clearance and are not exposed here.
              </div>
            )}
          </section>
        </div>
      )}

      {tab === "roles" && (
        <div className="space-y-3">
          {standingRoles.length === 0 ? (
            <EmptyState
              title="No active standing directory role assignments"
              description="All standing directory role assignments have been revoked or none exist."
            />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Role Name</th>
                    <th className="px-4 py-3">Assignment Type</th>
                    <th className="px-4 py-3">Membership Origin</th>
                    <th className="px-4 py-3">Scope</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {standingRoles.map((r) => (
                    <tr key={r.entitlement_id} data-testid={`role-row-${r.entitlement_id}`}>
                      <td className="px-4 py-3 font-medium text-slate-900">{r.role_display_name}</td>
                      <td className="px-4 py-3">
                        <StatusBadge tone="blue">{r.assignment_type}</StatusBadge>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge tone={r.member_type === "Group" ? "amber" : "green"}>
                          {r.member_type}
                        </StatusBadge>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{r.directory_scope_id}</td>
                      <td className="px-4 py-3 text-right">
                        {r.member_type === "Group" ? (
                          <span
                            title="Group-inherited role assignments cannot be removed directly on the role assignment resource; manage the owning role-assignable group membership (ACT-09 / ACT-20)."
                            className="inline-flex items-center gap-1 rounded border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-900"
                          >
                            Group-Inherited (Blocked Directly)
                          </span>
                        ) : (
                          <button
                            type="button"
                            data-testid={`remove-entitlement-${r.entitlement_id}`}
                            onClick={() => {
                              setTaskId("TASK-REMOVE-STANDING-ROLE");
                              setDialogMode({ kind: "remove_role", item: r });
                            }}
                            className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Remove
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "pim" && (
        <div className="space-y-3">
          {pimDisabledMsg && (
            <CapabilityUnavailablePanel capabilityName="pim_directory_roles" detail={pimDisabledMsg} />
          )}
          {!pimDisabledMsg && pimRoles.length === 0 ? (
            <EmptyState
              title="No active or eligible PIM directory role schedules"
              description="No PIM schedules remain for this account under Limited P0 PIM."
            />
          ) : (
            !pimDisabledMsg && (
              <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                    <tr>
                      <th className="px-4 py-3">Role Name</th>
                      <th className="px-4 py-3">Schedule Kind</th>
                      <th className="px-4 py-3">State</th>
                      <th className="px-4 py-3">Window (UTC)</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {pimRoles.map((r) => (
                      <tr key={r.entitlement_id} data-testid={`pim-row-${r.entitlement_id}`}>
                        <td className="px-4 py-3 font-medium text-slate-900">{r.role_display_name}</td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            tone={r.assignment_kind === "active_pim_directory_role" ? "indigo" : "purple"}
                          >
                            {r.assignment_kind === "active_pim_directory_role"
                              ? "Active PIM (Activated)"
                              : "Eligible PIM"}
                          </StatusBadge>
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge tone="slate">{r.status}</StatusBadge>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-600">
                          {r.start_at || "—"} → {r.end_at || "Permanent"}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            data-testid={`remove-entitlement-${r.entitlement_id}`}
                            onClick={() => {
                              setTaskId("TASK-REMOVE-PIM-ROLE");
                              setDialogMode({ kind: "remove_role", item: r });
                            }}
                            className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Remove Schedule
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}
        </div>
      )}

      {tab === "mfa" && (
        <div className="space-y-3">
          <div className="rounded border border-sky-200 bg-sky-50 p-3 text-xs text-sky-950">
            <strong>Microsoft Graph / Entra Auth Method Rules (`ACT-13`–`ACT-15`):</strong> Registered authentication methods do not reveal which phone serves as default Azure MFA. Deleting an <code className="font-mono">alternateMobile</code> phone fails unless <code className="font-mono">mobile</code> is updated first (`PATCH` Path A). Attempting to remove the protected default Azure MFA phone raises a durable <code className="font-mono">DEC-02</code> exception while preserving safe containment.
          </div>

          {authMethods.length === 0 ? (
            <EmptyState
              title="No removable/registered authentication methods remain"
              description="All inspected authentication methods have been removed."
            />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Method Type</th>
                    <th className="px-4 py-3">Target / Detail</th>
                    <th className="px-4 py-3">Method ID</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {authMethods.map((m) => (
                    <tr key={m.method_id} data-testid={`mfa-row-${m.method_id}`}>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <KeyRound className="h-4 w-4 text-slate-400" />
                          <span className="font-medium text-slate-900">{m.method_type}</span>
                          {m.phone_type && <StatusBadge tone="indigo">{m.phone_type}</StatusBadge>}
                        </div>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-700">
                        {m.phone_number || m.display_name || m.model || "—"}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-500">{m.method_id}</td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-2">
                          {m.method_type === "phone" && m.phone_type === "mobile" && (
                            <button
                              type="button"
                              data-testid={`patch-mobile-${m.method_id}`}
                              onClick={() => {
                                setTaskId("TASK-PATCH-MOBILE");
                                setDialogMode({ kind: "patch_mobile", item: m });
                              }}
                              className="inline-flex items-center gap-1 rounded border border-sky-300 bg-white px-2.5 py-1 text-xs font-semibold text-sky-800 hover:bg-sky-50"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                              Update Mobile
                            </button>
                          )}
                          {m.method_type === "password" ? (
                            <span className="rounded border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs text-slate-600">
                              Delete Unsupported (MSFT Spec)
                            </span>
                          ) : (
                            <button
                              type="button"
                              data-testid={`remove-mfa-${m.method_id}`}
                              onClick={() => {
                                setTaskId(`TASK-REMOVE-MFA-${m.method_type.toUpperCase()}`);
                                setDialogMode({ kind: "remove_mfa", item: m });
                              }}
                              className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              Delete Method
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "sessions" && (
        <div className="space-y-4">
          {!sessions ? (
            <EmptyState
              title="Session watermark unavailable for deleted account"
              description="Soft-deleted accounts cannot invoke live session inspection."
            />
          ) : (
            <section className="rounded-lg border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-slate-900">
                  Supported Session Inspection (`ACT-06`, `DEC-06`)
                </h2>
                <StatusBadge tone="amber" testId="sessions-unknown-badge">
                  Live Sessions: {sessions.live_sessions_status.toUpperCase()} (observable={String(sessions.observable)})
                </StatusBadge>
              </div>
              <dl className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
                <div className="rounded border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-slate-500">signInSessionsValidFrom Watermark</dt>
                  <dd data-testid="session-watermark-val" className="mt-1 font-mono text-sm font-semibold text-slate-900">
                    {sessions.sign_in_sessions_valid_from}
                  </dd>
                </div>
                <div className="rounded border border-slate-100 bg-slate-50 p-3">
                  <dt className="text-slate-500">Propagation Status</dt>
                  <dd className="mt-1 font-semibold text-slate-900">
                    {sessions.propagation_pending ? "Propagation Pending" : "Effective Immediately"}
                  </dd>
                </div>
              </dl>
              <div className="rounded border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950 space-y-1">
                <div className="font-semibold">Honest Platform Limitations</div>
                <ul className="list-disc pl-5 space-y-1">
                  <li>
                    Individual live sessions cannot be enumerated via Microsoft Graph v1.0 (`live_sessions_status = unknown`).
                  </li>
                  <li>
                    Non-CAE access tokens remain valid until natural expiration (variable <strong>60–90 minutes</strong>, average ~75 min). CAE-enabled sessions may require additional Continuous Access Evaluation enforcement.
                  </li>
                  {sessions.limitations.map((l, idx) => (
                    <li key={idx}>{l}</li>
                  ))}
                </ul>
              </div>
            </section>
          )}
        </div>
      )}

      {tab === "groups" && (
        <div className="space-y-3">
          <div className="rounded border border-sky-200 bg-sky-50 p-3 text-xs text-sky-950">
            <strong>Group membership removal</strong> maps to Microsoft Graph{" "}
            <code className="font-mono">DELETE /groups/{"{id}"}/members/{"{id}"}/$ref</code>. Members of a{" "}
            <strong>dynamic</strong> group cannot be removed manually; membership follows the group rule.
          </div>
          {groups.length === 0 ? (
            <EmptyState title="No group memberships" description="This account is not a direct member of any group." />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Group</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Membership</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {groups.map((g) => (
                    <tr key={g.group_id} data-testid={`group-row-${g.group_id}`}>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{g.display_name}</div>
                        <div className="text-xs text-slate-500">{g.description || g.group_id}</div>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge tone={g.group_kind === "Microsoft365" ? "indigo" : "blue"}>
                          {g.group_kind === "Microsoft365" ? "Microsoft 365" : "Security"}
                        </StatusBadge>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge tone={g.membership_type === "Dynamic" ? "amber" : "green"}>
                          {g.membership_type}
                        </StatusBadge>
                        {g.membership_rule && (
                          <div className="mt-1 font-mono text-[11px] text-slate-500">{g.membership_rule}</div>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          data-testid={`remove-group-${g.group_id}`}
                          title={g.removable ? undefined : "Dynamic membership: the API will return POLICY_BLOCKED"}
                          onClick={() => {
                            setTaskId("TASK-REMOVE-GROUP-MEMBERSHIP");
                            setDialogMode({ kind: "remove_group", item: g });
                          }}
                          className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "apps" && (
        <div className="space-y-3">
          <div className="rounded border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
            <strong>Enterprise app (SSO) assignments</strong> map to Microsoft Graph{" "}
            <code className="font-mono">DELETE /users/{"{id}"}/appRoleAssignments/{"{id}"}</code>.{" "}
            {appNote ||
              "Removes the SSO assignment in Entra only; the account inside the target application is not deactivated"}
            .
          </div>
          {appAssignments.length === 0 ? (
            <EmptyState title="No enterprise app assignments" description="No SSO app role assignments remain for this account." />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Application</th>
                    <th className="px-4 py-3">App role</th>
                    <th className="px-4 py-3">Assigned (UTC)</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {appAssignments.map((a) => (
                    <tr key={a.assignment_id} data-testid={`app-row-${a.assignment_id}`}>
                      <td className="px-4 py-3 font-medium text-slate-900">{a.resource_display_name}</td>
                      <td className="px-4 py-3">
                        <StatusBadge tone="slate">{a.app_role_display_name}</StatusBadge>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-600">{a.created_at}</td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          data-testid={`remove-app-${a.assignment_id}`}
                          onClick={() => {
                            setTaskId("TASK-REMOVE-APP-ASSIGNMENT");
                            setDialogMode({ kind: "remove_app", item: a });
                          }}
                          className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "sponsored" && account.user_type === "Guest" && (
        <div className="space-y-3">
          <div className="rounded border border-purple-200 bg-purple-50 p-3 text-xs text-purple-950">
            Sponsors are the users responsible for this guest (Microsoft Graph{" "}
            <code className="font-mono">GET /users/{"{id}"}/sponsors</code>, at most 5). Replace a leaving sponsor from the
            sponsor&apos;s own user page.
          </div>
          {sponsors.length === 0 ? (
            <EmptyState title="No sponsors" description="This account has no sponsors." />
          ) : (
            <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white text-sm">
              {sponsors.map((sp) => (
                <li key={sp.account_id} className="flex items-center justify-between px-4 py-3">
                  <Link to={`/users/${sp.account_id}`} className="font-medium text-sky-700 hover:underline">
                    {sp.display_name}
                  </Link>
                  <span className="font-mono text-xs text-slate-600">
                    {sp.worker_id || "—"} • {sp.user_principal_name}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {tab === "sponsored" && account.user_type !== "Guest" && (
        <div className="space-y-3">
          <div className="rounded border border-purple-200 bg-purple-50 p-3 text-xs text-purple-950">
            <strong>Guests sponsored by this user.</strong> Contain a guest with <strong>Block sign-in</strong>{" "}
            (revokeSignInSessions does not apply to external users). Hand the guest to a successor with{" "}
            <strong>Replace sponsor</strong> (Graph <code className="font-mono">POST /users/{"{id}"}/sponsors/$ref</code> +{" "}
            <code className="font-mono">DELETE /users/{"{id}"}/sponsors/{"{id}"}/$ref</code>).
          </div>
          {sponsoredGuests.length === 0 ? (
            <EmptyState title="No sponsored guests" description="This user does not sponsor any guest accounts." />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Guest</th>
                    <th className="px-4 py-3">Home tenant</th>
                    <th className="px-4 py-3">Sign-in</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sponsoredGuests.map((gu) => (
                    <tr key={gu.account_id} data-testid={`sponsored-row-${gu.account_id}`}>
                      <td className="px-4 py-3">
                        <Link to={`/users/${gu.account_id}`} className="font-medium text-sky-700 hover:underline">
                          {gu.display_name}
                        </Link>
                        <div className="font-mono text-xs text-slate-500">{gu.user_principal_name}</div>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{gu.home_tenant_domain || "—"}</td>
                      <td className="px-4 py-3">
                        <StatusBadge tone={gu.sign_in_allowed ? "green" : "red"}>
                          {gu.sign_in_allowed ? "Allowed" : "Blocked"}
                        </StatusBadge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            data-testid={`block-guest-${gu.account_id}`}
                            onClick={() => {
                              setTaskId("TASK-BLOCK-SPONSORED-GUEST");
                              setDialogMode({ kind: "block_guest", guest: gu });
                            }}
                            className="inline-flex items-center gap-1 rounded border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                          >
                            <Ban className="h-3.5 w-3.5" />
                            Block sign-in
                          </button>
                          <button
                            type="button"
                            data-testid={`replace-sponsor-${gu.account_id}`}
                            onClick={() => {
                              setTaskId("TASK-REPLACE-GUEST-SPONSOR");
                              setDialogMode({ kind: "replace_sponsor", guest: gu });
                            }}
                            className="inline-flex items-center gap-1 rounded border border-sky-300 bg-white px-2.5 py-1 text-xs font-semibold text-sky-800 hover:bg-sky-50"
                          >
                            <UserCheck className="h-3.5 w-3.5" />
                            Replace sponsor
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === "audit" && (
        <div className="space-y-3">
          {auditDisabledMsg && (
            <CapabilityUnavailablePanel capabilityName="audit_read" detail={auditDisabledMsg} />
          )}
          {!auditDisabledMsg && auditEvents.length === 0 ? (
            <EmptyState
              title="No directory audit events recorded yet for this account"
              description="Containment mutations executed on this user append immutable audit events here."
            />
          ) : (
            !auditDisabledMsg && (
              <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                    <tr>
                      <th className="px-4 py-3">Scenario Timestamp</th>
                      <th className="px-4 py-3">Category / Activity</th>
                      <th className="px-4 py-3">Actor / Case</th>
                      <th className="px-4 py-3">Result</th>
                      <th className="px-4 py-3">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {auditEvents.map((ev) => (
                      <tr key={ev.audit_event_id}>
                        <td className="px-4 py-3 font-mono">{ev.scenario_timestamp}</td>
                        <td className="px-4 py-3">
                          <div className="font-semibold text-slate-900">{ev.activity_name}</div>
                          <div className="text-slate-500">{ev.category}</div>
                        </td>
                        <td className="px-4 py-3 font-mono">
                          <div>{ev.actor_client_id || "system"}</div>
                          <div className="text-slate-500">{ev.case_id || "—"}</div>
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
              </div>
            )
          )}
        </div>
      )}

      {tab === "signins" && (
        <div className="space-y-3">
          {signInDisabledMsg && (
            <CapabilityUnavailablePanel capabilityName="sign_in_telemetry" detail={signInDisabledMsg} />
          )}
          {!signInDisabledMsg && signIns.length === 0 ? (
            <EmptyState
              title="No historical sign-in events recorded for this account"
              description="Triggering post-T0 sign-in drift from the Demo Admin Console appears here."
            />
          ) : (
            !signInDisabledMsg && (
              <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
                    <tr>
                      <th className="px-4 py-3">Timestamp</th>
                      <th className="px-4 py-3">Application</th>
                      <th className="px-4 py-3">IP Address</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Failure Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {signIns.map((s) => (
                      <tr key={s.signin_id}>
                        <td className="px-4 py-3 font-mono">{s.created_at}</td>
                        <td className="px-4 py-3 font-medium text-slate-900">{s.app_display_name}</td>
                        <td className="px-4 py-3 font-mono">{s.ip_address}</td>
                        <td className="px-4 py-3">
                          <StatusBadge tone={s.status_error_code === 0 ? "green" : "red"}>
                            {s.status_error_code === 0 ? "Success (0)" : `Error ${s.status_error_code}`}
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
      )}

      {/* Mutating Confirmation Dialog */}
      <ConfirmDialog
        open={dialogMode !== null}
        title={
          dialogMode?.kind === "disable"
            ? "Block User Sign-In (`ACT-04` / `ACT-17`)"
            : dialogMode?.kind === "revoke"
              ? "Revoke Supported Refresh Sessions (`ACT-05`)"
              : dialogMode?.kind === "remove_role"
                ? `Remove Role Entitlement: ${dialogMode.item.role_display_name}`
                : dialogMode?.kind === "remove_group"
                  ? `Remove from group: ${dialogMode.item.display_name}`
                  : dialogMode?.kind === "remove_app"
                    ? `Remove SSO assignment: ${dialogMode.item.resource_display_name}`
                    : dialogMode?.kind === "block_guest"
                      ? `Block guest sign-in: ${dialogMode.guest.display_name}`
                      : dialogMode?.kind === "replace_sponsor"
                        ? `Replace sponsor of ${dialogMode.guest.display_name}`
                        : dialogMode?.kind === "patch_mobile"
                  ? "Update Mobile Phone Number (`ACT-14` Step 1)"
                  : `Delete Authentication Method: ${dialogMode?.item.method_type}`
        }
        description={
          dialogMode?.kind === "disable"
            ? `Sets sign_in_allowed = false via POST /v1/apps/entra/accounts/${account.account_id}/disable with SupportFlo §11.2 ownership verification.`
            : dialogMode?.kind === "revoke"
              ? `Advances sign_in_sessions_valid_from watermark via POST /v1/apps/entra/accounts/${account.account_id}/revoke-sessions.`
              : dialogMode?.kind === "remove_role"
                ? `Revokes ${dialogMode.item.assignment_kind} entitlement (${dialogMode.item.entitlement_id}).`
                : dialogMode?.kind === "remove_group"
                  ? `Invokes POST .../groups/${dialogMode.item.group_id}/remove (Graph DELETE /groups/{id}/members/{id}/$ref).`
                  : dialogMode?.kind === "remove_app"
                    ? `Invokes POST .../app-assignments/${dialogMode.item.assignment_id}/remove (Graph DELETE /users/{id}/appRoleAssignments/{id}).`
                    : dialogMode?.kind === "block_guest"
                      ? `Sets sign_in_allowed = false on guest ${dialogMode.guest.user_principal_name} via POST .../disable.`
                      : dialogMode?.kind === "replace_sponsor"
                        ? `Adds the successor as sponsor and removes ${account.worker_id || "this user"} via POST .../accounts/${dialogMode.guest.account_id}/sponsors.`
                        : dialogMode?.kind === "patch_mobile"
                  ? "Updates the mobile authentication phone prior to deleting alternateMobile per Microsoft Graph documented ordering."
                  : `Invokes POST .../auth-methods/${dialogMode?.item.method_id}/remove.`
        }
        warningText={
          dialogMode?.kind === "remove_mfa" && dialogMode.item.phone_type === "alternateMobile"
            ? "Microsoft Graph restriction: removing alternateMobile fails if mobile matches its previous number without first updating mobile."
            : dialogMode?.kind === "remove_app"
              ? "Removes the SSO assignment in Entra only; the account inside the target application is not deactivated."
              : dialogMode?.kind === "remove_group" && !dialogMode.item.removable
                ? "Dynamic membership group: Entra does not allow manual member removal (expect POLICY_BLOCKED)."
                : dialogMode?.kind === "block_guest"
                  ? "Guest containment blocks resource-tenant access only; home-tenant sessions are unaffected."
            : dialogMode?.kind === "disable" && account.external_home_authority_managed
              ? "Guest containment blocks resource-tenant access only; home-tenant sessions are unaffected."
              : undefined
        }
        confirmLabel="Execute Canonical Operation"
        confirmTone={
          dialogMode?.kind === "patch_mobile" || dialogMode?.kind === "replace_sponsor" ? "primary" : "danger"
        }
        busy={busy}
        onCancel={() => setDialogMode(null)}
        onConfirm={() => void executeDialogAction()}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700">Case ID</label>
            <input
              type="text"
              value={caseId}
              onChange={(e) => setCaseId(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Task ID</label>
            <input
              type="text"
              value={taskId}
              onChange={(e) => setTaskId(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
            />
          </div>
        </div>

        {dialogMode?.kind === "replace_sponsor" && (
          <div>
            <label htmlFor="successor-worker-input" className="block text-xs font-semibold text-slate-700">
              Successor sponsor worker ID
            </label>
            <input
              id="successor-worker-input"
              type="text"
              value={successorWorkerId}
              onChange={(e) => setSuccessorWorkerId(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
            />
          </div>
        )}

        {(dialogMode?.kind === "disable" || dialogMode?.kind === "block_guest") && (
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Exit Authority Ref (HR Approval)
            </label>
            <input
              type="text"
              value={exitAuthRef}
              onChange={(e) => setExitAuthRef(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
            />
          </div>
        )}

        {(dialogMode?.kind === "remove_role" || dialogMode?.kind === "remove_group" || dialogMode?.kind === "remove_app") && (
          <div>
            <label className="block text-xs font-semibold text-slate-700">Justification</label>
            <input
              type="text"
              value={justification}
              onChange={(e) => setJustification(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
        )}

        {dialogMode?.kind === "patch_mobile" && (
          <div>
            <label htmlFor="new-phone-input" className="block text-xs font-semibold text-slate-700">
              New Mobile Number
            </label>
            <input
              id="new-phone-input"
              type="text"
              value={newPhoneNumber}
              onChange={(e) => setNewPhoneNumber(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
            />
          </div>
        )}
      </ConfirmDialog>
    </div>
  );
}
