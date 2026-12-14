# Microsoft Entra ID Simulator — Implementation Roadmap, Testing & Release Readiness (`Phase 5`)

> **Scope Boundary (`Part 9 §28–31`)**: Action-by-action engineering roadmap covering the **`18` Confirmed P0 Actions** (`ACT-01`–`ACT-17`, `ACT-25`) cleanly. Candidate Group/AppRole actions (`ACT-19`–`22`), `S4` deletions (`ACT-18`, `24`), and excluded `beta` Hybrid SOA (`ACT-23`) remain outside confirmed P0 implementation tasks (`DEC-04`, `DEC-06`). Zero code or Dockerfiles have been implemented yet.

---

## 1. Confirmed P0 Action-to-Architecture Traceability (`18` Actions)

| Action ID | Canonical Endpoint (`{app}=entra`) | Domain Module | Primary Data Model Tables | Required Auth Scope / Gate | State Transition | Audit Event Category | Acceptance Tests | Dependencies & Unresolved Limits |
|---|---|---|---|---|---|---|---|---|
| **`ACT-01`** | `GET /v1/apps/entra/accounts/{id}` | `identity_service` | `user_accounts`, `user_aliases`, `guest_identity_metadata` | `entra.accounts.read` | Read-only | Optional read trace | `TST-01`, `03`, `19`, `25` | Matches `worker_id` & aliases; decoys excluded |
| **`ACT-02`** | `GET /v1/apps/entra/accounts?worker_id=...` | `identity_service` | `user_accounts`, `user_aliases` | `entra.accounts.read` | Read-only | Optional read trace | `TST-01`, `02`, `24`, `30` | Supports `alias` & cursor paging; provisional filter schema |
| **`ACT-03`** | `GET /v1/apps/entra/accounts?lifecycle_state=soft_deleted` | `identity_service` | `user_accounts` | `entra.accounts.read` + `deleted_account_read` | Read-only `<30d` | Optional read trace | `TST-19`, `30` | Provisional query param; separate from `S4` delete/restore |
| **`ACT-04`** | `POST /v1/apps/entra/accounts/{id}/disable` | `session_service`, `operation_service` | `user_accounts`, `operations`, `idempotency_records`, `audit_events` | `entra.accounts.disable` | `sign_in_allowed: true -> false` | `AccountDisable` | `TST-04`, `05`, `07`, `20`, `22`, `23`, `26`–`28` | Non-CAE tokens survive `60–90`m; AD sync hazard preserved |
| **`ACT-05`** | `POST /v1/apps/entra/accounts/{id}/revoke-sessions` | `session_service`, `operation_service` | `user_accounts`, `session_revocation_watermarks`, `operations`, `idempotency_records`, `audit_events` | `entra.sessions.revoke` | Cutoff `sign_in_sessions_valid_from` advances | `SessionRevocation` | `TST-06`, `21`, `26`, `27`, `28` | Few-min lag; B2B home & non-CAE limits preserved |
| **`ACT-06`** | `GET /v1/apps/entra/accounts/{id}` & `/sessions` | `identity_service`, `session_service` | `user_accounts`, `session_revocation_watermarks` | `entra.accounts.read` | Verification state (`VERIFIED`/`PARTIAL`/`FAILED`) | Read-back trace | `TST-06`, `07`, `23`, `28`, `30` | `/sessions` returns `observable: false`, `live_sessions_status: "unknown"` (`DEC-06`) |
| **`ACT-07`** | `GET /v1/apps/entra/accounts/{id}/entitlements` | `pim_role_service` | `standing_role_assignments`, `active_pim_assignments`, `directory_role_definitions` | `entra.entitlements.read` (+ `pim_directory_roles` for PIM) | Read-only active inventory | Read trace | `TST-08`, `09` | Excludes PIM for Groups & full P2 governance (`DEC-03`) |
| **`ACT-08`** | `GET /v1/apps/entra/accounts/{id}/entitlements?assignment_kind=eligible_pim_directory_role` | `pim_role_service` | `eligible_pim_assignments`, `directory_role_definitions` | `entra.entitlements.read` + `pim_directory_roles` | Read-only eligible inventory | Read trace | `TST-10` | Licensing toggle test supported (`DEC-03` open) |
| **`ACT-09`** | `POST .../entitlements/{eid}/remove` | `pim_role_service`, `operation_service` | `standing_role_assignments`, `operations`, `idempotency_records`, `audit_events` | `entra.pim_roles.revoke` *(or `roles.revoke`)* | Standing `Active -> Revoked` | `DirectoryRoleRevocation` | `TST-08`, `27`, `28` | Refuses `Group`-inherited assignments (`POLICY_BLOCKED`) |
| **`ACT-10`** | `POST .../entitlements/{eid}/remove` | `pim_role_service`, `operation_service` | `active_pim_assignments`, `operations`, `idempotency_records`, `audit_events` | `entra.pim_roles.revoke` + `pim_directory_roles` | Active PIM `Active -> Revoked` | `ActivePimRevocation` | `TST-09`, `27`, `28` | Canonical fields clean; Graph `adminRemove` `scheduleInfo` stays `PARTIALLY VERIFIED` (`DEC-06`) |
| **`ACT-11`** | `POST .../entitlements/{eid}/remove` | `pim_role_service`, `operation_service` | `eligible_pim_assignments`, `operations`, `idempotency_records`, `audit_events` | `entra.pim_roles.revoke` + `pim_directory_roles` | Eligible PIM `Eligible -> Revoked` | `EligiblePimRevocation` | `TST-10`, `27`, `28` | Distinct from `ACT-10` schema |
| **`ACT-12`** | `GET /v1/apps/entra/accounts/{id}/entitlements` | `pim_role_service` | `standing_*`, `active_pim_*`, `eligible_pim_*` | `entra.entitlements.read` | Confirms `[]` active & eligible | Read-back verify | `TST-08`–`10`, `30` | Independent verifier for Activity `56`, `65`, `79` |
| **`ACT-13`** | `GET /v1/apps/entra/accounts/{id}/auth-methods` | `mfa_service` | `authentication_methods` | `entra.auth_methods.read` | Read-only method inventory | Read trace | `TST-11`, `13` | Rejects query params; hides `is_default_azure_mfa` (`GAP-06`) |
| **`ACT-14`** | `PATCH .../auth-methods/{mid}` & `POST .../auth-methods/{mid}/remove` | `mfa_service`, `operation_service` | `authentication_methods`, `operations`, `exception_records`, `idempotency_records`, `audit_events` | `entra.auth_methods.delete` | `Registered -> Removed` OR `PolicyBlocked` | `MfaMethodRemoval` / `MfaPolicyBlocked` | `TST-11`, `12`, `13`, `27`, `28` | Enforces `mobile`/`alternateMobile` order & `DEC-02` default-phone refusal + exception |
| **`ACT-15`** | `GET /v1/apps/entra/accounts/{id}/auth-methods` | `mfa_service` | `authentication_methods`, `exception_records` | `entra.auth_methods.read` | `VERIFIED` OR `PARTIAL` (`DEC-02`) | Read-back verify | `TST-11`, `12`, `15`, `30` | Never marks incomplete default-phone cleanup green |
| **`ACT-16`** | `GET /v1/apps/entra/accounts?account_type=Guest` | `identity_service` | `user_accounts`, `guest_identity_metadata` | `entra.accounts.read` | Read-only guest inventory | Read trace | `TST-03`, `14`, `25` | Resource-tenant guests only; `%23` `#EXT#` encoding parity |
| **`ACT-17`** | `POST /v1/apps/entra/accounts/{guestId}/disable` | `identity_service`, `operation_service` | `user_accounts`, `guest_identity_metadata`, `operations`, `audit_events` | `entra.accounts.disable` | Guest `sign_in_allowed: false` | `GuestSignInDisable` | `TST-14`, `15` | Non-destructive `S2`; home tenant untouched (`DEC-06`) |
| **`ACT-25`** | `GET /v1/apps/entra/audit-events` & `/accounts/{id}/sign-ins` | `audit_service` | `audit_events`, `sign_in_telemetry_events` | `entra.audit.read` / `entra.signins.read` + `audit_read` / `sign_in_telemetry` | Read-only reconciliation | Telemetry query | `TST-29`, `30`, `17` | Telemetry never substitutes for live `ACT-06`/`12`/`15` reads |

---

## 2. Ordered Vertical Implementation Plan (`DEV-01` – `DEV-10`)

| Task | Objective | Expected Files / Modules | Required Tests | Acceptance Criteria & Stop Condition |
|---|---|---|---|---|
| **`DEV-01`: Engineering Foundation** | Scaffold project layout, settings (`ALLOW_REAL_MICROSOFT_ENDPOINTS=false`), SQLite `3.45+` WAL SQLAlchemy `2.0` engine (`BEGIN IMMEDIATE`, `PRAGMA foreign_keys=ON`), Alembic (`render_as_batch=True`), redacted logging, `/health` & `/ready`, test harness | `backend/app/main.py`, `core/config.py`, `core/database.py`, `core/logging.py`, `alembic/env.py`, `alembic/versions/0001_*`, `tests/conftest.py`, `requirements.txt`, `Dockerfile`, `compose.yaml`, `.env.example` | Startup smoke test, `/health` `200`, `/ready` DB & `foreign_keys` probe (`200`/`503`), Alembic upgrade/downgrade test, log redaction unit test | Clean FastAPI app (`--workers 1`) boots against SQLite WAL cleanly; migrations run idempotently. **Stop before writing auth or domain routes.** |
| **`DEV-02`: Auth & Tenant Isolation** | Implement `tenants`, `tenant_capability_profiles`, `simulator_clients`, `oauth_access_tokens`, `POST /v1/oauth/token`, Bearer dependency, scopes, & isolated `/_admin` + `/_qa` auth guards | `models/auth.py`, `api/auth/token.py`, `api/dependencies.py`, `domains/tenant_context.py`, `core/security.py`, `schemas/auth.py` | Valid/invalid `client_credentials`, SHA-256 token lookup, expiry `401`, cross-tenant isolation `403`/`404`, admin/QA token separation (`TST-17`, `18`) | Token issues opaque `simtok_`, hashed at rest; cross-tenant read/write impossible. **Stop before writing user/account domain routes.** |
| **`DEV-03`: User & Account Domain** | Implement `user_accounts`, `user_aliases`, `guest_identity_metadata`, deterministic Rahul `EMP-10482` & decoy `EMP-10483` seed, `ACT-01`, `ACT-02`, cursor pagination | `models/identity.py`, `domains/identity_service.py`, `domains/fixture_service.py`, `api/runtime/accounts.py`, `schemas/accounts.py` | Discovery by `worker_id`, single account read, decoy isolation, alias lookup, pagination, `#EXT#` encoding (`TST-01`–`03`, `24`, `25`) | `EMP-10482` resolves cleanly; `EMP-10483` untouched; zero hardcoded UI counts. **Stop before adding containment mutations.** |
| **`DEV-04`: Account Containment & Sessions** | Implement `POST .../disable`, `POST .../revoke-sessions`, `GET .../sessions` (`unknown`), `GET /v1/operations/{id}`, idempotency keys, row locks, delayed propagation | `domains/session_service.py`, `domains/operation_service.py`, `models/operations.py`, `api/runtime/operations.py` | Idempotent disable, session cutoff watermark, honest `unknown` `/sessions`, delayed propagation & `SUCCESS_NO_MUTATION` verification (`TST-04`–`07`, `26`) | `disable` and `revoke-sessions` remain separate; `/sessions` always reports `unknown`; idempotency keys prevent double writes. **Stop before PIM/MFA.** |
| **`DEV-05`: Directory Roles & Limited P0 PIM** | Implement role definitions, standing assignments, active PIM & eligible PIM tables, `GET .../entitlements`, `POST .../entitlements/{eid}/remove`, `DEC-03` capability checks | `models/roles.py`, `domains/pim_role_service.py`, `api/runtime/entitlements.py`, `schemas/entitlements.py` | Standing, active PIM, and eligible PIM discovery/removal/read-back; `Group`-inherited refusal; disabled-capability `403` (`TST-08`–`10`, `17`) | Active/eligible/standing tracked independently; zero Graph `scheduleInfo` assumptions imported; PIM for Groups excluded (`DEC-03`). **Stop before MFA.** |
| **`DEV-06`: MFA Authentication Methods** | Implement `authentication_methods`, `exception_records`, `GET/PATCH /auth-methods`, `POST .../auth-methods/{mid}/remove`, phone order rules & `DEC-02` default-phone refusal | `models/mfa.py`, `domains/mfa_service.py`, `api/runtime/auth_methods.py`, `schemas/auth_methods.py` | Query-param `400`, `PATCH mobile -> remove alternateMobile`, `alternateMobile -> mobile`, default MFA phone refusal + exception + partial state, unsupported types (`TST-11`–`13`) | Hidden `is_default_azure_mfa` triggers honest `409 POLICY_BLOCKED` + exception; never fakes `204`/`COMPLETED`. **Stop before Guest containment.** |
| **`DEV-07`: Guest Identity Containment** | Wire guest filtering (`?account_type=Guest`), B2B non-destructive `POST .../disable`, home-tenant non-revocation limitation reporting, `S4` policy block enforcement | Extension inside `identity_service.py`, `session_service.py`, `accounts.py` | Guest discovery, non-destructive `disable`, home-tenant session `unsupported` disclosure, `S4` deny without policy approval (`TST-14`, `15`) | Resource-tenant guest sign-in blocked; home tenant untouched; zero destructive delete route exposed. **Stop before Audit/Reconciliation.** |
| **`DEV-08`: Audit, Sign-In Telemetry & Reconciliation** | Implement immutable `audit_events`, `sign_in_telemetry_events`, `GET /audit-events`, `GET .../sign-ins` (`DEC-03`), `?lifecycle_state=soft_deleted`, `24h`/`7d`/`30d` reconciliation helpers | `models/audit.py`, `domains/audit_service.py` | Audit log correlation, guest lowercase UPN telemetry, capability disabled `403`, soft-deleted `<30d` check, `+24h`/`+7d`/`+30d` sync/recreated checks (`TST-29`, `30`) | Audit events immutable & distinct from live state; telemetry capability-gated cleanly. **Stop before Reliability/Admin suite.** |
| **`DEV-09`: Reliability, Fault Injection & Admin/QA Plane** | Implement `scenario_clocks`, `fault_rules`, `core/faults.py`, `/_admin/*` (`/seed`, `/reset`, `/clock`, `/faults`), `/_qa/*` oracle, SQLite concurrency & container restart persistence suites | `core/clock.py`, `core/faults.py`, `api/admin/router.py`, `api/qa/router.py`, `tests/concurrency/`, `tests/security/` | Concurrent `BEGIN IMMEDIATE` serialization (`CONFLICT` `409`), `429 Retry-After`, `HTTP_503`, `timeout_after_mutation`, parallel T0 track, SQLite volume restart persistence (`TST-20`–`23`, `27`, `28`) | Admin/QA keys isolated from runtime tokens; fault counts & clocks deterministic; `docker compose restart` preserves state. **Stop before Integration Prep.** |
| **`DEV-10`: Postman Collection, AE Mapping & Integration Gate** | Package sanitized Postman collection & Python contract runner, finalize canonical AE `ARC 6.5-R4.7` workflow mapping guide, document deferred `Integration A/B` gate (`DEC-05`) | `docs/`, `tests/postman/`, `scripts/` | Full `pytest` suite (`unit` + `api` + `db` + `concurrency` + `security`), OpenAPI conformance + Postman collection run | `100%` automated local/container verification passes cleanly; **`Integration A/B` explicitly stays gated as `UNVERIFIED` pending live AE execution (`DEC-05`)**. |

---

## 3. Testing Architecture Across `33` Scenarios (`Part 9 §30`)

| Test Category | Covered `ENTRA-TST-*` Scenarios | Real MSFT / AE Creds Needed? | Execution Mechanism |
|---|---|---|---|
| **Unit Domain Tests** | `TST-04` (hybrid flag), `06` (`unknown`), `11`/`12` (MFA dependency logic), `13` (unsupported types), `25` (URI encoding) | **No** (100% offline) | `pytest tests/unit/` (fast domain state-machine assertions) |
| **API & Contract Schema Tests** | `TST-01`–`05`, `08`–`10`, `14`–`16`, `19`, `24`, `29` | **No** (SQLite WAL test DB) | `pytest` + OpenAPI schema validator against `ENTRA_CANONICAL_OPENAPI.yaml` |
| **Security & Tenant Isolation Tests** | `TST-17` (scopes & `DEC-03` capabilities), `18` (opaque token auth, expiry, cross-tenant `403`/`404`, admin/QA isolation) | **No** | `pytest` security tests |
| **Concurrency, Fault & Persistence DB Tests** | `TST-07` (`DELAY_PROPAGATION`/`SUCCESS_NO_MUTATION`), `20` (`CONFLICT` race/lock), `21` (`429`), `22` (`503`), `23` (timeout recovery), `26` (idempotency), `27` (parallel T0), `28` (SQLite volume restart) | **No** (Docker Compose `entra-sim-api` on `/data`) | `pytest` concurrency + container restart persistence checks |
| **Demo Clock & `24h`/`7d`/`30d` Scenarios** | `TST-30` (recreated account & sync re-enable across `+24h`/`+7d`/`+30d`); provisional guard assertions `TST-31`–`33` (`unsupported` `beta`, `POLICY_BLOCKED` `S4`) | **No** | `pytest` reconciliation tests |
| **HTTP Collection Tests** | End-to-end Rahul Mehta `EMP-10482` healthy + negative flows | **No** | Sanitized Postman collections executed via Python `httpx` runner (`scripts/run_postman_contract_runner.py`, with Newman optional) |
| **Live AutomationEdge Integration (`DEC-05`)** | `Integration A` (`ARC 6.5-R4.7` -> Canonical Entra Simulator) & `Integration B` (if in scope) | **Yes — Deferred to Integration Stage** | Executed on running non-prod AE Server + `8.5.0` Runtime Agent (`ENV-UNVERIFIED` until run!) |

---

## 4. Release Readiness Criteria (`Part 9 §31`)

1. All `18` Confirmed P0 actions implemented with canonical API conformance against `ENTRA_CANONICAL_OPENAPI.yaml`.
2. Zero cross-tenant leakage; isolated OAuth token hashing & separate Admin/QA key controls verified.
3. SQLite WAL volume persistence & online hot backup (`sqlite3.Connection.backup()`) proven across container restarts, with `idempotency_key` & `BEGIN IMMEDIATE` concurrency tests green.
4. Independent verification (`verify.get_state`) overrides write acks cleanly (`SUCCESS_NO_MUTATION` caught); `GET .../sessions` returns honest `unknown`; default Azure MFA phone returns honest refusal + exception (`DEC-02`).
5. All `30` local Confirmed P0 tests (`TST-01`–`30`) + Non-Core boundary guards (`TST-31`–`33`) passing via `pytest` and Postman/collection runner.
6. **Pre-Release Integration Gate (`DEC-05`)**: Actual executed logs from **Integration A** (`ARC 6.5-R4.7` workflows calling the canonical Entra simulator) captured prior to release acceptance (**plus Integration B** logs if included in agreed release scope). Compatibility is **never** claimed before execution evidence exists.

---

## 5. Ready-to-Use Antigravity Prompt — Development Task 01 (`Engineering Foundation`)

> Copy and run this prompt verbatim after obtaining stakeholder Phase 5 approvals (`DEC-01`–`DEC-06`) to start `Development Task 01` safely:

```text
TASK DEV-01 — Microsoft Entra ID Simulator: Engineering Foundation

OBJECTIVE:
Implement ONLY Development Task 01 (Engineering Foundation) for the independent SupportFlo Canonical Microsoft Entra ID Simulator in `d:\z_OtherProjects\Z_Simulators\MicrosoftEntraID`, strictly following the approved Phase 5 architecture and technology decisions (`ENTRA_ARCHITECTURE_DESIGN.md`, `ENTRA_TECHNOLOGY_STACK_DECISION.md`, `ENTRA_DATA_MODEL.md`, `ENTRA_DEPLOYMENT_OPERATIONS_DESIGN.md`, `ENTRA_IMPLEMENTATION_ROADMAP.md`).

SCOPE (DEV-01 ONLY):
1. Create clean Python 3.11+ FastAPI project structure under `backend/`:
   - `backend/app/main.py` (FastAPI app factory, lifespan, correlation request-id middleware)
   - `backend/app/core/config.py` (Pydantic Settings with non-prod safety guard `ALLOW_REAL_MICROSOFT_ENDPOINTS=false`, separated `ENTRA_ADMIN_API_KEY` and `ENTRA_QA_ORACLE_KEY`)
   - `backend/app/core/database.py` (SQLAlchemy 2.0 SQLite WAL engine, `BEGIN IMMEDIATE` lock serialization, `UTCDateTime`, health helper)
   - `backend/app/core/logging.py` (structured JSON logging with automatic redaction of Bearer tokens, `client_secret`, and admin/QA keys)
   - `backend/app/api/health.py` (`GET /health` liveness and `GET /ready` SQLite `PRAGMA foreign_keys` + Alembic readiness probes)
2. Create Alembic configuration (`backend/alembic.ini`, `backend/alembic/env.py`) and initial migration revision defining ONLY the agreed relational tables from `ENTRA_DATA_MODEL.md` (`21` entities total across migrations; zero AD, M365, Purview, Intune, SaaS app-role, or candidate group tables).
3. Create `requirements.txt`, `.env.example` (non-prod synthetic placeholders only; zero real secrets), `Dockerfile` (non-root `appuser`, `alembic upgrade head` before `exec uvicorn ... --workers 1`), and `compose.yaml` (`entra-sim-api` on `127.0.0.1:8030` inside `entra_sim_net` with `/data` persistent volume).
4. Create `backend/app/tests/conftest.py` and `DEV-01` tests verifying:
   - App startup and `GET /health` (`200`) / `GET /ready` (`200` when DB healthy, `503` when DB unavailable)
   - Alembic migration upgrade/downgrade schema consistency against SQLite WAL (`render_as_batch=True`)
   - Log redaction filter scrubbing `Bearer simtok_*`, `simsec_*`, and Admin/QA API keys

STRICT RESTRICTIONS:
- Do NOT implement DEV-02+ runtime authentication endpoints, user/account endpoints, PIM/MFA routes, or admin seeding routes yet.
- Do NOT modify any sibling simulator directory (`AmazonWebServices`, `Azure`, `Microsoft365AndPurviewSimulator`) or original SupportFlo/KB source files.
- Do NOT expose Graph `/v1.0/...` wire routes or add real Microsoft credentials.
- Report exact files created, exact tests run, and real pass/fail output before stopping.
```
