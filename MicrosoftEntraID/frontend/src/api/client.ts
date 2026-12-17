import { apiFetch } from "./http";
import type {
  AccountDetail,
  AccountListResponse,
  AppAssignmentListResponse,
  AdminSessionInfo,
  AdminStateResponse,
  AuditEventItem,
  AuthMethodListResponse,
  EntitlementListResponse,
  ExceptionRecordItem,
  GroupMembershipListResponse,
  OperationResponseEnvelope,
  RuntimeSessionInfo,
  SessionInspectionResponse,
  SignInEventItem,
  SponsoredGuestListResponse,
  SponsorListResponse,
  UiAuthMethodItem,
  UiOperationItem,
  UiOverviewResponse,
  UiRoleItem,
} from "../types/entra";

export function makeCorrelationPayload(prefix: string) {
  const suffix = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
  return {
    case_id: `CASE-UI-${prefix.toUpperCase()}`,
    task_id: `TASK-UI-${prefix.toUpperCase()}`,
    plan_revision: 1,
    execution_id: `exec-ui-${suffix}`,
    idempotency_key: `idemp-ui-${prefix}-${suffix}`,
  };
}

export const entraApi = {
  // Runtime UI BFF auth
  loginRuntime: (payload: { client_id: string; client_secret: string; scope?: string }) =>
    apiFetch<RuntimeSessionInfo>("/_ui-auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getRuntimeSession: () => apiFetch<RuntimeSessionInfo>("/_ui-auth/session"),

  logoutRuntime: () =>
    apiFetch<{ authenticated: boolean; revoked: boolean }>("/_ui-auth/logout", {
      method: "POST",
      csrfCookieName: "entra_ui_csrf",
    }),

  // UI BFF read aggregations
  getOverview: () => apiFetch<UiOverviewResponse>("/_ui/overview"),

  listAllRoles: (params?: { assignment_kind?: string; account_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.assignment_kind) qs.set("assignment_kind", params.assignment_kind);
    if (params?.account_id) qs.set("account_id", params.account_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<{
      items: UiRoleItem[];
      pim_directory_roles_enabled: boolean;
      observed_at: string;
      request_id: string;
    }>(`/_ui/roles${suffix}`);
  },

  listAllAuthMethods: (accountId?: string) => {
    const suffix = accountId ? `?account_id=${encodeURIComponent(accountId)}` : "";
    return apiFetch<{ items: UiAuthMethodItem[]; observed_at: string; request_id: string }>(
      `/_ui/auth-methods${suffix}`,
    );
  },

  listOperations: (accountId?: string) => {
    const suffix = accountId ? `?account_id=${encodeURIComponent(accountId)}` : "";
    return apiFetch<{ items: UiOperationItem[]; observed_at: string; request_id: string }>(
      `/_ui/operations${suffix}`,
    );
  },

  listExceptions: (accountId?: string) => {
    const suffix = accountId ? `?account_id=${encodeURIComponent(accountId)}` : "";
    return apiFetch<{ items: ExceptionRecordItem[]; observed_at: string; request_id: string }>(
      `/_ui/exceptions${suffix}`,
    );
  },

  listTenantSignIns: (params?: { account_id?: string; status_filter?: string }) => {
    const qs = new URLSearchParams();
    if (params?.account_id) qs.set("account_id", params.account_id);
    if (params?.status_filter) qs.set("status_filter", params.status_filter);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<{ items: SignInEventItem[]; observed_at: string; request_id: string }>(
      `/_ui/sign-ins${suffix}`,
    );
  },

  // Canonical Simulator APIs (/v1/apps/entra/...)
  listAccounts: (params?: {
    worker_id?: string;
    alias?: string;
    account_type?: "Member" | "Guest";
    lifecycle_state?: "active" | "soft_deleted";
    sponsor_worker_id?: string;
    cursor?: string | null;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.worker_id) qs.set("worker_id", params.worker_id);
    if (params?.alias) qs.set("alias", params.alias);
    if (params?.account_type) qs.set("account_type", params.account_type);
    if (params?.lifecycle_state) qs.set("lifecycle_state", params.lifecycle_state);
    if (params?.sponsor_worker_id) qs.set("sponsor_worker_id", params.sponsor_worker_id);
    if (params?.cursor) qs.set("cursor", params.cursor);
    if (params?.limit) qs.set("limit", String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<AccountListResponse>(`/v1/apps/entra/accounts${suffix}`);
  },

  getAccountDetail: (accountId: string) =>
    apiFetch<AccountDetail>(`/v1/apps/entra/accounts/${encodeURIComponent(accountId)}`),

  getAccountEntitlements: (accountId: string, assignmentKind?: string) => {
    const suffix = assignmentKind ? `?assignment_kind=${encodeURIComponent(assignmentKind)}` : "";
    return apiFetch<EntitlementListResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/entitlements${suffix}`,
    );
  },

  getAccountAuthMethods: (accountId: string) =>
    apiFetch<AuthMethodListResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/auth-methods`,
    ),

  inspectAccountSessions: (accountId: string) =>
    apiFetch<SessionInspectionResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/sessions`,
    ),

  getAccountGroups: (accountId: string) =>
    apiFetch<GroupMembershipListResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/groups`,
    ),

  getAccountAppAssignments: (accountId: string) =>
    apiFetch<AppAssignmentListResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/app-assignments`,
    ),

  getAccountSponsors: (accountId: string) =>
    apiFetch<SponsorListResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/sponsors`,
    ),

  getSponsoredGuests: (accountId: string) =>
    apiFetch<SponsoredGuestListResponse>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/sponsored-guests`,
    ),

  listAuditEvents: (params?: { account_id?: string; limit?: number; cursor?: string | null }) => {
    const qs = new URLSearchParams();
    if (params?.account_id) qs.set("account_id", params.account_id);
    if (params?.limit) qs.set("limit", String(params.limit));
    if (params?.cursor) qs.set("cursor", params.cursor);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<{
      items: AuditEventItem[];
      next_cursor: string | null;
      observed_at: string;
      request_id: string;
    }>(`/v1/apps/entra/audit-events${suffix}`);
  },

  listAccountSignIns: (accountId: string) =>
    apiFetch<{ items: SignInEventItem[]; observed_at: string; request_id: string }>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/sign-ins`,
    ),

  getOperationStatus: (operationId: string) =>
    apiFetch<OperationResponseEnvelope>(`/v1/operations/${encodeURIComponent(operationId)}`),

  // Canonical Mutations (strictly CSRF-checked via BFF cookie)
  disableAccount: (
    accountId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      expected_owner: string;
      exit_authority_ref: string;
      expected_worker_id?: string | null;
      policy_decision_ref?: string | null;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/disable`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  revokeSessions: (
    accountId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      expected_owner: string;
      expected_worker_id?: string | null;
      policy_decision_ref?: string | null;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/revoke-sessions`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  removeEntitlement: (
    accountId: string,
    entitlementId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      expected_assignment_kind?: string | null;
      justification?: string | null;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/entitlements/${encodeURIComponent(entitlementId)}/remove`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  patchMobilePhone: (
    accountId: string,
    methodId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      method_type: "phone";
      phone_type: "mobile";
      phone_number: string;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/auth-methods/${encodeURIComponent(methodId)}`,
      {
        method: "PATCH",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  removeAuthMethod: (
    accountId: string,
    methodId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      method_type: string;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/auth-methods/${encodeURIComponent(methodId)}/remove`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  removeGroupMembership: (
    accountId: string,
    groupId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      expected_owner?: string | null;
      expected_worker_id?: string | null;
      justification?: string | null;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/groups/${encodeURIComponent(groupId)}/remove`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  removeAppAssignment: (
    accountId: string,
    assignmentId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      expected_owner?: string | null;
      expected_worker_id?: string | null;
      justification?: string | null;
    },
  ) =>
    apiFetch<OperationResponseEnvelope & { note?: string }>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/app-assignments/${encodeURIComponent(assignmentId)}/remove`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  updateSponsors: (
    accountId: string,
    body: {
      case_id: string;
      task_id: string;
      plan_revision?: number;
      execution_id: string;
      idempotency_key: string;
      successor_worker_id: string;
      replace_sponsor_worker_id?: string | null;
      expected_worker_id?: string | null;
    },
  ) =>
    apiFetch<OperationResponseEnvelope>(
      `/v1/apps/entra/accounts/${encodeURIComponent(accountId)}/sponsors`,
      {
        method: "POST",
        csrfCookieName: "entra_ui_csrf",
        body: JSON.stringify(body),
      },
    ),

  // Admin Console Plane (separate cookie + separate CSRF)
  loginAdmin: (adminApiKey: string) =>
    apiFetch<AdminSessionInfo>("/_admin-ui-auth/login", {
      method: "POST",
      body: JSON.stringify({ admin_api_key: adminApiKey }),
    }),

  getAdminSession: () => apiFetch<AdminSessionInfo>("/_admin-ui-auth/session"),

  logoutAdmin: () =>
    apiFetch<{ authenticated: boolean }>("/_admin-ui-auth/logout", {
      method: "POST",
      csrfCookieName: "entra_admin_csrf",
    }),

  getAdminState: () => apiFetch<AdminStateResponse>("/_admin/state"),

  adminSeedScenario: (body: { scenario_id?: string; force?: boolean; active_lock?: boolean }) =>
    apiFetch<Record<string, unknown>>("/_admin/scenarios/seed", {
      method: "POST",
      csrfCookieName: "entra_admin_csrf",
      body: JSON.stringify(body),
    }),

  adminResetScenario: (body: { scenario_id?: string; force?: boolean; active_lock?: boolean }) =>
    apiFetch<Record<string, unknown>>("/_admin/scenarios/reset", {
      method: "POST",
      csrfCookieName: "entra_admin_csrf",
      body: JSON.stringify(body),
    }),

  adminUpdateClock: (body: {
    tenant_id: string;
    logical_now?: string | null;
    advance_seconds?: number;
    advance_hours?: number;
    advance_days?: number;
    clock_mode?: string;
  }) =>
    apiFetch<Record<string, unknown>>("/_admin/clock", {
      method: "PUT",
      csrfCookieName: "entra_admin_csrf",
      body: JSON.stringify(body),
    }),

  adminUpdateCapabilities: (body: {
    tenant_id: string;
    pim_directory_roles?: boolean | null;
    sign_in_telemetry?: boolean | null;
    audit_read?: boolean | null;
    deleted_account_read?: boolean | null;
  }) =>
    apiFetch<Record<string, unknown>>("/_admin/capabilities", {
      method: "PUT",
      csrfCookieName: "entra_admin_csrf",
      body: JSON.stringify(body),
    }),

  adminConfigureFaults: (body: {
    tenant_id: string;
    scenario_id?: string;
    replace_existing?: boolean;
    rules: Array<{
      operation_name: string;
      target_account_id?: string | null;
      occurrence_no?: number;
      fault_mode: string;
      retry_after_seconds?: number | null;
      delay_seconds?: number | null;
      is_active?: boolean;
    }>;
  }) =>
    apiFetch<Record<string, unknown>>("/_admin/faults", {
      method: "PUT",
      csrfCookieName: "entra_admin_csrf",
      body: JSON.stringify(body),
    }),

  adminInjectDrift: (body: {
    tenant_id: string;
    account_id: string;
    mode: string;
    principal_name?: string | null;
  }) =>
    apiFetch<Record<string, unknown>>("/_admin/scenarios/reconcile-drift", {
      method: "POST",
      csrfCookieName: "entra_admin_csrf",
      body: JSON.stringify(body),
    }),

  getHealth: () => apiFetch<{ status: string }>("/health"),

  getReady: () =>
    apiFetch<{ status: string; foreign_keys_on?: boolean; alembic_revision?: string }>("/ready"),
};
