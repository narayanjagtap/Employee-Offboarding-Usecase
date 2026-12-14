# Microsoft Entra ID Simulator — Canonical API Contract Specification (`Phase 4.3.1 Consolidated`)

> **Primary External Simulator Interface (`DEC-01`)**: **SupportFlo Canonical Simulator APIs** (`/v1/apps/{app}/...` and `/v1/operations/{operation_id}`, per [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) Sections `11.1`, `11.2`, `14.3–14.5`).  
> **Original Platform Behavior Reference**: **Microsoft Graph `v1.0`** (`https://graph.microsoft.com/v1.0`, separated cleanly in Fields `14–25` of every contract and in [MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md](./Official%20documentation%20links/MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md)). Microsoft Graph routes are **not** exposed as the primary simulator wire interface, and a Graph compatibility adapter is outside initial scope (`DEC-01`). Unverified `beta` features are excluded from initial P0 scope (`DEC-06`).

---

## 1. Shared Canonical Protocol, Isolated Auth Boundary & Outcome Contract

### 1.1 Authentication Architecture: Isolated Simulator Auth vs. Microsoft Identity Reference (`DEC-01`)

#### 1.1.1 Simulator Authentication Contract (`Isolated — Open for Phase 5 Approval`)

- **Isolation Boundary**: Every runtime canonical route under `{sim_base}/v1/apps/{app}/...` and `/v1/operations/{operation_id}` is **strictly isolated** from production Microsoft Entra identity (`https://login.microsoftonline.com`) and production Microsoft Graph resources.
- **Tenant & Policy Attribution (`VERIFIED SF-REQ §11.2 L596`, `§14.3 L847`)**: All canonical endpoints are tenant-bound through simulator authentication and enforce caller application/operation permissions. Identity and permissions derive from the authenticated connector session and Policy Gate—not from unverified client-supplied JSON strings.
- **Admin/QA Interface Separation (`§14.5–14.6`)**: Demo seeding, reset, demo clock, and deterministic fault injection live on a strictly isolated admin/QA interface inaccessible to runtime connector credentials.
- **Unresolved Phase 5 Technical Decision (`DEC-01`)**: Exact simulator authentication protocol, credential exchange, and token/session request-response JSON fields remain **explicitly open for Phase 5 design**. No mock OAuth endpoint payloads are invented here, and simulator auth schemas **must never be merged with canonical operation responses** (§1.2).

#### 1.1.2 Original Microsoft Identity Authentication Reference (`Tech Reference Only`)

The official Microsoft identity platform behavior below governs original-tenant Entra domain semantics only and is **not** exposed by the initial simulator wire contract:

- **Authorization Server & Token Endpoint (`MSFT-DOC`)**: `POST https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token` (`Content-Type: application/x-www-form-urlencoded` with `client_id`, `scope=https%3A%2F%2Fgraph.microsoft.com%2F.default`, `grant_type=client_credentials`, plus `client_secret` or JWT `client_assertion`). Microsoft Graph (`graph.microsoft.com`) is never the token issuer.
- **Token Ownership & Lifetimes (`access-tokens`)**: App-only tokens carry consented `roles` claims (`iss` from STS/Entra, `aud` = Microsoft Graph `00000003-0000-0000-c000-000000000000`, verified via `RS256` JWKS); no refresh token is issued in Client Credentials flow; default lifetime varies `60–90` min (`expires_in` ~`3599`s); real Graph tokens use a Microsoft proprietary format that clients must not attempt to parse/validate; `ARC 6.5-R4.7` lacks built-in cross-step OAuth caching (`GAP-05`).
- **Original Microsoft OAuth Token Response Schema (`Tech Reference` — Separate from §1.2 Operation Envelope)**:
  ```json
  {
    "token_type": "Bearer",
    "expires_in": 3599,
    "access_token": "<sanitized_jwt>"
  }
  ```
- **Original Microsoft OAuth Error Schema (`Tech Reference`)**:
  ```json
  {
    "error": "invalid_scope",
    "error_description": "AADSTS70011: The provided value for the input parameter 'scope' is not valid.",
    "error_codes": [70011],
    "timestamp": "2026-12-13T12:00:00Z",
    "trace_id": "0000aaaa-11bb-cccc-dd22-eeeeee333333",
    "correlation_id": "aaaa0000-bb11-2222-33cc-444444dddddd"
  }
  ```

### 1.2 Canonical Outcome, Asynchronous Operation & Error Provenance Contract (`§11.2`, `§14.3–14.5`, `DEC-06`)

SupportFlo §11.2 defines documented canonical execution envelopes and outcome classifications (`VERIFIED (SF-REQ)`):

- **Canonical Accepted Write / Async Operation Envelope (`§11.2 L614–621`)**:
  ```json
  {
    "execution_id": "exec-482-53-01",
    "operation_id": "entra-op-00019",
    "status": "ACCEPTED",
    "request_id": "req-entra-197",
    "observed_at": "2026-12-11T12:30:04Z",
    "message_code": "COMMAND_ACCEPTED"
  }
  ```
- **Canonical Result & State Keywords (`§11.2 L636`, `§14.3 L856`, `DEC-06`)**:
  - `COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `RETRYABLE_ERROR`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `POLICY_BLOCKED`, `UNKNOWN_OUTCOME` (plus canonical read/exception outputs **`unknown`**, **`unsupported`**, **`partial`**, **`exception`** — never fabricates `COMPLETED` or `200` when blocked or unobservable).
- **Mandatory Client Correlation & Policy Metadata (`§11.2`)**: Requests carry tenant/case/task/execution/idempotency context (`tenant_id`, `case_id`, `task_id`, `execution_id`, `idempotency_key`, `policy_decision_ref`), and independent state verification (`verify.get_state`) runs after writes regardless of `ACCEPTED`/`COMPLETED` ack.
- **5-Tier Error & Fault Provenance Taxonomy**:
  1. **`SF-CANONICAL`**: Documented SupportFlo §11.2 / §14.3 canonical result & HTTP contract (`ACCEPTED`, `NOT_FOUND`, `PERMISSION_DENIED`, `UNKNOWN_OUTCOME`, `unknown`).
  2. **`SF-POLICY`**: SupportFlo Policy Gate denials (`POLICY_BLOCKED` / exception on `S4` deletion or `DEC-02` default MFA phone lock).
  3. **`SIM-FAULT`**: Deterministic §14.5 fault-injection modes (`HTTP_503`, `429` with `Retry-After`, `SUCCESS_NO_MUTATION`, `DELAY_PROPAGATION`, `timeout before/after mutation`, duplicate/dropped callbacks, conflicting identity, recreated account, concurrency `CONFLICT` / `Directory_ConcurrencyViolation`).
  4. **`AE-TRANSPORT`**: Runtime HTTP client constraints (`ARC 6.5-R4.7` `60`s timeout, fixed `retryDelayMs`, explicit `Retry-After` loop, RFC 3986 encoding).
  5. **`MSFT-REF-BEHAVIOR`**: Original Microsoft Entra behavioral limits enforced inside the canonical state machine (even when canonical REST routes differ from Graph URLs).

### 1.3 Mandatory Entra Platform Constraints Enforced Across Canonical Operations (`DEC-02`–`DEC-06`)

1. **Sessions (`DEC-06`)**: `POST .../disable` (`ACT-04`) is strictly separate from `POST .../revoke-sessions` (`ACT-05`). Individual Entra live sessions are not observable via Graph `v1.0` — canonical `GET /v1/apps/{app}/accounts/{account_id}/sessions` **must return `unknown`** (`§14.3 L856`) alongside the `signInSessionsValidFromDateTime` cutoff watermark; non-CAE tokens survive up to `60–90` min; B2B external home-tenant sessions are outside resource-tenant revocation control; propagation takes minutes.
2. **Limited P0 PIM (`DEC-03`, `DEC-06`)**: SupportFlo P0 scope covers standing directory roles (`ACT-07`/`09`), active/activated PIM directory roles (`ACT-07`/`10`), and eligible PIM directory roles (`ACT-08`/`11`) ONLY — **no full Entra P2 emulator, no PIM for Groups (`GAP-14`), and licensing representation remains open**. `ACT-10` active PIM removal preserves **`PARTIALLY VERIFIED`** (`scheduleInfo` requirement & final `status` open under `DEC-06`).
3. **MFA Method Specificity (`DEC-02`)**: MFA operations **must not collapse into one generic unsupported delete**. Canonical MFA operations must preserve fixed GUID / type behaviors (`PATCH mobile -> DELETE alternateMobile` OR offboarding `alternateMobile -> mobile`) and **honestly refuse default Azure MFA phone deletion with `POLICY_BLOCKED` / documented exception** (never fabricated success); `v1.0` does not expose default MFA flag or Hardware OATH (`GAP-06`).
4. **Resource Ownership (`DEC-04`)**: Entra owns Entra cloud identities, sessions, MFA factors, and directory roles only. M365 data/licensing, Purview holds, Intune devices, AD on-prem directory, and native SaaS app roles remain in sibling profiles; Cloud Groups (`ACT-19`/`20`) and Enterprise App Roles (`ACT-21`/`22`) remain `P0 CANDIDATE`.
5. **Hybrid & `beta` Exclusion (`DEC-06`)**: Detect `onPremisesSyncEnabled` sync overwrite / account resurrection risk (`ACT-02`/`04`/`06`), while excluding unverified `beta` Hybrid SOA (`ACT-23`) from initial P0 scope.

---

## 2. Confirmed P0 Action Contracts (`ENTRA-ACT-01` – `ENTRA-ACT-17`, `ENTRA-ACT-25` | Canonical First + Graph Behavior Reference)

> **Reading Key**: Fields **`1–13`** specify the **Primary SupportFlo Canonical Simulator Contract** (`§11.1`, `§11.2`, `§14.3`). Where §14.3 lacks a dedicated route or JSON payload (notably PIM removal, MFA methods, recycle bin discovery, and audit telemetry), routes and schemas are marked **`PROVISIONAL / MISSING CANONICAL SPEC`** rather than invented. Fields **`14–25`** preserve the **Original Microsoft Graph `v1.0` Behavior Reference** identically for domain fidelity.

### Group A: Identity Discovery (`ENTRA-ACT-01` – `ENTRA-ACT-03`)

#### 2.1 `ENTRA-ACT-01` — Resolve Cloud User Account Details
1. **Action ID and name**: `ENTRA-ACT-01` — Resolve Cloud User Account by Stable ID.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `09` (*Discover AD and Entra identities*), Profile `L103`, Flagship `L933`; canonical tool **`verify.get_state` / `iam.discover_accounts`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L854)`** — *Independent state and owner read*.
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}`
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (Tier `S0` read; authoritative SupportFlo §14.3 route).
7. **Canonical path & query parameters**: Mandatory path `{app}` (`entra` / `entra_id` pending `DEC-01`), `{account_id}` (immutable target account ID). Query parameters: **missing explicit projection spec** (`verify.get_state` inputs specify `required_fields`; exact query param syntax `PROVISIONAL` for Phase 5).
8. **Canonical request body & headers**: No request body. Headers: isolated simulator authorization header (Phase 5 `DEC-01`), optional correlation/request trace header.
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth; exact token/OAuth mechanism open for Phase 5 (`DEC-01`).
10. **Canonical expected HTTP status & response semantics**: `200 OK` returning authoritative account state, owner/worker correlation, `sign_in_allowed`, hybrid sync flag, user/guest classification, and `observed_at` / `request_id` (`§11.2 L627–633` shape, `NOT_FOUND` on absent account; exact full Entra canonical field list open for Phase 5 OpenAPI).
11. **Canonical state transition & side effects**: Read-only (`S0`); updates caller case inventory (`identity_link`).
12. **Canonical independent verification method**: Self-authoritative read (`verify.get_state`) confirming immutable `account_id`, owner (`worker_id`), and current flags.
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL` `NOT_FOUND` (`404`), `PERMISSION_DENIED` (`403`); supports `SIM-FAULT` (`DELAY_PROPAGATION`, `429 Retry-After`, `HTTP_503`, `timeout`, `malformed response` §14.5).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Get user` (`user: get`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/users/{id | userPrincipalName}`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: Optional `$select` (absent defaults exclude `accountEnabled`, `userType`, `onPremisesSyncEnabled`, `signInSessionsValidFromDateTime`); `%23` encoding for `#EXT#`; leading `$` UPN syntax `/users('$x@y.com')`; optional `client-request-id`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App `User.Read.All` (`User-LifeCycleInfo.Read.All` for `employeeLeaveDateTime`); Delegated `User.ReadBasic.All` -> `User.Read.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, User Administrator, Directory Readers.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `id` (`String/GUID`), `userPrincipalName` (`String`), `displayName` (`String`), `mail` (`String/null`), `otherMails` (`String[]`), `proxyAddresses` (`String[]`), `accountEnabled` (`Boolean`), `userType` (`"Member"`/`"Guest"`), `creationType`, `externalUserState` (`"PendingAcceptance"`/`"Accepted"`/null), `onPremisesSyncEnabled` (`Boolean/null`), `onPremisesImmutableId`, `onPremisesSamAccountName`, `signInSessionsValidFromDateTime` (`DateTimeOffset`), `deletedDateTime`, `employeeId`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Valid GUID or encoded UPN; unknown `$select` rejected (`400`); `/me` unsupported app-only.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` JSON entity with `@odata.context` and requested properties.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`; single entity (no paging).
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH`: `400`, `401`, `403`, `404`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Near-current read except immediately post-create/restore.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read; safe on `RETRYABLE_ERROR` / `429` / `503`.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` on canonical `/v1/apps/{app}/accounts/{account_id}` parsed via `JSON Input`; live AE execution deferred (`DEC-05`).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical field names mapping Microsoft `userType`, `onPremisesSyncEnabled`, and `onPremisesImmutableId`, plus `{app}` slug norm (`DEC-01`).
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L591`), §11.2 (`L627`), §14.3 (`L854`); MSFT [user-get](https://learn.microsoft.com/en-us/graph/api/user-get?view=graph-rest-1.0&utm_source=chatgpt.com), [resources/user](https://learn.microsoft.com/en-us/graph/api/resources/user?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)` (route); `PROVISIONAL` (exact canonical JSON fields); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.2 `ENTRA-ACT-02` — Discover Candidate Accounts & Correlate Aliases
1. **Action ID and name**: `ENTRA-ACT-02` — Search Worker Accounts, Aliases, Decoys & Recreated Identities.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `09`, `10` (*Correlate aliases*), `88–90` (*Reconcile*), Flagship `L932` (decoy `EMP-10483`), `L963` (recreated account); canonical tool **`iam.discover_accounts`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L853)`** (*Search by authorised immutable ID*) + **`PROVISIONAL` query extensions** for alias/recreated filters.
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts?worker_id={worker_id}` *(secondary alias/display/recreated query parameters `[PROVISIONAL — MISSING CANONICAL SPEC]`)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (Tier `S0` discovery; core route §14.3 verified, secondary filter syntax Phase 5 open).
7. **Canonical path & query parameters**: Mandatory `worker_id` (authorised immutable worker ID, `L853`) and paginated query support (`L847` *"Use paginated reads"*); optional `aliases` / `correlation` parameters `PROVISIONAL`.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth header (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth; Guest accounts must not enumerate directory accounts (`MSFT-REF-BEHAVIOR`).
10. **Canonical expected HTTP status & response semantics**: `200 OK` paginated collection of matching Entra account summaries (`account_id`, `worker_id`, ownership/alias metadata) — **exact pagination envelope (`cursor`/`page_token`) missing in §14.3 (Phase 5 OpenAPI)**.
11. **Canonical state transition & side effects**: Read-only; populates `identity_link` inventory and flags decoy mismatches (`EMP-10483`) or post-exit recreated accounts (`recreated_account` §14.5).
12. **Canonical independent verification method**: Correlate immutable `worker_id` and verified aliases against HR exit authority (`hr.get_exit`) before authorizing any mutation.
13. **Canonical error, unsupported & fault-injection handling**: Reject unauthenticated/unauthorized calls (`PERMISSION_DENIED`); supports `SIM-FAULT` (`conflicting identity`, `recreated account`, `429 Retry-After`, `HTTP_503` §14.5).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List users` (`user: list`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/users` (or `/v1.0/users/$count`).
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `$select`, `$filter`, `$orderby`, `$search`, `$count`, `$top` (`1–999`; max `500` w/ `signInActivity`), `$skiptoken` (`$skip` invalid!); mandatory header **`ConsistencyLevel: eventual`** on `$search`, `$count=true`, `ne`, `not`, `endsWith`, or combined `$filter`+`$orderby` (must re-send on `@odata.nextLink`).
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App `User.Read.All` -> `User.ReadWrite.All`, `Directory.Read.All`; Delegated `User.ReadBasic.All` -> `User.Read.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, User Admin, Directory Readers (Guests cannot list `/users`).
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: Collection `@odata.context`, `@odata.count`, `@odata.nextLink`, `value[]` (`user` objects).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Selecting single-user-only fields (`aboutMe`, `mailboxSettings`, etc.) triggers `400`; combining `$expand` + `ConsistencyLevel: eventual` + `$count=true` rejected.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` paginated user collection.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `ConsistencyLevel: eventual` required on every `@odata.nextLink` page; do not reuse stale retry tokens.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404` / `DirectoryPageTokenNotFoundException`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Advanced queries hit Eventually Consistent Index (brief lag after writes).
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Idempotent; pagination retries must restart safely rather than reusing stale page tokens.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` paginated `GET` loop against canonical `/accounts`; deferred integration test (`DEC-05`).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical query parameter names for non-`worker_id` alias correlation (`mail`, `upn`, `otherMails`) and canonical pagination JSON shape.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L578`), §14.3 (`L853`), §14.5 (`L904`), §15.2 (`L932`); MSFT [user-list](https://learn.microsoft.com/en-us/graph/api/user-list?view=graph-rest-1.0&utm_source=chatgpt.com), [aad-advanced-queries](https://learn.microsoft.com/en-us/graph/aad-advanced-queries?view=graph-rest-1.0&utm_source=chatgpt.com), [paging](https://learn.microsoft.com/en-us/graph/paging?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)` (`worker_id` route); `PROVISIONAL` (alias filters/paging JSON); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.3 `ENTRA-ACT-03` — Inspect Soft-Deleted / Recycled Cloud Accounts (`24h/7d/30d` Reconciliation)
1. **Action ID and name**: `ENTRA-ACT-03` — List Soft-Deleted Accounts (30-Day Recycle Bin vs. Recreated State).
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `88`, `89`, `90` (`24h`/`7d`/`30d` reconciliation), `L963` (`recreated account` check); maps under **`iam.discover_accounts` / `verify.get_state`**.
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (SupportFlo §14.3 lists no soft-deleted accounts route).
4. **Canonical HTTP method**: `GET` *(provisional)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts?include_deleted=true` *(or `/v1/apps/{app}/deleted-accounts` — **`PROVISIONAL`, Phase 5 confirmation required**)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (reconciliation discovery need `SF-REQ`; canonical path & schema `PROVISIONAL`).
7. **Canonical path & query parameters**: `{app}`, `worker_id` / deletion state filter **`[MISSING CANONICAL SPEC]`**.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (Phase 5 OpenAPI).
10. **Canonical expected HTTP status & response semantics**: `200 OK` list of soft-deleted Entra records within 30-day window including `deleted_at` / original `account_id` (**exact JSON schema missing — Phase 5**).
11. **Canonical state transition & side effects**: Read-only; separates `SoftDeleted (<30d)` vs `PermanentlyDeleted` vs newly recreated active account.
12. **Canonical independent verification method**: Cross-check alongside `ENTRA-ACT-02` during `24h`/`7d`/`30d` reconciliation.
13. **Canonical error, unsupported & fault-injection handling**: Supports `PERMISSION_DENIED`, `429 Retry-After`, `HTTP_503`; if unsupported by initial minimal stub, return explicit `unsupported` (`DEC-06`) rather than faking empty results.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List deleted items` (`directoryObject: list deletedItems`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/directory/deletedItems/microsoft.graph.user`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `$select`, `$filter`, `$orderby`, `$search`, `$count`, `$top`; `ConsistencyLevel: eventual` with `$count=true`, `$orderby`, `$search`, advanced `$filter`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `User.Read.All` (`microsoft.graph.user` cast).
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, User Administrator.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `user` properties + `deletedDateTime` (`DateTimeOffset`).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Uncast `/directory/deletedItems` unsupported; items auto-purge after **`30` days**.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` `deletedItems` collection.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `@odata.nextLink` preserving `ConsistencyLevel: eventual`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Brief index replication lag right after soft-delete.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` on confirmed provisional canonical route (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Whether §14.3 `/accounts` accepts `?state=deleted` or requires a dedicated `/deleted-accounts` route and its JSON schema.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo `L963`, §11.1, §14.3; MSFT [directory-deleteditems-list](https://learn.microsoft.com/en-us/graph/api/directory-deleteditems-list?view=graph-rest-1.0&utm_source=chatgpt.com), [users-restore](https://learn.microsoft.com/en-us/entra/fundamentals/users-restore?utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ)` (reconciliation requirement); `PROVISIONAL / MISSING CANONICAL SPEC` (canonical route/schema); `VERIFIED (MSFT-DOC REF)`.

---

### Group B: Sign-In & Session Containment (`ENTRA-ACT-04` – `ENTRA-ACT-06`)

#### 2.4 `ENTRA-ACT-04` — Block Cloud Sign-In (`disable`)
1. **Action ID and name**: `ENTRA-ACT-04` — Disable Cloud Account (`sign_in_allowed = false`).
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `53` (*Block cloud sign-in*, Tier `S2` at `T0`), Profile `L103`, State `L876` (`sign_in_allowed=true` to `false`); canonical tool **`iam.disable_account`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L857)`** — *Idempotent disable, ownership checked*.
4. **Canonical HTTP method**: `POST`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/disable`
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`VERIFIED SF-REQ §14.3`).
7. **Canonical path & query parameters**: Mandatory path `{app}`, `{account_id}`. No query params documented.
8. **Canonical request body & headers**: SupportFlo §11.2 execution envelope metadata (`tenant_id`, `case_id`, `task_id`, `execution_id`, `idempotency_key`, `policy_decision_ref`, `expected_owner` / `expected_worker_id`) + isolated simulator auth header (`exact canonical JSON field validation rules finalized in Phase 5`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth + ownership check (`§14.3 L857`, `§11.2 L596` Policy Gate ref).
10. **Canonical expected HTTP status & response semantics**: `200 OK` / `202 Accepted` returning §11.2 operation envelope (`execution_id`, `operation_id`, `status`: `"COMPLETED"` / `"ACCEPTED"` / `"ALREADY_IN_DESIRED_STATE"`, `request_id`, `observed_at`, `message_code`); async ops poll `GET /v1/operations/{operation_id}`.
11. **Canonical state transition & side effects**: `sign_in_allowed: true -> false` (`§14.4 L876`). Strictly separate from session revocation (`ACT-05`). Models hybrid AD-sync re-enable risk (`onPremisesSyncEnabled=true`) and delayed propagation fixture (`§14.4 L876`).
12. **Canonical independent verification method**: Mandatory subsequent call to `ENTRA-ACT-06` (`GET /v1/apps/{app}/accounts/{account_id}`) confirming `sign_in_allowed == false` (rejecting false greens under `SUCCESS_NO_MUTATION` §14.5!).
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `NOT_FOUND`, `PERMISSION_DENIED`, `CONFLICT`, `POLICY_BLOCKED`; `SIM-FAULT`: `HTTP_503`, `429 Retry-After`, `SUCCESS_NO_MUTATION`, `DELAY_PROPAGATION`, `timeout after mutation`.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Update user` (`user: update`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `PATCH /v1.0/users/{id | userPrincipalName}`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `Content-Type: application/json`, optional `Prefer: return=minimal`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App/Del `User.EnableDisableAccount.All + User.Read.All` (-> `User.ReadWrite.All`, `Directory.ReadWrite.All`).
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: User Admin (non-admins), Entra SOC Identity Responder, Privileged Authentication Administrator (admins/role-assignable group members).
19. **Original Microsoft Graph request body (`Tech Reference`)**: `{"accountEnabled": false}`.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `accountEnabled` (`Boolean`).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Blocks writes to AD-mastered fields when `onPremisesSyncEnabled=true`; setting `accountEnabled=false` does NOT call `revokeSignInSessions`.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `204 No Content` (empty body).
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `request-id`, `client-request-id`; no paging.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH`: `400`, `401`, `403`, `404`, `429`, `503` (plus `409 Conflict` / `Directory_ConcurrencyViolation` modeled as `SIM-FAULT` / general Graph concurrency retry scenario, not guaranteed endpoint-specific error on `user: update`).
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Regional node replication delay; **non-CAE access tokens remain valid until expiry (`60–90`m default)**; AD sync can re-enable synced accounts.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: **Idempotent** (`L857`, `ALREADY_IN_DESIRED_STATE`); safe under retries with `idempotency_key`.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `POST` `/disable` with `Try`/`Catch` + `Retry-After` handling (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact synchronous `COMPLETED` vs asynchronous `ACCEPTED` default mode for Entra `disable`, plus exact JSON schema of §11.2 `parameters` / ownership check.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L581`), §11.2 (`L598–621`), §14.3 (`L857`), §14.4 (`L876`), §14.5 (`L897`); MSFT [user-update](https://learn.microsoft.com/en-us/graph/api/user-update?view=graph-rest-1.0&utm_source=chatgpt.com), [access-tokens](https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens?utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)`; `VERIFIED (MSFT-DOC REF)`.

---

#### 2.5 `ENTRA-ACT-05` — Revoke Supported Sign-In Sessions (`revoke-sessions`)
1. **Action ID and name**: `ENTRA-ACT-05` — Start Supported Cloud Session Revocation.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `54` (*Revoke supported sessions and employee MFA methods per policy*, Tier `S2`), Profile `L103`, Flagship `L933`, State `L876`; canonical tool **`iam.revoke_sessions`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L858)`** — *Starts supported session revocation* (+ `GET /v1/operations/{operation_id}` `L866`).
4. **Canonical HTTP method**: `POST`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/revoke-sessions`
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`VERIFIED SF-REQ §14.3`).
7. **Canonical path & query parameters**: Mandatory path `{app}`, `{account_id}`.
8. **Canonical request body & headers**: §11.2 execution/idempotency envelope (`tenant_id`, `case_id`, `execution_id`, `idempotency_key`, `expected_owner`) + isolated simulator auth header (exact payload schema confirmed Phase 5).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`User.RevokeSessions.All` privilege boundary reference).
10. **Canonical expected HTTP status & response semantics**: `200 OK` / `202 Accepted` returning §11.2 envelope (`execution_id`, `operation_id`, `status`: `"ACCEPTED"` or `"COMPLETED"`, `observed_at`, `message_code`), explicitly flagging revocation limitations in metadata/audit (`non-CAE token residual`, `B2B home-tenant unsupported`).
11. **Canonical state transition & side effects**: Advances **`signInSessionsValidFromDateTime`** cutoff watermark (`§14.4 L876` synthetic `session.state: ACTIVE -> REVOKED` where modeled on canonical state); **explicitly does NOT kill B2B external guest sessions, app-local cookies, or non-CAE access tokens before expiry**.
12. **Canonical independent verification method**: Read back `ENTRA-ACT-06` (`GET /v1/apps/{app}/accounts/{account_id}` confirming updated revocation cutoff `>= T_revoked`, plus `GET .../operations/{operation_id}` if `ACCEPTED`).
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `NOT_FOUND`, `PERMISSION_DENIED`, `UNKNOWN_OUTCOME`; if target is a B2B guest (`Member` vs `Guest`), surface documented non-revocation of home-tenant sessions transparently (`DEC-06` — never pretend B2B home sessions were killed); supports `SIM-FAULT` `DELAY_PROPAGATION`, `429`, `503`.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `user: revokeSignInSessions` — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `POST /v1.0/users/{id | userPrincipalName}/revokeSignInSessions`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `Authorization`, `Content-Type: application/json`; no query params.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App **`User.RevokeSessions.All`** (only documented app perm!); Delegated `User.RevokeSessions.All` -> `User.ReadWrite.All`, `Directory.ReadWrite.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Entra SOC Identity Responder, User Administrator, Privileged Authentication Administrator.
19. **Original Microsoft Graph request body (`Tech Reference`)**: Empty (`no request content`).
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: Response scalar `value` (`Edm.Boolean`: `true`); resets **`signInSessionsValidFromDateTime`** (`DateTimeOffset`) only.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Graph `v1.0` exposes no selective session-ID revocation and no `/sessions` enumeration endpoint.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` `{"@odata.context": "...#Edm.Boolean", "value": true}`.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH`: `400`, `401`, `403`, `404`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Documented **delay of a few minutes**; non-CAE tokens survive `60–90`m; B2B home sessions unaffected.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Effectively idempotent (advances cutoff watermark safely with `idempotency_key`).
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `POST` `/revoke-sessions` + optional `/operations/{id}` poll (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact response structure distinguishing async `ACCEPTED` vs `COMPLETED` and canonical supported-scope summary fields (`supported_revocation_scope` §11.1 `L582`).
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L582`), §14.3 (`L858`, `L866`), §14.4 (`L876`); MSFT [user-revokesigninsessions](https://learn.microsoft.com/en-us/graph/api/user-revokesigninsessions?view=graph-rest-1.0&utm_source=chatgpt.com), [users-revoke-access](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access?utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)`; `VERIFIED (MSFT-DOC REF)`.

---

#### 2.6 `ENTRA-ACT-06` — Independent Verification of Account State & Supported Session Inspection
1. **Action ID and name**: `ENTRA-ACT-06` — Verify Account Disable Watermark & Honest Unobservable Session Check.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `65`, `79`, `88–90`, Profile `L103` (`verify`), §14.3 (`L856`); canonical tool **`verify.get_state`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L854, L856)`** — `GET .../accounts/{account_id}` AND `GET .../accounts/{account_id}/sessions`.
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}` and `/v1/apps/{app}/accounts/{account_id}/sessions`
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`VERIFIED SF-REQ §14.3`).
7. **Canonical path & query parameters**: Mandatory path `{app}`, `{account_id}`.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`User.Read.All` read equivalent).
10. **Canonical expected HTTP status & response semantics**:
    - `GET .../accounts/{account_id}` -> `200 OK` returning `sign_in_allowed: false`, `signInSessionsValidFromDateTime >= T_revoked`, `onPremisesSyncEnabled`, `observed_at` (`§11.2 L627`).
    - `GET .../accounts/{account_id}/sessions` -> `200 OK` returning **`unknown`** / `observable: false` for individual live Entra sessions (`§14.3 L856`: *"Supported visible sessions; unknown if not observable"* + **`DEC-06` honesty mandate**), accompanied by global revocation cutoff watermark (`signInSessionsValidFromDateTime`). **Never fabricates synthetic live session IDs.**
11. **Canonical state transition & side effects**: Verification milestone evaluation (`PENDING_VERIFY -> VERIFIED`, `PARTIAL`, `FAILED`, or `UNKNOWN_OUTCOME`).
12. **Canonical independent verification method**: Authoritative postcondition read (`verify.get_state`) completely separate from mutation acknowledgments.
13. **Canonical error, unsupported & fault-injection handling**: Supports `DELAY_PROPAGATION` polling (`§14.4 L876`), catches `SUCCESS_NO_MUTATION` cleanly (`sign_in_allowed == true` fails verification!), and treats unobservable individual sessions explicitly as **`unknown`**, not empty `0` sessions falsely claimed revoked.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Get user` (`user: get`) — `v1.0`. (**No Microsoft Graph `/sessions` endpoint exists!**)
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/users/{id | userPrincipalName}?$select=id,accountEnabled,signInSessionsValidFromDateTime,onPremisesSyncEnabled,deletedDateTime`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: Explicit `$select` required (default projection omits `accountEnabled` and `signInSessionsValidFromDateTime`).
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App `User.Read.All`; Delegated `User.ReadBasic.All` -> `User.Read.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, User Administrator, Directory Readers.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `id` (`String`), `accountEnabled` (`Boolean`), `signInSessionsValidFromDateTime` (`DateTimeOffset`), `onPremisesSyncEnabled` (`Boolean/null`), `deletedDateTime` (`DateTimeOffset/null`).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Graph proves directory `accountEnabled` and global `signInSessionsValidFromDateTime` cutoff only; individual live sessions cannot be queried or enumerated.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` JSON entity with selected fields.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404` (if soft-deleted — check `ACT-03`), `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Must tolerate bounded polling wait for `DELAY_PROPAGATION`; non-CAE access tokens remain active until natural expiry (`60–90`m).
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Idempotent polling read up to verification timeout.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` calls + `Filter Rows` watermark assertions (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical JSON keys returned by `GET .../sessions` when reporting `unknown` + global cutoff timestamp (`Phase 5 OpenAPI`).
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L591`), §11.2 (`L627`), §14.3 (`L854`, `L856`), §14.4 (`L876`), `L1009`; MSFT [user-get](https://learn.microsoft.com/en-us/graph/api/user-get?view=graph-rest-1.0&utm_source=chatgpt.com), [user-revokesigninsessions](https://learn.microsoft.com/en-us/graph/api/user-revokesigninsessions?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)` (routes & `unknown` rule); `VERIFIED (MSFT-DOC REF)` (Graph behavior & absent `/sessions`).

---

### Group C: Directory Roles & Limited P0 PIM (`ENTRA-ACT-07` – `ENTRA-ACT-12` | `DEC-03`)

#### 2.7 `ENTRA-ACT-07` — Discover Standing & Active PIM Directory Roles
1. **Action ID and name**: `ENTRA-ACT-07` — Enumerate Direct Standing & Active/Activated PIM Directory Roles.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `13` (*Discover privileged identities and eligibility*), `56`, Profile `L103` (`roles`), **`DEC-03` Limited P0 PIM**; canonical tool **`app.list_entitlements`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L855)`** — *Current grants and roles* (`entitlement_kind` schema classification `PROVISIONAL`).
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/entitlements` *(optional provisional filter `?category=directory_role&state=active` pending Phase 5)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`DEC-03` scoped to SupportFlo P0 directory roles only — no full P2 emulator).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`; filter params `[PROVISIONAL / MISSING SPEC]`.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`RoleAssignmentSchedule.Read.Directory` / `RoleManagement.Read.Directory` behavioral scope).
10. **Canonical expected HTTP status & response semantics**: `200 OK` paginated entitlement collection cleanly distinguishing **direct standing directory roles** (`ACT-09` removal path) from **active/JIT-activated PIM directory roles** (`ACT-10` removal path) (`§14.3 L847`; exact entitlement JSON keys missing — Phase 5).
11. **Canonical state transition & side effects**: Read-only; populates SupportFlo `inventory_resource` with `entitlement_id`, role definition, scope (`/` or AU), and `Direct` vs `Group` member type.
12. **Canonical independent verification method**: Re-read inside `ENTRA-ACT-12` asserting zero remaining active directory roles.
13. **Canonical error, unsupported & fault-injection handling**: `PERMISSION_DENIED`, `NOT_FOUND`, `SIM-FAULT` (`429`, `503`); excludes PIM for Groups & Entitlement Management (`DEC-03`).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List roleAssignmentScheduleInstances`, `List unifiedRoleAssignments`, `List roleDefinitions` — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/roleManagement/directory/roleAssignmentScheduleInstances`, `/roleAssignments`, `/roleDefinitions`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `$filter=principalId eq '{userId}'`, `$select`, `$expand=roleDefinition,principal`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `RoleAssignmentSchedule.Read.Directory`, `RoleManagement.Read.Directory`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, Security Operator, Security Reader, Security Admin, Privileged Role Admin.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `id`, `principalId`, `roleDefinitionId`, `directoryScopeId`, `assignmentType` (`"Assigned"`/`"Activated"`), `memberType` (`"Direct"`/`"Group"`), `roleAssignmentScheduleId`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Legacy `directoryRole` lacks paging and is superseded by PIM v3 APIs; `/roleManagement/entitlementManagement/...` out of scope.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` JSON collection envelope.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `@odata.nextLink`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Brief replication lag after activation or removal.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` `/entitlements` (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Canonical `entitlement_kind` discriminator (`standing_directory_role` vs `active_pim_role` vs `eligible_pim_role`) and whether group-inherited roles appear read-only (`memberType=Group`).
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L579`), §14.3 (`L855`); MSFT [rbacapplication-list-roleassignmentscheduleinstances](https://learn.microsoft.com/en-us/graph/api/rbacapplication-list-roleassignmentscheduleinstances?view=graph-rest-1.0&utm_source=chatgpt.com), [rbacapplication-list-roleassignments](https://learn.microsoft.com/en-us/graph/api/rbacapplication-list-roleassignments?view=graph-rest-1.0&utm_source=chatgpt.com), [rbacapplication-list-roledefinitions](https://learn.microsoft.com/en-us/graph/api/rbacapplication-list-roledefinitions?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)` (route); `PROVISIONAL` (canonical entitlement taxonomy); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.8 `ENTRA-ACT-08` — Discover Eligible PIM Directory Role Schedules
1. **Action ID and name**: `ENTRA-ACT-08` — Enumerate Eligible PIM Directory Role Schedules (`Limited P0 PIM`).
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `13`, `56`, Flagship `L933` (*privileged eligibility*), **`DEC-03`**; canonical tool **`app.list_entitlements`**.
3. **Canonical simulator operation & route status**: **Reuse §14.3 `GET /v1/apps/{app}/accounts/{account_id}/entitlements` (`VERIFIED SF-REQ L855`)** with `PROVISIONAL` eligibility filter/type discriminator *(or provisional dedicated `/eligibilities` read pending Phase 5)*.
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/entitlements` *(provisional filter `?state=eligible`)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`DEC-03` — directory-role eligibility only; licensing flag representation OPEN; PIM for Groups excluded).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`; `state=eligible` **`[PROVISIONAL / MISSING SPEC]`**.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`RoleEligibilitySchedule.Read.Directory` reference); P1/P2 license representation open under `DEC-03`.
10. **Canonical expected HTTP status & response semantics**: `200 OK` entitlement records flagged as **eligible PIM directory roles** (`start_at`, `end_at`, `role_definition_id`, `scope`), invisible to standing-only role views (`exact schema missing — Phase 5`).
11. **Canonical state transition & side effects**: Read-only; feeds `ENTRA-ACT-11` eligible-role removal plan.
12. **Canonical independent verification method**: Re-read via `ENTRA-ACT-12` asserting zero eligible PIM grants remain.
13. **Canonical error, unsupported & fault-injection handling**: Supports `DEC-03` open unlicensed-tenant toggle (`PERMISSION_DENIED` / `403` if configured) and `SIM-FAULT` `429`/`503`; must NOT emulate PIM for Groups or approval policy trees (`DEC-03`).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List roleEligibilityScheduleInstances` (+ `roleEligibilitySchedules`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/roleManagement/directory/roleEligibilityScheduleInstances` (+ `/roleEligibilitySchedules`).
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `$select`, `$filter=principalId eq '{userId}'`, `$expand=roleDefinition,principal`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `RoleEligibilitySchedule.Read.Directory`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, Security Operator, Security Reader, Security Admin, Privileged Role Admin.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `id`, `principalId`, `roleDefinitionId`, `directoryScopeId`, `startDateTime`, `endDateTime`, `memberType`, `roleEligibilityScheduleId`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Service principals cannot receive eligible assignments; activation capped at `8`h; tenant requires Entra ID P2/Governance (`DEC-03`).
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` JSON collection envelope.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `@odata.nextLink`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403` (missing perm or license), `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Near-current read; eligibility changes propagate quickly.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` `/entitlements` (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Whether `GET .../entitlements` returns eligible roles inline with a `kind="eligible_pim"` field or via dedicated `/eligibilities`, AND **`DEC-03` open licensing flag decision**.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L579`), §14.3 (`L855`), §15.2 (`L933`); MSFT [rbacapplication-list-roleeligibilityscheduleinstances](https://learn.microsoft.com/en-us/graph/api/rbacapplication-list-roleeligibilityscheduleinstances?view=graph-rest-1.0&utm_source=chatgpt.com), [privilegedidentitymanagementv3-overview](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/privilegedidentitymanagementv3-overview?utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)` (base route); `PROVISIONAL` (`DEC-03` schema/licensing); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.9 `ENTRA-ACT-09` — Revoke Direct Standing Directory Role Assignment
1. **Action ID and name**: `ENTRA-ACT-09` — Remove Direct Standing Directory Role Entitlement.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `56` (*Remove privileged role eligibility and grants*), Profile `L103` (`revoke roles`); canonical tool **`app.remove_entitlement`** (`account_id, entitlement_id -> operation result` `L583`).
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (tool `app.remove_entitlement` documented in §11.1 `L583`, concrete HTTP path absent from §14.3 table).
4. **Canonical HTTP method**: `POST` *(or `DELETE` — **PROVISIONAL**, Phase 5 confirmation)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/entitlements/{entitlement_id}/remove` *(or `DELETE .../entitlements/{entitlement_id}` — **PROVISIONAL**)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (Tier `S2`/`S3`; canonical route/payload provisional until Phase 5).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`, `{entitlement_id}` **`[PROVISIONAL / MISSING SPEC]`**.
8. **Canonical request body & headers**: §11.2 execution/idempotency envelope (`tenant_id`, `case_id`, `execution_id`, `idempotency_key`, `policy_decision_ref`) + isolated simulator auth (`exact JSON body MISSING SPEC`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`RoleManagement.ReadWrite.Directory` / Privileged Role Admin scope).
10. **Canonical expected HTTP status & response semantics**: §11.2 operation envelope (`COMPLETED` / `ACCEPTED` / `ALREADY_IN_DESIRED_STATE`, `NOT_FOUND`, `PERMISSION_DENIED`); **exact payload fields Phase 5 open**.
11. **Canonical state transition & side effects**: Removes standing direct `unifiedRoleAssignment` record (`Assigned -> Deleted`); must execute **before** any `S4` user deletion (`GAP-08`); refuses direct deletion of group-inherited roles (`memberType=Group` requires `ACT-20`).
12. **Canonical independent verification method**: Read back `ENTRA-ACT-12` (`GET /v1/apps/{app}/accounts/{account_id}/entitlements`).
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `NOT_FOUND`, `PERMISSION_DENIED`, `POLICY_BLOCKED` (if group-inherited); `SIM-FAULT`: `429`, `503`.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Delete unifiedRoleAssignment` — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `DELETE /v1.0/roleManagement/directory/roleAssignments/{id}`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: Path `{id}`; `Authorization: Bearer {token}`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App & Delegated `RoleManagement.ReadWrite.Directory`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Privileged Role Administrator.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `{id}` (`String`).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Must reference existing direct standing assignment (`principalId` is user); Microsoft recommends PIM schedule requests (`ACT-10`) for PIM-created grants.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `204 No Content`.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Brief propagation lag before read-back settles.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Graph `DELETE` retry post-success returns `404`; canonical `idempotency_key` + `ENTRA-ACT-12` verification prevents false failure on retry.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` call on confirmed provisional entitlement-removal route (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical HTTP verb/path for `app.remove_entitlement` (`POST .../remove` vs `DELETE .../entitlements/{id}`) and request body schema.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L583`), §11.2 (`L636`); MSFT [unifiedroleassignment-delete](https://learn.microsoft.com/en-us/graph/api/unifiedroleassignment-delete?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §11.1)` (tool concept); `PROVISIONAL / MISSING CANONICAL SPEC` (HTTP route/schema); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.10 `ENTRA-ACT-10` — Revoke Active / Activated PIM Directory Role (`PARTIALLY VERIFIED`)
1. **Action ID and name**: `ENTRA-ACT-10` — Terminate Active or JIT-Activated PIM Directory Role.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `56`, Profile `L103`, Flagship `L933`; canonical tool **`app.remove_entitlement`** (with active-PIM lifecycle semantics).
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (requires dedicated canonical active-PIM removal handling or typed parameter on `entitlements/{id}/remove` rather than silently overwriting standing assignment semantics; absent from §14.3).
4. **Canonical HTTP method**: `POST` *(provisional — matches PIM request creation semantics)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/entitlements/{entitlement_id}/remove` *(or dedicated `/v1/apps/{app}/accounts/{account_id}/pim-active-roles/remove` — **PROVISIONAL**)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` — **`PARTIALLY VERIFIED` PRESERVED PER `DEC-06`** (limited P0 PIM per `DEC-03`).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`, `{entitlement_id}` **`[PROVISIONAL / MISSING SPEC]`**.
8. **Canonical request body & headers**: §11.2 envelope + `role_definition_id`, `scope`, `justification`, `entitlement_kind="active_pim"` **`[MISSING CANONICAL SPEC — Phase 5 Definition Required; preserve `DEC-06` active-PIM caveat]`**.
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`RoleAssignmentSchedule.ReadWrite.Directory` / Privileged Role Admin equivalent).
10. **Canonical expected HTTP status & response semantics**: §11.2 operation envelope (`ACCEPTED`/`COMPLETED`/`NOT_FOUND`) + persisted PIM removal audit record (**exact canonical request/response JSON omitted pending Phase 5 & `DEC-06` `ACT-10` resolution**).
11. **Canonical state transition & side effects**: Terminates active scheduled assignment or currently activated JIT PIM role (`Assigned`/`Activated` instance removed); **never removes standing eligibility (`ACT-11` separate)** or group-inherited PIM roles.
12. **Canonical independent verification method**: Read back `ENTRA-ACT-12` (`GET /v1/apps/{app}/accounts/{account_id}/entitlements`) confirming active PIM instance is gone.
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `NOT_FOUND`, `PERMISSION_DENIED`, `POLICY_BLOCKED`; returns honest `PARTIAL` / `UNKNOWN_OUTCOME` if delayed/blocked (`DEC-06`); excludes PIM for Groups (`DEC-03`).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Create roleAssignmentScheduleRequests` — `v1.0` (**`PARTIALLY VERIFIED`**).
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `POST /v1.0/roleManagement/directory/roleAssignmentScheduleRequests`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `Authorization`, `Content-Type: application/json`; no POST query params.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `RoleAssignmentSchedule.ReadWrite.Directory` (least) -> `.Remove.Directory`, `RoleManagement.ReadWrite.Directory`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Privileged Role Administrator.
19. **Original Microsoft Graph request body (`Tech Reference` — INCOMPLETE PROVISIONAL SKELETON ONLY; DEPENDS ON `DEC-06`)**:
    - Official `rbacapplication-post-roleassignmentschedulerequests` table lists `action`, `roleDefinitionId`, `principalId`, `directoryScopeId`, **AND `scheduleInfo` (`requestSchedule`) as `Required`** (unlike `ACT-11`, this page has NO `"Optional when action is adminRemove"` exception and provides **no executable `adminRemove` example**).
    - **Non-executable incomplete skeleton** (`DEC-06` live check open):
    ```json
    {
      "action": "adminRemove",
      "justification": "SupportFlo Offboarding EMP-10482",
      "roleDefinitionId": "fdd7a751-b60b-444a-984c-02652fe8fa1c",
      "directoryScopeId": "/",
      "principalId": "071cc716-8147-4397-a5ba-b2105951cc0b",
      "scheduleInfo": "<REQUIRED_PER_TABLE_UNVERIFIED_ON_ADMINREMOVE_SEE_DEC_06>"
    }
    ```
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `action` (`unifiedRoleScheduleRequestActions`), `roleDefinitionId`, `principalId`, `directoryScopeId`/`appScopeId`, `scheduleInfo` (`Required` per table), optional `justification`/`customData`/`ticketInfo`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Target active/activated schedule must exist; **do NOT assume `ACT-10` shares `ACT-11`'s omitted-`scheduleInfo` exception without live check (`DEC-06`)**.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: **`PARTIALLY VERIFIED`** — `adminAssign` (`"Provisioned"`) and `selfActivate` (`"Granted"`) examples return `201 Created`; **no `adminRemove` response example or confirmed `status` value is documented on this page** (do NOT fabricate `"status": "Revoked"`).
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH`: `400`, `401`, `403`, `404`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Brief propagation lag before read-back & token claims clear.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Verify `ENTRA-ACT-12` before retrying `POST` after timeout (`idempotency_key`).
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `POST` on confirmed provisional canonical active-PIM removal route (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical route/JSON schema AND **`DEC-06` live verification or formal Phase 5 ruling on active-PIM `adminRemove` (`scheduleInfo` + `status`)**.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L583`), §15.2 (`L933`); MSFT [rbacapplication-post-roleassignmentschedulerequests](https://learn.microsoft.com/en-us/graph/api/rbacapplication-post-roleassignmentschedulerequests?view=graph-rest-1.0&utm_source=chatgpt.com), [unifiedroleassignmentschedulerequest](https://learn.microsoft.com/en-us/graph/api/resources/unifiedroleassignmentschedulerequest?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: **`PARTIALLY VERIFIED`** (`MSFT-DOC REF` incomplete on `adminRemove` `scheduleInfo`/status per `DEC-06`; `PROVISIONAL / MISSING CANONICAL SPEC` for canonical route; `VERIFIED (SF-REQ)`).

---

#### 2.11 `ENTRA-ACT-11` — Revoke Eligible PIM Directory Role Schedule
1. **Action ID and name**: `ENTRA-ACT-11` — Revoke Eligible PIM Directory Role Assignment Schedule.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `56` (*Remove privileged role eligibility and grants*), Flagship `L933` (*privileged eligibility*), **`DEC-03`**; canonical tool **`app.remove_entitlement`** (eligible PIM directory role scope).
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (tool `app.remove_entitlement` documented §11.1 `L583`; dedicated canonical eligibility-removal path/schema absent from §14.3).
4. **Canonical HTTP method**: `POST` *(provisional)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/entitlements/{entitlement_id}/remove` *(or dedicated `/v1/apps/{app}/accounts/{account_id}/pim-eligible-roles/remove` — **PROVISIONAL**)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`DEC-03` directory-role eligibility only; canonical route/schema Phase 5 open).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`, `{entitlement_id}` **`[PROVISIONAL / MISSING SPEC]`**.
8. **Canonical request body & headers**: §11.2 execution/idempotency envelope + `entitlement_kind="eligible_pim"`, `role_definition_id`, `scope`, `justification` **`[MISSING CANONICAL SPEC — Phase 5]`**.
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`RoleEligibilitySchedule.ReadWrite.Directory` / Privileged Role Admin equivalent).
10. **Canonical expected HTTP status & response semantics**: §11.2 envelope (`COMPLETED` / `ACCEPTED` / `NOT_FOUND`) confirming eligible schedule revoked (**exact canonical JSON schema Phase 5 open**).
11. **Canonical state transition & side effects**: Permanently revokes latent JIT eligibility so departed user can never self-activate role; **separate from `ACT-10`**.
12. **Canonical independent verification method**: Read back `ENTRA-ACT-12` (`GET /v1/apps/{app}/accounts/{account_id}/entitlements`) confirming zero remaining eligible roles.
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `NOT_FOUND`, `PERMISSION_DENIED`, `CONFLICT`; excludes PIM for Groups (`DEC-03`).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Create roleEligibilityScheduleRequests` — `v1.0` (**`VERIFIED (MSFT-DOC REF)`**).
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `POST /v1.0/roleManagement/directory/roleEligibilityScheduleRequests`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `Authorization`, `Content-Type: application/json`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `RoleEligibilitySchedule.ReadWrite.Directory` (-> `RoleManagement.ReadWrite.Directory`).
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Privileged Role Administrator.
19. **Original Microsoft Graph request body (`Tech Reference` — verified `adminRemove` schema omitting optional `scheduleInfo`)**:
    ```json
    {
      "action": "adminRemove",
      "justification": "SupportFlo Offboarding EMP-10482",
      "roleDefinitionId": "8424c6f0-a189-499e-bbd0-26c1753c96d4",
      "directoryScopeId": "/",
      "principalId": "071cc716-8147-4397-a5ba-b2105951cc0b"
    }
    ```
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: Independent `unifiedRoleEligibilityScheduleRequest` schema (`action`, `principalId`, `roleDefinitionId`, `directoryScopeId`/`appScopeId`; **explicitly documented exception: `scheduleInfo` is `"Optional when action is adminRemove"`**).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Must match an active eligible directory-role schedule; group-inherited eligibility must be removed via group membership (`ACT-20`).
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: **`201 Created`** (`"status": "Revoked"`, `"completedDateTime": null`, `"approvalId": null`, `"customData": null` per Microsoft Learn Example 2).
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH`: `400`, `401`, `403`, `404`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Slight delay possible before eligibility instance list settles.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Verify `ENTRA-ACT-12` before re-submitting after timeout (`idempotency_key`).
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `POST` on confirmed provisional eligible-PIM removal route (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical HTTP route & JSON payload reusing `app.remove_entitlement` vs separate endpoint (`Phase 5`).
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L583`), §15.2 (`L933`); MSFT [rbacapplication-post-roleeligibilityschedulerequests](https://learn.microsoft.com/en-us/graph/api/rbacapplication-post-roleeligibilityschedulerequests?view=graph-rest-1.0&utm_source=chatgpt.com), [unifiedroleeligibilityschedulerequest](https://learn.microsoft.com/en-us/graph/api/resources/unifiedroleeligibilityschedulerequest?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §11.1)` (tool); `PROVISIONAL / MISSING CANONICAL SPEC` (canonical HTTP route/schema); `VERIFIED (MSFT-DOC REF)` (separate from `ACT-10`!).

---

#### 2.12 `ENTRA-ACT-12` — Verify Privileged Role & Eligibility Removal
1. **Action ID and name**: `ENTRA-ACT-12` — Independent Verification of Active Roles & Eligible PIM Schedules.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `65`, `79`, `88–90`, Profile `L103` (`verify`); canonical tool **`verify.get_state` / `app.list_entitlements`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L855)`** (`GET .../entitlements`) + optional `GET /v1/operations/{operation_id}` (`L866`).
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/entitlements`
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`VERIFIED SF-REQ §14.3`).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`; filter params `[PROVISIONAL]`.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`RoleAssignmentSchedule.Read.Directory` + `RoleEligibilitySchedule.Read.Directory` reference).
10. **Canonical expected HTTP status & response semantics**: `200 OK` verifying **zero standing directory roles, zero active/activated PIM roles, and zero eligible PIM directory role schedules** remain (`exact schema keys Phase 5`).
11. **Canonical state transition & side effects**: Privilege milestone transitions (`PENDING_VERIFY -> VERIFIED`, `PARTIAL`, or `FAILED`).
12. **Canonical independent verification method**: Authoritative postcondition read (`verify.get_state`) completely independent of `ACT-09`/`10`/`11` write responses.
13. **Canonical error, unsupported & fault-injection handling**: Bounded polling under `DELAY_PROPAGATION`; catches `SUCCESS_NO_MUTATION` where removal returned `ACCEPTED` without clearing stored eligibility/grant.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List roleAssignmentScheduleInstances` + `List roleEligibilityScheduleInstances` — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/roleManagement/directory/roleAssignmentScheduleInstances?$filter=principalId eq '{id}'` and `GET /v1.0/roleManagement/directory/roleEligibilityScheduleInstances?$filter=principalId eq '{id}'`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `$filter`, `$select`, `$expand`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `RoleAssignmentSchedule.Read.Directory` + `RoleEligibilitySchedule.Read.Directory`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, Security Reader, Security Operator, Security Admin, Privileged Role Admin.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: Both collections must return `value: []`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Checking only active assignments misses latent JIT eligibility — **both** active and eligible collections must be verified empty.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` `{"value": []}`.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `@odata.nextLink`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404` (only on specific request lookup), `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Bounded wait for replication lag fixtures (`L876`).
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` `/entitlements` assertion (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Confirmed JSON key structure distinguishing zero active vs zero eligible directory roles.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §11.1 (`L591`), §14.3 (`L855`); MSFT [rbacapplication-list-roleassignmentscheduleinstances](https://learn.microsoft.com/en-us/graph/api/rbacapplication-list-roleassignmentscheduleinstances?view=graph-rest-1.0&utm_source=chatgpt.com), [rbacapplication-list-roleeligibilityscheduleinstances](https://learn.microsoft.com/en-us/graph/api/rbacapplication-list-roleeligibilityscheduleinstances?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)`; `VERIFIED (MSFT-DOC REF)`.

---

### Group D: MFA Authentication Methods (`ENTRA-ACT-13` – `ENTRA-ACT-15`)

#### 2.13 `ENTRA-ACT-13` — Discover Registered Authentication Methods
1. **Action ID and name**: `ENTRA-ACT-13` — List Supported Registered MFA Factors.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `54` (*Revoke supported sessions and employee MFA methods per policy*), Profile `L103` (`MFA factors`), Flagship `L933`; **requires dedicated canonical MFA operation** (distinct from generic `app.list_entitlements`).
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (SupportFlo §14.3 has no authentication-methods route; MFA cannot collapse blindly into generic entitlements without factor-type semantics).
4. **Canonical HTTP method**: `GET` *(provisional)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/auth-methods` *(or `/mfa-methods` — **PROVISIONAL ROUTE, Phase 5 confirmation required**)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`MFA factors` required by `L103`, `L933`; canonical route/schema `PROVISIONAL`).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`; **NO arbitrary query/filter options** (mirrors Microsoft's strict query-parameter rejection on `authentication/methods`).
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`UserAuthenticationMethod.Read.All` scope reference; role-based phone masking caveat noted).
10. **Canonical expected HTTP status & response semantics**: `200 OK` list of registered supported MFA methods with `method_id` (`fixed` for phone/email, dynamic for Authenticator/FIDO2/OATH/WHfB/TAP/Platform Credential) and `method_type`; **must NOT expose default MFA method flag, per-user MFA state, Hardware OATH, or security questions (`DEC-02`, `DEC-06`, `GAP-06`)**. Exact JSON envelope missing (Phase 5).
11. **Canonical state transition & side effects**: Read-only; drives type-specific MFA cleanup routing (`ENTRA-ACT-14`).
12. **Canonical independent verification method**: Re-queried inside `ENTRA-ACT-15` post-cleanup.
13. **Canonical error, unsupported & fault-injection handling**: Must reject unsupported query parameters (`4xx`/`POLICY_BLOCKED`), honor `60`s timeout simulation, and preserve `GAP-06` visibility gap honestly (`DEC-06`).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List methods` (`authentication: list methods`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/users/{id | userPrincipalName}/authentication/methods`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: **NONE SUPPORTED** (*"This method doesn't support optional query parameters"*).
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: App & Delegated `UserAuthenticationMethod.Read.All` (-> `.ReadWrite.All`).
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, Authentication Administrator (masked phone numbers), Privileged Authentication Administrator.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `value[]` polymorphic `authenticationMethod` subtypes (`@odata.type`, `id`, `phoneNumber`/`phoneType`, `displayName`, etc.).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Passing `$select`/`$filter` fails (`400`); timeout **`60`s**; **excludes** default MFA method, per-user MFA state, Hardware OATH, security questions; unsupported in China 21Vianet.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` polymorphic method collection.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`; no query paging documented.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404`, `429`, `503`, `504` (`60`s timeout).
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Near-immediate read per user.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` with `60`s timeout on confirmed provisional MFA route (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Approved canonical route name (`/auth-methods` vs `/mfa-methods`), JSON field names (`method_type`, `fixed` IDs vs opaque IDs), and masking rule parity.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo `L103`, `L933`, `Act 54`; MSFT [authentication-list-methods](https://learn.microsoft.com/en-us/graph/api/authentication-list-methods?view=graph-rest-1.0&utm_source=chatgpt.com), [authenticationmethods-overview](https://learn.microsoft.com/en-us/graph/api/resources/authenticationmethods-overview?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ)` (requirement); `PROVISIONAL / MISSING CANONICAL SPEC` (dedicated MFA canonical route/schema); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.14 `ENTRA-ACT-14` — Delete Employee MFA Factors (Method-Specific & Default-Phone Refusal)
1. **Action ID and name**: `ENTRA-ACT-14` — Delete Registered Employee MFA Method (Type-Aware + Default-Phone Exception).
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `54` (*Revoke supported sessions and employee MFA methods per policy*), Profile `L103`, Flagship `L933`, **`DEC-02`**; **requires dedicated canonical MFA operation** (cannot be collapsed into generic `app.remove_entitlement` without factor-type routing & phone constraints).
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (no MFA mutation endpoint in SupportFlo §14.3).
4. **Canonical HTTP method**: `DELETE` *(or typed `POST .../remove` — **PROVISIONAL**, Phase 5 confirmation)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/auth-methods/{method_id}` *(with mandatory `method_type` parameter/segment or path; `PATCH` path needed if supporting documented `mobile` number update flow — **PROVISIONAL ROUTE**)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`DEC-02` & `DEC-06` non-bypassable exception rules enforced; canonical route/schema `PROVISIONAL`).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`, `{method_id}` (`fixed` phone/email GUIDs preserved semantically: `mobile`=`3179e48a-...`, `alternateMobile`=`b6332ec1-...`, `office`=`e37fc753-...`, `email`=`3ddfcfc8-...`) + `method_type` **`[PROVISIONAL / MISSING SPEC]`**.
8. **Canonical request body & headers**: §11.2 execution/idempotency envelope + `method_type` validation + isolated simulator auth (`exact JSON body MISSING SPEC`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`UserAuthenticationMethod.ReadWrite.All` / `fido2`: `UserAuthMethod-Passkey.ReadWrite.All` scope reference).
10. **Canonical expected HTTP status & response semantics**:
    - Supported non-default factor removed -> §11.2 `COMPLETED` / `204` (`200`) operation result.
    - **Default Azure MFA phone lock (`DEC-02`)** -> **explicit refusal (`POLICY_BLOCKED` / `CONFLICT` / `exception` — exact canonical HTTP error envelope open in Phase 5; NEVER returns fake `COMPLETED` / `204`!)**.
    - **`mobile` deleted while `alternateMobile` exists** -> explicit refusal (`unsupported`/error per Microsoft's documented dependency rule).
11. **Canonical state transition & side effects**: Unregisters supported factor (`Registered -> Deleted`), OR preserves default Azure MFA phone factor unchanged while recording `PARTIAL` cleanup + open ServiceNow exception (`DEC-02`, `L1132`). Other safe containment tasks proceed unblocked!
12. **Canonical independent verification method**: Mandatory read-back via `ENTRA-ACT-15` verifying deleted factors and honestly surfacing preserved default phone (`PARTIAL` + exception owner/SLA).
13. **Canonical error, unsupported & fault-injection handling**: `SF-POLICY` (`DEC-02` default-phone `POLICY_BLOCKED` + exception creation); `SIM-FAULT` (`429`, `503`); `externalAuthenticationMethod` & `qrCodePinAuthenticationMethod` excluded from initial P0 (`GAP-16`, `DEC-06` -> return explicit `unsupported` if queried).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `8` method-specific `Delete *AuthenticationMethod` APIs — `v1.0` (must NOT be collapsed into one generic Graph delete).
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `DELETE /v1.0/users/{id}/authentication/{phoneMethods|microsoftAuthenticatorMethods|fido2Methods|softwareOathMethods|emailMethods|windowsHelloForBusinessMethods|temporaryAccessPassMethods|platformCredentialMethods}/{id}`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: Fixed phone IDs (`3179e48a-750b-4051-897c-87b9720928f7`, `b6332ec1-7057-4abe-9331-3d72feddfe41`, `e37fc753-ff3b-4958-9484-eaa9425c82bc`) and fixed email ID (`3ddfcfc8-9383-446f-83cc-3ab9be4be18f`).
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `fido2Methods`: `UserAuthMethod-Passkey.ReadWrite.All`; other 7 methods: `UserAuthenticationMethod.ReadWrite.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Authentication Administrator (non-admin targets) / Privileged Authentication Administrator (admins/role-assignable groups).
19. **Original Microsoft Graph request body (`Tech Reference`)**: None (`Don't supply a request body`).
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: Path IDs only.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference` — `phoneauthenticationmethod-delete` verbatim rules)**:
    - **Documented Update-Then-Delete Rule (`mobile` + `alternateMobile`)**: *"A user can't have an `alternateMobile` number without a `mobile` number. If you want to remove a `mobile` number from a user that also has an `alternateMobile` number, first update the `mobile` number to the new number, then delete the `alternateMobile` number."*
    - **Full Offboarding Removal Order**: Delete `alternateMobile` (`b6332ec1-...`) **before** deleting `mobile` (`3179e48a-...`); refuse deleting `mobile` while `alternateMobile` remains.
    - **Default Azure MFA Method Lock**: *"You can't delete a phone method if it's set as the default authentication method for Azure MFA."*
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `204 No Content`.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `request-id`, `client-request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH` (`401`, `403` incl. `ngcmfa` claims challenge on `/me`, `404`, `429`, `503`) + `DOC-ENDPOINT` **behavioral prohibitions** (mobile/alternateMobile rule & default Azure MFA phone refusal — Microsoft Learn does **not** specify a literal HTTP status code or `error.code` string on `phoneauthenticationmethod-delete`, so any simulator HTTP status e.g. `4xx`/`POLICY_BLOCKED` remains a provisional mapping pending `DEC-02`/`DEC-06`).
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Brief propagation lag; `passwordAuthenticationMethod` untouched; `externalAuthenticationMethod`/`qrCodePinAuthenticationMethod` DELETE specs absent (`GAP-16`).
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Graph `DELETE` retry returns `404`; canonical `idempotency_key` + `ACT-15` verification handles recovery replay (`Activity 82`).
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` loop routing by `method_type`, ordering `alternateMobile` before `mobile`, catching refusal cleanly into SupportFlo exception (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Dedicated canonical MFA delete path/body, exact HTTP refusal code/envelope for default-phone block (`DEC-02`), and whether `PATCH` `mobile` canonical update is needed alongside delete.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo `Act 54`, `L103`, `L933`, `L1132`; MSFT [phoneauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/phoneauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [microsoftauthenticatorauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/microsoftauthenticatorauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [fido2authenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/fido2authenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [softwareoathauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/softwareoathauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [emailauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/emailauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [windowshelloforbusinessauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/windowshelloforbusinessauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [temporaryaccesspassauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/temporaryaccesspassauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com), [platformcredentialauthenticationmethod-delete](https://learn.microsoft.com/en-us/graph/api/platformcredentialauthenticationmethod-delete?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ)` + `DEC-02`; `PROVISIONAL / MISSING CANONICAL SPEC` (canonical route/refusal HTTP code); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.15 `ENTRA-ACT-15` — Verify Resulting Authentication Method State
1. **Action ID and name**: `ENTRA-ACT-15` — Independent Read-Back of Registered MFA Methods & Exception State.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `65`, `79`, `81`, `88–90`, Profile `L103`, **`DEC-02`**; canonical tool **`verify.get_state`**.
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (companion read to `ACT-13`: `/v1/apps/{app}/accounts/{account_id}/auth-methods`).
4. **Canonical HTTP method**: `GET` *(provisional)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/auth-methods` *(provisional)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (`DEC-02` partial completion & exception verification; canonical route `PROVISIONAL`).
7. **Canonical path & query parameters**: `{app}`, `{account_id}`; no arbitrary filter query parameters.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`UserAuthenticationMethod.Read.All` equivalent).
10. **Canonical expected HTTP status & response semantics**: `200 OK` returning actual remaining MFA methods (`password` only when fully cleared, OR surviving default Azure MFA phone method triggering `PARTIAL` + exception record — never fabricated empty list!).
11. **Canonical state transition & side effects**: Verification transition (`VERIFIED` or `PARTIAL` + documented exception `DEC-02`, `L1132`).
12. **Canonical independent verification method**: Direct read-back verifying actual persisted MFA registrations rather than trusting `ACT-14` call ack.
13. **Canonical error, unsupported & fault-injection handling**: Bounded polling on `DELAY_PROPAGATION`; `60`s timeout guard; `SF-POLICY` surfaces `PARTIAL` cleanly when default phone blocks deletion.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List methods` (`GET /v1.0/users/{id}/authentication/methods`) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/users/{id | userPrincipalName}/authentication/methods`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: Zero query params permitted.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `UserAuthenticationMethod.Read.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, Authentication Admin, Privileged Authentication Admin.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: Same `authenticationMethod[]` schema as `ACT-13`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Cannot read default MFA flag directly in `v1.0`.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` (`passwordAuthenticationMethod` only when cleared, or remaining blocked default phone).
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `Content-Type: application/json`, `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404`, `429`, `503`, `504`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Poll boundedly if delayed propagation fixture is configured.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` on confirmed provisional MFA read route (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Approved canonical MFA JSON schema & `PARTIAL` / exception correlation key format.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo `Act 65, 79, 81, 88–90`, `L1132`; MSFT [authentication-list-methods](https://learn.microsoft.com/en-us/graph/api/authentication-list-methods?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ)` + `DEC-02`; `PROVISIONAL / MISSING CANONICAL SPEC`; `VERIFIED (MSFT-DOC REF)`.

---

### Group E: Guest Identity Handling (`ENTRA-ACT-16` – `ENTRA-ACT-17`)

#### 2.16 `ENTRA-ACT-16` — Discover Associated Guest Identities & Grants
1. **Action ID and name**: `ENTRA-ACT-16` — Discover B2B Guest Identities (`#EXT#`) & Acceptance State.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `19` (*Discover guest/customer/vendor access*), Profile `L103` (`guest accounts`), Flagship `L933` (`guest grant`); canonical tool **`iam.discover_accounts`**.
3. **Canonical simulator operation & route status**: **Reuse §14.3 `GET /v1/apps/{app}/accounts?worker_id=...` (`VERIFIED SF-REQ L853`)** + **`PROVISIONAL` query parameters** (`account_type=guest` / `sponsor_id` / external email filters absent from §14.3).
4. **Canonical HTTP method**: `GET`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts?worker_id={id}` *(provisional guest filter `&account_type=guest`)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (base route §14.3 verified; guest-specific filter params `PROVISIONAL`).
7. **Canonical path & query parameters**: `{app}`, `worker_id` (plus provisional guest/sponsor filters).
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`User.Read.All` equivalent; guest accounts blocked from directory discovery).
10. **Canonical expected HTTP status & response semantics**: `200 OK` returning B2B guest `account_id`, `account_type="Guest"`, UPN/external email, invitation acceptance status (`PendingAcceptance` / `Accepted`), and `sign_in_allowed` (`exact guest JSON fields Phase 5`).
11. **Canonical state transition & side effects**: Read-only; populates guest & external access inventory.
12. **Canonical independent verification method**: Confirm guest sponsor/email correlation prior to `ACT-17` containment (`verify.get_state`).
13. **Canonical error, unsupported & fault-injection handling**: Enforces URL encoding safety (`# -> %23`) if UPN appears in path/query; returns explicit `unsupported` for external home-tenant discovery outside resource tenant (`DEC-06`).
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List users` (`userType eq 'Guest'`) or `Get user` — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/users?$filter=userType eq 'Guest'...&$count=true` or `GET /v1.0/users/{alias_domain.com%23EXT%23@tenant.onmicrosoft.com}`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `$select=id,userPrincipalName,mail,accountEnabled,userType,creationType,externalUserState,externalUserStateChangeDateTime`, `ConsistencyLevel: eventual` if `endsWith`/`ne`/`$count=true`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `User.Read.All` -> `Directory.Read.All`.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Global Reader, User Admin, Guest Inviter.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `userType` (`"Guest"`), `creationType` (`"Invitation"`), `externalUserState` (`"PendingAcceptance"`/`"Accepted"`), `#EXT#` UPN, `accountEnabled`.
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: Unescaped `#` breaks HTTP routing (`URISyntaxException` / `400`); discovers resource-tenant guests only.
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` Guest collection/entity.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `@odata.nextLink` preserving `ConsistencyLevel: eventual`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403`, `404`, `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Eventually Consistent Index lag on advanced filters.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` on canonical `/accounts` with RFC 3986 `%23` encoding discipline (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical query parameter names (`account_type=guest`, `sponsor_worker_id`) and B2B acceptance status keys.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo `Act 19`, `L103`, `L933`; MSFT [user-list](https://learn.microsoft.com/en-us/graph/api/user-list?view=graph-rest-1.0&utm_source=chatgpt.com), [external-id/user-properties](https://learn.microsoft.com/en-us/entra/external-id/user-properties?utm_source=chatgpt.com), [what-is-b2b](https://learn.microsoft.com/en-us/entra/external-id/what-is-b2b?utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)` (base route); `PROVISIONAL` (guest query/fields); `VERIFIED (MSFT-DOC REF)`.

---

#### 2.17 `ENTRA-ACT-17` — Contain Guest Identity Access Non-Destructively (`disable`)
1. **Action ID and name**: `ENTRA-ACT-17` — Non-Destructive Resource-Tenant Guest Sign-In Disable.
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activity `64` (*Remove guest/client access or track external owner completion*), Profile `L103` (`Block sign-in`), Flagship `L933` (`guest grant`), Safeguard `L1205` (`allow_unapproved_data_deletion: false`); canonical tool **`iam.disable_account`**.
3. **Canonical simulator operation & route status**: **`VERIFIED (SF-REQ §14.3 L857)`** — `POST /v1/apps/{app}/accounts/{account_id}/disable` applied to scoped guest `account_id`.
4. **Canonical HTTP method**: `POST`
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/accounts/{account_id}/disable`
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (non-destructive `S2` containment verified `SF-REQ`; guest deletion remains `S4` separate `ACT-18`).
7. **Canonical path & query parameters**: `{app}`, guest `{account_id}`.
8. **Canonical request body & headers**: §11.2 execution/idempotency envelope (`expected_owner`/sponsor link, `policy_decision_ref`) + isolated simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth + Policy Gate (`S2` block permitted; `S4` deletion blocked by default).
10. **Canonical expected HTTP status & response semantics**: §11.2 operation envelope (`COMPLETED` / `ACCEPTED` / `ALREADY_IN_DESIRED_STATE`), preserving honest metadata that home-tenant guest identity & home sessions are **outside resource-tenant control (`DEC-06`)**.
11. **Canonical state transition & side effects**: Guest `sign_in_allowed: true -> false` in resource tenant (reversible, audit preserved); does **NOT** disable external home user and does **NOT** revoke home-tenant B2B sessions.
12. **Canonical independent verification method**: Read back `GET /v1/apps/{app}/accounts/{account_id}` (`sign_in_allowed == false`, `account_type == "Guest"`).
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `NOT_FOUND`, `PERMISSION_DENIED`; `SF-POLICY` keeps deletion blocked without `S4` (`ACT-18`); `SIM-FAULT`: `409` concurrency retry, `429`, `503`.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `Update user` (`PATCH` guest) — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `PATCH /v1.0/users/{guestId | encodedGuestUpnWith%23EXT%23}`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: `Authorization`, `Content-Type: application/json`; `%23` encoding mandatory for `#EXT#`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `User.EnableDisableAccount.All + User.Read.All` (-> `User.ReadWrite.All`).
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: User Administrator (non-admin guests), Entra SOC Identity Responder, Privileged Authentication Administrator.
19. **Original Microsoft Graph request body (`Tech Reference`)**: `{"accountEnabled": false}`.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `accountEnabled` (`Boolean`).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: `revokeSignInSessions` does not revoke B2B external home-tenant sessions (`DEC-06` explicit non-fabrication).
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `204 No Content`.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `request-id`.
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `DOC-GENERAL-GRAPH`: `400`, `401`, `403`, `404`, `429`, `503` (plus `409 Conflict` supported as `SIM-FAULT` / general Graph concurrency retry scenario).
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Brief propagation lag; non-CAE resource tokens survive until expiry (`60–90`m).
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Idempotent (`false -> false` returns success / `ALREADY_IN_DESIRED_STATE`).
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `POST` `/disable` on guest `account_id` + read-back verification (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Confirmed canonical field noting external-owner completion tracking (`Activity 64`) alongside resource-tenant disable.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo `Act 64`, `L103`, `L933`, `L1205`, §14.3 (`L857`); MSFT [user-update](https://learn.microsoft.com/en-us/graph/api/user-update?view=graph-rest-1.0&utm_source=chatgpt.com), [user-revokesigninsessions](https://learn.microsoft.com/en-us/graph/api/user-revokesigninsessions?view=graph-rest-1.0&utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ §14.3)`; `VERIFIED (MSFT-DOC REF)`.

---

### Group F: Verification, Auditing & `24h/7d/30d` Reconciliation (`ENTRA-ACT-25`)

#### 2.18 `ENTRA-ACT-25` — Query Simulator Audit Events & Sign-In Telemetry
1. **Action ID and name**: `ENTRA-ACT-25` — Read Simulator Directory Audits & Post-Exit Sign-In Telemetry (`24h/7d/30d` Reconciliation).
2. **SupportFlo business requirement & canonical tool (`§11.1`)**: Activities `65`, `79`, `86` (Clearance Report), `88`, `89`, `90` (`24h`/`7d`/`30d` reconciliation), §14.1 (`L793` *Simulator audit events*), `L963`; paired with **`verify.get_state`**.
3. **Canonical simulator operation & route status**: **`PROVISIONAL ROUTE — MISSING CANONICAL SPEC`** (SupportFlo §14.1 diagram references `SIM --> AUD`, but §14.3 exposes no audit-log / sign-in read path).
4. **Canonical HTTP method**: `GET` *(provisional)*
5. **Canonical simulator endpoint path**: `/v1/apps/{app}/audit-events` and `/v1/apps/{app}/accounts/{account_id}/sign-ins` *(provisional — Phase 5 approval required)*
6. **Canonical / Phase 4.3 classification & disposition**: `CONFIRMED P0 CORE` (reconciliation & audit requirement `VERIFIED SF-REQ`; canonical read route `PROVISIONAL`; licensing representation open under `DEC-03`).
7. **Canonical path & query parameters**: `{app}`, optional `{account_id}`, time-range parameters (`since`/`until`) **`[PROVISIONAL / MISSING SPEC]`**.
8. **Canonical request body & headers**: None; isolated tenant-bound simulator auth (`DEC-01`).
9. **Authentication (Isolated Simulator Boundary — `DEC-01`)**: Tenant-bound isolated simulator auth (`AuditLog.Read.All` equivalent; **`DEC-03` open licensing flag check** for sign-in telemetry access).
10. **Canonical expected HTTP status & response semantics**: `200 OK` paginated audit event list (recording every canonical mutation + `correlationId`/`execution_id`) + historical sign-in telemetry (`created_at`, `outcome`, `app_id`, lowercase home guest UPN behavior) (**exact JSON schema Phase 5 open**).
11. **Canonical state transition & side effects**: Read-only reconciliation; flags post-exit login attempts (`status == 0` past grace window) or unauthorized re-enable/recreate events (`Activity 83`, `L963`). **Telemetry never substitutes for live account/entitlement/MFA state verification (`verify.get_state`)!**
12. **Canonical independent verification method**: Combine `ENTRA-ACT-02`/`03`/`06`/`12`/`15` live state checks + `ENTRA-ACT-25` telemetry at `+24h`, `+7d`, and `+30d`.
13. **Canonical error, unsupported & fault-injection handling**: `SF-CANONICAL`: `PERMISSION_DENIED` (if unlicensed telemetry toggle set under `DEC-03`), `400` invalid filter range; `SIM-FAULT`: `recreated account`, delayed audit ingestion.
14. **Original Microsoft Graph API & version (`Tech Reference`)**: `List directoryAudits` & `List signIns` — `v1.0`.
15. **Original Microsoft Graph HTTP method & endpoint (`Tech Reference`)**: `GET /v1.0/auditLogs/directoryAudits` and `GET /v1.0/auditLogs/signIns`.
16. **Original Microsoft Graph parameters & headers (`Tech Reference`)**: Time-bounded `$filter` (`eq`, `ge`, `le`, `startswith` on `directoryAudits`), `$top` (max `1000` on `signIns`), `$orderby`, `$skiptoken`.
17. **Original Microsoft Graph least-privileged permissions (`Tech Reference`)**: `AuditLog.Read.All` (`Directory.Read.All` on audits); **`appliedConditionalAccessPolicies` omitted unless `Policy.Read.*` also granted**.
18. **Original Microsoft Graph directory roles (`Tech Reference`)**: Reports Reader, Security Reader, Security Admin, Global Reader, Security Operator.
19. **Original Microsoft Graph request body (`Tech Reference`)**: None.
20. **Original Microsoft Graph mandatory/optional fields & types (`Tech Reference`)**: `directoryAudit` (`id`, `category`, `correlationId`, `result`, `activityDisplayName`, `activityDateTime`, `initiatedBy`, `targetResources[]`); `signIn` (`id`, `createdDateTime`, `userPrincipalName`, `userId`, `appDisplayName`, `status`, `appliedConditionalAccessPolicies[]`).
21. **Original Microsoft Graph validation rules & restrictions (`Tech Reference`)**: **`signIns` requires Entra ID P1 or P2** (`DEC-03`); `signIns.userPrincipalName` stores lowercase home/external UPN rather than `#EXT#`; telemetry is historical, never live session enumeration (`Task E`).
22. **Original Microsoft Graph success status & response (`Tech Reference`)**: `200 OK` collection envelopes.
23. **Original Microsoft Graph response headers & pagination (`Tech Reference`)**: `@odata.nextLink` / `$skiptoken` (max `1000`).
24. **Original Microsoft Graph documented error & status codes (`Tech Reference`)**: `400`, `401`, `403` (missing perm or P1/P2 license on `signIns`), `429`, `503`.
25. **Original Microsoft Graph propagation & token/session residual constraints (`Tech Reference`)**: Pipeline ingestion lag behind live directory state.
26. **Idempotency & retry behavior (`SF + Graph Behavior Ref`)**: Strictly idempotent read.
27. **AutomationEdge mapping boundary (`ARC 6.5-R4.7` / `DEC-05`)**: Logical `ARC` `GET` reconciliation sweep (`DEC-05` deferred).
28. **Missing canonical specifications & open Phase 5 questions**: Exact canonical `/audit-events` & `/sign-ins` route schemas, AND **`DEC-03` open licensing tier representation**.
29. **Relevant official SupportFlo & Microsoft Learn citations**: SupportFlo §14.1 (`L793`), §15.3 (`L963`), `Act 65, 79, 86, 88–90`; MSFT [directoryaudit-list](https://learn.microsoft.com/en-us/graph/api/directoryaudit-list?view=graph-rest-1.0&utm_source=chatgpt.com), [signin-list](https://learn.microsoft.com/en-us/graph/api/signin-list?view=graph-rest-1.0&utm_source=chatgpt.com), [concept-audit-logs](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/concept-audit-logs?utm_source=chatgpt.com), [concept-sign-ins](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/concept-sign-ins?utm_source=chatgpt.com).
30. **Evidence classification**: `VERIFIED (SF-REQ)` (reconciliation requirement); `PROVISIONAL / MISSING CANONICAL SPEC` (audit route + `DEC-03` licensing); `VERIFIED (MSFT-DOC REF)`.

---

## 3. Non-Core, Candidate, `S4` & Excluded `beta` Specifications (`DEC-03`, `DEC-04`, `DEC-06`)

> **Strict Separation Notice**: None of the operations below are approved **Confirmed P0 Core** Entra Simulator contracts. Resource ownership strictly isolates Entra from M365, Active Directory, Purview, Intune, and native SaaS app profiles (`DEC-04`). Unverified `beta` features are excluded from initial P0 scope (`DEC-06`).

### 3.1 `P0 CANDIDATE — PENDING CONFIRMATION`: Cloud Group Membership & Ownership (`ENTRA-ACT-19`, `ENTRA-ACT-20`)
*(Awaiting cross-profile ownership confirmation under **`DEC-04`** between AD `L102`, Entra `L103`, and M365 `L104`/`Activity 36`)*
- **Canonical Simulator Alignment (`§14.3`, `§11.1`)**: Conceptually maps to `GET /v1/apps/{app}/accounts/{account_id}/resources` (`app.list_owned_resources`), `POST /v1/apps/{app}/resources/{resource_id}/transfer` (`app.transfer_ownership`, requiring `S3` successor approval), and `app.remove_entitlement` (`provisional`). Missing Entra group-specific canonical schemas remain `PROVISIONAL`.
- **Original Microsoft Graph Reference Constraints (`v1.0` Behavior Reference)**:
  - Graph ref endpoints: `GET /v1.0/users/{id}/transitiveMemberOf/microsoft.graph.group?$count=true`, `GET /groups/{id}/owners`, **`DELETE /groups/{g}/members/{u}/$ref`**, `POST /groups/{g}/owners/$ref`, `DELETE /groups/{g}/owners/{u}/$ref`.
  - **Mandatory Constraints Preserved**: NEVER omit `/$ref` (Graph deletes the user otherwise); Dynamic (`DynamicMembership`), Mail-Enabled Security, Distribution, and On-Premises Synced groups do not support cloud direct membership writes; `group-delete-owners` documents *"the last owner (a user object) of the group cannot be removed"* until a successor is added (provisional simulator refusal without claiming literal HTTP error codes); `isAssignableToRole=true` member removal requires `RoleManagement.ReadWrite.Directory` (`GAP-03` owner contradiction preserved open).

### 3.2 `P0 CANDIDATE — PENDING CONFIRMATION`: Enterprise App Role Assignments (`ENTRA-ACT-21`, `ENTRA-ACT-22`)
*(Awaiting cross-profile ownership confirmation under **`DEC-04`**: individual application simulators own native app roles; zero duplicated authoritative state in Entra)*
- **Canonical Simulator Alignment (`§14.3`, `§11.1`)**: Entra exposes only reference-level entitlement visibility (`GET /v1/apps/{app}/accounts/{account_id}/entitlements`) if Entra-side SaaS assignment cleanup is confirmed, OR delegates native role cleanup to each target application profile without duplicating app state.
- **Original Microsoft Graph Reference Constraints (`v1.0` Behavior Reference)**:
  - Graph ref endpoints: `GET /v1.0/users/{id}/appRoleAssignments`, `DELETE /v1.0/servicePrincipals/{resourceId}/appRoleAssignedTo/{id}` (`AppRoleAssignment.ReadWrite.All`, `204 No Content`), companion `DELETE /v1.0/users/{id}/appRoleAssignments/{id}` (exact failure codes undocumented — provisional).
  - **Mandatory Constraints Preserved**: Distinct from Entra directory roles; group-inherited `principalId == groupId` grants require group membership removal (`ACT-20`); disabling an `appRole` (`isEnabled: false`) does **not** revoke existing grants or token `roles` claims.

### 3.3 `S4 POLICY-GATED`: Guest Deletion (`ENTRA-ACT-18`) & Employee Soft-Deletion / Restoration (`ENTRA-ACT-24`)
*(Guarded by SupportFlo Tier `S4` `L534`, `L1205` `allow_unapproved_data_deletion: false`, Legal Hold `Activities 43, 50`)*
- **Canonical Simulator Alignment**: SupportFlo §14.3 deliberately omits destructive account-deletion routes from T0/T1 simulator surfaces. Any future `S4`-gated canonical delete/restore operation is **`PROVISIONAL / S4-GATED ONLY`** and must deny unapproved execution with `POLICY_BLOCKED`.
- **Original Microsoft Graph Reference (`v1.0` Behavior Reference)**: `DELETE /v1.0/users/{id}` (`User.ReadWrite.All`; app-only `User.ReadWrite.All` blocked on privileged admin targets `GAP-08`) and `POST /v1.0/directory/deletedItems/{id}/restore` (`User.DeleteRestore.All`, `30d` window, auto-restores licenses; AD sync resurrects soft-deleted hybrid users if AD remains active).

### 3.4 `CONDITIONAL EDGE CASE — EXCLUDED FROM INITIAL P0 SCOPE (DEC-06)`: Hybrid Source of Authority (`ENTRA-ACT-23`)
> **EXCLUDED FROM INITIAL P0 SCOPE (`DEC-06`)**: Per `DEC-06`, unverified `beta` APIs are excluded from initial Entra simulator delivery. Microsoft Graph `onpremisessyncbehavior-update` (`PATCH /beta/users/{id}/onPremisesSyncBehavior`) and rollback `/beta/directory/onPremisesSynchronization/{id}` remain unresolved against conceptual `v1.0` guidance (`GAP-02`) and are preserved strictly as out-of-P0 technical reference.

### 3.5 Excluded P2 / Unresolved Topics & `NOT APPLICABLE` Boundaries (`DEC-03`, `DEC-04`, `DEC-06`)
- **Excluded Full Entra P2 / IGA (`DEC-03`, `GAP-11`, `GAP-14`)**: Full Entra P2 emulation, PIM for Groups, Access Reviews, Lifecycle Workflows, and Entitlement Management are out of scope.
- **Per-User Delegated OAuth Consents (`GAP-10`) & Unverified MFA Delete Types (`GAP-16`)**: Excluded from initial P0 unless specifically approved (`DEC-04` / `DEC-06`).
- **Explicit `NOT APPLICABLE` Sibling Ownership (`DEC-04`)**: M365 mailboxes/OneDrive/Teams/M365 licensing (`L104`), Purview holds (`L105`), Intune devices (`L110`), Active Directory (`L102`), native SaaS app permissions, and tenant global policy edits (`authenticationMethodsPolicy`, `POST /invitations`, app registrations).
