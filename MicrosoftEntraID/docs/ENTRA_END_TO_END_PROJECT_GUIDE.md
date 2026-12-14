# Microsoft Entra ID Canonical Simulator — Complete End-to-End Developer & Architecture Guide

**Revision Date:** 2026-12-14  
**Project Status:** Complete Backend, Complete React + TypeScript Frontend UI, Multi-Stage Docker Deployment Ready for GitHub Push *(with documented `DEC-05` external AutomationEdge integration limitation)*

---

## 1. Project Overview
Microsoft Entra ID is the cloud identity and access control plane managing enterprise users, B2B guest identities, directory administrative roles, Privileged Identity Management (PIM), multi-factor authentication (MFA), sign-in blocking, refresh-token revocation watermarks, and directory audit/sign-in logs.

This simulator was built to support **SupportFlo Enterprise Employee Offboarding** (`EMP-10482` flagship workflow) in an **isolated, reproducible local/container environment** without touching production Microsoft tenants or real employee accounts. Rather than acting as a wire-compatible clone of Microsoft Graph (`/v1.0/...`), it implements **SupportFlo's canonical REST interface (`/v1/apps/entra/...`)** while faithfully preserving Microsoft Entra's documented business behaviors, dependency rules, asynchronous propagation patterns, and platform limitations (`DEC-01`–`DEC-06`).

---

## 2. SupportFlo Enterprise Architecture
SupportFlo orchestrates offboarding across independent enterprise platform simulators, where each platform owns only its native state:

```mermaid
flowchart LR
    SF["SupportFlo Orchestrator / Postman / Newman"] -->|"REST (Canonical APIs)"| AE["AutomationEdge Workflows (ARC 6.5-R4.7)"]
    BR["Browser User / Reviewer (/ui & /ui/admin)"] -->|"HTTPS/HTTP Same-Origin Cookie + CSRF"| BFF["FastAPI BFF & SPA Server (:8030)"]
    AE -->|"OAuth Client Credentials + Bearer"| BFF
    BFF -->|"Isolated State (21 Tables)"| DB[("SQLite 3.46+ WAL (/data/db/entra_simulator.db)")]
    QA["QA Test Harness"] -->|"X-QA-Oracle-Key (/_qa/*)"| BFF

    subgraph PlatformBoundary["Separate Application Ownership (DEC-04)"]
        BFF -. "Owns Entra identities, directory roles, P0 PIM, MFA, sessions" .- ENTRA["Entra Simulator (:8030)"]
        M365["M365 & Purview Simulator (:8020/:3020)"]
        AD["On-Prem Active Directory"]
        AWS["AWS Simulator (:8000) / Azure (:8010)"]
    end
```

- **Entra Simulator (`127.0.0.1:8030`):** Owns cloud/hybrid user identities, B2B guest records (`#EXT#`), standing/PIM directory roles, authentication methods, session revocation watermarks, and Entra directory audit/sign-in events.
- **Boundary Separation (`DEC-04`):** Microsoft 365 collaboration/group ownership, on-premises Active Directory account authorities, and app-native roles live outside confirmed Entra P0 mutations. Cross-profile sibling simulators remain completely separate.

---

## 3. Scope of Entra Simulator
- **Implemented & Verified (`18` Confirmed P0 Operations):** `ACT-01`–`ACT-17` and `ACT-25` across identity discovery/correlation/soft-deleted read, sign-in blocking, supported session revocation & honest `unknown` inspection, standing direct roles, active PIM & eligible PIM removals (`DEC-03`), MFA discovery/`PATCH` mobile/method-specific deletion + `DEC-02` default Azure MFA phone exception handling, non-destructive B2B guest containment, immutable audit events, and capability-gated sign-in telemetry.
- **Intentionally Excluded / Deferred (`DEC-03`, `DEC-04`, `DEC-06`):**
  - `ACT-18`, `ACT-24`: `S4` policy-gated guest/user deletion and restoration (absent from runtime routes & UI).
  - `ACT-19`–`ACT-22`: P0 candidates for cloud group `/$ref` and enterprise application app-role mutations.
  - `ACT-23`: Beta-only Hybrid Source of Authority (`SOA`) transfer.
  - Full Entra P2 governance, PIM for Groups, and Microsoft Graph `/v1.0` wire compatibility.

---

## 4. Technology Stack (Actual Verified Versions)
- **Backend:** Python `3.11.9`, FastAPI `0.138.0`, Pydantic `2.13.4` (`extra="forbid"`), SQLAlchemy `2.0.52`, Alembic `1.14.1`, `argon2-cffi`, Uvicorn `--workers 1`.
- **Database:** SQLite `3.46.1` (`WAL` journal mode, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, `BEGIN IMMEDIATE` write serialization; `21` application tables + `alembic_version`). *(PostgreSQL is not used in runtime deployment.)*
- **Frontend:** React `19.0.0`, TypeScript `5.7.3`, Vite `6.4.6`, Tailwind CSS `3.4.17`, React Router `7.1.5`, `lucide-react`.
- **Deployment & Testing:** Multi-stage Docker (`node:22-alpine` → `python:3.11-slim`), `pytest 9.1.1`, Vitest `3.2.7`, Playwright (`@playwright/test` Chromium `160`), Postman Newman `6.2.3` (`npx`), Python `httpx`, `openapi_spec_validator`.

---

## 5. Repository Structure
- [README.md](../README.md): Entry documentation, live URLs, test status, and deliverable index.
- [Dockerfile](../Dockerfile) & [compose.yaml](../compose.yaml): Multi-stage SPA + backend container definition on loopback port `8030`, volume `entra_sim_data:/data`, and Microsoft loopback `extra_hosts`.
- [.env.example](../.env.example), [.gitignore](../.gitignore), [.dockerignore](../.dockerignore): Configuration template and hygiene exclusions.
- `backend/`:
  - `alembic/versions/` (`0001_initial_foundation.py` → `0007_audit_telemetry.py`): 7 vertical migrations creating all 21 application tables.
  - `app/main.py`: FastAPI entrypoint, `X-Request-Id` correlation middleware, router mounting, `/ui` SPA & `/ui/assets` static serving.
  - `app/core/`: `config.py` (non-prod guards), `database.py` (WAL + FK pragmas + `BEGIN IMMEDIATE`), `security.py` (Argon2id secrets, SHA-256 token digests, HMAC Admin cookies, timing-safe compares), `clock.py`, `faults.py`, `errors.py`, `logging.py`.
  - `app/api/`: `dependencies.py` (Bearer OR BFF cookie+CSRF + plane separation), `health.py`, `auth/token.py`, `runtime/{accounts,entitlements,auth_methods,sessions,audit_telemetry,operations}.py`, `admin/router.py`, `qa/router.py`, `ui_bff.py`.
  - `app/models/` (`foundation.py`, `auth.py`, `identity.py`, `operations.py`, `roles_pim.py`, `mfa.py`, `audit.py`), `app/schemas/`, `app/domains/` (`auth_service.py`, `fixture_service.py`, `identity_service.py`, `session_service.py`, `pim_role_service.py`, `mfa_service.py`, `audit_service.py`, `operation_service.py`).
  - `app/tests/`: `test_dev01`–`test_dev10` + `test_ui_bff_and_security.py` (`27` tests).
- `frontend/`: React + Vite SPA source (`src/api/`, `src/components/`, `src/context/`, `src/pages/`, `src/types/`, `src/test/uiComponents.test.tsx`) and Playwright browser tests (`e2e/entra-ui.spec.ts`).
- `postman/`: `Entra_Simulator_Environment.json`, `4` core collections (`48` requests), supplementary `Entra_Extended_Admin_And_BFF_Collection.json` (`16` requests), and `Entra_Concurrency_Tests.md`.
- `scripts/`: `validate_phase5.py`, `run_postman_contract_runner.py`, `backup_sqlite.py`.
- `docs/`: Technical knowledge base, API specs, behavioral reports, UI design/results, and audit package.

---

## 6. Architecture and Request Flow

```mermaid
sequenceDiagram
    participant UI as Browser (/ui)
    participant API as FastAPI (:8030)
    participant Auth as dependencies.py
    participant Dom as Domain Service + Operation
    participant DB as SQLite WAL

    UI->>API: POST /_ui-auth/login (client_id, client_secret)
    API->>DB: Verify Argon2id + store SHA-256 token
    API-->>UI: Set HttpOnly entra_ui_session + entra_ui_csrf

    UI->>API: POST /v1/apps/entra/accounts/{id}/disable (Cookie + X-CSRF-Token)
    API->>Auth: Validate token hash, scopes, CSRF match
    Auth-->>Dom: TenantContext (tenant_id pinned)
    Dom->>DB: BEGIN IMMEDIATE -> idempotency + fault check + mutate UserAccount + Operation + AuditEvent
    API-->>UI: 200 COMPLETED (or 202 ACCEPTED if DELAY_PROPAGATION)
    UI->>API: GET /v1/apps/entra/accounts/{id} (Independent read-back)
```

---

## 7. Frontend Understanding
- **Runtime Portal (`/ui`):** Protected by `RequireRuntimeAuth`; displays top `SIMULATOR` banner, active tenant slug, and logical clock. Pages: `/ui/login`, `/ui/overview`, `/ui/users`, `/ui/users/:accountId` (7 tabs), `/ui/roles`, `/ui/authentication-methods`, `/ui/sessions`, `/ui/audit-logs`, `/ui/sign-in-activity`, `/ui/operations`. Every mutating button requires `ConfirmDialog`, submits `case_id`/`task_id`/`execution_id`/`idempotency_key` over canonical REST APIs with `X-CSRF-Token`, supports `ACCEPTED` polling, renders `DEC-02` `ExceptionPanel`, and displays `CapabilityUnavailablePanel` when capability flags are off.
- **Separate Demo Admin Console (`/ui/admin/login`, `/ui/admin`):** Distinct dark header bar; authenticates with `ENTRA_ADMIN_API_KEY` via `POST /_admin-ui-auth/login` (key never persisted in browser storage or Vite bundle). Drives `/_admin/*` seeding, reset/force lock, logical clock (`+24h/+7d/+30d`), `DEC-03` capabilities, faults, drift injection, and `/health`/`/ready`.

---

## 8. Backend & API Understanding
> For complete per-endpoint parameter specifications, OAuth examples, Pydantic schemas, Postman integration, and error codes, see [ENTRA_API_DEVELOPER_GUIDE.md](./ENTRA_API_DEVELOPER_GUIDE.md).

- **Canonical Runtime (`13` routes):** `/v1/apps/entra/accounts`, `/v1/apps/entra/accounts/{account_id}`, `.../disable`, `.../revoke-sessions`, `.../sessions`, `.../entitlements`, `.../entitlements/{entitlement_id}/remove`, `.../auth-methods` (`GET`, `PATCH`, `POST .../remove`), `/v1/apps/entra/audit-events`, `.../accounts/{account_id}/sign-ins`, `/v1/operations/{operation_id}`.
- **OAuth (`1`):** `POST /v1/oauth/token` (form or HTTP Basic client_credentials -> opaque `simtok_...` stored as SHA-256 hex).
- **UI BFF (`12`, `include_in_schema=False`):** `/_ui-auth/{login,session,logout}`, `/_admin-ui-auth/{login,session,logout}`, `/_ui/{overview,roles,auth-methods,operations,exceptions,sign-ins}`.
- **Admin (`7`):** `GET /_admin/state`, `POST /_admin/scenarios/{seed,reset,reconcile-drift}`, `PUT /_admin/{clock,faults,capabilities}`.
- **QA (`1`):** `GET /_qa/accounts/{account_id}/truth` (`X-QA-Oracle-Key` only).
- **Health & Docs / SPA (`10`):** `/health`, `/ready`, `/`, `/ui`, `/ui/assets`, `/ui/{full_path:path}`, `/openapi.json`, `/docs`, `/docs/oauth2-redirect`, `/redoc`.

---

## 9. Authentication & Security
- **OAuth Client Secrets & Bearer Tokens:** Hashed with **Argon2id** (`simulator_clients`); opaque Bearer tokens (`simtok_...`) hashed with **SHA-256** (`oauth_access_tokens`), supporting expiry, instant revocation (`/logout`), and secret rotation.
- **BFF Cookies & CSRF:** `entra_ui_session` (`HttpOnly`, `SameSite=Lax`, `Path=/`) holds the opaque runtime token server-side only; `entra_admin_session` (`HttpOnly`, `SameSite=Lax`) holds an HMAC-SHA256 timed token derived from `ENTRA_ADMIN_API_KEY` without embedding the raw key. Double-submit headers (`X-CSRF-Token` matching `entra_ui_csrf` / `entra_admin_csrf`) are required on cookie mutations.
- **Tenant Isolation:** Composite `(tenant_id, parent_id)` FKs plus JWT/token `tenant_id` scoping reject cross-tenant queries (`404`) and body spoofing (`403`).
- **Outbound Isolation:** `ALLOW_REAL_MICROSOFT_ENDPOINTS=false` enforced in `config.py`, `APP_ENV=production` refused, and Docker `extra_hosts` loopbacks `graph.microsoft.com` / `login.microsoftonline.com` to `127.0.0.1`. Zero remote CDNs are loaded by `/ui`.

---

## 10. Database Understanding (`21` App Tables + `alembic_version`)
- **WAL & Integrity:** Configured on every connection via SQLAlchemy listener (`journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=5000`, `synchronous=NORMAL`). All domain writes run under `BEGIN IMMEDIATE` (`run_in_immediate_tx`) with single Uvicorn worker (`--workers 1`).

```mermaid
erDiagram
    TENANTS ||--|| TENANT_CAPABILITY_PROFILES : "has"
    TENANTS ||--|| SCENARIO_CLOCKS : "tracks"
    TENANTS ||--o{ SCENARIO_FIXTURES : "locks"
    TENANTS ||--o{ FAULT_RULES : "injects"
    TENANTS ||--o{ SIMULATOR_CLIENTS : "owns"
    SIMULATOR_CLIENTS ||--o{ OAUTH_ACCESS_TOKENS : "mints"
    TENANTS ||--o{ USER_ACCOUNTS : "contains"
    USER_ACCOUNTS ||--o{ USER_ALIASES : "correlates"
    USER_ACCOUNTS ||--o| GUEST_IDENTITY_METADATA : "guest_meta"
    USER_ACCOUNTS ||--o{ STANDING_ROLE_ASSIGNMENTS : "standing"
    USER_ACCOUNTS ||--o{ ACTIVE_PIM_ASSIGNMENTS : "active_pim"
    USER_ACCOUNTS ||--o{ ELIGIBLE_PIM_ASSIGNMENTS : "eligible_pim"
    DIRECTORY_ROLE_DEFINITIONS ||--o{ STANDING_ROLE_ASSIGNMENTS : "defines"
    DIRECTORY_ROLE_DEFINITIONS ||--o{ ACTIVE_PIM_ASSIGNMENTS : "defines"
    DIRECTORY_ROLE_DEFINITIONS ||--o{ ELIGIBLE_PIM_ASSIGNMENTS : "defines"
    USER_ACCOUNTS ||--o{ AUTHENTICATION_METHODS : "mfa"
    USER_ACCOUNTS ||--o{ SESSION_REVOCATION_WATERMARKS : "cutoffs"
    OPERATIONS ||--o{ IDEMPOTENCY_RECORDS : "caches"
    OPERATIONS ||--o{ EXCEPTION_RECORDS : "dec02_exc"
    TENANTS ||--o{ AUDIT_EVENTS : "audits"
    USER_ACCOUNTS ||--o{ SIGN_IN_TELEMETRY_EVENTS : "telemeters"
```

---

## 11. Microsoft Entra Behaviour & Limitations
- See [ENTRA_FINAL_MICROSOFT_BEHAVIORAL_COMPARISON.md](./ENTRA_FINAL_MICROSOFT_BEHAVIORAL_COMPARISON.md) for all 18 confirmed P0 behaviors (including unknown individual sessions `observable=false`, variable `60–90` min non-CAE vs CAE residual caveats, `PATCH mobile` before `alternateMobile` removal dependency, protected default Azure MFA `409 DEC-02` exception, B2B resource-tenant-only disablement, and `ACT-10` Graph `scheduleInfo` doc ambiguity preserved via canonical payload separation).

---

## 12. Installation & Environment Setup (Windows PowerShell)
- **Prerequisites:** Python `3.11.9+`, Node.js `22+` / npm `10+`, Docker Desktop / Compose v2+.
```powershell
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID
copy .env.example .env   # optional if overriding defaults
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
cd ..\frontend
npm install
npm run build
```

---

## 13. Running the Application
```powershell
# Recommended: Single Multi-Stage Docker Deployment (UI + API on 8030)
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID
docker compose up -d --build --wait
```
- **Portal UI:** `http://127.0.0.1:8030/ui` (`sf-contoso-client` / synthetic secret from test fixtures, leave scopes blank)
- **Demo Admin Console:** `http://127.0.0.1:8030/ui/admin` (`ENTRA_ADMIN_API_KEY` from `.env` or dev default in `compose.yaml`)
- **Swagger UI & Health:** `http://127.0.0.1:8030/docs`, `http://127.0.0.1:8030/health`, `http://127.0.0.1:8030/ready`
- **Local Dev Vite + FastAPI:** `backend\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8030 --workers 1` + `cd frontend; npm run dev` (`http://127.0.0.1:3030/ui/` proxying to `:8030`).

---

## 14. Testing Commands (Observed Verified Baseline)
```powershell
# 1. Backend pytest suite (27 tests)
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID\backend
.\.venv\Scripts\python.exe -m pytest -v

# 2. Frontend Vitest unit suite (5 tests) & Playwright E2E (4 suites / ENTRA-UI-TST-01..38)
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID\frontend
npm test
npm run test:e2e

# 3. Postman Newman (5 collections = 64 requests/assertions) & HTTPX runner
cd D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID
$collections = @('postman/Entra_Authentication_Collection.json','postman/Entra_EndToEnd_Offboarding_Collection.json','postman/Entra_Negative_Security_Tests.json','postman/Entra_Simulator_Collection.json','postman/Entra_Extended_Admin_And_BFF_Collection.json')
foreach ($c in $collections) { npx.cmd --yes newman run $c -e postman/Entra_Simulator_Environment.json }
.\backend\.venv\Scripts\python.exe scripts/run_postman_contract_runner.py --base-url http://127.0.0.1:8030 --include-extended

# 4. Docs + OpenAPI 3.1.0 validator
.\backend\.venv\Scripts\python.exe scripts/validate_phase5.py
```

---

## 15. Postman & AutomationEdge Notes
- All Postman v2.1 collections live in `postman/` paired with `Entra_Simulator_Environment.json` (synthetic dev variables only).
- AutomationEdge hosts Process Studio `8.4.0`/`8.5.0`, Runtime Agents `8.5.0 Build 12`, and `ARC 6.5-R4.7` (see [ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md](./ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md)). Live AutomationEdge workflow execution remains **`AUTOMATIONEDGE_TEST_PENDING` (`DEC-05`)**.

---

## 16. Admin & QA Operations
- Seed/reset baseline (`EMP-10482`, Decoy `EMP-10483`, Guest, Soft-Deleted) via `/ui/admin` or `/_admin/scenarios/{seed,reset}` (respects `active_lock=true` unless `force=true`).
- Advance demo clock (`+24h/+7d/+30d`), toggle capability profiles (`pim_directory_roles`, `sign_in_telemetry`, `audit_read`, `deleted_account_read`), configure deterministic §14.5 faults (`HTTP_429`, `HTTP_503`, `TIMEOUT_AFTER_MUTATION`, `DELAY_PROPAGATION`, `SUCCESS_NO_MUTATION`, `CONFLICT`), and inject drift (`ad_sync_reenable`, `recreated_account`, `post_t0_signin`).
- QA truth inspection (`GET /_qa/accounts/{account_id}/truth` with `X-QA-Oracle-Key`) remains unreachable by both Runtime UI and Admin Console cookies.

---

## 17. Backup, Recovery & Maintenance
```powershell
# Online SQLite WAL backup inside Docker (never raw cp while active; never use docker compose down -v)
docker compose exec -T entra-sim-api python -c "import sqlite3; s=sqlite3.connect('/data/db/entra_simulator.db'); d=sqlite3.connect('/data/backups/manual.db'); s.backup(d); print(d.execute('PRAGMA integrity_check').fetchone()[0])"
```
- Safe restore verification: use `sqlite3.Connection.backup()` into an isolated staging/temp path and verify `PRAGMA integrity_check == ok` before swapping on a stopped service.

---

## 18. Sanitized API & State Examples
```json
// Canonical Disable Request (POST /v1/apps/entra/accounts/87d349ed-0001-4000-8000-000000010482/disable)
{
  "case_id": "CASE-OFFBOARD-10482",
  "task_id": "TASK-DISABLE",
  "execution_id": "exec-disable-01",
  "idempotency_key": "idemp-disable-01",
  "expected_owner": "rahul.mehta@contoso.sim",
  "expected_worker_id": "EMP-10482",
  "exit_authority_ref": "HR-EXIT-10482"
}
```
```json
// DEC-02 Default Azure MFA Phone Refusal Response (HTTP 409 CONFLICT)
{
  "execution_id": "exec-mfa-default-01",
  "operation_id": "op-54148394cfbf449e",
  "status": "POLICY_BLOCKED",
  "outcome": "exception",
  "message_code": "DEFAULT_MFA_PHONE_PROTECTED",
  "error_provenance": "SF-POLICY",
  "exception_record_id": "exc-..."
}
```

---

## 19. Known Limitations
1. Individual live session IDs are unknown (`observable=false`); revocation sets `sign_in_sessions_valid_from`.
2. Non-CAE access tokens survive revocation until natural expiration (~`60–90` min variable); CAE tokens differ.
3. B2B guest containment only disables resource-tenant sign-in, never home-tenant credentials or sessions.
4. Default Azure MFA phone deletion is blocked (`409 DEFAULT_MFA_PHONE_PROTECTED`, creating durable partial `ExceptionRecord`).
5. `ACT-10` Active PIM Graph reference `scheduleInfo` contradiction remains `PARTIALLY VERIFIED` (handled safely via SupportFlo canonical payload).
6. Cloud group mutations (`ACT-19`, `20`), enterprise app-role mutations (`ACT-21`, `22`), `S4` deletion/restore (`ACT-18`, `24`), and `/beta` Hybrid SOA (`ACT-23`) are intentionally out of runtime scope.
7. Live Microsoft tenant verification (`ALLOW_REAL_MICROSOFT_ENDPOINTS=false`) and live AutomationEdge execution (`DEC-05`) have not been run.

---

## 20. Development & Extension Guide
1. Keep platform ownership clean (`DEC-04`); add SQLAlchemy columns/tables via new numbered migrations in `backend/alembic/versions/` using `render_as_batch=True` SQLite rules.
2. Add domain service functions accepting `(db, ctx, ..., now, op_id, delay)` inside `backend/app/domains/` and enforce `@extra="forbid"` Pydantic schemas in `backend/app/schemas/`.
3. Protect new mutating routes via `require_scopes(...)` + `execute_idempotent_operation(...)` + `record_operation_audit(...)`; keep BFF routes under `/_ui*` without polluting canonical P0 scope.
4. Update `docs/ENTRA_CANONICAL_OPENAPI.yaml`, Postman collections, React pages/tests (`vitest` + `playwright`), and run `scripts/validate_phase5.py`.

---

## 21. Current Project Status (Verified 2026-12-14)
- **API & UI Surfaces:** `44` registered FastAPI route/mount entries verified (`44/44` positive & negative HTTP tests passing), `21` OpenAPI `3.1.0` canonical specs + `3` Admin UI helper endpoints in live `/openapi.json`, `12` UI BFF routes, `4` SPA/static routes, `4` FastAPI docs routes.
- **Test Suites Passing:** `27/27 pytest`, `5/5 Vitest`, `4/4 Playwright E2E groups (ENTRA-UI-TST-01..38)`, `64/64 Newman 6.2.3` (`5` collections), `64/64 HTTPX Runner`, `SQLITE 3.46.1 WAL + PRAGMA integrity_check=ok` backup/restore, `PROD_NPM_AUDIT_VULNS=0` (`3` dev-only `vitest` advisories documented).
- **Pending External Gate:** `DEC-05` live AutomationEdge runtime execution (`AUTOMATIONEDGE_TEST_PENDING`).
