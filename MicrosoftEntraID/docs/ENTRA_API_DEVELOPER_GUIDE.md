# Microsoft Entra ID Simulator — API Developer & Integration Guide

**Target Base URL:** `http://127.0.0.1:8030`  
**Canonical Specification:** [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) (`OpenAPI 3.1.0`)  
**Companion Architecture Guide:** [ENTRA_END_TO_END_PROJECT_GUIDE.md](./ENTRA_END_TO_END_PROJECT_GUIDE.md)

---

## 1. Quick Orientation & Route Planes

This simulator provides **SupportFlo canonical REST APIs** (`DEC-01`) backed by isolated synthetic SQLite WAL state (`21` tables). It reproduces Microsoft Entra ID P0 offboarding business behaviors and platform constraints without exposing Microsoft Graph `/v1.0` wire endpoints (`ALLOW_REAL_MICROSOFT_ENDPOINTS=false`).

### Strict Plane Separation (Do Not Mix Callers)
> [!IMPORTANT]
> Only the **Canonical Runtime APIs** (`13` endpoints) and **Isolated OAuth** (`1` endpoint) are intended for SupportFlo / AutomationEdge runtime connectors. **Admin**, **QA Oracle**, and **UI BFF** routes are strictly separated internal control, test-oracle, and browser surfaces.

| Plane | Route Prefix(es) | Count | Auth Mechanism | Audience |
|---|---|---:|---|---|
| **Isolated OAuth** | `/v1/oauth/token` | `1` | Synthetic `client_id` + `client_secret` (Form or Basic) | Runtime API callers & Postman |
| **Canonical Runtime API** | `/v1/apps/entra/...`, `/v1/operations/{operation_id}` | `13` | `Authorization: Bearer <simtok_...>` (+ BFF cookie for UI) | SupportFlo / AutomationEdge runtime integration |
| **Admin Control Plane** | `/_admin/*` *(internal/demo only)* | `7` | `X-Admin-Api-Key` (or Admin UI cookie + CSRF) | Demo setup, logical clock, faults, capability toggles |
| **QA Oracle Plane** | `/_qa/accounts/{account_id}/truth` *(test-only)* | `1` | `X-QA-Oracle-Key` only | Automated QA verification (exposes hidden `is_default_azure_mfa`) |
| **UI BFF Auth & Reads** | `/_ui-auth/*`, `/_admin-ui-auth/*`, `/_ui/*` *(browser BFF)* | `12` | `HttpOnly` cookies (`entra_ui_session` / `entra_admin_session`) + `X-CSRF-Token` | React SPA (`/ui`, `/ui/admin`) only |
| **Health, Docs & SPA** | `/health`, `/ready`, `/openapi.json`, `/docs`, `/redoc`, `/`, `/ui*` | `10` | Public | Container probes, developers & browser SPA |

**Route Count Clarification (`21` vs `24` vs `44`):**  
- [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) specifies the **`21`** baseline endpoints (`1` OAuth + `13` Runtime + `2` Health + `4` Admin + `1` QA).  
- Live FastAPI `/openapi.json` returns **`24`** operations because `GET /_admin/state`, `PUT /_admin/capabilities`, and `POST /_admin/scenarios/reconcile-drift` in `backend/app/api/admin/router.py` also have `include_in_schema=True`.  
- All `12` UI BFF routes, `4` SPA routes, and `4` FastAPI docs routes use `include_in_schema=False`, totaling **`44`** registered FastAPI routes/mounts verified against the live server ([ENTRA_COMPLETE_ENDPOINT_VERIFICATION_MATRIX.md](./ENTRA_COMPLETE_ENDPOINT_VERIFICATION_MATRIX.md)).

---

## 2. Environment Setup & Starting the Simulator

### 2.1 Docker Compose Deployment (Recommended)
```powershell
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID
copy .env.example .env   # Optional; customize non-prod keys if needed
docker compose up -d --build --wait
```

Verify liveness and SQLite WAL readiness (`foreign_keys=ON` and Alembic `HEAD`):
```powershell
curl http://127.0.0.1:8030/health
# {"status":"ok"}

curl http://127.0.0.1:8030/ready
# {"status":"ready","foreign_keys_on":true,"alembic_revision":"0007_audit_telemetry"}
```

### 2.2 Local Native Python Runtime
```powershell
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8030 --workers 1
```
> Always run Uvicorn with `--workers 1` when using SQLite WAL mode (`BEGIN IMMEDIATE` transaction serialization).

### 2.3 Key Configuration Variables ([.env.example](../.env.example))
| Variable | Default / Example | Purpose |
|---|---|---|
| `APP_ENV` | `development` | Startup refuses `APP_ENV=production` |
| `ALLOW_REAL_MICROSOFT_ENDPOINTS` | `false` | Startup refuses `true`; disables real Microsoft egress |
| `ENTRA_API_PORT` | `8030` | Non-conflicting host port (`127.0.0.1:8030`) |
| `DATABASE_URL` | `sqlite:///./data/entra_simulator.db` | Docker overrides via `DOCKER_DATABASE_URL=sqlite:////data/db/entra_simulator.db` |
| `SQLITE_BUSY_TIMEOUT_MS` | `5000` | SQLite WAL lock wait timeout |
| `SIM_TOKEN_TTL_SECONDS` | `3600` | Default opaque Bearer token lifetime (seconds) |
| `SIM_DEFAULT_CAPABILITIES` | `pim_directory_roles,sign_in_telemetry,audit_read,deleted_account_read` | Synthetic tenant capability profile (`DEC-03`) |
| `ENTRA_ADMIN_API_KEY` | Placeholder dev key | Authenticates `/_admin/*` (must differ from QA key) |
| `ENTRA_QA_ORACLE_KEY` | Placeholder dev key | Authenticates `/_qa/*` only |
| `SIM_COOKIE_SECURE` | `false` | Set `true` behind HTTPS reverse proxy |

---

## 3. Runtime Authentication, Scopes & Tenant Isolation

### 3.1 OAuth 2.0 Client Credentials (`POST /v1/oauth/token`)
- **Operation ID:** `issueOAuthToken`
- **Auth Input:** `application/x-www-form-urlencoded` body (`grant_type=client_credentials`, `client_id`, `client_secret`, optional space-separated `scope`) OR `Authorization: Basic base64(client_id:client_secret)` header paired with `grant_type=client_credentials` in form data.
- **Token Properties:** Generates a random `simtok_...` opaque Bearer token, persists **only its SHA-256 hex digest** in `oauth_access_tokens` (`expires_at = now + SIM_TOKEN_TTL_SECONDS`), verifies `client_secret` via Argon2id, and pins `tenant_id` from the client's record.

**Seeded Synthetic Tenants & Clients (`fixture_service.py` — non-production fixtures):**
| Tenant Slug | Tenant ID (`UUID`) | Client ID | Local Dev Client Secret |
|---|---|---|---|
| `demo-enterprise` (Contoso) | `11111111-1111-1111-1111-111111111111` | `sf-contoso-client` | `simsec-contoso-dev-001` |
| `fabrikam-isolated` (Fabrikam) | `22222222-2222-2222-2222-222222222222` | `sf-fabrikam-client` | `simsec-fabrikam-dev-002` |

**Request Example (`application/x-www-form-urlencoded`):**
```text
POST /v1/oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=sf-contoso-client&client_secret=simsec-contoso-dev-001
```

**Success Response (`200 OK`):**
```json
{
  "token_type": "Bearer",
  "expires_in": 3600,
  "access_token": "simtok_<REDACTED_OPAQUE_TOKEN>"
}
```
*(Illustrative placeholder `<REDACTED_OPAQUE_TOKEN>`; actual responses contain a high-entropy `simtok_...` string.)*

**OAuth Error Responses (RFC 6749 shape, never wraps an `operation_id`):**
- `400 unsupported_grant_type`: `grant_type` missing or != `client_credentials`
- `400 invalid_scope`: requested scope not in client's `allowed_scopes`
- `401 invalid_client`: unknown/inactive client, inactive tenant, or wrong secret

### 3.2 Granted Runtime Scopes (`ALL_RUNTIME_SCOPES`)
| Scope | Endpoints Authorized |
|---|---|
| `entra.accounts.read` | `GET /v1/apps/entra/accounts`, `GET /v1/apps/entra/accounts/{id}`, `GET .../sessions`, `GET /_ui/overview`, `GET /_ui/exceptions` |
| `entra.accounts.disable` | `POST /v1/apps/entra/accounts/{id}/disable` |
| `entra.sessions.revoke` | `POST /v1/apps/entra/accounts/{id}/revoke-sessions` |
| `entra.entitlements.read` | `GET /v1/apps/entra/accounts/{id}/entitlements`, `GET /_ui/roles` |
| `entra.pim_roles.revoke` | `POST /v1/apps/entra/accounts/{id}/entitlements/{eid}/remove` |
| `entra.auth_methods.read` | `GET /v1/apps/entra/accounts/{id}/auth-methods`, `GET /_ui/auth-methods` |
| `entra.auth_methods.delete` | `PATCH /v1/apps/entra/accounts/{id}/auth-methods/{mid}`, `POST .../auth-methods/{mid}/remove` |
| `entra.audit.read` | `GET /v1/apps/entra/audit-events` |
| `entra.signins.read` | `GET /v1/apps/entra/accounts/{id}/sign-ins`, `GET /_ui/sign-ins` |
| `entra.operations.read` | `GET /v1/operations/{operation_id}`, `GET /_ui/operations` |

### 3.3 Token Validation, Expiration & Cross-Tenant Isolation
- **Missing/Invalid/Expired/Revoked Token (`401 PERMISSION_DENIED`):** Returns `MISSING_BEARER_TOKEN`, `EMPTY_BEARER_TOKEN`, `UNAUTHORIZED_TOKEN`, `EXPIRED_TOKEN`, or `UNAUTHORIZED_CLIENT` with `WWW-Authenticate: Bearer`.
- **Missing Scope (`403 PERMISSION_DENIED`):** Returns `INSUFFICIENT_SCOPE`.
- **Tenant Isolation:** Every database lookup scopes strictly by `ctx.tenant_id`. Querying another tenant's account returns `404 ACCOUNT_NOT_FOUND`; passing an optional `tenant_id` in a request body that differs from the token's tenant returns `403 CROSS_TENANT_FORBIDDEN`.
- **Browser Cookie Mode Note:** Programmatic callers pass `Authorization: Bearer <token>` and **do not** send CSRF headers. Cookie-authenticated UI callers must include `X-CSRF-Token`.

---

## 4. Shared Request & Response Contracts (SupportFlo §11.2)

All canonical mutating endpoints share `ExecutionEnvelopeRequest` (`ConfigDict(extra="forbid")`, rejecting unknown fields like Graph `scheduleInfo` with `400 INVALID_REQUEST_PAYLOAD`):
- `tenant_id` (`string | null`, optional): validated against token tenant (`403` on mismatch)
- `case_id` (`string`, required): offboarding ticket/case identifier
- `task_id` (`string`, required): workflow step identifier
- `plan_revision` (`integer`, optional, default `1`)
- `execution_id` (`string`, required): workflow execution correlation ID
- `idempotency_key` (`string`, required, max `160` chars): unique per logical action + payload
- `policy_decision_ref` (`string | null`, optional): recorded in `audit_events`

Every canonical mutation and canonical error returns `OperationResponseEnvelope`:
- `status`: `COMPLETED` | `ACCEPTED` | `ALREADY_IN_DESIRED_STATE` | `RETRYABLE_ERROR` | `PERMISSION_DENIED` | `NOT_FOUND` | `CONFLICT` | `POLICY_BLOCKED` | `UNKNOWN_OUTCOME`
- `outcome`: `none` | `unknown` | `unsupported` | `partial` | `exception`
- `error_provenance`: `null` on success, otherwise `SF-CANONICAL` | `SF-POLICY` | `SIM-FAULT` | `MSFT-REF-BEHAVIOR`
- `exception_record_id`: populated when a durable `DEC-02` `ExceptionRecord` is created
- `limitations`: list of documented Microsoft/canonical caveats (`Hybrid`, `B2B Guest`, `Non-CAE token TTL`, `DEC-02`, `DEC-06`)

---

## 5. Supported Canonical Runtime APIs (`13` Endpoints Covering `18` P0 Operations)

> Optional correlation header on all runtime endpoints: `X-Request-Id` (auto-generated as `req-<hex>` and echoed back if omitted). Required auth header: `Authorization: Bearer <simtok_...>`.

---

### 5.1 `GET /v1/apps/entra/accounts` (`listAccounts` — `ACT-01`, `02`, `03`, `16`)
- **Purpose:** Search and correlate active cloud/hybrid Members, B2B Guests, or inspect 30-day soft-deleted users read-only.
- **Required Scope:** `entra.accounts.read` *(plus capability `deleted_account_read=true` when `lifecycle_state=soft_deleted`)*.
- **Query Parameters:** `worker_id`, `alias` (matches UPN, `mail`, or `user_aliases`), `account_type` (`Member` | `Guest`), `lifecycle_state` (`active` default | `soft_deleted`), `cursor` (base64 offset), `limit` (`1..100`, default `50`).

**Verified Response Example (`GET /v1/apps/entra/accounts?worker_id=EMP-10482`, `200 OK`):**
```json
{
  "items": [
    {
      "account_id": "87d349ed-0001-4000-8000-000000010482",
      "tenant_id": "11111111-1111-1111-1111-111111111111",
      "worker_id": "EMP-10482",
      "user_principal_name": "rahul.mehta@contoso.sim",
      "display_name": "Rahul Mehta",
      "mail": "rahul.mehta@contoso.sim",
      "user_type": "Member",
      "on_premises_sync_enabled": true,
      "sign_in_allowed": true,
      "lifecycle_state": "active"
    },
    {
      "account_id": "87d349ed-0003-4000-8000-000000020482",
      "tenant_id": "11111111-1111-1111-1111-111111111111",
      "worker_id": "EMP-10482",
      "user_principal_name": "rahul.mehta_partner.com#EXT#@contoso.sim",
      "display_name": "Rahul Mehta (External Partner)",
      "mail": "rahul.mehta@partner.com",
      "user_type": "Guest",
      "on_premises_sync_enabled": false,
      "sign_in_allowed": true,
      "lifecycle_state": "active"
    }
  ],
  "next_cursor": null,
  "total_count": 2,
  "observed_at": "2026-12-14T09:00:00Z",
  "request_id": "req-0e99a6b74eae"
}
```
- **Errors:** `400 INVALID_CURSOR`, `403 CAPABILITY_DISABLED` (`deleted_account_read=false`), `401`/`403` auth/scope errors.
- **Business Rules:** Soft-deleted inspection enforces a `30`-day retention window relative to the tenant's logical scenario clock.

---

### 5.2 `GET /v1/apps/entra/accounts/{account_id}` (`getAccountDetail` — `ACT-01`, `06`)
- **Purpose:** Authoritative read-back of a single account by UUID or URL-encoded UPN (`rahul.mehta_partner.com%23EXT%23%40contoso.sim`).
- **Required Scope:** `entra.accounts.read`.
- **Path Parameter:** `account_id` (`string`, UUID or URL-encoded UPN).

**Verified Response Example (`200 OK`):**
```json
{
  "account_id": "87d349ed-0001-4000-8000-000000010482",
  "tenant_id": "11111111-1111-1111-1111-111111111111",
  "worker_id": "EMP-10482",
  "user_principal_name": "rahul.mehta@contoso.sim",
  "display_name": "Rahul Mehta",
  "mail": "rahul.mehta@contoso.sim",
  "user_type": "Member",
  "on_premises_sync_enabled": true,
  "sign_in_allowed": true,
  "lifecycle_state": "active",
  "aliases": [
    { "alias_type": "altMail", "alias_value": "r.mehta@contoso.sim" },
    { "alias_type": "samAccountName", "alias_value": "rmehta" }
  ],
  "external_user_state": null,
  "external_home_authority_managed": false,
  "on_premises_immutable_id": "imm-emp-10482-ad-guid==",
  "sign_in_sessions_valid_from": "2026-12-09T09:00:00Z",
  "deleted_at": null,
  "observed_at": "2026-12-14T09:00:00Z",
  "request_id": "req-499ed3e8fa51"
}
```
- **Errors:** `404 ACCOUNT_NOT_FOUND` (missing ID, cross-tenant ID, or soft-deleted when `deleted_account_read=false`).
- **Business Rules:** Reflects delayed propagation windows cleanly (`sign_in_allowed` and `sign_in_sessions_valid_from` only flip once `scenario_now >= effective_at`).

---

### 5.3 `POST /v1/apps/entra/accounts/{account_id}/disable` (`disableAccount` — `ACT-04`, `17`)
- **Purpose:** Block cloud sign-in (`sign_in_allowed = false`) for an active Member or perform non-destructive resource-tenant containment for a B2B Guest (`lifecycle_state` stays `active`).
- **Required Scope:** `entra.accounts.disable`.
- **Request Body (`DisableAccountRequest`):** Inherits `ExecutionEnvelopeRequest` + required `expected_owner` (`string`: matches UPN, `mail`, or alias), required `exit_authority_ref` (`string`), optional `expected_worker_id` (`string | null`).

**Verified Request Example:**
```json
{
  "case_id": "OFF-2026-10482",
  "task_id": "task-disable",
  "execution_id": "exec-01",
  "idempotency_key": "doc-dis-7a2b1c",
  "expected_owner": "rahul.mehta@contoso.sim",
  "expected_worker_id": "EMP-10482",
  "exit_authority_ref": "HR-EXIT-10482"
}
```

**Verified Response Example (`200 OK`):**
```json
{
  "execution_id": "exec-01",
  "operation_id": "op-ccccb09ed44949b3",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-a83dc70150ca",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "ACCOUNT_DISABLED",
  "detail": "Account 'rahul.mehta@contoso.sim' sign_in_allowed set to False.",
  "error_provenance": null,
  "exception_record_id": null,
  "limitations": [
    "Hybrid identity (on_premises_sync_enabled=True): cloud signIn blocked; Active Directory synchronization may re-enable unless on-premises AD account is also disabled."
  ]
}
```
- **Statuses & Errors:** `200 COMPLETED` (`ACCOUNT_DISABLED`) or `200 ALREADY_IN_DESIRED_STATE` (`ACCOUNT_ALREADY_DISABLED`); `202 ACCEPTED` (`ACCOUNT_DISABLE_ACCEPTED`) under `DELAY_PROPAGATION`; `404 ACCOUNT_NOT_FOUND`; `409 EXPECTED_OWNER_MISMATCH` / `EXPECTED_WORKER_ID_MISMATCH` (`SF-POLICY`, protects Decoy `EMP-10483`); `409 IDEMPOTENCY_KEY_CONFLICT`.

---

### 5.4 `POST /v1/apps/entra/accounts/{account_id}/revoke-sessions` (`revokeAccountSessions` — `ACT-05`)
- **Purpose:** Invalidate refresh tokens by resetting `sign_in_sessions_valid_from` to the current scenario timestamp and recording `SessionRevocationWatermark`.
- **Required Scope:** `entra.sessions.revoke`.
- **Request Body (`RevokeSessionsRequest`):** `ExecutionEnvelopeRequest` + required `expected_owner`, optional `expected_worker_id`.

**Verified Request Example:**
```json
{
  "case_id": "OFF-2026-10482",
  "task_id": "task-revoke",
  "execution_id": "exec-02",
  "idempotency_key": "doc-rev-9c11d4",
  "expected_owner": "rahul.mehta@contoso.sim",
  "expected_worker_id": "EMP-10482"
}
```

**Verified Response Example (`200 OK`):**
```json
{
  "execution_id": "exec-02",
  "operation_id": "op-295554784a22430d",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-3a6f98a76868",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "SESSIONS_REVOKED",
  "detail": "Supported resource-tenant refresh/session watermark reset to current logical timestamp.",
  "error_provenance": null,
  "exception_record_id": null,
  "limitations": [
    "Microsoft Graph v1.0 revokeSignInSessions resets signInSessionsValidFromDateTime only; revocation propagation delay may take several minutes (distinct from access-token lifetime).",
    "Non-CAE access tokens carry a variable 60-90 minute lifetime (averaging ~75 minutes, not a guaranteed limit) and remain valid until expiry.",
    "Continuous Access Evaluation (CAE) long-lived tokens are handled separately and rely on real-time CAE event enforcement.",
    "Individual live session enumeration is unavailable via Graph v1.0 (reported as unknown)."
  ]
}
```
- **Statuses & Errors:** `200 COMPLETED` (`SESSIONS_REVOKED`); `202 ACCEPTED` (`SESSIONS_REVOCATION_ACCEPTED`); `404 ACCOUNT_NOT_FOUND`; `409 EXPECTED_OWNER_MISMATCH` / `EXPECTED_WORKER_ID_MISMATCH`.

---

### 5.5 `GET /v1/apps/entra/accounts/{account_id}/sessions` (`inspectAccountSessions` — `ACT-06`, `DEC-06`)
- **Purpose:** Verify session cutoff watermark state without fabricating live session IDs.
- **Required Scope:** `entra.accounts.read`.

**Verified Response Example (`200 OK`):**
```json
{
  "account_id": "87d349ed-0001-4000-8000-000000010482",
  "observable": false,
  "live_sessions_status": "unknown",
  "sessions": [],
  "sign_in_sessions_valid_from": "2026-12-14T09:00:00Z",
  "propagation_pending": false,
  "limitations": [
    "Individual live Entra session enumeration is unsupported in Microsoft Graph v1.0 (observable=false, status=unknown).",
    "Revocation watermark signInSessionsValidFromDateTime may take several minutes to propagate (separate from token TTL).",
    "Non-CAE access tokens have a variable 60-90 minute lifetime (averaging ~75 minutes); CAE long-lived tokens are modeled separately."
  ],
  "observed_at": "2026-12-14T09:00:00Z",
  "request_id": "req-add329f0bebc"
}
```
- **Constraints:** `observable` is strictly `false`, `live_sessions_status` is strictly `"unknown"`, and `sessions` is strictly `[]`.

---

### 5.6 `GET /v1/apps/entra/accounts/{account_id}/entitlements` (`listAccountEntitlements` — `ACT-07`, `08`, `12`)
- **Purpose:** Discover active standing directory role assignments (`Direct`/`Group`), active PIM assignments, and eligible PIM schedules.
- **Required Scope:** `entra.entitlements.read` *(plus `pim_directory_roles=true` capability for PIM discovery)*.
- **Query Parameter:** `assignment_kind` optional enum: `standing_directory_role` | `active_pim_directory_role` | `eligible_pim_directory_role`.

**Verified Response Example (`200 OK` — abbreviated middle entries):**
```json
{
  "items": [
    {
      "entitlement_id": "10000001-0001-4000-8000-000000000001",
      "account_id": "87d349ed-0001-4000-8000-000000010482",
      "role_definition_id": "fe930be7-5e62-47db-91af-98c3a49a38b1",
      "role_display_name": "User Administrator",
      "assignment_kind": "standing_directory_role",
      "assignment_type": "Assigned",
      "directory_scope_id": "/",
      "member_type": "Direct",
      "start_at": null,
      "end_at": null,
      "status": "Active"
    },
    {
      "entitlement_id": "10000001-0002-4000-8000-000000000002",
      "account_id": "87d349ed-0001-4000-8000-000000010482",
      "role_definition_id": "e8611ab8-c189-46e8-94e1-60213ab1f814",
      "role_display_name": "Privileged Role Administrator",
      "assignment_kind": "standing_directory_role",
      "assignment_type": "Assigned",
      "directory_scope_id": "/",
      "member_type": "Group",
      "start_at": null,
      "end_at": null,
      "status": "Active"
    },
    {
      "entitlement_id": "20000001-0001-4000-8000-000000000001",
      "account_id": "87d349ed-0001-4000-8000-000000010482",
      "role_definition_id": "194ae4cb-b126-40b2-bd5b-6091b380977d",
      "role_display_name": "Security Administrator",
      "assignment_kind": "active_pim_directory_role",
      "assignment_type": "Activated",
      "directory_scope_id": "/",
      "member_type": "Direct",
      "start_at": "2026-12-14T07:00:00Z",
      "end_at": "2026-12-14T13:00:00Z",
      "status": "Active"
    },
    {
      "entitlement_id": "30000001-0001-4000-8000-000000000001",
      "account_id": "87d349ed-0001-4000-8000-000000010482",
      "role_definition_id": "62e90394-69f5-4237-9190-012177145e10",
      "role_display_name": "Global Administrator",
      "assignment_kind": "eligible_pim_directory_role",
      "assignment_type": "Eligible",
      "directory_scope_id": "/",
      "member_type": "Direct",
      "start_at": "2026-11-14T09:00:00Z",
      "end_at": "2027-06-12T09:00:00Z",
      "status": "Eligible"
    }
  ],
  "observed_at": "2026-12-14T09:00:00Z",
  "request_id": "req-a8371c14b6b9"
}
```
- **Capability Rule (`DEC-03`):** If `pim_directory_roles=false`, unfiltered calls return standing roles only; explicit `assignment_kind=active_pim_directory_role` or `eligible_pim_directory_role` returns `403 CAPABILITY_DISABLED`.

---

### 5.7 `POST /v1/apps/entra/accounts/{account_id}/entitlements/{entitlement_id}/remove` (`removeAccountEntitlement` — `ACT-09`, `10`, `11`)
- **Purpose:** Revoke a Direct standing role, an Active PIM schedule, or an Eligible PIM schedule.
- **Required Scope:** `entra.pim_roles.revoke`.
- **Request Body (`EntitlementRemoveRequest`):** `ExecutionEnvelopeRequest` + optional `expected_assignment_kind`, optional `justification`.

**Verified Request Example:**
```json
{
  "case_id": "OFF-2026-10482",
  "task_id": "task-role",
  "execution_id": "exec-03",
  "idempotency_key": "doc-rol-42b0f1",
  "expected_assignment_kind": "standing_directory_role",
  "justification": "EMP-10482 offboarding"
}
```

**Verified Response Example (`200 OK`):**
```json
{
  "execution_id": "exec-03",
  "operation_id": "op-c566c1c816f84fa1",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-6c08fdf79724",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "ENTITLEMENT_REVOKED",
  "detail": "Revoked standing_directory_role entitlement '10000001-0001-4000-8000-000000000001'.",
  "error_provenance": null,
  "exception_record_id": null,
  "limitations": []
}
```
- **Statuses & Errors:**
  - `200 ALREADY_IN_DESIRED_STATE` (`ENTITLEMENT_ALREADY_REVOKED`)
  - `202 ACCEPTED` (`ENTITLEMENT_REMOVAL_ACCEPTED`) on delayed propagation
  - `400 INVALID_REQUEST_PAYLOAD` if Graph-only `scheduleInfo` is sent (`extra="forbid"`)
  - `403 CAPABILITY_DISABLED` (`pim_directory_roles=false` on PIM kinds)
  - `404 ENTITLEMENT_NOT_FOUND` / `ACCOUNT_NOT_FOUND`
  - `409 ASSIGNMENT_KIND_MISMATCH` (`CONFLICT`)
  - `409 GROUP_INHERITED_ROLE_IMMUTABLE` (`POLICY_BLOCKED`, `MSFT-REF-BEHAVIOR`) when `member_type == "Group"`

---

### 5.8 `GET /v1/apps/entra/accounts/{account_id}/auth-methods` (`listAccountAuthMethods` — `ACT-13`, `15`)
- **Purpose:** List registered authentication methods while preserving Microsoft Graph's limitation of **not exposing** `is_default_azure_mfa`.
- **Required Scope:** `entra.auth_methods.read`.
- **Query Params:** **None permitted** (`?$filter` / `?$select` returns `400 UNSUPPORTED_QUERY_PARAMETER` with `outcome="unsupported"`).

**Verified Response Example (`200 OK`, truncated method list showing phone, FIDO2, MS Auth & password):**
```json
{
  "items": [
    {
      "method_id": "3179e48a-750b-4051-897c-87b9720928f7",
      "method_type": "phone",
      "phone_type": "mobile",
      "phone_number": "+91 9820010482",
      "display_name": null,
      "model": null,
      "created_at": "2026-08-16T09:00:00Z"
    },
    {
      "method_id": "b6332ec1-7057-4abe-9331-3d72feddfe41",
      "method_type": "phone",
      "phone_type": "alternateMobile",
      "phone_number": "+91 9820099999",
      "display_name": null,
      "model": null,
      "created_at": "2026-08-16T09:00:00Z"
    },
    {
      "method_id": "fido2-key-0001-4000-8000-000000000001",
      "method_type": "fido2",
      "phone_type": null,
      "phone_number": null,
      "display_name": "YubiKey 5C NFC",
      "model": "Yubico YubiKey 5",
      "created_at": "2026-08-16T09:00:00Z"
    },
    {
      "method_id": "pwd-method-0001-4000-8000-000000000001",
      "method_type": "password",
      "phone_type": null,
      "phone_number": null,
      "display_name": null,
      "model": null,
      "created_at": "2026-08-16T09:00:00Z"
    }
  ],
  "observed_at": "2026-12-14T09:00:00Z",
  "request_id": "req-cc8ea377a47c"
}
```
*(Supported seeded `method_type` values in `AuthMethodItem`: `password`, `phone`, `microsoftAuthenticator`, `fido2`, `softwareOath`, `email`, `windowsHelloForBusiness`, `temporaryAccessPass`, `platformCredential`.)*

---

### 5.9 `PATCH /v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}` (`updateMobileAuthMethod` — `ACT-14` Path A)
- **Purpose:** Update the registered `mobile` phone number cleanly before removing `alternateMobile` per Microsoft's documented sequence.
- **Required Scope:** `entra.auth_methods.delete`.
- **Request Body (`AuthMethodPhonePatchRequest`):** `ExecutionEnvelopeRequest` + `method_type: "phone"`, `phone_type: "mobile"`, `phone_number`.

**Verified Request & Response (`200 OK`):**
```json
{
  "case_id": "OFF-2026-10482",
  "task_id": "task-mfa-patch",
  "execution_id": "exec-04",
  "idempotency_key": "doc-pm-519a0e",
  "method_type": "phone",
  "phone_type": "mobile",
  "phone_number": "+1-555-0199"
}
```
```json
{
  "execution_id": "exec-04",
  "operation_id": "op-3c201b00d80d4781",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-fb1a35595dcf",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "MOBILE_PHONE_UPDATED",
  "detail": "Updated mobile phone method '3179e48a-750b-4051-897c-87b9720928f7'.",
  "error_provenance": null,
  "exception_record_id": null,
  "limitations": []
}
```
- **Errors:** `404 AUTH_METHOD_NOT_FOUND`, `409 INVALID_PHONE_PATCH_TARGET` (when targeting `alternateMobile` or non-phone methods).

---

### 5.10 `POST /v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}/remove` (`removeAccountAuthMethod` — `ACT-14`, `DEC-02`)
- **Purpose:** Delete a registered MFA factor using method-specific validation.
- **Required Scope:** `entra.auth_methods.delete`.
- **Request Body (`AuthMethodRemoveRequest`):** `ExecutionEnvelopeRequest` + `method_type` (`string`).

**Safe Removal Example (`alternateMobile` after `PATCH mobile`, `200 OK`):**
```json
{
  "case_id": "OFF-2026-10482",
  "task_id": "task-mfa-alt",
  "execution_id": "exec-05",
  "idempotency_key": "doc-am-882d1b",
  "method_type": "phone"
}
```
```json
{
  "execution_id": "exec-05",
  "operation_id": "op-e1f7f157260a4b00",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-86afd3649734",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "AUTH_METHOD_REMOVED",
  "detail": "Removed phone authentication method 'b6332ec1-7057-4abe-9331-3d72feddfe41'.",
  "error_provenance": null,
  "exception_record_id": null,
  "limitations": []
}
```

**Default Azure MFA Phone Protection (`DEC-02`, `409 CONFLICT` + Durable Exception):**
```json
{
  "execution_id": "exec-06",
  "operation_id": "op-611ca79f7fcb4758",
  "status": "POLICY_BLOCKED",
  "outcome": "exception",
  "request_id": "req-941fb77dff71",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "DEFAULT_MFA_PHONE_PROTECTED",
  "detail": "Default Azure MFA phone method cannot be deleted via Graph v1.0 / canonical endpoint (DEC-02); factor preserved and exception recorded.",
  "error_provenance": "SF-POLICY",
  "exception_record_id": "exc-725505a8858c",
  "limitations": [
    "Microsoft documents refusal of deleting a default Azure MFA phone method without guaranteeing exact HTTP status 409/POLICY_BLOCKED; this envelope follows project DEC-02 canonical contract."
  ]
}
```
- **Other Business Rules & Errors:**
  - `400 UNSUPPORTED_AUTH_METHOD_TYPE` (`POLICY_BLOCKED`, `outcome="unsupported"`) for `password`, `external`, `externalAuthenticationMethod`, `qrCodePin`, `securityQuestions`.
  - `409 ALTERNATE_MOBILE_DEPENDENCY` (`POLICY_BLOCKED`) if deleting `mobile` while `alternateMobile` is still registered.
  - `409 AUTH_METHOD_TYPE_MISMATCH` if `body.method_type` does not match the stored method.
  - `200 ALREADY_IN_DESIRED_STATE` (`AUTH_METHOD_ALREADY_REMOVED`).

---

### 5.11 `GET /v1/apps/entra/audit-events` (`listAuditEvents` — `ACT-25`)
- **Purpose:** Query immutable correlated directory audit events ordered descending by `scenario_timestamp`.
- **Required Scope:** `entra.audit.read` + `audit_read=true` capability (`403 CAPABILITY_DISABLED` when off).
- **Query Params:** `account_id`, `since`, `until` (ISO datetimes), `cursor`, `limit` (`1..100`).

**Verified Response Example (`200 OK`):**
```json
{
  "items": [
    {
      "audit_event_id": "ef87b7cc-416b-4038-9a01-9515c3b5be1b",
      "tenant_id": "11111111-1111-1111-1111-111111111111",
      "actor_client_id": "sf-contoso-client",
      "case_id": "OFF-2026-10482",
      "execution_id": "exec-03",
      "request_id": "req-6c08fdf79724",
      "operation_id": "op-c566c1c816f84fa1",
      "category": "RoleManagement",
      "activity_name": "Remove directory role assignment/schedule",
      "target_type": "UserAccount",
      "target_id": "87d349ed-0001-4000-8000-000000010482",
      "result": "success",
      "result_reason": "Revoked standing_directory_role entitlement '10000001-0001-4000-8000-000000000001'.",
      "policy_decision_ref": null,
      "error_provenance": null,
      "scenario_timestamp": "2026-12-14T09:00:00+00:00",
      "recorded_at": "2026-12-14T04:45:56.265722+00:00"
    }
  ],
  "next_cursor": "MQ==",
  "observed_at": "2026-12-14T09:00:00+00:00",
  "request_id": "req-9952f28d4789"
}
```

---

### 5.12 `GET /v1/apps/entra/accounts/{account_id}/sign-ins` (`listAccountSignIns` — `ACT-25`)
- **Purpose:** Query historical sign-in telemetry for `+24h` / `+7d` / `+30d` reconciliation.
- **Required Scope:** `entra.signins.read` + `sign_in_telemetry=true` capability (`403 CAPABILITY_DISABLED` when off).
- **Query Params:** `since`, `until` (ISO datetimes).

**Verified Response Example (`200 OK`):**
```json
{
  "items": [
    {
      "signin_id": "da5666aa-f562-475d-ac5e-613bbb9f7eaf",
      "account_id": "87d349ed-0001-4000-8000-000000010482",
      "principal_name_logged": "rahul.mehta@contoso.sim",
      "app_display_name": "Microsoft 365 SharePoint Online",
      "ip_address": "203.0.113.42",
      "status_error_code": 0,
      "failure_reason": null,
      "created_at": "2026-12-14T06:00:00+00:00"
    }
  ],
  "observed_at": "2026-12-14T09:00:00+00:00",
  "request_id": "req-3cd8369fc44f"
}
```

---

### 5.13 `GET /v1/operations/{operation_id}` (`getOperationStatus`)
- **Purpose:** Poll asynchronous operation state until propagation window elapses (`ACCEPTED` → `COMPLETED`).
- **Required Scope:** `entra.operations.read`.

**Verified Response Example (`200 OK`):**
```json
{
  "execution_id": "exec-01",
  "operation_id": "op-ccccb09ed44949b3",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-5ea91539fd99",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "ACCOUNT_DISABLED",
  "detail": "Account 'rahul.mehta@contoso.sim' sign_in_allowed set to False.",
  "error_provenance": null,
  "exception_record_id": null,
  "limitations": [
    "Hybrid identity (on_premises_sync_enabled=True): cloud signIn blocked; Active Directory synchronization may re-enable unless on-premises AD account is also disabled."
  ]
}
```
- **Errors:** `404 OPERATION_NOT_FOUND` (missing or cross-tenant operation ID).

---

## 6. Non-Runtime Control, QA & Browser Routes Reference

> [!WARNING]
> **Never integrate Admin, QA, or Browser BFF endpoints into SupportFlo production connectors.** Runtime tokens receive `401` on all `/_admin/*` and `/_qa/*` endpoints.

### 6.1 Admin Control Plane (`/_admin/*`, `X-Admin-Api-Key` or Admin Cookie + CSRF)
| Endpoint | Purpose |
|---|---|
| `GET /_admin/state` | Inspect tenant clocks, capability profiles, fixture lock status, and fault rules (`schema=True`) |
| `POST /_admin/scenarios/seed` | Seed deterministic Contoso (`EMP-10482`) & Fabrikam fixtures; `409 SCENARIO_ACTIVE_LOCKED` if locked unless `force=true` |
| `POST /_admin/scenarios/reset` | Reset synthetic baseline; respects `active_lock` unless `force=true` |
| `PUT /_admin/clock` | Advance (`advance_seconds`/`hours`/`days`) or set `logical_now` for propagation & `+24h/+7d/+30d` reconciliation |
| `PUT /_admin/faults` | Inject §14.5 faults (`HTTP_429`, `HTTP_503`, `HTTP_500`, `CONFLICT`, `DELAY_PROPAGATION`, `SUCCESS_NO_MUTATION`, `TIMEOUT_AFTER_MUTATION`) per `operation_name` & `occurrence_no` |
| `PUT /_admin/capabilities` | Toggle `pim_directory_roles`, `sign_in_telemetry`, `audit_read`, `deleted_account_read` (`DEC-03`) |
| `POST /_admin/scenarios/reconcile-drift` | Inject `ad_sync_reenable`, `recreated_account`, or `post_t0_signin` (`404 ACCOUNT_NOT_FOUND` on cross-tenant IDs) |

### 6.2 QA Oracle Plane (`/_qa/*`, `X-QA-Oracle-Key` Only)
- `GET /_qa/accounts/{account_id}/truth?tenant_id=...`: Exposes raw vs effective state, watermarks, all roles, `auth_methods_oracle` (revealing hidden `is_default_azure_mfa`), durable `exceptions`, audit counts, and sign-in counts. Rejects Admin keys and runtime Bearer tokens (`401`).

### 6.3 Browser UI BFF & SPA Routes (`/ui`, `/_ui-auth/*`, `/_admin-ui-auth/*`, `/_ui/*`)
- `/_ui-auth/login`, `/_ui-auth/session`, `/_ui-auth/logout`: Mint/inspect/revoke `HttpOnly` `entra_ui_session` cookie + `entra_ui_csrf`.
- `/_admin-ui-auth/login`, `/_admin-ui-auth/session`, `/_admin-ui-auth/logout`: Mint/clear HMAC-SHA256 `entra_admin_session` cookie + `entra_admin_csrf`.
- `/_ui/{overview,roles,auth-methods,operations,exceptions,sign-ins}`: Safe read aggregations strictly omitting `is_default_azure_mfa`.
- `/`, `/ui`, `/ui/assets`, `/ui/{full_path:path}`, `/docs`, `/redoc`, `/openapi.json`: SPA entry, local Vite assets, and interactive API docs.

---

## 7. Complete Flagship Offboarding Flow (`EMP-10482` Rahul Mehta vs `EMP-10483` Decoy)

Matches [Entra_EndToEnd_Offboarding_Collection.json](../postman/Entra_EndToEnd_Offboarding_Collection.json) and `test_dev10_e2e_and_contract_parity.py`:

```mermaid
flowchart TD
    S1["1. Admin Seed & OAuth Token (sf-contoso-client)"] --> S2["2. Discover EMP-10482 (GET /accounts?worker_id=EMP-10482)"]
    S2 --> S3["3. Resolve Guest #EXT# (GET /accounts/{guestUpnEncoded})"]
    S3 --> S4["4. Disable Member & Guest Sign-In (POST .../disable -> COMPLETED)"]
    S4 --> S5["5. Revoke Sessions + Inspect Unknown (POST .../revoke-sessions -> GET .../sessions)"]
    S5 --> S6["6. Remove Direct Role, Active PIM, Eligible PIM (Group-inherited blocked 409)"]
    S6 --> S7["7. MFA Path A: PATCH mobile -> Delete alternateMobile -> Delete safe methods"]
    S7 --> S8["8. Attempt Default Mobile Delete -> 409 DEFAULT_MFA_PHONE_PROTECTED (DEC-02 Exception)"]
    S8 --> S9["9. Verify Audit Events + Decoy EMP-10483 Unchanged + QA Oracle Check"]
```

Key guarantees verified across E2E tests:
1. Decoy account `87d349ed-0002-4000-8000-000000010483` (`EMP-10483`) remains enabled (`sign_in_allowed=true`, standing role intact), and accidental calls with Rahul's `expected_owner` fail safely (`409`).
2. When `DEFAULT_MFA_PHONE_PROTECTED` returns `409` (`exception_record_id`), earlier safe containment steps remain committed and partial offboarding state is preserved (`DEC-02`).

---

## 8. Postman Collections & Test Automation

All synthetic credentials live in [Entra_Simulator_Environment.json](../postman/Entra_Simulator_Environment.json):
- [Entra_Authentication_Collection.json](../postman/Entra_Authentication_Collection.json) (`4` requests): seed, token issuance, invalid secret `401`, invalid grant `400`.
- [Entra_EndToEnd_Offboarding_Collection.json](../postman/Entra_EndToEnd_Offboarding_Collection.json) (`16` requests): complete `EMP-10482` workflow + `DEC-02` `409` + Decoy check + QA check.
- [Entra_Negative_Security_Tests.json](../postman/Entra_Negative_Security_Tests.json) (`7` requests): missing Bearer `401`, runtime token rejected on Admin `401`, MFA `$filter` `400`, Graph `scheduleInfo` `400`, Decoy ownership protection `409`.
- [Entra_Simulator_Collection.json](../postman/Entra_Simulator_Collection.json) (`21` requests): 1:1 walkthrough of all `21` baseline OpenAPI routes.
- [Entra_Extended_Admin_And_BFF_Collection.json](../postman/Entra_Extended_Admin_And_BFF_Collection.json) (`16` supplementary requests): `/_admin/state`, `/_admin/capabilities`, `/_admin/scenarios/reconcile-drift`, `/_ui-auth/*`, `/_ui/*`, `/_admin-ui-auth/*`, `/ui`.

**Run via Newman (`64/64`) or Python HTTPX (`64/64`):**
```powershell
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID
$collections = @(
  'postman/Entra_Authentication_Collection.json',
  'postman/Entra_EndToEnd_Offboarding_Collection.json',
  'postman/Entra_Negative_Security_Tests.json',
  'postman/Entra_Simulator_Collection.json',
  'postman/Entra_Extended_Admin_And_BFF_Collection.json'
)
foreach ($c in $collections) { npx.cmd --yes newman run $c -e postman/Entra_Simulator_Environment.json }

.\backend\.venv\Scripts\python.exe scripts/run_postman_contract_runner.py --base-url http://127.0.0.1:8030 --include-extended
```

---

## 9. Idempotency, Async Polling, Faults & Troubleshooting

- **Idempotency (`execute_idempotent_operation`):** Deduplicates `(tenant_id, idempotency_key, http_method, route_path)`. Replaying the identical payload returns the exact stored status + JSON body *without* re-executing mutations or consuming new fault hits. Reusing `idempotency_key` with a different JSON payload fails `409 IDEMPOTENCY_KEY_CONFLICT`.
- **Delayed Propagation (`ACCEPTED` Polling):** When `DELAY_PROPAGATION` fires, writes commit inside SQLite with `effective_at = scenario_now + delay_seconds`, returning HTTP `202 ACCEPTED`. Reads stay pre-mutation until the clock reaches `effective_at`; polling `GET /v1/operations/{operation_id}` then automatically transitions `status` to `COMPLETED`.
- **Fault Injection Cheat Sheet (§14.5):**
  - `HTTP_429` → `429 RETRYABLE_ERROR` + `Retry-After` header
  - `HTTP_503` / `HTTP_500` → `503` / `500 RETRYABLE_ERROR`
  - `CONFLICT` → `409 FAULT_INJECTED_CONCURRENCY_CONFLICT`
  - `TIMEOUT_AFTER_MUTATION` → Commits DB changes cleanly, then returns `504 UNKNOWN_OUTCOME`; retry safely using the **same `idempotency_key`**
  - `SUCCESS_NO_MUTATION` → Returns `200 SIMULATED_SUCCESS_NO_MUTATION` without mutating state (detected by mandatory independent GET read-back!)
- **Troubleshooting:**
  - `409 SCENARIO_ACTIVE_LOCKED`: Active lock flag is enabled in `scenario_fixtures`; pass `"force": true` on Admin seed/reset.
  - `403 CSRF_VALIDATION_FAILED` on API call: You attached a browser cookie instead of `Authorization: Bearer`; remove cookies on programmatic requests or pass `X-CSRF-Token`.
  - `docker compose logs -f backend` fails: Service name in `compose.yaml` is `entra-sim-api` (`docker compose logs -f entra-sim-api`).

---

## 10. Unsupported Operations & Known Platform Limitations
1. **Excluded S4 Operations (`ACT-18`, `ACT-24`):** Hard/soft deleting or restoring accounts/guests is blocked from runtime endpoints & UI (`S4` policy gate).
2. **Candidate Scope Deferred (`ACT-19`–`ACT-22`, `DEC-04`):** Cloud group `/$ref` mutations and enterprise app-role mutations remain outside confirmed Entra P0 scope (`GROUP_INHERITED_ROLE_IMMUTABLE` protects group-derived roles).
3. **Excluded Beta Feature (`ACT-23`):** Hybrid Source of Authority (`SOA`) transfer is omitted.
4. **Honest Session Limits (`ACT-06`):** Live session lists are always `unknown` (`observable=false`); non-CAE tokens carry variable `60–90` min (~`75`m avg) lifetimes; CAE tokens & B2B home-tenant sessions are unaffected by local revocation.
5. **`ACT-10` Reference Ambiguity (`DEC-06`):** Original Graph `roleAssignmentScheduleRequests` `scheduleInfo` schema contradiction remains `PARTIALLY VERIFIED` in documentation; the simulator exposes clean canonical payloads and rejects `scheduleInfo`.
6. **External Integration Gate (`DEC-05`):** Live AutomationEdge (`ARC 6.5-R4.7` / Engine REST) execution remains **`AUTOMATIONEDGE_TEST_PENDING`**.
