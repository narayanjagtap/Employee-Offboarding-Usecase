# Microsoft Entra ID Simulator — Final API Contract Verification (`21/21` OpenAPI 3.1.0 Operations)

- **OpenAPI Source**: [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) (`openapi: "3.1.0"`, `jsonschema` `Draft202012Validator` + `FormatChecker`)
- **Endpoint Coverage**: `21 / 21` documented OpenAPI paths & methods implemented, matched 1:1 with live `/openapi.json` `operationId`s, and verified via HTTP (`21/21` pass, `100%` tested).
- **Sanitized Request/Response Samples**: [sanitized_api_samples.json](./ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/sanitized_api_samples.json)

---

## 1. Endpoint-by-Endpoint Contract Verification Matrix (`21` Operations)

| # | `operationId` | Method & Route | Auth / Scope | Expected Status & Error Envelope | OpenAPI `3.1` Schema Check (`Draft202012Validator`) | Observed Live Result |
|---:|---|---|---|---|---|---|
| `1` | `getLivenessHealth` | `GET /health` | Public health probe | `200 OK` `{"status":"ok"}` + `X-Request-Id` | Valid JSON response | **PASS** |
| `2` | `getReadinessState` | `GET /ready` | Public readiness probe | `200 OK` (`foreign_keys_on:true`, `alembic_revision:"0007_audit_telemetry"`); `503` if degraded | Valid JSON response | **PASS** |
| `3` | `issueOAuthToken` | `POST /v1/oauth/token` | Client credentials (form or HTTP Basic) | `200` `OAuthTokenResponse`; `400` `invalid_scope`/`unsupported_grant_type`; `401` `invalid_client` | **`0` schema errors** (`200`, `401`) | **PASS** |
| `4` | `listAccounts` | `GET /v1/apps/entra/accounts` | Bearer `entra.accounts.read` | `200` `AccountListResponse`; `400` bad cursor; `403` `deleted_account_read=false`; `429`/`503` faults | **`0` schema errors** (UUIDs fixed `DEF-02`) | **PASS** |
| `5` | `getAccountDetail` | `GET /v1/apps/entra/accounts/{account_id}` | Bearer `entra.accounts.read` | `200` `AccountDetail` (UUID or `%23EXT%23`); `404` `ACCOUNT_NOT_FOUND`; `429` | **`0` schema errors** | **PASS** |
| `6` | `inspectAccountSessions` | `GET /v1/apps/entra/accounts/{account_id}/sessions` | Bearer `entra.accounts.read` | `200` `SessionInspectionResponse` (`observable:false`, `live_sessions_status:"unknown"`, `sessions:[]`) | **`0` schema errors** (`maxItems: 0`, const enforced) | **PASS** |
| `7` | `disableAccount` | `POST /v1/apps/entra/accounts/{account_id}/disable` | Bearer `entra.accounts.disable` + `DisableAccountRequest` | `200` `COMPLETED`/`ALREADY_IN_DESIRED_STATE`; `202` `ACCEPTED` (delay); `400`; `403`; `404`; `409` owner/idempotency; `504` | **`0` schema errors** | **PASS** |
| `8` | `revokeAccountSessions` | `POST /v1/apps/entra/accounts/{account_id}/revoke-sessions` | Bearer `entra.sessions.revoke` + `RevokeSessionsRequest` | `200`/`202` `OperationResponseEnvelope` (`60-90`m non-CAE & separate CAE notes) | **`0` schema errors** | **PASS** |
| `9` | `listAccountEntitlements` | `GET /v1/apps/entra/accounts/{account_id}/entitlements` | Bearer `entra.entitlements.read` | `200` `EntitlementListResponse`; `403` `pim_directory_roles=false` | **`0` schema errors** (UUIDs fixed `DEF-02`) | **PASS** |
| `10` | `removeAccountEntitlement` | `POST .../entitlements/{entitlement_id}/remove` | Bearer `entra.pim_roles.revoke` + `EntitlementRemoveRequest` | `200` `COMPLETED`/`ALREADY_IN_DESIRED_STATE`; `400` (`scheduleInfo` rejected); `403`; `409` group-inherited | **`0` schema errors** | **PASS** |
| `11` | `listAccountAuthMethods` | `GET /v1/apps/entra/accounts/{account_id}/auth-methods` | Bearer `entra.auth_methods.read` | `200` `AuthMethodListResponse` (no `is_default_azure_mfa`); `400` query filter refused | **`0` schema errors** (`200`, `400`) | **PASS** |
| `12` | `updateMobileAuthMethod` | `PATCH .../auth-methods/{method_id}` | Bearer `entra.auth_methods.delete` + `AuthMethodPhonePatchRequest` | `200` `COMPLETED` (`MOBILE_PHONE_UPDATED`); `404`; `409` non-mobile target | **`0` schema errors** | **PASS** |
| `13` | `removeAccountAuthMethod` | `POST .../auth-methods/{method_id}/remove` | Bearer `entra.auth_methods.delete` + `AuthMethodRemoveRequest` | `200` `COMPLETED`; `400` `unsupported`; `409` `ALTERNATE_MOBILE_DEPENDENCY` or `DEFAULT_MFA_PHONE_PROTECTED` | **`0` schema errors** (`200`, `409`) | **PASS** |
| `14` | `listAuditEvents` | `GET /v1/apps/entra/audit-events` | Bearer `entra.audit.read` | `200` paginated events; `403` `audit_read=false` | **`0` schema errors** | **PASS** |
| `15` | `listAccountSignIns` | `GET /v1/apps/entra/accounts/{account_id}/sign-ins` | Bearer `entra.signins.read` | `200` historical sign-ins; `403` `sign_in_telemetry=false` | **`0` schema errors** | **PASS** |
| `16` | `getOperationStatus` | `GET /v1/operations/{operation_id}` | Bearer `entra.operations.read` | `200` `OperationResponseEnvelope` (`ACCEPTED -> COMPLETED` post-delay); `404` | **`0` schema errors** | **PASS** |
| `17` | `adminSeedScenario` | `POST /_admin/scenarios/seed` | Header `X-Admin-Api-Key` | `200` seeded summary; `401` on Bearer token; `409` if `active_lock` without `force` | Verified HTTP JSON | **PASS** |
| `18` | `adminResetScenario` | `POST /_admin/scenarios/reset` | Header `X-Admin-Api-Key` | `200` reset summary; `401` on Bearer token; `409` if locked | Verified HTTP JSON | **PASS** |
| `19` | `adminUpdateClock` | `PUT /_admin/clock` | Header `X-Admin-Api-Key` | `200` updated logical UTC timestamp | Verified HTTP JSON | **PASS** |
| `20` | `adminConfigureFaults` | `PUT /_admin/faults` | Header `X-Admin-Api-Key` | `200` configured fault rule count | Verified HTTP JSON | **PASS** |
| `21` | `qaInspectAccountTruth` | `GET /_qa/accounts/{account_id}/truth` | Header `X-QA-Oracle-Key` | `200` ground truth incl. hidden `is_default_azure_mfa`; `401` on Bearer/Admin keys | Verified HTTP JSON | **PASS** |

---

## 2. Representative Sanitised Payloads (Captured Live)

### Request (`POST /v1/apps/entra/accounts/87d349ed-0001-4000-8000-000000010482/disable`)
```json
{
  "case_id": "L1",
  "task_id": "t1",
  "execution_id": "ex1",
  "idempotency_key": "live-dis-1",
  "expected_owner": "rahul.mehta@contoso.sim",
  "exit_authority_ref": "wd1",
  "expected_worker_id": "EMP-10482"
}
```

### Response (`200 OK`)
```json
{
  "execution_id": "ex1",
  "operation_id": "op-08449c1251144291",
  "status": "COMPLETED",
  "outcome": "none",
  "request_id": "req-live-audit",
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

### Default MFA Phone Refusal (`POST .../auth-methods/3179e48a-750b-4051-897c-87b9720928f7/remove` -> `409 Conflict`)
```json
{
  "execution_id": "exdef",
  "operation_id": "op-17fb144d19134f00",
  "status": "POLICY_BLOCKED",
  "outcome": "exception",
  "request_id": "req-live-audit",
  "observed_at": "2026-12-14T09:00:00Z",
  "message_code": "DEFAULT_MFA_PHONE_PROTECTED",
  "detail": "Default Azure MFA phone method cannot be deleted via Graph v1.0 / canonical endpoint (DEC-02); factor preserved and exception recorded.",
  "error_provenance": "SF-POLICY",
  "exception_record_id": "exc-6a27a093b824",
  "limitations": [
    "Microsoft documents refusal of deleting a default Azure MFA phone method without guaranteeing exact HTTP status 409/POLICY_BLOCKED; this envelope follows project DEC-02 canonical contract."
  ]
}
```
