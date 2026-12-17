# Workday Simulator — Complete API Contract (Proposed)

- **Stage**: Stage 02 — Blueprint (contract proposal; nothing implemented)
- **Last Updated**: 2026-12-14
- **Status**: `PROPOSED_ENGINEERING_DECISION_PENDING_REVIEW` — freeze happens after user review of [`WORKDAY_API_SURFACE_AND_COMPATIBILITY_DECISION.md`](./WORKDAY_API_SURFACE_AND_COMPATIBILITY_DECISION.md)
- **Machine-readable REST contract**: [`WORKDAY_SIMULATOR_OPENAPI.yaml`](./WORKDAY_SIMULATOR_OPENAPI.yaml) (all REST operations below). SOAP is specified in §7 (XML; validated against the archived `v47.1` XSD types).
- **Native shapes** are taken from the archived specs: `staffing_v7_20261128_oas3.json`, `common_v1_swagger.json`, `businessProcess_v1_20261128_oas3.json`, `wql_v1_20261128_oas3.json`, `Staffing.wsdl`, `Human_Resources.wsdl`, `Integrations.wsdl` (`SRC-WD-007`, `SRC-WD-044`, `SRC-WD-045`).
- **Base URL (dev)**: `http://localhost:8040`

---

## 1. Surfaces and Conventions

| Surface | Prefix | Content type | Auth | Classification |
|---|---|---|---|---|
| OAuth token | `/auth/v1/token` | `application/x-www-form-urlencoded` → JSON | client credentials | `SIMULATOR_SPECIFIC` path modelled on WCP `/auth/v1/token` (`SRC-WD-029`) |
| Canonical | `/v1/workday/` | JSON | Bearer | `SIMULATOR_SPECIFIC` |
| Native REST | `/staffing/v7/`, `/common/v1/`, `/businessProcess/v1/`, `/wql/v1/` | JSON | Bearer | `NATIVE_WORKDAY` subset |
| Native SOAP | `/ccx/service/{tenant}/{Service}/v47.1` | `text/xml; charset=utf-8` (SOAP 1.1) | WS-Security or Bearer | `NATIVE_WORKDAY` subset |
| Console | `/console/v1/` | JSON (CSV upload for imports) | session cookie + CSRF | `SIMULATOR_SPECIFIC` |
| QA | `/qa/v1/` | JSON | `X-QA-Api-Key` | `SIMULATOR_SPECIFIC`, disabled by default |
| System | `/health/*`, `/version` | JSON | none | `SIMULATOR_SPECIFIC` |

### 1.1 Common request headers

| Header | Surfaces | Required | Behaviour |
|---|---|---|---|
| `Authorization` | runtime | Yes | `Bearer <token>` (REST, canonical, SOAP alt) / token endpoint `ID <base64>` or `Basic <base64>` |
| `X-Correlation-ID` | all | No | Echoed back; stored in `audit_events.correlation_id`, `bp_events.correlation_id`. Max 128 chars, `[A-Za-z0-9._:-]`. SupportFlo should send `execution_id`. |
| `wd-external-request-id`, `wd-external-application-id`, `wd-external-originator-id` | native REST + SOAP | No | Workday tracing headers (`SRC-WD-039`); logged (first 50 chars); `wd-external-request-id` used as SOAP idempotency key **only** if profile `soap_dedupe_on_external_request_id=true` (default `false`) |
| `Idempotency-Key` | canonical + console mutations (required); native REST mutations (optional accommodation) | see §1.4 | 1–128 chars |
| `wd-request-timeout` | native REST | No | ms; if processing would exceed it → `499`/`503` per fault/profile (`SRC-WD-039`) |
| `X-Validate-Only` | SOAP | No | `1` → validate, never persist (`SRC-WD-039`); response contains `<wd:Validate_Only>1</wd:Validate_Only>` only where the WSDL allows; otherwise normal response without persistence |
| `wd-warning-action` | native REST mutations | No | `Proceed` lets Warning-severity validations pass (`SRC-WD-039`, `SRC-WD-073`) |
| `X-CSRF-Token` | console mutations | Yes | Must equal session CSRF token |

### 1.2 Common response headers

`X-Request-ID` (always; simulator-generated `req-wd-<ulid>`), `X-Correlation-ID` (echo), `Retry-After` (429/503 on REST and canonical), `X-WDSim-Logical-Time` (canonical + console only; never on native surfaces), `Cache-Control: no-store` (all authenticated responses).

### 1.3 Error schemas

**Native REST** — exactly Workday's models (`businessProcess_v1` components):

```json
{ "error": "Invalid request.", "errors": [ { "error": "The worker is not visible.", "code": "S22", "field": "worker", "path": "/worker" } ] }
```
`ERROR_MODEL_REFERENCE = {error*, code, field, path}`; `VALIDATION_ERROR_MODEL_REFERENCE = {error*, errors[]}`. Codes: Workday codes only where evidenced (`S1`–`S38`, `A219`, `A2443`, `A2444`, `SRC-WD-039`, `SRC-WD-043`); otherwise simulator codes prefixed `SIM-`.

**Canonical / console / QA** — compatible superset:

```json
{ "error": "Employment does not belong to exit.", "code": "SIM-EMPLOYMENT-MISMATCH",
  "errors": [ { "error": "employment_id mismatch", "code": "SIM-EMPLOYMENT-MISMATCH", "field": "employment_id" } ],
  "request_id": "req-wd-01JF…", "result_code": "CONFLICT" }
```
`result_code` uses SupportFlo §11.2 values: `COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `RETRYABLE_ERROR`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `POLICY_BLOCKED`, `UNKNOWN_OUTCOME`.

**SOAP** — §7.9.

### 1.4 Idempotency

- Required header on: `API-CAN-07`, `API-CAN-11`, all console `POST/PUT/PATCH/DELETE`.
- Optional on native REST mutations (`API-WD-BP-06/07/10–13`); when absent, retries behave by state (second rescind → `A219`-style error), matching Workday's lack of an idempotency contract.
- Scope: `(tenant, principal, API ID, key)`; TTL 24 h. Same key + same body hash → original status and body replayed with header `Idempotent-Replayed: true`. Same key + different body → `422 SIM-IDEMPOTENCY-KEY-REUSED`. Key in flight → `409 SIM-IDEMPOTENCY-IN-PROGRESS` with `Retry-After: 1`.

### 1.5 Pagination

| Surface | Parameters | Limits | Response |
|---|---|---|---|
| Native REST | `limit`, `offset` | default 20, max 100 (`SRC-WD-053`); WQL max 10,000 (`SRC-WD-028`) | `{ "total": n, "data": [...] }`, ascending by internal creation order (stable) |
| Canonical lists | `limit`, `offset` | default 50, max 200 | `{ "total", "data", "limit", "offset" }` |
| Canonical event feed | `after_sequence`, `limit` | default 100, max 500 | `{ "data", "next_after_sequence", "has_more" }` |
| SOAP `Get_Workers` | `Response_Filter/Page`, `Count` | `Count` 1–999, default 100 (`SRC-WD-062`) | `Response_Results` (`Total_Results`, `Total_Pages`, `Page_Results`, `Page`) |

### 1.6 Retry guidance returned to clients

| Status | Retry? | Header |
|---|---|---|
| 429 | Yes, after `Retry-After` | `Retry-After: <s>` |
| 503 / 504 / 499 | Yes, with backoff; **read back before replaying a mutation** (SF §12.2) | `Retry-After` on 503 |
| SOAP HTTP 500 `Server.error` / throttle | Yes with backoff (AE ARC does not retry 500 automatically; workflows parse the fault) | — |
| 400/401/403/404/409/422 | No (fix request / permissions) | — |

### 1.7 Correlation

Every request gets `request_id`. All writes record `request_id`, `correlation_id`, principal, surface and logical time in `audit_events`. BP events created by a request store its `correlation_id` and `wd-external-request-id`. Outbox events carry no request IDs in the §8.1 payload (SupportFlo contract unchanged); delivery logs do.

---

## 2. Identifier Formats

| Identifier | Format | Example |
|---|---|---|
| WID | 32 lowercase hex | `3aa5550b7fe348b98d7b5741afc65534` |
| Reference ID in native `{ID}` path | `{Type}={value}` (`SRC-WD-031`) | `Employee_ID=EMP-10482` |
| `Employee_ID` / `Contingent_Worker_ID` | tenant-defined | `EMP-10482`, `CW-30011` |
| `Event_ID` / `approval_ref` | tenant-defined | `HR-APP-482` |
| `exit_id` | `exit-{year}-{n}` | `exit-2026-482` |
| `employment_id` | data model §8 | `EMPLOYMENT-10482-IN` |
| `event_id` (canonical) | `evt-{worker digits}-{source_version}` + suffix if needed | `evt-10482-3` |
| `task_id` (canonical) | BP step WID | — |

---

## 3. Authorization Model (runtime)

Each runtime call is checked in this order: token valid → tenant active → **domain permission** for the operation → **contextual visibility** (constrained ISSG org scope) → **BP policy** for BP mutations. Permission failures:

| Failure | Native REST | SOAP | Canonical |
|---|---|---|---|
| Missing/invalid token | 401 `{"error":"invalid_token"}` | HTTP 500 `Client.authenticationError` | 401 `SIM-UNAUTHENTICATED` |
| Domain permission missing | 403 `S`-code not evidenced → `SIM-DOMAIN-DENIED` | `Client.validationError` with `Validation_Error/Code=SIM-DOMAIN-DENIED` (Workday's exact message is gated, `SRC-WD-051`) | 403 `PERMISSION_DENIED` |
| Target outside constrained scope / other tenant | 404 (no existence leak) | `Client.validationError` "invalid ID" | 404 `NOT_FOUND` |
| BP policy missing (e.g. rescind) | 400 `A2443` | `Client.validationError` `Code=A2443` | 403 |

Canonical scopes on OAuth clients: `supportflo.exits.read`, `supportflo.workers.read`, `supportflo.events.read`, `supportflo.tasks.write`, `supportflo.sensitive.read` (unredacts exit reason). Native permissions come from the ISU's security groups (`domain_permissions`, `bp_policy_permissions`).

---

## 4. OAuth Contract

### `API-AUTH-01` — `POST /auth/v1/token`

| Item | Specification |
|---|---|
| Purpose | Issue a bearer token for an API client mapped to an ISU (client credentials, `SRC-WD-026`) |
| Request headers | `Authorization: ID <base64(client_id:client_secret)>` (Workday form) **or** `Basic <base64>` when `oauth.accept_basic_client_auth=true`; `Content-Type: application/x-www-form-urlencoded` |
| Body | `grant_type=client_credentials` (required); `tenant_alias=<tenant>` (optional; must match the client's tenant if present); `scope=<space-separated>` (optional; must be subset of client scopes) |
| Also accepted | `client_id` + `client_secret` in body **only** if profile `oauth.accept_body_client_auth=true` (default `false`) |
| 200 response | `{"access_token":"<opaque 43+ chars>","token_type":"Bearer","expires_in":3600,"scope":"supportflo.exits.read …"}` |
| Errors | 400 `{"error":"unsupported_grant_type"}` / `{"error":"invalid_request"}` / `{"error":"invalid_scope"}`; 401 `{"error":"invalid_client"}` (unknown, disabled, wrong secret, wrong scheme) |
| DB | insert `oauth_tokens` (SHA-256 only); audit `TOKEN_ISSUED` (no token value) |
| Token | Opaque random (256-bit, base64url). Expiry default 60 min (`SRC-WD-026`), per client configurable 300–86,400 s. Not refreshable; clients request a new token (AE can cache until `expires_in - 60`). |
| Rate limit | 30 requests / minute / client_id (429 + `Retry-After`) |
| Refresh / auth-code grants | `OUT_OF_SCOPE` for first release |

Example:
```http
POST /auth/v1/token HTTP/1.1
Authorization: ID c3VwcG9ydGZsby1hZTpzM2NyZXQ=
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&tenant_alias=demo-enterprise
```

---

## 5. Canonical SupportFlo Facade (`/v1/workday`)

All canonical endpoints: Bearer token; tenant from token; `X-Correlation-ID` echoed; `X-WDSim-Logical-Time` returned; errors per §1.3; reads are side-effect free (except `api_request_log`).

### `API-CAN-01` — `GET /v1/workday/exits/{exit_id}` (`hr.get_exit`)

| Item | Specification |
|---|---|
| Purpose | Latest exit version and authority + employment checks for Activities 02, 04, 06, 51 |
| Scope | `supportflo.exits.read` (+ `supportflo.sensitive.read` to see `exit_reason`) |
| Path | `exit_id` string, 1–64 |
| Query | `employment_id` (**required**, string) |
| 200 | Schema `CanonicalExit` (below) |
| 404 | unknown exit or not visible; 409 `SIM-EMPLOYMENT-MISMATCH`; 400 missing `employment_id` |
| DB | read only (on-read recompute of status at logical now) |
| Retry | safe |

```json
{
  "schema_version": "1.0",
  "tenant_id": "demo-enterprise",
  "exit_id": "exit-2026-482",
  "source_version": 3,
  "status": "APPROVED",
  "kind": "TERMINATION",
  "exit_type": "RESIGNATION",
  "urgency": "STANDARD",
  "worker_id": "EMP-10482",
  "employment_id": "EMPLOYMENT-10482-IN",
  "effective_at": "2026-12-11T12:30:00Z",
  "effective_timezone": "Asia/Kolkata",
  "effective_basis": "EXACT_APPROVED_INSTANT",
  "termination_date": "2026-12-11",
  "last_day_of_work": "2026-12-11",
  "native_effective_at": "2026-12-11T18:30:01Z",
  "country": "IN",
  "manager_id": "EMP-20001",
  "approval_ref": "HR-APP-482",
  "risk_flag": "ELEVATED",
  "confidentiality": "STANDARD",
  "exit_reason": { "code": "TERM_VOLUNTARY_RESIGNATION", "name": "Resignation", "involuntary": false },
  "authority": {
    "business_process": "TERMINATION",
    "event_wid": "5b1f2c0e9a6d4c1fb7e2d3a4c5b6a798",
    "event_id": "HR-APP-482",
    "bp_status": "SUCCESSFULLY_COMPLETED",
    "completed_at": "2026-12-09T09:30:00Z"
  },
  "employment_checks": {
    "employment_status": "PENDING_END",
    "worker_active_native": true,
    "other_active_employments": [],
    "rehired_after_exit": false,
    "superseded": false
  },
  "workday": { "worker_wid": "3aa5550b7fe348b98d7b5741afc65534", "job_wid": "9c0e…", "position_id": "P-10482-1" },
  "observed_at": "2026-12-11T12:30:02Z"
}
```

Field rules: `status` ∈ data model §5.4; `effective_basis` ∈ `EXACT_APPROVED_INSTANT`, `WORKDAY_NEXT_DAY_RULE`; `exit_reason` is `null` without `supportflo.sensitive.read` or when `confidentiality=RESTRICTED` and the client lacks it; `risk_flag` ∈ `STANDARD`, `ELEVATED`, `HIGH`; `confidentiality` ∈ `STANDARD`, `RESTRICTED`; `urgency` ∈ `STANDARD`, `URGENT`, `EMERGENCY`; `kind` ∈ `TERMINATION`, `CONTRACT_END`, `ADDITIONAL_JOB_END`; `other_active_employments[]` items `{employment_id, is_primary, job_wid, position_id, status}`; `rehired_after_exit` true when a newer job for the same worker exists that started after this exit's `native_effective_at`; `superseded` true when another non-terminal exit exists for the same job (should not happen; integrity flag).

### `API-CAN-02` — `GET /v1/workday/exits/{exit_id}/versions`

Returns `{ "exit_id", "data": [ { "source_version", "change_kind", "termination_date", "last_day_of_work", "effective_at", "exit_type", "urgency", "logical_at" } ] }` ordered by version. Scope `supportflo.exits.read`. 404 if unknown.

### `API-CAN-03` — `GET /v1/workday/workers/{worker_id}`

`worker_id` = `Employee_ID`/`Contingent_Worker_ID`. Scope `supportflo.workers.read`. 200:
```json
{ "worker_id": "EMP-10482", "worker_type": "EMPLOYEE", "display_name": "Rahul Mehta", "work_email": "rahul.mehta@demo-enterprise.example",
  "active": true, "timezone": "Asia/Kolkata", "country": "IN", "manager_id": "EMP-20001",
  "primary_employment_id": "EMPLOYMENT-10482-IN", "supervisory_organization": { "id": "SUP-ITOPS", "name": "IT Operations" },
  "workday": { "worker_wid": "3aa5…" }, "observed_at": "…" }
```

### `API-CAN-04` — `GET /v1/workday/workers/{worker_id}/employments` (SF §14.3)

Query `status` (optional, multi: `ACTIVE`, `PENDING_END`, `ENDED`). 200 `{ "worker_id", "data": [ { "employment_id", "is_primary", "status", "start_date", "end_date", "country", "business_title", "position_id", "job_wid", "supervisory_organization_id", "manager_id", "open_exit_id" } ], "observed_at" }`.

### `API-CAN-05` — `GET /v1/workday/events`

| Item | Specification |
|---|---|
| Purpose | Poll feed of SF §8.1 events (same rows as webhooks) |
| Scope | `supportflo.events.read` |
| Query | `after_sequence` (int ≥ 0, default 0), `limit` (1–500, default 100), `event_type` (multi, optional), `exit_id` (optional) |
| 200 | `{ "data": [ { "sequence": 17, "event": { …exact SF §8.1 object… } } ], "next_after_sequence": 17, "has_more": false }` |
| Semantics | Only events with `available_at <= logical now` are returned (delivery-delay rule applies to polling too); ordered by `sequence`; at-least-once — consumers dedupe by `event_id` and order by `(exit_id, source_version)` |
| Errors | 400 invalid cursor; 503 when `SERVICE_UNAVAILABLE` fault active (`T17`) |

### `API-CAN-06` — `GET /v1/workday/workers/{worker_id}/pending-tasks`

Steps in `AWAITING_ACTION` that are **assigned to** the worker (Activity 34 discovery; `SIMULATOR_SPECIFIC` cross-worker view, because native `eventSteps` only lists the caller's own steps, `SRC-WD-042`, `SRC-WD-043`). Scope `supportflo.workers.read`. 200 `{ "worker_id", "data": [ { "task_id", "event_wid", "event_id", "business_process", "subject_worker_id", "step_type", "step_name", "due_date", "created_at", "assignees": [ "EMP-10482" ], "reassignable": true } ] }`.

### `API-CAN-07` — `POST /v1/workday/tasks/{task_id}/reassign`

| Item | Specification |
|---|---|
| Scope | `supportflo.tasks.write`; ISU also needs BP policy `REASSIGN` on the task's BP type |
| Headers | `Idempotency-Key` (required) |
| Body | `{ "from_worker_id": "EMP-10482", "to_worker_id": "EMP-20002", "reason": "Exit EMP-10482 (exit-2026-482)", "expected_event_wid": "…" }` — all required except `expected_event_wid` |
| 200 | `{ "result_code": "COMPLETED" | "ALREADY_IN_DESIRED_STATE", "task_id", "assignees": ["EMP-20002"], "operation_id": "op-…", "observed_at" }` |
| Errors | 404 task; 409 `SIM-TASK-NOT-AWAITING` / `SIM-CONFLICT-STALE`; 422 `SIM-ASSIGNEE-LACKS-ROLE`; 403 |
| DB | `bp_step_assignees` (deactivate from, add to), `bp_event_history` `REASSIGNED`, audit |
| Equivalent native | `POST /businessProcess/v1/eventSteps/{ID}/reassign` (`API-WD-BP-10`) |

### `API-CAN-08` — `GET /v1/workday/workers/{worker_id}/account`

200 `{ "worker_id", "user_name", "state": "ENABLED"|"DISABLED"|"EXPIRED", "account_disabled": false, "account_expires_at": "2026-12-11T12:30:00Z", "last_changed_by_event_id": "HR-APP-482", "observed_at" }`. 404 if worker has no account.

### `API-CAN-09` — `GET /v1/workday/roster/changes`

Query `since` (UTC instant, required), `limit`, `offset`. 200 `{ "since", "until", "data": [ { "worker_id", "change": "EXIT_APPROVED|EXIT_UPDATED|EXIT_RESCINDED|EMPLOYMENT_ENDED|EMPLOYMENT_REACTIVATED|ACCOUNT_CHANGED", "employment_id", "exit_id", "logical_at" } ], "total" }`. Source: `termination_versions`, `worker_jobs` transitions, account changes.

### `API-CAN-10` — `GET /v1/workday/workers/{worker_id}/direct-reports`

200 `{ "worker_id", "manages_organizations": [ { "id": "SUP-ITOPS", "name" } ], "data": [ { "worker_id", "display_name", "employment_id" } ] }`.

### `API-CAN-11` — `POST /v1/workday/workers/{worker_id}/manager-role-transfers`

| Item | Specification |
|---|---|
| Purpose | Activity 34 "reporting responsibilities": move the manager role of organizations managed by the departing worker to an authorised successor |
| Classification | `SIMULATOR_SPECIFIC`. Native equivalent `Staffing.Assign_Roles` is `FUTURE_ENHANCEMENT` |
| Scope | `supportflo.tasks.write`; ISU group needs synthetic domain `SIM: Organization Roles` `Modify` |
| Headers | `Idempotency-Key` required |
| Body | `{ "organization_ids": ["SUP-ITOPS"], "successor_worker_id": "EMP-20002", "effective_date": "2026-12-11", "reason": "…" }` |
| 200 | `{ "result_code": "COMPLETED"|"ALREADY_IN_DESIRED_STATE", "transfers": [ { "organization_id", "from_worker_id", "to_worker_id" } ], "observed_at" }` |
| Errors | 404; 409 org not managed by worker; 422 successor inactive |
| DB | `supervisory_organizations.manager_worker_id`, audit; does **not** reassign BP steps (use `API-CAN-07`) |

### `API-CAN-WH-01` — Outbound webhook (simulator → subscriber)

| Item | Specification |
|---|---|
| Method / URL | `POST {webhook_subscriptions.url}` |
| Body | Exact SF §8.1 object (`schema_version`, `tenant_id`, `source="workday-sim"`, `event_id`, `exit_id`, `source_version`, `event_type`, `occurred_at`, `worker_id`, `employment_id`, `exit_type`, `effective_at`, `effective_timezone`, `country`, `manager_id`, `approval_ref`, `risk_flag`, `confidentiality`) |
| Headers | `Content-Type: application/json`; `X-WDSim-Event-Id`; `X-WDSim-Delivery-Id`; `X-WDSim-Attempt`; `X-WDSim-Timestamp` (unix seconds); `X-WDSim-Signature: v1=<hex HMAC-SHA256(secret, timestamp + "." + raw_body)>` |
| Success | Any 2xx within 10 s |
| Retry | Non-2xx/timeout → backoff `[5, 15, 45, 120, 300]` s (subscription-configurable), max 6 attempts, then `GAVE_UP` (visible in console, reconciliation finding) |
| Ordering | Per `exit_id` in `source_version` order: delivery of version *n+1* waits until *n* succeeded or gave up |
| Delay | `available_at = occurred_at + delay` per profile: `IMMEDIATE` (0), `ORCHESTRATE_DELAY` (configurable s), `STATUS_CHANGE_SCHEDULED` (rescind/correct events +15 min, `SRC-WD-018`) |

---

## 6. Native Workday REST Subset

Common to all: Bearer token; tenant from token; native error model (§1.3); `limit/offset` per §1.5; `effectiveAsOfDay` / `effectiveAsOfMoment` accepted on reads — **as-of evaluation is supported only for worker/job status and event status** (other fields return current values; documented limitation). Instance references use `INSTANCE_MODEL_REFERENCE = {id*, descriptor, href}`.

### 6.1 `staffing/v7`

| API ID | Operation | Domain (spec) | Params | 200 body |
|---|---|---|---|---|
| `API-WD-STF-01` | `GET /staffing/v7/workers` | `Worker Data: Public Worker Reports` (+ `FLW Service`, `Self-Service: Current Staffing Information`) | `limit`, `offset`, `search`, `email`, `includeTerminatedWorkers` (bool, default false), `filterByOrgVisibility`, `effectiveAsOfDay`, `effectiveAsOfMoment` | `{total, data[workerData]}` |
| `API-WD-STF-02` | `GET /staffing/v7/workers/{ID}` | same | `ID` = WID or `Employee_ID=…`/`Contingent_Worker_ID=…` | `workerData` |
| `API-WD-STF-03` | `GET /staffing/v7/jobs` | `Worker Position: View` | `limit`, `offset`, `effectiveAs*` | `{total, data[jobData]}` |
| `API-WD-STF-04` | `GET /staffing/v7/jobs/{ID}` | `Worker Position: View` | `ID` = job WID | `jobData` |

`workerData` (fields implemented; others from the spec are omitted, not null-faked):
```json
{ "id": "3aa5550b7fe348b98d7b5741afc65534", "descriptor": "Rahul Mehta", "workerId": "EMP-10482",
  "workerType": { "id": "…", "descriptor": "Employee" },
  "person": { "id": "<person_wid>", "email": "rahul.mehta@demo-enterprise.example", "phone": "+91-…" },
  "primaryJob": { "id": "<job_wid>", "descriptor": "Senior Manager, IT Operations", "Position_ID": "P-10482-1",
    "businessTitle": "Senior Manager, IT Operations",
    "jobType": { "descriptor": "Regular", "Job_Type_Name_ID": "Regular" },
    "jobProfile": { "id": "…", "descriptor": "IT Operations Manager", "Job_Profile_ID": "JP-ITOPS-MGR" },
    "location": { "id": "…", "descriptor": "Pune", "Location_ID": "LOC-PUNE", "country": { "id": "…", "descriptor": "India" } },
    "supervisoryOrganization": { "id": "…", "descriptor": "IT Operations", "Organization_Reference_ID": "SUP-ITOPS" } },
  "additionalJobs": [] }
```
Rules: terminated workers excluded from `GET /workers` unless `includeTerminatedWorkers=true`; `GET /workers/{ID}` returns terminated workers (Workday keeps them, `SRC-WD-044`); `primaryJob` absent when no active/pending job; no termination date/reason in REST (`SRC-WD-007` — use SOAP or `businessProcess/v1`). `jobData` = `{id, descriptor, Position_ID, businessTitle, jobType, jobProfile, location, supervisoryOrganization, worker{id, descriptor}}` (`nextPayPeriodStartDate` omitted).

### 6.2 `common/v1`

| API ID | Operation | Domain (spec) | 200 body |
|---|---|---|---|
| `API-WD-COM-01` | `GET /common/v1/workers/{ID}` | `Worker Data: Public Worker Reports` | `workerProfile`: `{id, descriptor, href, primaryWorkEmail, primaryWorkPhone, businessTitle, isManager, location{id,descriptor,href}, primarySupervisoryOrganization{…}, yearsOfService, supervisoryOrganizationsManaged (url)}` (`dateOfBirth`, `primaryWorkAddressText` omitted — not seeded) |
| `API-WD-COM-02` | `GET /common/v1/workers/{ID}/directReports` | `Reports: Manager` | `{total, data[workerSummary{id, descriptor, href, businessTitle, isManager, primaryWorkEmail, primaryWorkPhone, primarySupervisoryOrganization}]}` |
| `API-WD-COM-03` | `GET /common/v1/supervisoryOrganizations/{ID}` | `Reports: Organization` | `supervisoryOrganizationSummary{id, descriptor, href, name, code, manager{id,descriptor,href}, workers (url)}` |

`common/v1` `{ID}` accepts WID only (spec text says "The Workday ID of the resource").

### 6.3 `businessProcess/v1`

Domains (spec): `Core Navigation`, `Public Business Processes` + BP policy (`VIEW` for reads; specific action for mutations). Events are visible only if the caller's groups have `VIEW` on that BP type and the subject worker is in scope.

| API ID | Operation | Params / body | 2xx | Errors / rules |
|---|---|---|---|---|
| `API-WD-BP-01` | `GET /events` | `worker` (one; else empty collection), `businessProcess[]` (type WIDs), `status[]`, `initiatedOnOrAfter/Before`, `completedOnOrAfter/Before`, `initiator[]`, `limit`, `offset` | 200 `{total, data[eventDetails]}` | 400 bad dates |
| `API-WD-BP-02` | `GET /events/{ID}` | `ID` = event WID or `Event_ID=HR-APP-482` | 200 `eventDetails` | 404 |
| `API-WD-BP-03` | `GET /events/{ID}/inProgressSteps` | `limit`, `offset` | 200 `{total, data[stepsInProgressView{id, descriptor, status, awaitingPersons[{id,descriptor}], creationDate, dueDate, order, anonymous:false, businessProcessStep{id,descriptor}}]}` | 404 |
| `API-WD-BP-04` | `GET /events/{ID}/completedSteps` | `limit`, `offset` | 200 `{total, data[completedStepsView{id, descriptor, order, status, event, creationDate, completedDate, completedByPerson, comments[{commentDate, person, comment}], dueDate}]}` | 404 |
| `API-WD-BP-05` | `GET /events/{ID}/remainingSteps` | `limit`, `offset` | 200 `{total, data[remainingStepView{id, descriptor, step, order, stepType, completionStep, dueDate, groups[{id,descriptor}]}]}` | 404 |
| `API-WD-BP-06` | `POST /events/{ID}/cancel` | body `businessProcessEventAction{comment}` | 201 `{id, descriptor, comment, status:"Canceled"}` | `CANCEL` policy; 400 if not in progress |
| `API-WD-BP-07` | `POST /events/{ID}/rescind` | body `{comment}` | 201 `{id, descriptor, comment, status:"Rescinded"}` | 400 `A219` not completed / `A2444` not rescindable / `A2443` no permission |
| `API-WD-BP-08` | `GET /eventSteps` | `businessProcess[]`, `stepType[]`, `createdOnOrAfter/Before`, `dueDateOnOrAfter/Before`, `limit`, `offset` | 200 `{total, data[eventStepsSummary]}` — steps awaiting the **processing person** (caller's groups) | — |
| `API-WD-BP-09` | `GET /eventSteps/{ID}` | — | 200 `eventStepsView` | 404 if caller cannot view event (spec) |
| `API-WD-BP-10` | `POST /eventSteps/{ID}/reassign` | `{addAssignees[{id}], removeAssignees[{id}], comment, awaitingRoles?}` (`id` = worker WID) | 201 echo with resulting assignees | `REASSIGN` policy; 400 assignee lacks role; DocuSign-type steps not modelled |
| `API-WD-BP-11` | `POST /eventSteps/{ID}/approve` | `{comment}` | 201 `{id, descriptor, comment, eventStatus{id,descriptor}}` | caller must be assignee; 400 not awaiting |
| `API-WD-BP-12` | `POST /eventSteps/{ID}/deny` | `{comment, stepAction?}` | 201 `{id, descriptor, comment, eventStatus}` | approval steps only |
| `API-WD-BP-13` | `POST /eventSteps/{ID}/sendBack` | `{reason*, to*{id}}` (`to.id` = earlier step WID from `completedSteps`) | 201 echo | 400 invalid `to` |

`eventDetails`:
```json
{ "id": "5b1f…", "descriptor": "Termination: Rahul Mehta (EMP-10482)",
  "overallBusinessProcess": { "id": "<bp type wid>", "descriptor": "Termination" },
  "status": { "id": "<status wid>", "descriptor": "Successfully Completed" },
  "for": { "id": "3aa5…", "descriptor": "Rahul Mehta" },
  "initiator": { "id": "…", "descriptor": "ISU_SupportFlo_AE" },
  "effectiveDate": "2026-12-11", "creationDate": "2026-12-09", "dueDate": "2026-12-10",
  "completedDate": "2026-12-09T09:30:00.000Z", "subBusinessProcesses": [] }
```
DB effects of mutations: see data model §5.1 transition table. All mutations write `bp_event_history` and audit; rescind writes outbox `EXIT_RESCINDED`.

### 6.4 `wql/v1` (restricted subset)

| API ID | Operation | Request | Response |
|---|---|---|---|
| `API-WD-WQL-01` | `GET /wql/v1/data?query=…&limit=&offset=` | `query` ≤ 2,048 chars | 200 `{ "total": n, "data": [ {<selected fields>} ] }` |
| `API-WD-WQL-02` | `POST /wql/v1/data?limit=&offset=` | `{ "query": "…" }` | 200 same (see note) |

Domain: `Workday Query Language` (spec). Grammar (simulator-defined, case-insensitive keywords):
```
SELECT field[, field…] FROM allWorkers [WHERE cond [AND cond]…] [LIMIT n]
cond := field = 'text' | field = true|false | field IN ('a','b') | field >= 'YYYY-MM-DD' | field <= 'YYYY-MM-DD'
```
Fields of simulator data source `allWorkers` (**names are simulator-defined; real WQL field aliases are tenant/data-source specific**): `workdayID`, `employeeID`, `worker` (descriptor), `workerType`, `active`, `hireDate`, `terminationDate`, `primaryPositionID`, `supervisoryOrganization`, `managerEmployeeID`, `hasAdditionalJobs`, `pendingTerminationEventID`. Limits: `limit` max 10,000; total result ≤ 1,000,000 (`SRC-WD-028`, `SRC-WD-060`); `offset=0` always re-executes (no 30-min cache emulation beyond that). Unknown data source/field/syntax → 400 `{"error":"Invalid WQL query", "errors":[{"error":"…", "code":"SIM-WQL-SYNTAX", "field":"query"}]}`.
Note: the archived OAS lists `201` with an `adhocQuery` echo for `POST /data`, which conflicts with the WQL guide describing data results. The simulator returns `200` with data; real-tenant status code is `UNVERIFIED`.

---

## 7. Native SOAP Subset (WWS `v47.1`)

### 7.1 Transport

| Item | Specification |
|---|---|
| Endpoint | `POST /ccx/service/{tenant_alias}/{Staffing|Human_Resources|Integrations}/v47.1` (`SRC-WD-030`) |
| WSDL | `GET /ccx/service/{tenant_alias}/{Service}/v47.1?wsdl` → generated subset WSDL (implemented operations + type closure from archived WSDL; `soap:address` rewritten to simulator host) |
| SOAP version | 1.1 only (WSDL binding namespace `http://schemas.xmlsoap.org/wsdl/soap/`, document style). SOAP 1.2 content type → HTTP 500 `Client` fault `SIM-SOAP-VERSION-UNSUPPORTED` |
| Content-Type | `text/xml; charset=utf-8` |
| SOAPAction | Not required — the WSDL binding declares no `soapAction`; the operation is chosen from the Body root element. Header is ignored if present. |
| Version | Path version must be `v47.1`; request root `wd:version` attribute, if present, must be `v47.1` (fixed value in WSDL); otherwise `Client.validationError` |
| Max body | 10 MiB (Import: 25 MiB); larger → HTTP 413 |
| Parser | `lxml` with `resolve_entities=False`, `no_network=True`, DTDs forbidden, `huge_tree=False` |
| Validation | Request Body element validated against the archived XSD type (compiled once at startup from the WSDL `<xsd:schema>`); schema errors → `Client.validationError` with `Xpath` |

### 7.2 Namespaces and envelope

| Prefix | URI |
|---|---|
| `soapenv` / `SOAP-ENV` | `http://schemas.xmlsoap.org/soap/envelope/` |
| `wd` | `urn:com.workday/bsvc` (element namespace for all request/response elements) |
| `wsse` | `http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd` |

### 7.3 Authentication

1. **WS-Security UsernameToken** (`SRC-WD-025`): `wsse:Security/wsse:UsernameToken/wsse:Username` = `{isu_user}@{tenant_alias}`; `wsse:Password` with `Type="…#PasswordText"`. PasswordDigest and nonce/created are **not** supported (fault `SIM-WSSE-DIGEST-UNSUPPORTED`). Missing `@tenant` → `SOAP-ENV:Server.error` "Customer id was not specified" (`SRC-WD-025`). Wrong password/unknown user/disabled ISU → `SOAP-ENV:Client.authenticationError`. Tenant in username must equal `{tenant_alias}` in the path.
2. **Bearer token** in HTTP `Authorization` (`SRC-WD-026`) — the token's ISU is the caller; any `wsse:Security` header is then ignored.
3. Permissions: SOAP `Get`/`Put` on the operation's domain (`SRC-WD-013`) + BP policy for BP mutations. ISU-initiated `Terminate_Employee` skips initiation-step validations (`SRC-WD-044`) — implemented as: definition steps flagged `initiation_validation` are not evaluated for ISU callers.

Request skeleton:
```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:wd="urn:com.workday/bsvc">
  <soapenv:Header>
    <wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
      <wsse:UsernameToken>
        <wsse:Username>ISU_SupportFlo_AE@demo-enterprise</wsse:Username>
        <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">********</wsse:Password>
      </wsse:UsernameToken>
    </wsse:Security>
  </soapenv:Header>
  <soapenv:Body> <!-- operation request element --> </soapenv:Body>
</soapenv:Envelope>
```

### 7.4 Operation table

| API ID | Service.Operation | Request root (type) | Response root (type) | Permission | Sync/async |
|---|---|---|---|---|---|
| `API-SOAP-STF-01` | `Staffing.Terminate_Employee` | `Terminate_Employee_Request` (`Terminate_Employee_RequestType`) | `Terminate_Employee_Event_Response` (`Event_Reference`) | `Put` + BP `INITIATE` (TERMINATION) | Returns on BP creation; BP continues asynchronously |
| `API-SOAP-STF-02` | `Staffing.Import_Terminate_Employee` | `Import_Terminate_Employee_Request` (0..n `Terminate_Employee_Information_HV`) | `Put_Import_Process_Response` (`Import_Process_Reference`, `Header_Instance_Reference`) | `Put` + BP `INITIATE` | Async import |
| `API-SOAP-STF-03` | `Staffing.End_Contingent_Worker_Contract` | `End_Contingent_Worker_Contract_Request` | `End_Contingent_Worker_Contract_Response` (`Event_Reference`) | `Put` + BP `INITIATE` (END_CONTINGENT_WORKER_CONTRACT) | as STF-01 |
| `API-SOAP-HR-01` | `Human_Resources.Get_Workers` | `Get_Workers_Request` | `Get_Workers_Response` | `Get` on `Worker Data: Public Worker Reports` + `Worker Data: Workers` (`SRC-WD-037`) | sync |
| `API-SOAP-HR-02` | `Human_Resources.Get_Workday_Account` | `Get_Workday_Account_Request` | `Get_Workday_Account_Response` | `Get` (synthetic domain `SIM: Workday Accounts`) | sync |
| `API-SOAP-HR-03` | `Human_Resources.Update_Workday_Account` | `Workday_Account_for_Worker_Update` | empty output message (no response element in WSDL) → empty `soapenv:Body` | `Put` (synthetic domain `SIM: Workday Accounts`) | sync |
| `API-SOAP-INT-01` | `Integrations.Get_Event_Detail` | `Get_Event_Details_Request` | `Get_Event_Details_Response` | `Get` + BP `VIEW` | sync |
| `API-SOAP-INT-02` | `Integrations.Cancel_Business_Process` | `Cancel_Business_Process_Request` | `Cancel_Business_Process_Response` (`Event_Reference`) | BP `CANCEL` | sync |
| `API-SOAP-INT-03` | `Integrations.Rescind_Business_Process` | `Rescind_Business_Process_Request` | `Rescind_Business_Process_Response` (`Event_Reference`) | BP `RESCIND` | sync |
| `API-SOAP-INT-04` | `Integrations.Reassign_Business_Process_Step` | `Reassign_Business_Process_Step_Request` | `Reassign_Business_Process_Step_Response` (`Event_Record_Reference`) | BP `REASSIGN` | sync |
| `API-SOAP-INT-05` | `Integrations.Get_Import_Processes` | `Get_Import_Processes_Request` | `Get_Import_Processes_Response` | `Get` | sync |
| `API-SOAP-INT-06` | `Integrations.Get_Import_Process_Messages` | `Get_Import_Process_Messages_Request` | `Get_Import_Process_Messages_Response` | `Get` | sync |

### 7.5 `Terminate_Employee` (`API-SOAP-STF-01`)

Implemented request elements (others in the XSD are **accepted and ignored** with an audit note, except sub-processes that would change unsupported domains, which are ignored):

| XPath (relative to `Terminate_Employee_Request`) | Card. | Use |
|---|---|---|
| `Business_Process_Parameters/Auto_Complete` | 0..1 | If `true` and definition allows → event completes immediately |
| `Business_Process_Parameters/Run_Now` | 0..1 | Accepted (no effect; processing is immediate) |
| `Business_Process_Parameters/Comment_Data/Comment` | 0..1 | Stored in history |
| `Terminate_Employee_Data/Employee_Reference/ID[@wd:type='WID'|'Employee_ID']` | 1..1 | Worker |
| `Terminate_Employee_Data/Termination_Date` | 1..1 | `xsd:date` |
| `…/Terminate_Event_Data/Primary_Reason_Reference/ID[@wd:type='Termination_Subcategory_ID'|'WID'|'Event_Classification_Subcategory_ID']` | 1..1 | Reason (tenant-configured values) |
| `…/Terminate_Event_Data/Secondary_Reason_Reference` | 0..n | Stored |
| `…/Terminate_Event_Data/Last_Day_of_Work` | 0..1 | Stored |
| `…/Terminate_Event_Data/Notification_Date`, `Resignation_Date`, `Pay_Through_Date` | 0..1 | Stored (display only) |
| `…/Terminate_Event_Data/Regrettable_Reference`, `Eligible_for_Hire_Reference` (`Yes_No_Type_ID`) | 0..1 | Stored |
| `…/Terminate_Event_Data/Close_Position` | 0..1 | Position → `CLOSED` on effective |
| `…/Terminate_Event_Data/Job_Overlap_Allowed` | 0..1 | Stored |
| `Terminate_Employee_Data/End_Additional_Job_Sub_Process` | 0..n | **Not supported** in first release → `Client.validationError` `SIM-SOAP-SUBPROCESS-UNSUPPORTED` (prevents silent partial behaviour) |

Behaviour: the job ended is the worker's **primary job**; additional jobs remain active (worker stays active if any remain). Validation faults: worker not found/not visible; worker inactive; worker is a contingent worker (`SIM-VAL-WORKER-TYPE`); pending termination exists (`SIM-VAL-PENDING-TERMINATION`); reason not configured/not applicable; `Termination_Date` earlier than hire date. **DB**: `terminations` v1, `bp_events`, steps, history, audit; if auto-completed also the completion side effects.

Response:
```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <wd:Terminate_Employee_Event_Response xmlns:wd="urn:com.workday/bsvc" wd:version="v47.1">
      <wd:Event_Reference wd:Descriptor="Termination: Rahul Mehta (EMP-10482)">
        <wd:ID wd:type="WID">5b1f2c0e9a6d4c1fb7e2d3a4c5b6a798</wd:ID>
      </wd:Event_Reference>
    </wd:Terminate_Employee_Event_Response>
  </soapenv:Body>
</soapenv:Envelope>
```
The response proves **submission only**. Clients track completion with `API-SOAP-INT-01` or `API-WD-BP-02`.

### 7.6 `Import_Terminate_Employee` (`API-SOAP-STF-02`)

- Request: 1–5,000 `Terminate_Employee_Information_HV` items (each `Terminate_Employee_Request_HVType` = `Business_Process_Parameters` + `Terminate_Employee_Data`). 0 items → `Client.validationError`.
- Synchronous part: envelope/XSD validation, auth, size; creates `import_processes` (`QUEUED`) and `import_items`; returns immediately:
```xml
<wd:Put_Import_Process_Response xmlns:wd="urn:com.workday/bsvc" wd:version="v47.1">
  <wd:Import_Process_Reference><wd:ID wd:type="WID">a1b2…</wd:ID></wd:Import_Process_Reference>
  <wd:Header_Instance_Reference><wd:ID wd:type="WID">c3d4…</wd:ID></wd:Header_Instance_Reference>
</wd:Put_Import_Process_Response>
```
- Asynchronous part (worker process): items processed in chunks of `profile.bulk.chunk_size` (default 25) with `profile.bulk.item_delay_ms`; each item runs the same `TerminationService.initiate` as STF-01; failures become `import_messages` (`ERROR`) and `import_items.status=FAILED`; per-item faults via `fault_rules` (`surface=IMPORT_ITEM`). Header `x-bulk-processing-mode-override` (`SRC-WD-044`) is accepted and logged; it only changes chunk concurrency (`serial` → 1).
- Optional `X-Validate-Only: 1` → validates all items synchronously, persists nothing, returns no import reference (`Client.validationError` lists failures if any).

### 7.7 Other operations — implemented elements

| Operation | Request elements implemented | Response content |
|---|---|---|
| `End_Contingent_Worker_Contract` | `Contingent_Worker_Reference/ID` (`WID`/`Contingent_Worker_ID`), `Contract_End_Date`, `End_Contract_Event_Data/{Last_Day_of_Work, Primary_Reason_Reference, Secondary_Reason_Reference, Regrettable_Reference, Close_Position}`, `Business_Process_Parameters` | `Event_Reference/ID[@type=WID]` |
| `Get_Workers` | `Request_References/Worker_Reference/ID` (`WID`, `Employee_ID`, `Contingent_Worker_ID`); `Request_Criteria/{Exclude_Inactive_Workers, Exclude_Employees, Exclude_Contingent_Workers, Organization_Reference, Transaction_Log_Criteria_Data (Updated_From/Through, Effective_From/Through)}`; `Response_Filter/{As_Of_Effective_Date, As_Of_Entry_DateTime, Page, Count}`; `Response_Group/{Include_Reference, Include_Personal_Information, Include_Employment_Information, Include_Additional_Jobs, Include_Organizations, Include_User_Account, Include_Transaction_Log_Data}` | `Response_Results{Total_Results, Total_Pages, Page_Results, Page}`; `Response_Data/Worker[]` with `Worker_Reference`, `Worker_Data{Worker_ID, User_ID, Personal_Data/Name_Data (legal name), Employment_Data/{Worker_Job_Data[@Primary_Job]/Position_Data (Position_ID, Business_Title, Job_Profile, Location), Worker_Status_Data{Active, Hire_Date, Original_Hire_Date, End_Employment_Date, Termination_Status_Data{Terminated, Termination_Date, Termination_Category, Termination_Reason, Involuntary_Termination, Eligible_For_Rehire_Reference}}}, Organization_Data (supervisory), User_Account_Data{User_Name, Account_Disabled, Account_Expiration_Date}, Transaction_Log_Entry_Data, Transaction_Log_Corrected_And_Rescinded_Data}`. Unimplemented response groups are omitted. Exact child element names are taken from the archived XSD at implementation time and enforced by XSD validation of responses in tests. |
| `Get_Workday_Account` | worker reference(s) | account data (`User_Name`, `Account_Disabled`, `Account_Expiration_Date`) per XSD |
| `Update_Workday_Account` | `Worker_Reference`, `Workday_Account_for_Worker_Data/{User_Name (must match existing), Account_Disabled, Account_Expiration_Date}`; password and MFA elements **rejected** (`SIM-SOAP-FIELD-UNSUPPORTED`) | empty Body |
| `Get_Event_Detail` | `Request_References/Event_Reference/ID` (`WID`, `Event_ID`) 1..n | event data: state, target, creation date, process history, remaining steps (per XSD `Event_Response_DataType`) |
| `Cancel_Business_Process` | `Event_Reference/ID`; `Cancel_Business_Process_Data/{Comment, Suppress_Notifications}` | `Event_Reference`; fault if current step `is_participation` (`SRC-WD-045`) |
| `Rescind_Business_Process` | `Event_Reference/ID`; `Rescind_Business_Process_Data/{Comment, Suppress_Notifications}` | `Event_Reference`; faults `A219`/`A2444`/`A2443` in `Validation_Error/Code` |
| `Reassign_Business_Process_Step` | `Event_Record_Reference/ID` (`WID`/`IID` of the step), `Reassign_Business_Process_Step_Data/{Reassign_To_Reference (Employee_ID/WID), Reassign_From_Reference, Reason}` | `Event_Record_Reference` |
| `Get_Import_Processes` | `Request_References/Import_Process_Reference/ID` (`WID`) | `Import_Process_Data{Process_Description, Process_Completed_DateTime, Import_Header_Reference, Status_Reference, Has_Messages, Validate_Only}` |
| `Get_Import_Process_Messages` | import reference (+ paging) | messages per XSD |

### 7.8 Date/time serialisation (SOAP)

`xsd:date` fields as `YYYY-MM-DD` (no offset). `xsd:dateTime` output in profile zone `soap_datetime_zone` (default `America/Los_Angeles`, `SRC-WD-033`, `SRC-WD-062`) with explicit offset, e.g. `2026-12-11T04:30:00.000-08:00`. Input `xsd:dateTime` with offset is normalised to UTC; without offset it is interpreted in `soap_datetime_zone`.

### 7.9 SOAP faults

All faults: **HTTP 500**, SOAP 1.1 fault (`SRC-WD-025`). Detail elements are those defined in the WSDL (`Validation_Fault/Validation_Error{Message, Detail_Message, Xpath, Code}`, `Processing_Fault{Detail_Message, Code}`).

| Case | `faultcode` | Detail |
|---|---|---|
| Bad credentials / unknown ISU / disabled | `SOAP-ENV:Client.authenticationError` | none |
| Username without `@tenant` | `SOAP-ENV:Server.error` | `Processing_Fault` "Customer id was not specified" |
| XSD / business validation | `SOAP-ENV:Client.validationError` | `Validation_Fault/Validation_Error` (one per error) |
| Unsupported operation / version / SOAP 1.2 | `SOAP-ENV:Client.validationError` | `Code = SIM-SOAP-*` |
| Injected server fault / throttling | `SOAP-ENV:Server.error` | `Processing_Fault` |

```xml
<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://schemas.xmlsoap.org/soap/envelope/">
  <SOAP-ENV:Body>
    <SOAP-ENV:Fault xmlns:wd="urn:com.workday/bsvc">
      <faultcode>SOAP-ENV:Client.validationError</faultcode>
      <faultstring>Validation error occurred. The worker already has a pending termination.</faultstring>
      <detail>
        <wd:Validation_Fault>
          <wd:Validation_Error>
            <wd:Message>The worker already has a pending termination.</wd:Message>
            <wd:Detail_Message>Termination HR-APP-482 is In Progress for EMP-10482.</wd:Detail_Message>
            <wd:Xpath>/wd:Terminate_Employee_Request[1]/wd:Terminate_Employee_Data[1]/wd:Employee_Reference[1]</wd:Xpath>
            <wd:Code>SIM-VAL-PENDING-TERMINATION</wd:Code>
          </wd:Validation_Error>
        </wd:Validation_Fault>
      </detail>
    </SOAP-ENV:Fault>
  </SOAP-ENV:Body>
</SOAP-ENV:Envelope>
```
Message texts are simulator-authored (real Workday wording is not in the public evidence) — only the structure is spec-derived.

### 7.10 Long-running tracking pattern (documented for AE)

1. `Terminate_Employee` → store `Event_Reference/ID`.
2. Poll `Get_Event_Detail` or `GET /businessProcess/v1/events/{WID}` with backoff until status ∈ {`Successfully Completed`, `Denied`, `Canceled`, `Rescinded`}.
3. For bulk: `Import_Terminate_Employee` → poll `Get_Import_Processes` until terminal → `Get_Import_Process_Messages` for failures → per-worker `GET /businessProcess/v1/events?worker=…`.
4. Never report "terminated" from step 1 or step 3 alone.

---

## 8. Console API (`/console/v1`) — browser only

Auth: session cookie `wdsim_session` (HttpOnly, Secure in prod-like, SameSite=Strict) + `X-CSRF-Token` on mutations; roles per [`WORKDAY_SIMULATOR_SECURITY_ARCHITECTURE.md`](./WORKDAY_SIMULATOR_SECURITY_ARCHITECTURE.md) §6. Tenant selected by header `X-WDSim-Tenant` (must be in the user's `tenant_ids`). JSON shapes are defined in the OpenAPI file (`Console*` schemas). Every mutation requires `Idempotency-Key`, writes audit, and goes through the same services as runtime APIs.

| API ID | Method + path | Purpose | Roles |
|---|---|---|---|
| `API-CON-01` | `POST /console/v1/auth/login` | Username/password → session | public |
| `API-CON-02` | `POST /console/v1/auth/logout` | End session | any |
| `API-CON-03` | `GET /console/v1/auth/session` | Current user, roles, tenants, CSRF token | any |
| `API-CON-10` | `GET /console/v1/dashboard/summary` | Counts: active workers, pending terminations, BP in progress, events pending delivery, imports running, clock | any |
| `API-CON-11` | `GET /console/v1/workers` | Search/filter/paginate | any |
| `API-CON-12` | `GET /console/v1/workers/{wid}` | Worker overview | any (sensitive fields per role) |
| `API-CON-13` | `GET /console/v1/workers/{wid}/jobs` | Employments and jobs | any |
| `API-CON-14` | `GET /console/v1/workers/{wid}/terminations` | Termination history with versions | `HR_*`, `AUDITOR` |
| `API-CON-15` | `GET /console/v1/workers/{wid}/business-processes` | BP history | any |
| `API-CON-16` | `GET /console/v1/workers/{wid}/audit` | Worker audit trail | `AUDITOR`, `HR_ADMIN` |
| `API-CON-17` | `GET /console/v1/supervisory-organizations` | Org tree | any |
| `API-CON-18` | `GET /console/v1/supervisory-organizations/{wid}` | Org detail + members | any |
| `API-CON-20` | `POST /console/v1/terminations` | Initiate termination / contract end (same service as SOAP) | `HR_PARTNER`, `HR_ADMIN` |
| `API-CON-21` | `GET /console/v1/terminations` | List with status filters | `HR_*`, `AUDITOR` |
| `API-CON-22` | `GET /console/v1/terminations/{exit_id}` | Detail incl. canonical projection | `HR_*`, `AUDITOR` |
| `API-CON-23` | `POST /console/v1/terminations/{exit_id}/correct` | UI-only Correct Termination (new version, `EXIT_UPDATED`) | `HR_ADMIN` |
| `API-CON-24` | `POST /console/v1/terminations/{exit_id}/rescind` | Rescind | `HR_ADMIN` |
| `API-CON-25` | `POST /console/v1/terminations/{exit_id}/cancel` | Cancel in-progress | `HR_PARTNER`, `HR_ADMIN` |
| `API-CON-26` | `POST /console/v1/workers/{wid}/jobs/{job_wid}/end` | End additional job | `HR_ADMIN` |
| `API-CON-27` | `POST /console/v1/workers/{wid}/rehire` | Rehire (new job + employment) | `HR_ADMIN` |
| `API-CON-30` | `GET /console/v1/business-processes` | BP events list | any |
| `API-CON-31` | `GET /console/v1/business-processes/{event_wid}` | Detail: steps, assignees, history | any |
| `API-CON-32` | `GET /console/v1/tasks` | Approval inbox (`scope=mine|all`) | any (`all` needs `HR_ADMIN`) |
| `API-CON-33` | `POST /console/v1/tasks/{step_wid}/approve` | Approve / complete to-do | assignee (`HR_PARTNER`, `HR_ADMIN`, `MANAGER_PROXY`) |
| `API-CON-34` | `POST /console/v1/tasks/{step_wid}/deny` | Deny | assignee |
| `API-CON-35` | `POST /console/v1/tasks/{step_wid}/send-back` | Send back | assignee |
| `API-CON-36` | `POST /console/v1/tasks/{step_wid}/reassign` | Reassign | `HR_ADMIN` |
| `API-CON-40` | `GET /console/v1/workday-accounts` | List | `SECURITY_ADMIN`, `HR_ADMIN`, `AUDITOR` |
| `API-CON-41` | `GET /console/v1/workday-accounts/{wid}` | Detail | same |
| `API-CON-42` | `POST /console/v1/workday-accounts/{wid}/disable` | Disable | `SECURITY_ADMIN` |
| `API-CON-43` | `POST /console/v1/workday-accounts/{wid}/enable` | Enable | `SECURITY_ADMIN` |
| `API-CON-44` | `PUT /console/v1/workday-accounts/{wid}/expiration` | Set/clear expiration | `SECURITY_ADMIN` |
| `API-CON-50` | `GET /console/v1/integration-events` | Outbox + delivery status | `INTEGRATION_ADMIN`, `AUDITOR` |
| `API-CON-51` | `POST /console/v1/integration-events/{event_id}/redeliver` | Re-queue delivery (same `event_id`) | `INTEGRATION_ADMIN` |
| `API-CON-52` | `GET /console/v1/webhook-subscriptions` | List | `INTEGRATION_ADMIN` |
| `API-CON-53` | `POST /console/v1/webhook-subscriptions` | Create (secret returned once) | `INTEGRATION_ADMIN` |
| `API-CON-54` | `PATCH /console/v1/webhook-subscriptions/{id}` | Update URL/types/enabled | `INTEGRATION_ADMIN` |
| `API-CON-55` | `POST /console/v1/webhook-subscriptions/{id}/rotate-secret` | Rotate (returned once) | `INTEGRATION_ADMIN` |
| `API-CON-56` | `DELETE /console/v1/webhook-subscriptions/{id}` | Delete | `INTEGRATION_ADMIN` |
| `API-CON-60` | `GET /console/v1/imports` | Import processes | `HR_ADMIN`, `INTEGRATION_ADMIN` |
| `API-CON-61` | `GET /console/v1/imports/{wid}` | Detail + counters | same |
| `API-CON-62` | `GET /console/v1/imports/{wid}/items` | Items + messages | same |
| `API-CON-63` | `POST /console/v1/imports` | CSV termination import (multipart; same pipeline as SOAP import) | `HR_ADMIN` |
| `API-CON-70` | `POST /console/v1/reconciliation-runs` | Start run (`run_type`) | `INTEGRATION_ADMIN` |
| `API-CON-71` | `GET /console/v1/reconciliation-runs` | List | `INTEGRATION_ADMIN`, `AUDITOR` |
| `API-CON-72` | `GET /console/v1/reconciliation-runs/{id}` | Detail + findings | same |
| `API-CON-80` | `GET /console/v1/audit-events` | Filtered audit search | `AUDITOR` |
| `API-CON-A01` | `GET /console/v1/admin/scenarios` | Available fixtures + active run | `SCENARIO_ADMIN` |
| `API-CON-A02` | `POST /console/v1/admin/scenarios/{fixture_id}/seed` | Seed (new run) | `SCENARIO_ADMIN` |
| `API-CON-A03` | `POST /console/v1/admin/reset` | Reset tenant (two-step confirm token) | `SCENARIO_ADMIN` |
| `API-CON-A04` | `GET /console/v1/admin/clock` | Clock state | `SCENARIO_ADMIN`, any (read) |
| `API-CON-A05` | `POST /console/v1/admin/clock/advance` | Advance by duration | `SCENARIO_ADMIN` |
| `API-CON-A06` | `POST /console/v1/admin/clock/set` | Set to instant (forward only within a run) | `SCENARIO_ADMIN` |
| `API-CON-A07` | `POST /console/v1/admin/clock/mode` | `REAL`/`OFFSET`/`FROZEN` | `SCENARIO_ADMIN` |
| `API-CON-A10` | `GET /console/v1/admin/tenant-profile` | Active profile + versions | `SCENARIO_ADMIN` |
| `API-CON-A11` | `PUT /console/v1/admin/tenant-profile` | New profile version | `SCENARIO_ADMIN` |
| `API-CON-A12` | `GET /console/v1/admin/bp-definitions` | BP definitions | `SCENARIO_ADMIN` |
| `API-CON-A13` | `PUT /console/v1/admin/bp-definitions/{bp_type}` | New definition version | `SCENARIO_ADMIN` |
| `API-CON-A20` | `GET /console/v1/admin/oauth-clients` | List (no secrets) | `SECURITY_ADMIN` |
| `API-CON-A21` | `POST /console/v1/admin/oauth-clients` | Create (secret once) | `SECURITY_ADMIN` |
| `API-CON-A22` | `POST /console/v1/admin/oauth-clients/{client_id}/rotate-secret` | Rotate | `SECURITY_ADMIN` |
| `API-CON-A23` | `PATCH /console/v1/admin/oauth-clients/{client_id}` | Disable/scopes/TTL | `SECURITY_ADMIN` |
| `API-CON-A24` | `GET /console/v1/admin/isus` | ISUs | `SECURITY_ADMIN` |
| `API-CON-A25` | `POST /console/v1/admin/isus` | Create ISU | `SECURITY_ADMIN` |
| `API-CON-A26` | `POST /console/v1/admin/isus/{id}/password` | Set password (shown once if generated) | `SECURITY_ADMIN` |
| `API-CON-A27` | `PATCH /console/v1/admin/isus/{id}` | Disable / groups | `SECURITY_ADMIN` |
| `API-CON-A28` | `GET /console/v1/admin/security-groups` | Groups + permissions | `SECURITY_ADMIN` |
| `API-CON-A29` | `PUT /console/v1/admin/security-groups/{id}/permissions` | Replace domain + BP permissions | `SECURITY_ADMIN` |
| `API-CON-A30` | `GET /console/v1/admin/users` | Console users | `SECURITY_ADMIN` |
| `API-CON-A31` | `POST /console/v1/admin/users` | Create | `SECURITY_ADMIN` |
| `API-CON-A32` | `PATCH /console/v1/admin/users/{id}` | Roles / disable / reset password | `SECURITY_ADMIN` |
| `API-CON-A40` | `GET /console/v1/admin/fault-rules` | List | `SCENARIO_ADMIN` |
| `API-CON-A41` | `POST /console/v1/admin/fault-rules` | Create | `SCENARIO_ADMIN` |
| `API-CON-A42` | `PATCH /console/v1/admin/fault-rules/{id}` | Enable/disable/edit | `SCENARIO_ADMIN` |
| `API-CON-A43` | `DELETE /console/v1/admin/fault-rules/{id}` | Delete | `SCENARIO_ADMIN` |
| `API-CON-A44` | `GET /console/v1/admin/fault-log` | Fired faults | `SCENARIO_ADMIN`, `AUDITOR` |
| `API-CON-A50` | `GET /console/v1/admin/system/health` | Detailed health (DB, worker heartbeat, queue depth) | `SCENARIO_ADMIN`, `SECURITY_ADMIN` |
| `API-CON-A51` | `GET /console/v1/admin/system/database` | Migration head, size, last backup | same |
| `API-CON-A52` | `POST /console/v1/admin/system/backups` | Queue `pg_dump` backup job | `SECURITY_ADMIN` |

Console mutations that change HR state (`API-CON-20`–`27`, `33`–`36`) call exactly the same service methods as SOAP/REST.

---

## 9. QA API (`/qa/v1`)

Enabled only when `WD_SIM_QA_API_ENABLED=true` and never in `production-like` mode. Auth `X-QA-Api-Key`. Read-only except seeding/clock when the key has that scope.

| API ID | Method + path | Scope | Purpose |
|---|---|---|---|
| `API-QA-01` | `GET /qa/v1/oracle/workers/{worker_id}` | `oracle.read` | Full truth: jobs, terminations, versions, account, computed status, materialised status |
| `API-QA-02` | `GET /qa/v1/oracle/exits/{exit_id}` | `oracle.read` | Truth for one exit incl. BP steps and outbox events |
| `API-QA-03` | `GET /qa/v1/fault-log` | `oracle.read` | Faults fired in run |
| `API-QA-04` | `GET /qa/v1/runs/{run_key}/report` | `oracle.read` | Run summary: fixture hash, counts, faults, events, deliveries |
| `API-QA-05` | `POST /qa/v1/scenarios/{fixture_id}/seed` | `seed` | Seed for automated tests |
| `API-QA-06` | `POST /qa/v1/clock/advance` | `clock` | Advance clock |
| `API-QA-07` | `GET /qa/v1/outbox` | `oracle.read` | All outbox events + deliveries |

## 10. System

| API ID | Method + path | Auth | Response |
|---|---|---|---|
| `API-SYS-01` | `GET /health/live` | none | `200 {"status":"ok"}` if process up |
| `API-SYS-02` | `GET /health/ready` | none | `200` when DB reachable and Alembic at head; else `503` |
| `API-SYS-03` | `GET /version` | none | `{"version","git_sha","mode","wws_version":"v47.1"}` (no secrets, no tenant data) |
