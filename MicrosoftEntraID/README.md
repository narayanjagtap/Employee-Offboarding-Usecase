# Microsoft Entra ID Simulator (SupportFlo Enterprise Offboarding)

Runnable, independently deployable **Microsoft Entra ID Canonical Simulator** for the SupportFlo Enterprise Employee Offboarding platform. Reproduces all **`18` Confirmed P0 Entra ID operations (`ENTRA-ACT-01`–`17`, `ENTRA-ACT-25`)** over SupportFlo's canonical `/v1/apps/entra/...` REST API.

> **Final Release & GitHub Pre-Push Decision**: **`READY FOR GITHUB PUSH`** *(with documented `DEC-05` external AutomationEdge integration limitation)* — Full final verification against the multi-stage Docker container (`http://127.0.0.1:8030`) passed **`44/44` registered route checks (positive + negative)**, **`27/27` `pytest` tests**, **`5/5` Vitest tests**, **`4/4` Playwright browser E2E groups (`ENTRA-UI-TST-01`–`38`)**, **`64/64` Postman requests & assertions via `newman 6.2.3`** across `5` collections (`48` canonical baseline + `16` extended Admin/BFF) and Python HTTPX runner (`64/64`), **`21/21` OpenAPI `3.1.0` schema validations**, **`RESTORE_INTEGRITY=ok`** SQLite WAL hot-backup + safe restore check, and pre-push secret/hygiene audits (`0` production npm vulnerabilities). Live **AutomationEdge (`ARC 6.5-R4.7`)** execution remains **`AUTOMATIONEDGE_TEST_PENDING` (`DEC-05`)**, and `ALLOW_REAL_MICROSOFT_ENDPOINTS=false` keeps Microsoft production endpoints disabled.

## Web Application & Interactive URLs
- **Entra Simulator Portal UI:** `http://127.0.0.1:8030/ui` (redirects cleanly to `/ui/overview` or `/ui/login`)
- **Separate Demo Scenario Admin Console:** `http://127.0.0.1:8030/ui/admin`
- **Swagger / OpenAPI Docs:** `http://127.0.0.1:8030/docs`
- **Health & Readiness:** `http://127.0.0.1:8030/health` and `http://127.0.0.1:8030/ready`

## Current Implementation Baseline
- **Runtime & UI Stack**: Multi-stage Docker image (`node:22-alpine` Vite/React/TypeScript/Tailwind build → `python:3.11-slim` runtime), FastAPI `0.138.0`, Pydantic `2.13.4`, SQLite `3.45+` (WAL mode + `PRAGMA foreign_keys=ON` + `BEGIN IMMEDIATE` serialization, `--workers 1`), SQLAlchemy `2.0.52`, Alembic `1.14.1` (`7` vertical migrations `0001`–`0007`, **`21` actual database tables**).
- **Browser Auth & Plane Separation**: Runtime Portal authenticates via `HttpOnly` `SameSite=Lax` BFF cookies (`/_ui-auth/*`) + double-submit `X-CSRF-Token`; Admin Console authenticates separately (`/_admin-ui-auth/*`) using HMAC-SHA256 `HttpOnly` cookies; QA Oracle (`/_qa/*`) stays isolated (`X-QA-Oracle-Key` only). Zero tokens or secrets appear in browser JS or `localStorage`.
- **Canonical API Surface**: `18` Confirmed P0 operations across `21` OpenAPI `3.1.0` endpoints (`/v1/oauth/token`, `/v1/apps/entra/...`, `/v1/operations/{operation_id}`, `/_admin/*`, `/_qa/*`, `/health`, `/ready`). UI BFF support endpoints (`/ui`, `/_ui-auth/*`, `/_admin-ui-auth/*`, `/_ui/*`) are excluded from the canonical `21`-operation count.
- **Collection Execution**: Verified via genuine **Postman Newman `6.2.3`** (`npx.cmd --yes newman run ...`, `48/48` assertions) AND Python HTTPX fallback runner ([run_postman_contract_runner.py](./scripts/run_postman_contract_runner.py), `48/48`).
- **Outbound Isolation Note**: Zero outbound HTTP client code exists in `backend/app/`, zero remote CDNs exist in the Vite UI bundle, `ALLOW_REAL_MICROSOFT_ENDPOINTS=false` is enforced at startup (`config.py`), and `compose.yaml` `extra_hosts` maps `graph.microsoft.com` & `login.microsoftonline.com` to `127.0.0.1`.

## Groups, Enterprise-App SSO Assignments & Guest Sponsors (migration `0008_groups_apps_sponsors`)

Added for SupportFlo design §7 activities 11 (SaaS access discovery), 19 (guest/vendor discovery) and 64 (guest access removal / owner hand-off). Each endpoint maps to a real Microsoft Graph v1.0 capability. Writes use the standard §11.2 execution envelope (`case_id`, `task_id`, `execution_id`, `idempotency_key`), idempotent replay, `ALREADY_IN_DESIRED_STATE`, fault hooks, and audit events with the case id.

| Method & canonical route | Scope | Real Graph equivalent | Notes |
| :--- | :--- | :--- | :--- |
| `GET /v1/apps/entra/accounts/{id}/groups` | `entra.groups.read` | `GET /users/{id}/memberOf` | Security, Microsoft 365 (`Unified`) and dynamic groups. |
| `POST /v1/apps/entra/accounts/{id}/groups/{group_id}/remove` | `entra.groups.write` | `DELETE /groups/{id}/members/{id}/$ref` | Optional `expected_owner` / `expected_worker_id` guard (409). Dynamic group → `409 POLICY_BLOCKED` / `DYNAMIC_MEMBERSHIP`. |
| `GET /v1/apps/entra/accounts/{id}/app-assignments` | `entra.app_assignments.read` | `GET /users/{id}/appRoleAssignments` | Response carries `note`. |
| `POST /v1/apps/entra/accounts/{id}/app-assignments/{assignment_id}/remove` | `entra.app_assignments.write` | `DELETE /users/{id}/appRoleAssignments/{id}` | Response includes `note: "Removes the SSO assignment in Entra only; the account inside the target application is not deactivated"`. |
| `GET /v1/apps/entra/accounts/{id}/sponsors` | `entra.accounts.read` | `GET /users/{id}/sponsors` | Max 5 sponsors. |
| `POST /v1/apps/entra/accounts/{id}/sponsors` | `entra.sponsors.write` | `POST /users/{id}/sponsors/$ref` + `DELETE /users/{id}/sponsors/{id}/$ref` | Body `successor_worker_id` (e.g. `EMP-20002`), optional `replace_sponsor_worker_id` (e.g. `EMP-10482`). >5 → `SPONSOR_LIMIT_EXCEEDED`. |
| `GET /v1/apps/entra/accounts/{id}/sponsored-guests` | `entra.accounts.read` | (filter of users by sponsor) | Also `GET /v1/apps/entra/accounts?sponsor_worker_id=EMP-10482`. |

**Changed behaviour:** `POST .../revoke-sessions` on a **Guest** now returns `409 POLICY_BLOCKED` / `NOT_SUPPORTED_FOR_EXTERNAL_USERS` and changes nothing. Real `revokeSignInSessions` does not apply to external users. Contain a guest with `POST .../disable` (block sign-in).

**Seed additions** (admin seed/reset, and the `0008` migration for an already-seeded DB): Rahul (EMP-10482) is in `IT-Ops-Admins` (security), `VPN-Users` (security), `ITOps-All` (Microsoft 365) and `All-Employees-Dynamic` (dynamic). The decoy EMP-10483 is in `VPN-Users` and `All-Employees-Dynamic`. Rahul's SSO assignments are `Salesforce (SSO)`, `AWS IAM Identity Center (SSO)` and `ServiceNow (SSO)`, and the decoy also has `ServiceNow (SSO)`. Successor **Priya Nair EMP-20002** (`priya.nair@contoso.sim`) is a member account. Vendor guest `vendor.consultant_fabrikam.com#EXT#@contoso.sim` (worker id `EXT-VENDOR-01`) is sponsored by Rahul.

**Faults:** `PERMISSION_DENIED` gives 403 before any change. `TIMEOUT_AFTER_MUTATION` commits the change, then returns 504 `UNKNOWN_OUTCOME`. A retry with the same `idempotency_key` returns the committed result; a retry with a new key returns `ALREADY_IN_DESIRED_STATE`. `PUT /_admin/faults` now rejects unknown `fault_mode` values with **422** `UNSUPPORTED_FAULT_MODE`. Allowed values: `HTTP_429`, `HTTP_503`, `HTTP_500`, `CONFLICT`, `PERMISSION_DENIED`, `DELAY_PROPAGATION`, `SUCCESS_NO_MUTATION`, `TIMEOUT_AFTER_MUTATION`.

**UI:** the user detail page has the tabs **Groups**, **App assignments** and **Sponsored guests** (shown as **Sponsors** on a guest). They offer Remove, Block sign-in and Replace sponsor buttons, and every button calls the same canonical API. The Admin console fault builder lists the new operations and the `PERMISSION_DENIED` / `HTTP_500` modes.

## Not modelled / real-product limits

- **No session listing.** Graph has no API that lists a user's sign-in sessions. `revokeSignInSessions` only resets `signInSessionsValidFromDateTime`, so `GET .../sessions` reports `observable=false` and `live_sessions_status=unknown`. The simulator never creates per-session ACTIVE→REVOKED objects.
- **Removing an app assignment does not deactivate the user in the target app.** Deleting an `appRoleAssignment` only stops new SSO sign-ins through Entra. The user's account, data and API keys inside Salesforce, AWS or ServiceNow stay as they are until that application (or its own provisioning connector) deactivates them. Sessions already open in the app also last until they expire. No SCIM provisioning is modelled.
- **revokeSignInSessions does not apply to guests.** External users authenticate in their home tenant. Guest containment is block sign-in (`accountEnabled=false`) in the resource tenant, and home-tenant credentials and sessions are untouched.
- **Dynamic groups cannot be edited by hand.** Membership follows the rule, so a member leaves only when their attributes change. The simulator does not evaluate rules.
- **Group-based licensing, nested groups, group owners and PIM for Groups** are not modelled.
- **Sponsor changes are immediate.** `DELAY_PROPAGATION` is not applied to sponsor updates.

## Quick Start (Docker Compose & Newman)

```powershell
docker compose up -d --build --wait
curl http://127.0.0.1:8030/ready
npx.cmd --yes newman run postman/Entra_EndToEnd_Offboarding_Collection.json -e postman/Entra_Simulator_Environment.json
.\backend\.venv\Scripts\python.exe scripts/run_postman_contract_runner.py --base-url http://127.0.0.1:8030
```

## Final Testing, Audit & Engineering Documentation Index

| Document | Purpose |
| :--- | :--- |
| [ENTRA_API_DEVELOPER_GUIDE.md](./docs/ENTRA_API_DEVELOPER_GUIDE.md) | Practical API integration guide: auth, endpoints, schemas, `EMP-10482` flow, Postman, errors & retries. |
| [ENTRA_END_TO_END_PROJECT_GUIDE.md](./docs/ENTRA_END_TO_END_PROJECT_GUIDE.md) | Complete 21-section developer architecture, UI, API, SQLite WAL, setup & testing guide. |
| [ENTRA_FINAL_RELEASE_READINESS_REPORT.md](./docs/ENTRA_FINAL_RELEASE_READINESS_REPORT.md) | Final GitHub pre-push release verdict (`READY FOR GITHUB PUSH`) & executive summary. |
| [ENTRA_COMPLETE_ENDPOINT_VERIFICATION_MATRIX.md](./docs/ENTRA_COMPLETE_ENDPOINT_VERIFICATION_MATRIX.md) | Live 44-route inventory & verification matrix across Canonical, OAuth, BFF, Admin, QA, & SPA. |
| [ENTRA_FULL_SYSTEM_E2E_TEST_REPORT.md](./docs/ENTRA_FULL_SYSTEM_E2E_TEST_REPORT.md) | Full-stack E2E results (`pytest`, Vitest, Playwright, Newman, HTTPX, SQLite backup/restore). |
| [ENTRA_API_REQUEST_RESPONSE_AUDIT.md](./docs/ENTRA_API_REQUEST_RESPONSE_AUDIT.md) | Request/response contract, OpenAPI `3.1.0` parity, and `AUD-DEF-01` defect resolution audit. |
| [ENTRA_FINAL_MICROSOFT_BEHAVIORAL_COMPARISON.md](./docs/ENTRA_FINAL_MICROSOFT_BEHAVIORAL_COMPARISON.md) | Evidence-backed Microsoft Learn comparison for all `18` Confirmed P0 operations + exclusions. |
| [ENTRA_GITHUB_PRE_PUSH_CHECKLIST.md](./docs/ENTRA_GITHUB_PRE_PUSH_CHECKLIST.md) | Repository secret scan, `.gitignore`, lockfile, npm/pip audit, & sibling isolation checklist. |
| [ENTRA_FINAL_UI_AND_SYSTEM_ACCEPTANCE_REPORT.md](./docs/ENTRA_FINAL_UI_AND_SYSTEM_ACCEPTANCE_REPORT.md) | Final full-stack (React UI + BFF + Canonical API) acceptance verdict and test summary. |
| [ENTRA_FRONTEND_UI_DESIGN.md](./docs/ENTRA_FRONTEND_UI_DESIGN.md) | React + TypeScript + Vite SPA architecture, BFF `HttpOnly` cookie/CSRF security model, and Admin Console design. |
| [ENTRA_UI_BEHAVIOR_TRACEABILITY.md](./docs/ENTRA_UI_BEHAVIOR_TRACEABILITY.md) | Screen-to-endpoint traceability linking UI screens to canonical routes and Microsoft Entra behaviors. |
| [ENTRA_UI_ACCEPTANCE_TEST_PLAN.md](./docs/ENTRA_UI_ACCEPTANCE_TEST_PLAN.md) | `38`-scenario UI & browser acceptance baseline (`ENTRA-UI-TST-01`–`38`). |
| [ENTRA_UI_TEST_RESULTS.md](./docs/ENTRA_UI_TEST_RESULTS.md) | Observed Vitest (`5/5`), Playwright (`4/4` suites / `38` scenarios), Newman (`48/48`), pytest (`27/27`), & screenshot evidence. |
| [ENTRA_UI_OFFICIAL_SOURCE_PARITY_REPORT.md](./docs/ENTRA_UI_OFFICIAL_SOURCE_PARITY_REPORT.md) | UI workflow and behavioral parity review against official Microsoft Entra Learn documentation. |
| [ENTRA_FINAL_POSTMAN_TEST_REPORT.md](./docs/ENTRA_FINAL_POSTMAN_TEST_REPORT.md) | Newman `6.2.3` & HTTPX test report across all `4` collections (`48/48` requests & assertions). |
| [ENTRA_FINAL_API_CONTRACT_VERIFICATION.md](./docs/ENTRA_FINAL_API_CONTRACT_VERIFICATION.md) | Endpoint-by-endpoint OpenAPI `3.1.0` contract verification (`21/21` operations + sanitized payloads). |
| [ENTRA_FINAL_BEHAVIORAL_PARITY_REPORT.md](./docs/ENTRA_FINAL_BEHAVIORAL_PARITY_REPORT.md) | Final Microsoft Entra ID behavioral parity report across all `18` P0 actions (`16` verified, `1` partial `ACT-10`, `1` `DEC-02` limitation). |
| [ENTRA_FINAL_ACCEPTANCE_RESULTS.md](./docs/ENTRA_FINAL_ACCEPTANCE_RESULTS.md) | Live execution results for all `33` SupportFlo acceptance scenarios (`ENTRA-TST-01`–`33`: `33/33` PASS). |
| [ENTRA_FINAL_DEFECT_REGISTER.md](./docs/ENTRA_FINAL_DEFECT_REGISTER.md) | Final defect register (`4` fixed defects `DEF-01`–`DEF-04`, `0` remaining software defects, external `DEC-05` gate). |
| [ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/README.md](./docs/ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/README.md) | Sanitized Newman, HTTPX, acceptance, and API JSON evidence artifacts. |
| [ENTRA_FINAL_QUALITY_AUDIT_REPORT.md](./docs/ENTRA_FINAL_QUALITY_AUDIT_REPORT.md) | Independent code, security, repo hygiene, and test traceability audit report. |
| [ENTRA_FINAL_TEST_TRACEABILITY.md](./docs/ENTRA_FINAL_TEST_TRACEABILITY.md) | Full `33`-scenario traceability across `pytest`, Postman collections, and HTTPX evidence. |
| [ENTRA_RELEASE_ACCEPTANCE_REPORT.md](./docs/ENTRA_RELEASE_ACCEPTANCE_REPORT.md) | Release acceptance report and `DEC-05` remaining gate. |
| [ENTRA_DEVELOPMENT_PROGRESS.md](./docs/ENTRA_DEVELOPMENT_PROGRESS.md) | `DEV-01`–`DEV-10` progress ledger and verified status for all `18` Confirmed P0 actions. |
| [ENTRA_BEHAVIORAL_PARITY_REPORT.md](./docs/ENTRA_BEHAVIORAL_PARITY_REPORT.md) | Behavioral parity and limitation summary (MFA order, variable `60–90`m non-CAE vs CAE tokens, unknown sessions). |
| [ENTRA_INSTALLATION_DEPLOYMENT_GUIDE.md](./docs/ENTRA_INSTALLATION_DEPLOYMENT_GUIDE.md) | Docker Compose, native Python `.venv`, HTTPX runner, and SQLite WAL hot-backup guide. |
| [ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md](./docs/ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md) | `ARC 6.5-R4.7` canonical HTTP mapping guide & live AE prerequisite checklist (`DEC-05`). |
| [postman/README.md](./postman/README.md) | Postman v2.1.0 collections, environment, concurrency guide, and HTTPX runner. |
| [ENTRA_CANONICAL_OPENAPI.yaml](./docs/ENTRA_CANONICAL_OPENAPI.yaml) | Validated OpenAPI `3.1.0` specification matching all `21` implemented FastAPI routes and `operationId`s. |
| [ENTRA_DATA_MODEL.md](./docs/ENTRA_DATA_MODEL.md) | `21`-table SQLite WAL relational schema with composite `(tenant_id, parent_id)` foreign keys and state machines. |
| [ENTRA_DECISION_REGISTER.md](./docs/ENTRA_DECISION_REGISTER.md) | Governance register (`DEC-01`–`DEC-06`) tracking lead decisions and pending stakeholder ratifications. |
| [ENTRA_API_CONTRACT.md](./docs/ENTRA_API_CONTRACT.md) | Canonical API specifications alongside clearly separated Microsoft Graph behavioral references. |
| [ENTRA_COMPATIBILITY_MATRIX.md](./docs/ENTRA_COMPATIBILITY_MATRIX.md) | `25`-row traceability matrix across SupportFlo activities, Microsoft refs, and canonical routes. |
| [ENTRA_ACCEPTANCE_TEST_PLAN.md](./docs/ENTRA_ACCEPTANCE_TEST_PLAN.md) | Authoritative `33`-scenario acceptance test baseline (`ENTRA-TST-01`–`33`). |
| [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./docs/source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) | Authoritative SupportFlo business requirements (`EMP-10482`, `S0–S4`, canonical APIs). |
| [MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md](./docs/Official%20documentation%20links/MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md) | Official Microsoft Learn & AutomationEdge knowledge base (`123` preserved canonical URLs). |
