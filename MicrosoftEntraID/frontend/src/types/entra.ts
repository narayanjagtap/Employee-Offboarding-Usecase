export type ResultStatus =
  | "COMPLETED"
  | "ACCEPTED"
  | "ALREADY_IN_DESIRED_STATE"
  | "RETRYABLE_ERROR"
  | "PERMISSION_DENIED"
  | "NOT_FOUND"
  | "CONFLICT"
  | "POLICY_BLOCKED"
  | "UNKNOWN_OUTCOME";

export type SubOutcome = "none" | "unknown" | "unsupported" | "partial" | "exception";

export interface CapabilityFlags {
  pim_directory_roles: boolean;
  sign_in_telemetry: boolean;
  audit_read: boolean;
  deleted_account_read: boolean;
}

export interface RuntimeSessionInfo {
  authenticated: boolean;
  tenant_id: string;
  tenant_slug: string;
  client_id: string;
  token_id: string;
  scopes: string[];
  capabilities: CapabilityFlags;
  logical_now: string | null;
  expires_in?: number;
}

export interface AdminSessionInfo {
  authenticated: boolean;
  role: "admin";
}

export interface AliasItem {
  alias_type: string;
  alias_value: string;
}

export interface AccountSummary {
  account_id: string;
  tenant_id: string;
  worker_id: string | null;
  user_principal_name: string;
  display_name: string;
  mail: string | null;
  user_type: "Member" | "Guest";
  on_premises_sync_enabled: boolean | null;
  sign_in_allowed: boolean;
  lifecycle_state: "active" | "soft_deleted";
}

export interface AccountDetail extends AccountSummary {
  aliases: AliasItem[];
  external_user_state: "PendingAcceptance" | "Accepted" | null;
  external_home_authority_managed: boolean;
  on_premises_immutable_id: string | null;
  sign_in_sessions_valid_from: string;
  deleted_at: string | null;
  observed_at: string;
  request_id: string;
}

export interface AccountListResponse {
  items: AccountSummary[];
  next_cursor: string | null;
  total_count: number;
  observed_at: string;
  request_id: string;
}

export type AssignmentKind =
  | "standing_directory_role"
  | "active_pim_directory_role"
  | "eligible_pim_directory_role";

export interface EntitlementItem {
  entitlement_id: string;
  account_id: string;
  role_definition_id: string;
  role_display_name: string;
  assignment_kind: AssignmentKind;
  assignment_type: "Assigned" | "Activated" | "Eligible";
  directory_scope_id: string;
  member_type: "Direct" | "Group";
  start_at: string | null;
  end_at: string | null;
  status: "Active" | "Eligible" | "Revoked";
}

export interface UiRoleItem extends EntitlementItem {
  display_name: string;
  user_principal_name: string;
  worker_id: string | null;
}

export interface EntitlementListResponse {
  items: EntitlementItem[];
  observed_at: string;
  request_id: string;
}

export interface AuthMethodItem {
  method_id: string;
  method_type:
    | "password"
    | "phone"
    | "microsoftAuthenticator"
    | "fido2"
    | "softwareOath"
    | "email"
    | "windowsHelloForBusiness"
    | "temporaryAccessPass"
    | "platformCredential";
  phone_type: "mobile" | "alternateMobile" | "office" | null;
  phone_number: string | null;
  display_name: string | null;
  model: string | null;
  created_at: string;
}

export interface UiAuthMethodItem extends AuthMethodItem {
  account_id: string;
  user_display_name: string;
  user_principal_name: string;
  worker_id: string | null;
}

export interface AuthMethodListResponse {
  items: AuthMethodItem[];
  observed_at: string;
  request_id: string;
}

export interface SessionInspectionResponse {
  account_id: string;
  observable: false;
  live_sessions_status: "unknown";
  sessions: never[];
  sign_in_sessions_valid_from: string;
  propagation_pending: boolean;
  limitations: string[];
  observed_at: string;
  request_id: string;
}

export interface OperationResponseEnvelope {
  execution_id: string;
  operation_id: string;
  status: ResultStatus;
  outcome: SubOutcome;
  request_id: string;
  observed_at: string;
  message_code: string;
  detail: string | null;
  error_provenance: string | null;
  exception_record_id: string | null;
  limitations: string[];
}

export interface UiOperationItem {
  operation_id: string;
  execution_id: string;
  case_id: string;
  task_id: string;
  target_account_id: string | null;
  operation_type: string;
  status: ResultStatus;
  outcome: SubOutcome;
  message_code: string;
  detail: string | null;
  error_provenance: string | null;
  limitations: string[];
  effective_at: string | null;
  created_at: string;
  completed_at: string | null;
  observed_at: string;
}

export interface ExceptionRecordItem {
  exception_id: string;
  account_id: string;
  user_display_name: string | null;
  user_principal_name: string | null;
  operation_id: string;
  exception_code: string;
  severity: string;
  detail: string;
  created_at: string;
  resolved_at: string | null;
}

export interface AuditEventItem {
  audit_event_id: string;
  tenant_id: string;
  actor_client_id: string | null;
  case_id: string | null;
  execution_id: string | null;
  request_id: string | null;
  operation_id: string | null;
  category: string;
  activity_name: string;
  target_type: string;
  target_id: string;
  result: string;
  result_reason: string | null;
  policy_decision_ref: string | null;
  error_provenance: string | null;
  scenario_timestamp: string;
  recorded_at: string;
}

export interface SignInEventItem {
  signin_id: string;
  account_id: string;
  principal_name_logged: string;
  app_display_name: string;
  ip_address: string;
  status_error_code: number;
  failure_reason: string | null;
  created_at: string;
}

export interface UiOverviewResponse {
  tenant_id: string;
  tenant_slug: string;
  logical_now: string;
  clock_mode: string;
  seed_version: string | null;
  capabilities: CapabilityFlags;
  counts: {
    active_accounts: number;
    soft_deleted_accounts: number | null;
    disabled_accounts: number;
    member_accounts: number;
    guest_accounts: number;
    hybrid_accounts: number;
    standing_roles: number;
    active_pim_roles: number | null;
    eligible_pim_roles: number | null;
    registered_auth_methods: number;
    open_exceptions: number;
    total_operations: number;
  };
  observed_at: string;
  request_id: string;
}

export interface AdminTenantState {
  tenant_id: string;
  slug: string;
  display_name: string;
  primary_domain: string;
  status: string;
  clock: {
    scenario_id: string;
    clock_mode: string;
    logical_now: string;
    updated_at: string;
  } | null;
  capabilities: CapabilityFlags | null;
  fixture: {
    scenario_id: string;
    seed_version: string;
    seeded_at: string;
    active_lock: boolean;
  } | null;
}

export interface AdminFaultRuleItem {
  rule_id: string;
  tenant_id: string;
  scenario_id: string;
  operation_name: string;
  target_account_id: string | null;
  occurrence_no: number;
  trigger_count: number;
  fault_mode: string;
  retry_after_seconds: number | null;
  delay_seconds: number | null;
  is_active: boolean;
}

export interface AdminStateResponse {
  tenants: AdminTenantState[];
  fault_rules: AdminFaultRuleItem[];
}

// Group memberships, enterprise-app SSO assignments, sponsors (migration 0008)
export interface GroupMembershipItem {
  group_id: string;
  display_name: string;
  description: string | null;
  group_kind: "Security" | "Microsoft365";
  group_types: string[];
  security_enabled: boolean;
  mail_enabled: boolean;
  membership_type: "Assigned" | "Dynamic";
  membership_rule: string | null;
  removable: boolean;
  status: "Active";
}

export interface GroupMembershipListResponse {
  account_id: string;
  items: GroupMembershipItem[];
  observed_at: string;
  request_id: string;
}

export interface AppAssignmentItem {
  assignment_id: string;
  account_id: string;
  resource_id: string;
  resource_display_name: string;
  app_role_id: string;
  app_role_display_name: string;
  created_at: string;
  status: "Active";
}

export interface AppAssignmentListResponse {
  account_id: string;
  items: AppAssignmentItem[];
  note: string;
  observed_at: string;
  request_id: string;
}

export interface SponsorItem {
  account_id: string;
  worker_id: string | null;
  user_principal_name: string;
  display_name: string;
  added_at: string;
}

export interface SponsorListResponse {
  account_id: string;
  items: SponsorItem[];
  max_sponsors: number;
  observed_at: string;
  request_id: string;
}

export interface SponsoredGuestItem extends AccountSummary {
  external_user_state: string | null;
  home_tenant_domain: string | null;
  sponsored_since: string;
}

export interface SponsoredGuestListResponse {
  sponsor_account_id: string;
  sponsor_worker_id: string | null;
  items: SponsoredGuestItem[];
  observed_at: string;
  request_id: string;
}
