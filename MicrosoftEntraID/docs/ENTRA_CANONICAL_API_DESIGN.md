# Microsoft Entra ID Simulator — Final Canonical API Design (`Phase 5`)

> **API Authority (`DEC-01`, SupportFlo §14.2–14.3)**: **SupportFlo Canonical Simulator APIs** are the primary external contract using **`entra`** as the canonical `{app}` path slug (aligned with SupportFlo §14.2 `profiles/entra/` `L808`, replacing prior inconsistent `entra_id` placeholders) and shared operation polling at **`GET /v1/operations/{operation_id}`** (`§14.3 L866` — `/v1/apps/entra/operations/{id}` is NOT used).  
> **Scope & Provisional Markers**: All extensions beyond §14.3's baseline table are explicitly tagged **`PROJECT-CANONICAL [PROVISIONAL — Pending Phase 5/Lead Approval]`**. Microsoft Graph `v1.0` specifications serve strictly as behavioral reference (`Tech Ref`), never wire compatibility. Candidate mutations (`ACT-19`–`22`), `S4` deletions (`ACT-18`, `24`), and `beta` Hybrid SOA (`ACT-23`) remain excluded from P0 runtime routes.

---

## 1. Documented SupportFlo Baseline vs. Missing Schema Extensions (`Part 4 §9–10`)

| Endpoint Path | Provenance | Actions Served | Design Decision |
|---|---|---|---|
| `POST /v1/oauth/token` | `PROJECT-CANONICAL [PROVISIONAL]` | Auth (`DEC-01`) | Isolated OAuth 2.0 `client_credentials` token endpoint (`ENTRA_AUTHENTICATION_SECURITY_DESIGN.md`). |
| `GET /v1/apps/entra/accounts` | `VERIFIED (SF-REQ §14.3 L853)` + `PROJECT-CANONICAL` query params | `ACT-02`, `ACT-03`, `ACT-16` | Reuses baseline `?worker_id=...`; adds optional `account_type`, `alias`, `lifecycle_state` (`active`/`soft_deleted`), `cursor`, `limit` (`<=100`). |
| `GET /v1/apps/entra/accounts/{account_id}` | `VERIFIED (SF-REQ §14.3 L854)` | `ACT-01`, `ACT-06` | Independent state & owner read (`verify.get_state`); reflects `effective_at` propagation lag cleanly. |
| `GET /v1/apps/entra/accounts/{account_id}/entitlements` | `VERIFIED (SF-REQ §14.3 L855)` + `PROJECT-CANONICAL` discriminator | `ACT-07`, `ACT-08`, `ACT-12` | Returns distinct standing, active PIM, and eligible PIM directory-role representations (`DEC-03` scoped). |
| `POST /v1/apps/entra/accounts/{account_id}/entitlements/{entitlement_id}/remove` | `PROJECT-CANONICAL [PROVISIONAL]` (`§11.1 app.remove_entitlement`) | `ACT-09`, `ACT-10`, `ACT-11` | Unified §11.2 mutation path handling standing, active-PIM, and eligible-PIM directory roles; avoids Graph `scheduleInfo` uncertainty (`DEC-06`). |
| `GET /v1/apps/entra/accounts/{account_id}/sessions` | `VERIFIED (SF-REQ §14.3 L856)` | `ACT-06` | Returns `observable: false`, `live_sessions_status: "unknown"`, and global `sign_in_sessions_valid_from` watermark (`DEC-06`). |
| `POST /v1/apps/entra/accounts/{account_id}/disable` | `VERIFIED (SF-REQ §14.3 L857)` | `ACT-04`, `ACT-17` | Idempotent `sign_in_allowed: true -> false` for Members & Guests (non-destructive). |
| `POST /v1/apps/entra/accounts/{account_id}/revoke-sessions` | `VERIFIED (SF-REQ §14.3 L858)` | `ACT-05` | Advances `sign_in_sessions_valid_from` cutoff watermark; flags non-CAE & B2B home limits. |
| `GET /v1/apps/entra/accounts/{account_id}/auth-methods` | `PROJECT-CANONICAL [PROVISIONAL]` | `ACT-13`, `ACT-15` | Dedicated method-aware MFA read (rejects filter queries; hides default MFA flag & OATH hardware per `GAP-06`). |
| `PATCH /v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}` | `PROJECT-CANONICAL [PROVISIONAL]` | `ACT-14` (Path A) | Supports Microsoft's documented `mobile` number update prerequisite prior to `alternateMobile` removal. |
| `POST /v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}/remove` | `PROJECT-CANONICAL [PROVISIONAL]` | `ACT-14` | Dedicated §11.2 typed MFA removal (chosen over bodyless `DELETE` so all canonical mutations carry `execution_id`/`idempotency_key` & `method_type` for `ARC 6.5-R4.7`). |
| `GET /v1/apps/entra/audit-events` | `PROJECT-CANONICAL [PROVISIONAL]` (`§14.1 L793`) | `ACT-25` | Immutable actor/before/after audit log (`audit_read` gate `DEC-03`). |
| `GET /v1/apps/entra/accounts/{account_id}/sign-ins` | `PROJECT-CANONICAL [PROVISIONAL]` | `ACT-25` | Historical telemetry log (`sign_in_telemetry` capability gate `DEC-03`, lowercase guest home UPN quirk). |
| `GET /v1/operations/{operation_id}` | `VERIFIED (SF-REQ §14.3 L866)` | `ACT-04`, `05`, `09–11`, `14`, `17` | Documented shared async operation status route (`ACCEPTED` -> `COMPLETED`/`FAILED`/`UNKNOWN_OUTCOME`). |

*(SupportFlo §14.3 `/resources` and `/resources/{resource_id}/transfer` remain reserved cleanly outside confirmed Entra P0 until `ACT-19`/`20` ownership is ratified under `DEC-04`.)*

---

## 2. Shared Request, Response & Error Envelopes (`Part 4 §14`)

### 2.1 SupportFlo §11.1 & §11.2 Typed Request Contracts (`Phase 5.1 Canonical Mapping`)

SupportFlo §11.1 (`L581–583`) and §11.2 (`L598–610`) distinguish **correlation/idempotency metadata**, **ownership validation (`expected_owner`, `expected_worker_id`)**, and **authorization references (`exit_authority_ref`, `policy_decision_ref`)**—they must never be conflated:
- **`ExecutionEnvelopeRequest` (Base Write Correlation)**: `case_id`, `task_id`, `plan_revision`, `execution_id`, `idempotency_key`, optional `tenant_id` (validated against token tenant -> `403` mismatch), optional `policy_decision_ref`.
- **`DisableAccountRequest` (`iam.disable_account(account_id, expected_owner, exit_authority_ref)`)**: Extends base envelope with explicit **`expected_owner`** (`string`, matching target account owner/UPN/immutable ref), explicit **`exit_authority_ref`** (`string`, Workday/HR exit authority reference), and optional **`expected_worker_id`** (`EMP-10482`). Missing or mismatched ownership returns `409 Conflict` (`CONFLICT` / `OWNERSHIP_MISMATCH`).
- **`RevokeSessionsRequest` (`iam.revoke_sessions(account_id, expected_owner)`)**: Extends base envelope with explicit **`expected_owner`** and optional **`expected_worker_id`**.
```json
{
  "case_id": "OFF-2026-00482",
  "task_id": "task-53-entra-disable",
  "plan_revision": 3,
  "execution_id": "exec-482-53-01",
  "idempotency_key": "OFF-2026-00482:entra:acc-87d349ed:disable:v1",
  "policy_decision_ref": "pol-482-53",
  "expected_owner": "rahul.mehta@contoso.sim",
  "exit_authority_ref": "wd-exit-EMP-10482-v3",
  "expected_worker_id": "EMP-10482"
}
```

### 2.2 Canonical Mutation Response Envelope (`VERIFIED §11.2` + `PROJECT-CANONICAL` Additions)
- **Result Status Enum (`§11.2 L636`)**: `COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `RETRYABLE_ERROR`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `POLICY_BLOCKED`, `UNKNOWN_OUTCOME`.
- **Read / Sub-Outcome Modifiers (`DEC-06`)**: `unknown`, `unsupported`, `partial`, `exception`.
- **Canonical Error Envelope (`PROJECT-CANONICAL [PROVISIONAL]` aligned to §11.2)**:
```json
{
  "execution_id": "exec-482-54-09",
  "operation_id": "entra-op-00042",
  "status": "POLICY_BLOCKED",
  "outcome": "exception",
  "request_id": "req-entra-409",
  "observed_at": "2026-12-11T12:30:12Z",
  "message_code": "DEFAULT_MFA_PHONE_PROTECTED",
  "detail": "Phone authentication method is configured as the default Azure MFA method and cannot be deleted.",
  "error_provenance": "SF-POLICY",
  "exception_record_id": "exc-entra-00011"
}
```
> **Strict Honest Disclosure (`DEC-02`)**: HTTP `409 Conflict` + `POLICY_BLOCKED` + `DEFAULT_MFA_PHONE_PROTECTED` is a **`PROJECT-CANONICAL`** refusal contract designed to represent Microsoft Learn's documented behavioral prohibition (*"You can't delete a phone method if it's set as the default authentication method for Azure MFA"*). Microsoft Graph documentation does not specify this exact HTTP error code string.

---

## 3. Baseline Endpoints (`VERIFIED §14.3` — Core Schema Refined)

1. **`GET /v1/apps/entra/accounts`** (`ACT-02`, `ACT-03`, `ACT-16`):
   - **Query Params**: `worker_id` (baseline §14.3), plus `[PROVISIONAL]` `alias`, `account_type` (`Member`/`Guest`), `lifecycle_state` (`active`/`soft_deleted` defaulting `active` so `ACT-02` & `ACT-03` stay cleanly distinct!), `cursor`, `limit` (`1–100`, default `50`).
   - **Response (`200 OK`)**: `{"items": [AccountSummary...], "next_cursor": null, "total_count": 1, "observed_at": "...", "request_id": "..."}` where `AccountSummary` carries compact identity correlation properties (`account_id`, `tenant_id`, `worker_id`, `user_principal_name`, `display_name`, `mail`, `user_type`, `on_premises_sync_enabled`, `sign_in_allowed`, `lifecycle_state`).
2. **`GET /v1/apps/entra/accounts/{account_id}`** (`ACT-01`, `ACT-06` — `§11.2 L627` aligned):
   - **Response (`200 OK`)**: Full `AccountDetail` expanding `AccountSummary` with `aliases[]`, `external_user_state`, `external_home_authority_managed` (`false` for Guests), `on_premises_immutable_id`, `sign_in_sessions_valid_from`, `deleted_at`, `observed_at`, `request_id`.
3. **`GET /v1/apps/entra/accounts/{account_id}/sessions`** (`ACT-06` — `§14.3 L856` & `DEC-06`):
   - **Response (`200 OK`)**:
     ```json
     {
       "account_id": "87d349ed-44d7-43e1-9a83-5f2406dee5bd",
       "observable": false,
       "live_sessions_status": "unknown",
       "sessions": [],
       "sign_in_sessions_valid_from": "2026-12-11T12:30:05Z",
       "propagation_pending": false,
       "limitations": [
         "Individual Entra live sessions cannot be enumerated in Microsoft Graph v1.0.",
         "Non-CAE access tokens remain valid until natural expiry (60-90 min default).",
         "External B2B guest home-tenant sessions are outside resource-tenant revocation control."
       ],
       "observed_at": "2026-12-11T12:31:00Z",
       "request_id": "req-entra-205"
     }
     ```
4. **`POST /v1/apps/entra/accounts/{account_id}/disable`** (`ACT-04`, `ACT-17`) & **`POST .../revoke-sessions`** (`ACT-05`):
   - Enforce `expected_worker_id` ownership if supplied (`CONFLICT` on mismatch), apply `idempotency_key` deduplication, optionally simulate `DELAY_PROPAGATION` via `effective_at`, and return `200 OK` (`COMPLETED`/`ALREADY_IN_DESIRED_STATE`) or `202 Accepted` (`ACCEPTED` + `operation_id` when async simulation delay configured). **Never** conflates `disable` and `revoke-sessions`.

---

## 4. Completed `PROJECT-CANONICAL [PROVISIONAL]` Extension Specifications (`Part 4 §10–13`)

Every missing Entra capability identified in Phase 4.3 is specified below across all `14` mandatory specification points:

### 4.1 PIM Directory Role Discovery & Unified Canonical Removal (`ACT-07`–`12` | `DEC-03`, `DEC-06`)
- **SupportFlo Action & Operation**: `ACT-07`/`08`/`12` (`app.list_entitlements` / `verify.get_state`) and `ACT-09`/`10`/`11` (`app.remove_entitlement`, named `RemoveEntraRoleEntitlement` — **`PROJECT-CANONICAL [PROVISIONAL]`**).
- **Purpose**: Discover and remove P0 **standing directory roles** (`ACT-09`), **active/activated PIM directory roles** (`ACT-10`), and **eligible PIM directory roles** (`ACT-11`) without building a full P2 / PIM-for-Groups emulator (`DEC-03`).
- **HTTP Method & Path**:
  - Read: `GET /v1/apps/entra/accounts/{account_id}/entitlements` (optional `?assignment_kind=standing|active_pim|eligible_pim&state=active|revoked`).
  - Remove: `POST /v1/apps/entra/accounts/{account_id}/entitlements/{entitlement_id}/remove`
- **Parameters & Request Body**: Path `{account_id}`, `{entitlement_id}` (UUID). Body extends §11.2 envelope with `"expected_assignment_kind": "standing" | "active_pim" | "eligible_pim"` and optional `"justification"` (`string`). **Crucial `DEC-06` distinction**: No undocumented Microsoft Graph `scheduleInfo` object is imported into this canonical payload (`ACT-10` uses clean business fields while retaining `PARTIALLY VERIFIED` on the Graph reference note).
- **Response Schema (`200 OK` Read)**: `items[]` with `entitlement_id`, `account_id`, `role_definition_id`, `role_display_name`, `assignment_kind`, `directory_scope_id`, `member_type` (`Direct`/`Group`), `assignment_type` (`Assigned`/`Activated`/`Eligible`), `start_at`, `end_at`, `status` (`Active`/`Eligible`/`Revoked`). Read requires `pim_directory_roles` capability enabled on tenant for PIM types (`DEC-03`; disabled -> omits or returns `403 PERMISSION_DENIED CAPABILITY_DISABLED`).
- **Response Schema (`POST .../remove`)**: §11.2 envelope (`COMPLETED`, `ACCEPTED`, or `ALREADY_IN_DESIRED_STATE`).
- **Validation, State Changes & Errors**: Refuses direct removal of `member_type == "Group"` grants with `409 Conflict` / `POLICY_BLOCKED` (`GROUP_INHERITED_ENTITLEMENT`); rejects missing grant (`404 NOT_FOUND`); marks target assignment `Revoked`, sets `revoked_at`, writes `audit_event`.
- **Idempotency & Verification**: Composite `(tenant_id, idempotency_key)` deduplication; re-read `GET /v1/apps/entra/accounts/{account_id}/entitlements` confirms `[]` active & eligible roles (`ACT-12`).
- **Original MSFT Reference**: `unifiedroleassignment-delete`, `rbacapplication-post-roleassignmentschedulerequests` (`PARTIALLY VERIFIED` `adminRemove` `scheduleInfo`), `rbacapplication-post-roleeligibilityschedulerequests`.

### 4.2 Method-Specific MFA Discovery, Mobile Update & Removal (`ACT-13`–`15` | `DEC-02`, `DEC-06`)
- **SupportFlo Action & Operation**: `ACT-13`/`15` (`ListAuthMethods`), `ACT-14` Path A (`UpdatePhoneAuthMethod`), `ACT-14` Removal (`RemoveAuthMethod`) — **`PROJECT-CANONICAL [PROVISIONAL]`** (strictly separated from `/entitlements`).
- **Purpose**: Enumerate and remove supported MFA factors respecting method-specific types, `mobile`/`alternateMobile` dependencies, and honest default-phone refusal (`DEC-02`).
- **HTTP Method & Path**:
  - `GET /v1/apps/entra/accounts/{account_id}/auth-methods` (no filter query parameters allowed!)
  - `PATCH /v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}` (`phone` `mobile` number update only)
  - `POST /v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}/remove`
- **Parameters & Request Body**:
  - `GET` rejects ANY query parameter (`$filter`/`$select`/`type`) with `400 Bad Request` (`INVALID_QUERY_PARAMETER` — faithful to `authentication-list-methods`).
  - `PATCH` body: §11.2 envelope + `{"method_type": "phone", "phone_type": "mobile", "phone_number": "+1 2065550199"}`.
  - `POST .../remove` body: §11.2 envelope + `"method_type": "phone" | "microsoftAuthenticator" | "fido2" | "softwareOath" | "email" | "windowsHelloForBusiness" | "temporaryAccessPass" | "platformCredential"`. Passing `"password"`, `"external"`, or `"qrCodePin"` returns **`400 Bad Request`** (`outcome: "unsupported"`, `message_code: "UNSUPPORTED_AUTH_METHOD_TYPE"`, `DEC-06`).
- **Response Schema (`GET`)**: `items[]` with `method_id`, `method_type`, `phone_type` (optional), `phone_number` (masked if non-privileged caller scope), `display_name`, `model`, `created_at`, `observed_at`. **Never returns `is_default_azure_mfa`** (`GAP-06`).
- **State Changes & Expected Errors**:
  - If removing `phone` (`3179e48a-750b-4051-897c-87b9720928f7`, `mobile`) while `alternateMobile` (`b6332ec1-7057-4abe-9331-3d72feddfe41`) is registered: returns **`409 Conflict` / `POLICY_BLOCKED`** (`outcome: "exception"`, `message_code: "ALTERNATE_MOBILE_DEPENDENCY"`).
  - If removing any `phone` whose hidden DB flag `is_default_azure_mfa == true`: returns **`409 Conflict` / `POLICY_BLOCKED`** (`outcome: "exception"`, `message_code: "DEFAULT_MFA_PHONE_PROTECTED"`), inserts `exception_records` row, leaves method intact, and permits caller verification (`ACT-15`) to report **`partial`** completion (`DEC-02`).
- **Idempotency & Verification**: Idempotency key prevents duplicate errors on replay; independent read `GET .../auth-methods` confirms remaining methods.
- **Original MSFT Reference**: `authentication-list-methods`, `phoneauthenticationmethod-delete` + 7 method-specific DELETE references.

### 4.3 Soft-Deleted Account Reconciliation Read (`ACT-03` | `24h/7d/30d`)
- **Operation**: `DiscoverAccounts` with `?lifecycle_state=soft_deleted` (`GET /v1/apps/entra/accounts?lifecycle_state=soft_deleted`) — **`PROJECT-CANONICAL [PROVISIONAL]`** (reuses existing `/accounts` endpoint!).
- **Behavior**: Read-only view of synthetic soft-deleted accounts within `30` days (`deleted_at` present, `worker_id` filterable); strictly separate from disabled `S4` deletion/restore operations. Capability-gated on `deleted_account_read` (`DEC-03`).

### 4.4 Audit Events & Sign-In Telemetry (`ACT-25` | `DEC-03`)
- **Operations (`PROJECT-CANONICAL [PROVISIONAL]`)**:
  - `GET /v1/apps/entra/audit-events?account_id=...&since=...&until=...&cursor=...&limit=50` -> requires `audit_read` capability + `entra.audit.read` scope (`403 PERMISSION_DENIED` if capability false). Exposes `audit_event_id`, `activity_name`, `execution_id`, `request_id`, `result`, `policy_decision_ref`, `error_provenance`, `before_state`, `after_state`, `scenario_timestamp`.
  - `GET /v1/apps/entra/accounts/{account_id}/sign-ins?since=...&until=...&cursor=...&limit=50` -> requires `sign_in_telemetry` capability + `entra.signins.read` scope (`403 PERMISSION_DENIED` with `message_code: "CAPABILITY_DISABLED"` when disabled under `DEC-03` fixture!). Guest logs display lowercase home email in `principal_name_logged` (`signin-list` reference).

### 4.5 Admin & QA Plane Endpoints (`/_admin/*` & `/_qa/*` — Isolated Plane)
- `POST /_admin/scenarios/seed` (deterministic Rahul Mehta `EMP-10482`, decoy `EMP-10483`, guests, PIM, MFA default phone), `POST /_admin/scenarios/reset`, `PUT /_admin/clock` (`logical_now` advancement for `+24h`/`+7d`/`+30d`), `PUT /_admin/faults` (`§14.5` fault rules), `GET /_qa/accounts/{account_id}/truth` (oracle inspection including hidden `is_default_azure_mfa`), `GET /health` & `GET /ready` (public health probes).
