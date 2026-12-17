# API Contracts — Payroll & Finance Clearance Simulator

**Contract classification: `SIMULATOR_SPECIFIC` canonical API, version `v1`.** It follows SupportFlo spec §11.2 (result envelope), §12.3 (callback contract) and §14.3 (canonical simulator APIs that do not reproduce Workday vendor contracts). **No Workday endpoint path, SOAP operation or payload is reproduced.** The machine-readable contract is served at `/openapi.json`. Every example below was captured from the running simulator (`docs/evidence/api_examples.json`, tokens and signatures redacted).

## 1. Conventions

| Item | Rule |
|---|---|
| Base URL | `http://127.0.0.1:8060` (configurable host/port) |
| Version | path prefix `/v1` |
| Content type | `application/json` (token endpoint also accepts `application/x-www-form-urlencoded`) |
| Auth | `Authorization: Bearer <opaque token>` from `POST /v1/oauth/token` |
| Idempotency | All runtime `POST`/`PATCH` writes: `Idempotency-Key` header (or `idempotency_key` body field, max 200 chars). Same key + same body → stored response replayed with `Idempotent-Replay: true`; same key + different body → `409 IDEMPOTENCY_KEY_REUSED`; missing → `400 IDEMPOTENCY_KEY_REQUIRED`. Exempt: `verify` (naturally repeatable) and the callback (deduplicated by `event_id`). |
| Correlation | Optional `X-Correlation-Id` request header; echoed as `X-Correlation-Id` and as envelope `request_id` |
| Response headers | `X-Simulator: workday-payroll-finance-clearance; simulator-specific; no-real-payments`, `Cache-Control: no-store` |
| Unknown fields | Rejected (`400 INVALID_REQUEST_PAYLOAD`) |
| Dates | ISO 8601; amounts are decimal strings/numbers with `amount_basis` (`SYNTHETIC`, `SYNTHETIC_FIXTURE`, `EXTERNALLY_SUPPLIED`) |

### 1.1 Result envelope (§11.2)
```json
{"execution_id": "exec-1007-01", "operation_id": null, "status": "COMPLETED",
 "request_id": "req-f1a8666fd471", "observed_at": "2026-12-14T08:15:18.648140+00:00",
 "message_code": "CLEARANCE_INITIATED", "...": "operation payload"}
```
`status` ∈ `COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `RETRYABLE_ERROR`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `POLICY_BLOCKED`, `UNKNOWN_OUTCOME`.

### 1.2 Error structure
Same envelope plus `detail` (human text, never secrets) and optional extra keys (e.g. `available_modes`, `country`).

| HTTP | `status` | Typical `message_code` |
|---|---|---|
| 400 | POLICY_BLOCKED | INVALID_REQUEST_PAYLOAD, IDEMPOTENCY_KEY_REQUIRED, REVIEWER_REQUIRED, COMMENT_REQUIRED |
| 401 | PERMISSION_DENIED | UNAUTHENTICATED, INVALID_TOKEN, SIGNATURE_REQUIRED, SIGNATURE_EXPIRED, INVALID_SIGNATURE |
| 403 | PERMISSION_DENIED | INSUFFICIENT_SCOPE, TENANT_MISMATCH, REVIEWER_ROLE_REQUIRED, REVIEWER_NOT_AUTHORISED, SELF_APPROVAL_FORBIDDEN, REVIEWER_IDENTITY_MISMATCH, CSRF_TOKEN_INVALID, SOURCE_NOT_AUTHORISED_FOR_OPERATION |
| 404 | NOT_FOUND | `<ENTITY>_NOT_FOUND` (e.g. CLEARANCE_NOT_FOUND, WORKER_NOT_FOUND, EMPLOYMENT_NOT_FOUND), ROUTE_NOT_FOUND |
| 405 | POLICY_BLOCKED | METHOD_NOT_ALLOWED |
| 409 | CONFLICT | INVALID_STATE_TRANSITION, IDEMPOTENCY_KEY_REUSED, TERMINATION_NOT_APPROVED, CASE_ON_HOLD, OUTSTANDING_OBLIGATIONS, APPROVAL_PRECONDITION_UNMET, EVENT_ID_REUSED, CALLBACK_REFERENCE_MISMATCH, CALLBACK_STATE_TRANSITION_INVALID, RETRY_NOT_APPLICABLE, NOTHING_TO_SUBMIT |
| 422 | POLICY_BLOCKED | PAYROLL_PROFILE_NOT_CONFIGURED, EMPLOYMENT_WORKER_MISMATCH, TERMINATION_AUTHORITY_INVALID, CAPABILITY_UNAVAILABLE, ON_DEMAND_PERIOD_RULE, END_DATE_BEFORE_START, EXTERNAL_INPUT_NOT_EDITABLE, COMPLETION_REFERENCES_REQUIRED |
| 500 | RETRYABLE_ERROR | INTERNAL_ERROR (detail tells the caller to read state before retrying) |
| 502/503 | RETRYABLE_ERROR | PROVIDER_REJECTED, PROVIDER_UNAVAILABLE_RETRYABLE (no `Retry-After` header is sent; AE ARC cannot honour it anyway — use a fixed-delay bounded retry) |
| 504 | UNKNOWN_OUTCOME | PROVIDER_TIMEOUT_OUTCOME_UNKNOWN |

Observed error example:
```json
HTTP 422
{"operation_id": null, "status": "POLICY_BLOCKED", "request_id": "req-749c7c38d7ac",
 "observed_at": "2026-12-14T08:15:18.890302+00:00", "message_code": "PAYROLL_PROFILE_NOT_CONFIGURED",
 "detail": "No payroll profile is configured for country 'BR' on this employment; the simulator will not invent payroll behaviour for an unconfigured country.",
 "country": "BR"}
```

## 2. Token — `POST /v1/oauth/token`
| | |
|---|---|
| Body | `grant_type=client_credentials`, `client_id`, `client_secret`, optional `scope` (form or JSON); or HTTP Basic client auth + `grant_type` |
| 200 | `{"access_token":"paysim_…","token_type":"Bearer","expires_in":3600,"scope":"finance.approvals.read finance.clearance.read finance.clearance.write finance.reports.read"}` |
| Errors | `401 {"error":"invalid_client"}`, `400 unsupported_grant_type`, `400 invalid_scope` (RFC 6749 shape, not the envelope) |
| Side effect | Token hash stored (SHA-256); token value never stored or logged |

## 3. Runtime operations

### FIN-ACT-01 Initiate clearance — `POST /v1/finance/clearances`
Scope `finance.clearance.write`. Body (strict):

| Field | Type | Req | Notes |
|---|---|---|---|
| worker_id | string 1–64 | Y | synthetic worker |
| employment_id | string 1–64 | Y | scopes the case; must belong to worker |
| authority_ref | string 1–64 | Y | HR approval reference of the termination |
| termination_ref | string ≤64 | N | if given must match the current termination |
| termination_version | int ≥1 | N | stale value → 409 STALE_TERMINATION_VERSION |
| supportflo_case_id, execution_id, tenant_id, idempotency_key | string | N | tenant_id must equal the token tenant |

Responses: `201 COMPLETED CLEARANCE_INITIATED` (new), `200 ALREADY_IN_DESIRED_STATE CLEARANCE_ALREADY_EXISTS` (same termination, new key), `201` replay (same key). Side effects: case created, discovery runs, input end requests and approvals created, audit. Verification: FIN-ACT-02.

Observed request/response (abridged):
```http
POST /v1/finance/clearances
Authorization: Bearer <redacted>
Idempotency-Key: OFF-2026-01007:finance:initiate:v1
{"worker_id":"EMP-1007","employment_id":"EMPLOYMENT-1007-IN","authority_ref":"HRAPP-1007-IN","supportflo_case_id":"OFF-2026-01007","execution_id":"exec-1007-01"}

HTTP 201
{"execution_id":"exec-1007-01","operation_id":null,"status":"COMPLETED","message_code":"CLEARANCE_INITIATED",
 "clearance":{"clearance_id":"FCL-9109D181F751","worker_id":"EMP-1007","employment_id":"EMPLOYMENT-1007-IN","country":"IN",
   "payroll_profile":"IN-PARTNER","payroll_model":"EXTERNAL_PARTNER","termination_ref":"TERM-1007-IN","termination_version":1,
   "status":"AWAITING_PAYROLL_REVIEW","finance_state":"PENDING_APPROVAL","hr_finance_track":"PENDING",
   "discovery_status":"COMPLETED","discovery":{"coverage":"COMPLETE","end_requests_created":2,"external_inputs":2,...},
   "next_actions":[...],"data_notice":"SYNTHETIC ..."}}
```

### FIN-ACT-02 Read clearance — `GET /v1/finance/clearances/{clearance_id}`, `GET /v1/finance/clearances`
Scope `finance.clearance.read`. List query: `status`, `worker_id`, `employment_id`, `page` (≥1), `page_size` (1–100, default 25). Case view fields: ids, country, profile, payroll_model, termination (ref, version, current version, status, dates), `status`, `finance_state` (OPEN, PENDING_APPROVAL, PENDING_SETTLEMENT, CLEARED, EXCEPTION, CANCELLED), `hr_finance_track` (PENDING/CLEARED/EXCEPTION), discovery, approvals summary, obligations summary, processing, `hold_reason`, `residual_actions`, `next_actions`, `settlement_reference`. Another tenant's case → 404.

### FIN-ACT-03 Payroll inputs — `GET /v1/finance/clearances/{id}/payroll-inputs`, `GET /v1/finance/payroll-inputs/{input_ref}`
Each item: input_ref, source (`WORKDAY_NATIVE`/`EXTERNAL_PROVIDER`), input_type, pay_component, category, amount + `amount_basis`, start/end, status, `end_request` (status, proposed_end_date, handling, eligibility_reason) or `not_ended_reason`. When discovery failed, `items: []` plus a `note` stating that the empty list is **not** evidence of zero inputs.

### FIN-ACT-04 Input end requests
- `POST /v1/finance/clearances/{id}/payroll-input-end-requests/submit` → `202 END_REQUESTS_SUBMITTED_FOR_REVIEW` + `approval` (type PAYROLL_INPUT_END, step "Review End Payroll Inputs by Worker"); repeat → `200 ALREADY_IN_DESIRED_STATE`; none pending → `409 NOTHING_TO_SUBMIT`.
- `PATCH .../payroll-input-end-requests/{request_id}` body `{proposed_end_date, reason}` → `200 END_DATE_CORRECTED`; before input start → `422 END_DATE_BEFORE_START`; external input → `422 EXTERNAL_INPUT_NOT_EDITABLE`.
- Approval of PAYROLL_INPUT_END applies the end dates and flags later REGULAR pay results `REQUIRES_RECALCULATION`.

### FIN-ACT-05/06 Obligations
- `GET|POST /v1/finance/clearances/{id}/obligations`; `GET /v1/finance/obligations/{ref}`.
- Create body: `obligation_type` (ADVANCE, LOAN, EXPENSE_CLAIM, REIMBURSEMENT, RECOVERABLE_DUE, CORPORATE_CARD, STATUTORY_REFERENCE, BENEFITS_REFERENCE, OTHER), `direction` (PAYABLE_TO_EMPLOYEE, RECOVERABLE_FROM_EMPLOYEE, REFERENCE_ONLY), `description`, `amount?`, `currency?`, `amount_basis?` (required with amount), `mandatory` (default true). `201 OBLIGATION_CREATED`.
- `POST .../assign {reviewer_id}`, `.../adjust {reviewer_id, new_amount, reason}` (records adjustment; basis becomes EXTERNALLY_SUPPLIED), `.../resolve {reviewer_id, resolution_type, resolution_ref | comment}` — resolution types RECOVERED_IN_FINAL_PAY, PAID_IN_FINAL_PAY, SETTLED_SEPARATELY, WAIVED (comment required), CONFIRMED_REFERENCE. Scope `finance.obligations.write` and role FINANCE_APPROVER.

### FIN-ACT-07/08 Approvals
- `GET /v1/finance/approvals?clearance_id&status&role&page&page_size` (status default PENDING; `ALL` for every state); `GET /v1/finance/approvals/{id}` includes `history`.
- `POST /v1/finance/approvals/{id}/decision` body `{decision: APPROVE|REJECT|REQUEST_INFO, reviewer_id, comment}`; comment required for REJECT/REQUEST_INFO. Scope `finance.approvals.decide`; reviewer must hold `required_role`; reviewer's own worker record → `403 SELF_APPROVAL_FORBIDDEN`. Re-deciding the same way → `200 ALREADY_IN_DESIRED_STATE`; a different decision on a decided approval → `409 APPROVAL_ALREADY_DECIDED`.
- `POST /v1/finance/approvals/{id}/resubmit {comment}` → new revision (`APPROVAL_RESUBMITTED`).
- Approval types: PAYROLL_CLEARANCE, FINANCE_CLEARANCE, HR_CLEARANCE, PAYROLL_INPUT_END, FINAL_PAY_RESULT.

### FIN-ACT-09/10 Final pay / external processing
- `POST /v1/finance/clearances/{id}/final-pay` body `{requested_mode?}`. Case must be APPROVED.
  - US profile → mode NATIVE_ON_DEMAND: termination date must be within the current period (`422 ON_DEMAND_PERIOD_RULE`), creates an IN_PROGRESS synthetic On Demand result + FINAL_PAY_RESULT approval → `202 ACCEPTED ON_DEMAND_RESULT_AWAITING_REVIEW`.
  - IN profile → mode EXTERNAL_PROVIDER: submits to the partner adapter → `202 ACCEPTED PROVIDER_ACCEPTED_AWAITING_RESULT`; provider reject `502 PROVIDER_REJECTED`; unavailable `503 PROVIDER_UNAVAILABLE_RETRYABLE`; timeout `504 UNKNOWN_OUTCOME PROVIDER_TIMEOUT_OUTCOME_UNKNOWN`.
  - Mode not offered by profile → `422 CAPABILITY_UNAVAILABLE` with `available_modes`.
  - Existing active processing → `200 ALREADY_IN_DESIRED_STATE` with the same `operation_id`.
- `POST .../final-pay/retry`: after UNKNOWN_OUTCOME first reconciles with the provider by client reference (`RECONCILED_EXISTING_PROVIDER_JOB`, no duplicate submission); after FAILED resubmits with attempt+1; otherwise `409 RETRY_NOT_APPLICABLE`.
- `GET /v1/operations/{operation_id}`, `GET .../final-pay` (with `history`). `processing.is_native_workday_calculation` is always `false` (synthetic).

### FIN-ACT-11 Settlement completion callback — `POST /v1/finance/callbacks/settlement`
Headers: `Authorization: Bearer` (client bound to a completion source, scope `finance.callbacks.write`), `X-Callback-Timestamp` (unix seconds, ±300 s), `X-Callback-Signature: sha256=<hex HMAC-SHA256(source key, timestamp + "." + raw body)>`.
Body (§12.3 + clearance fields): `event_id`, `tenant_id`, `operation_id`, `execution_id?`, `clearance_id`, `worker_id`, `employment_id`, `external_reference?`, `state` (PROCESSING, COMPLETED, FAILED, CANCELLED), `event_version` (≥1), `occurred_at`, `result_reference?`, `settlement_reference?` (both required for COMPLETED), `failure_reason?`, `synthetic_amounts?`.

| Situation | Response |
|---|---|
| Valid, applied | `202 ACCEPTED CALLBACK_RECORDED_VERIFICATION_REQUIRED`, `verification_required: true`, case stays AWAITING_SETTLEMENT_COMPLETION |
| Same event_id + same body | `200 ALREADY_IN_DESIRED_STATE DUPLICATE_IGNORED` (no side effect) |
| Same event_id + different body | `409 EVENT_ID_REUSED` |
| Older event_version | `200 STALE_EVENT_IGNORED` |
| Operation superseded / termination changed | `200 RECORDED_ONLY` |
| Bad/missing/expired signature | `401 INVALID_SIGNATURE / SIGNATURE_REQUIRED / SIGNATURE_EXPIRED` (stored in rejected-callback log) |
| Wrong source, wrong tenant | `403 SOURCE_NOT_AUTHORISED_FOR_OPERATION / TENANT_MISMATCH` |
| Worker/employment/clearance/external ref mismatch | `409 CALLBACK_REFERENCE_MISMATCH` |
| Illegal transition | `409 CALLBACK_STATE_TRANSITION_INVALID` |

### FIN-ACT-12 Verify — `POST /v1/finance/clearances/{id}/verify`
Checks: termination_current, discovery_complete, native_payroll_inputs_ended, required_approvals_approved, mandatory_obligations_resolved, completion_reported, external_payroll_inputs_handled_by_provider, independent_settlement_readback, no_results_requiring_recalculation, case_not_on_hold. Outcome PASS → `200 COMPLETED VERIFICATION_PASS`, case → COMPLETED; FAIL → `200 POLICY_BLOCKED VERIFICATION_FAIL`; source unreadable → `200 UNKNOWN_OUTCOME` (never success).

### FIN-ACT-13 Reports
- `GET /v1/finance/clearances/{id}/report` → `PAYROLL_FINANCE_CLEARANCE_SUMMARY`; `overall_clearance_status` CLEARED only when COMPLETED with a PASS verification (`final_report: true`), otherwise PENDING/PARTIALLY_CLEARED/EXCEPTION with `final_report_note` and `unresolved_items`.
- `GET /v1/finance/clearances/{id}/audit`; `GET /v1/finance/reports/{settlement-status|pending-approvals|outstanding-obligations|failed-delayed}` (scope `finance.reports.read`).

## 4. Supporting endpoints
| Endpoint | Auth | Purpose |
|---|---|---|
| `POST /v1/finance/hr-events` | `finance.hr_events.write` | HR feed: TERMINATION_APPROVED/CHANGED/RESCINDED, versioned, deduplicated by event_id |
| `POST /v1/finance/clearances/{id}/discovery|revalidate|hold|resume|cancel` | `finance.clearance.write` | case control |
| `GET /v1/finance/workers/{id}`, `/employments/{id}`, `/payroll-profiles` | `finance.clearance.read` | references |
| `/health`, `/ready` | none | liveness / readiness (DB check) |
| `/_admin/*` | `X-Admin-Key` | scenarios, reset, faults, clock, advance processing truth, sign callbacks, rejected callbacks |
| `/_qa/clearances/{id}/truth` | `X-QA-Key` | test oracle |
| `/_ui/*` | UI session cookie + CSRF | UI support reads, login/logout |
