# Microsoft Entra ID Simulator — API Request & Response Contract Audit

**Scope:** OpenAPI `3.1.0` contract parity, Pydantic schema strictness, authentication error envelopes, idempotency, and observed contract discrepancies.  
**Authoritative Spec:** [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) (`21` baseline operations validated by `openapi_spec_validator`).

---

## 1. Request Contract Findings
1. **Strict Input Validation (`ConfigDict(extra="forbid")`):**
   - Verified across `ExecutionEnvelopeRequest`, `DisableAccountRequest`, `RevokeSessionsRequest`, `EntitlementRemoveRequest`, `AuthMethodPhonePatchRequest`, `AuthMethodRemoveRequest`, and Admin models.
   - Sending Graph-only `scheduleInfo` on `POST .../entitlements/{id}/remove` deterministically rejects with `400 Bad Request` (`INVALID_REQUEST_PAYLOAD`, tested in Newman Negative 05 and `test_dev05`).
   - Sending `$filter`/`$select` query parameters on `GET .../auth-methods` rejects with `400 UNSUPPORTED_QUERY_PARAMETER` (`MSFT-REF-BEHAVIOR`), matching Microsoft Graph v1.0 refusal.
2. **Path Encoding & Unicode Handling:**
   - URL-encoded external B2B guest UPNs containing `%23EXT%23` (`rahul.mehta_partner.com%23EXT%23%40contoso.sim`) resolve accurately (`GET /v1/apps/entra/accounts/{account_id}`).
3. **Pagination & Cursors:**
   - `GET /v1/apps/entra/accounts` and `GET /v1/apps/entra/audit-events` enforce bounded `limit` and validate cursor format (`400 INVALID_CURSOR` on malformed cursor).
4. **CSRF Enforcement Separation:**
   - Cookie-authenticated browser requests (`entra_ui_session`, `entra_admin_session`) require matching `X-CSRF-Token` header on `POST`/`PUT`/`PATCH`/`DELETE` (`403 CSRF_VALIDATION_FAILED` when absent/mismatched).
   - Programmatic `Authorization: Bearer <simtok_...>` and `X-Admin-Api-Key` header requests remain stateless and do not require CSRF headers.

---

## 2. Response Envelope & OpenAPI `3.1.0` Validation
- **OpenAPI `3.1.0` Parity:** `test_openapi_spec_parity_with_live_fastapi_routes` validated all `21` documented operations (`operationId` match + `Draft202012Validator` + `FormatChecker` response schema verification).
- **Live `/openapi.json` Diff (`24` vs `21`):** Live FastAPI `/openapi.json` exposes `24` operations because `GET /_admin/state`, `PUT /_admin/capabilities`, and `POST /_admin/scenarios/reconcile-drift` carry `include_in_schema=True` in [admin/router.py](../backend/app/api/admin/router.py). The `21` baseline canonical/health/OAuth/Admin/QA paths match identically; UI BFF endpoints (`12`) use `include_in_schema=False`.
- **Distinct Error Shapes:**
  - `/v1/oauth/token` returns RFC 6749 OAuth error JSON (`{error, error_description}`) on `400`/`401` rather than SupportFlo operation IDs.
  - Canonical §11.2 endpoints distinguish `status` (`COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `CONFLICT`, `POLICY_BLOCKED`, `PERMISSION_DENIED`, `NOT_FOUND`, `RETRYABLE_ERROR`, `UNKNOWN_OUTCOME`) from `outcome` (`none`, `unknown`, `unsupported`, `partial`, `exception`) and `error_provenance` (`SF-CANONICAL`, `SF-POLICY`, `SIM-FAULT`, `MSFT-REF-BEHAVIOR`).
- **Zero Secret or Oracle Leakage:** Neither `/v1/oauth/token`, `/_ui-auth/*`, `/_admin-ui-auth/*`, `/_ui/*`, nor `GET .../auth-methods` ever returns plaintext `client_secret`, `ENTRA_ADMIN_API_KEY`, `ENTRA_QA_ORACLE_KEY`, `simtok_` in JSON login responses, or internal `is_default_azure_mfa`.

---

## 3. Defect Discovered & Fixed During Audit

| Defect ID | Endpoint | Observed Failure Before Fix | Root Cause | Resolution & Regression Verification |
|---|---|---|---|---|
| **AUD-DEF-01** | `POST /_admin/scenarios/reconcile-drift` | Passing a `tenant_id` differing from `account_id`'s owning tenant in `post_t0_signin` / `recreated_account` triggered an unhandled `sqlite3.IntegrityError: FOREIGN KEY constraint failed` -> **`500 Internal Server Error`**. | `admin_inject_reconcile_drift` in `backend/app/api/admin/router.py` queried `db.get(UserAccount, body.account_id)` without asserting `acc.tenant_id == body.tenant_id`. | Added `acc is None or acc.tenant_id != body.tenant_id` checks across all three drift modes (`ad_sync_reenable`, `recreated_account`, `post_t0_signin`), returning clean `404 ACCOUNT_NOT_FOUND`. Verified in `test_ui_bff_and_security.py`, Docker rebuild, `44/44` route sweep, and Newman Extended (`16/16`). |
