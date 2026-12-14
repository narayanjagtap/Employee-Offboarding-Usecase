# Microsoft Entra ID Canonical Simulator — Frontend & Admin Console Architecture Design

**Status:** Architectural Specification (Implementation Phase — Frontend & UI Integration)  
**Primary Service Origin:** `http://127.0.0.1:8030` (FastAPI serving REST APIs + BFF + Static React SPA at `/ui`)  
**Evidence Baseline:** SupportFlo Design (`./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md`), Decision Register (`./ENTRA_DECISION_REGISTER.md`), Canonical OpenAPI (`./ENTRA_CANONICAL_OPENAPI.yaml`), Official Microsoft Entra Learn references.

---

## 1. Architectural Alignment & Scope Principles

### 1.1 SupportFlo §14.1 Separation Mandate
Every SupportFlo application simulator must preserve four separated layers over one isolated persistent database:

1. **Application-Specific Browser UI (`/ui`, `/ui/overview`, `/ui/users`, …):** Microsoft Entra-inspired administrative workspace allowing operators and reviewers to inspect users, entitlements, authentication methods, session watermarks, audit logs, sign-in logs, and asynchronous operations, as well as execute P0 containment tasks through canonical APIs.
2. **Canonical Simulator APIs (`/v1/apps/entra/...`, `/v1/operations/...`, `/oauth2/token`):** The authoritative SupportFlo automation boundary (`21` documented OpenAPI `3.1.0` operations, preserved **100% unchanged** in schema, routes, scopes, and idempotency semantics).
3. **Separate Demo Scenario Admin Console (`/ui/admin`):** Operational control plane for demo seeding/resetting (with active-lock override), logical clock travel (`T-24h` → `T0` → `+24h/+7d/+30d`), deterministic fault injection, capability profile toggles (`DEC-03`), post-`T0` drift injection, and service health/readiness verification. Must **never** be accessible to runtime connectors or runtime UI sessions.
4. **Separate QA Oracle Plane (`/_qa/*`):** Ground-truth inspection endpoint (`X-QA-Oracle-Key` only) exposing internal simulator oracle flags such as `is_default_azure_mfa`. Completely isolated from **both** the Runtime Portal UI and the Demo Scenario Admin Console.

### 1.2 Official Microsoft Entra UI vs. Simulator Presentation Boundary

| Domain | Official Microsoft Entra Admin Center Behaviour | Simulator UI Implementation | Classification |
|---|---|---|---|
| **Users & Guest Discovery** | **Entra ID → Users → All users** & **Deleted users** (<30d soft-deleted restore window); `Member` vs `Guest` (`PendingAcceptance`/`Accepted`); hybrid `onPremisesSyncEnabled` badge & SLA notice | Search/filter by `worker_id`, `alias`/`UPN`, `accountType` (`Member`/`Guest`), `lifecycleState` (`active`/`soft_deleted`); displays hybrid sync status & B2B external authority limits; omits S4 soft-delete/restore mutation buttons | `VERIFIED (MSFT-DOC)` / `VERIFIED (SF-REQ)` |
| **Directory Roles & PIM** | **Entra ID → Roles and admins** + **Identity Governance → Privileged Identity Management → Microsoft Entra roles** distinguishing **Direct/Group Standing**, **Active (Time-bound/Permanent)**, and **Eligible** assignments | Separate views & badges for `standing_directory_role`, `active_pim_directory_role`, `eligible_pim_directory_role`, `Direct` vs `Group`, `directoryScopeId`, start/end timestamps; excludes PIM for Groups & S4 app-role/group mutations | `VERIFIED (MSFT-DOC)` / `DEC-03` |
| **Authentication Methods** | **Users → Authentication methods** (modern view replacing retired legacy MFA blade); lists usable methods (`phone`, `microsoftAuthenticator`, `fido2`, `email`, `password`, etc.) without reliably returning default Azure MFA state; deleting `alternateMobile` fails unless `mobile` is changed or updated first; default Azure MFA phone cannot be deleted outright | Lists methods cleanly **without** revealing internal `is_default_azure_mfa`; provides **Update Mobile (`PATCH`)** action, method-specific **Remove** dialog with explicit `alternateMobile` dependency guidance, and handles `409 POLICY_BLOCKED (DEFAULT_MFA_PHONE_PROTECTED)` cleanly via an Exception Panel (`DEC-02`) | `VERIFIED (MSFT-DOC)` / `DEC-02` |
| **Sessions & Containment** | User overview **Block sign-in** (`accountEnabled=false`) vs **Revoke sessions** (`revokeSignInSessions`); Graph/Entra does **not** provide a v1.0 enumeration of active browser/app session IDs; existing non-CAE access tokens remain active until expiration (typically **60–90 min**, **75 min** avg) or longer with CAE unless evaluated | Clearly separates **Block Sign-In** from **Revoke Sessions**; renders honest **Unknown (`observable: false`)** live-session state alongside `signInSessionsValidFrom` watermark, propagation pending indicator, variable 60–90m/CAE residual risk notice, and B2B home-tenant session note | `VERIFIED (MSFT-DOC)` / `DEC-06` |
| **Audit & Sign-in Logs** | **Monitoring & health → Audit logs** (Service/Category/Activity/Actor/Target/Correlation/Result) & **Sign-in logs** (Interactive/Non-interactive/SP status/Conditional Access, gated by P1/P2 telemetry capability) | Filterable tables backed by `audit_read` and `sign_in_telemetry` tenant capability flags (`DEC-03`); renders explicit `CapabilityUnavailablePanel` (`CAPABILITY_UNAVAILABLE`) when disabled in Demo Admin Console | `VERIFIED (MSFT-DOC)` / `DEC-03` |

---

## 2. Technology Stack & Packaging Decisions

| Layer | Choice | Justification |
|---|---|---|
| **Framework & Language** | React 19 + TypeScript (strict mode) | Strong typing across canonical SupportFlo §11.2 request/response envelopes, deterministic UI state transitions, and zero dynamic schema drift |
| **Build Tool** | Vite (`base: "/ui/"`) | Fast local production bundle emitted to `frontend/dist/` and served directly from FastAPI `/ui` on port `8030` |
| **Styling & Icons** | Tailwind CSS + `lucide-react` | Compact Microsoft Fluent / Entra-inspired high-contrast neutral enterprise UI with zero runtime CDN requests (all CSS/SVGs local in Vite bundle) |
| **Testing** | Vitest + React Testing Library (`jsdom`) + Playwright (`@playwright/test`) | Fast component/hook unit coverage (`vitest`) plus full browser E2E verification against live Docker container on desktop (`1440x900`), tablet (`768x1024`), and mobile (`390x844`) |
| **Containerization** | Multi-stage `Dockerfile` (`node:22-alpine` → `python:3.11-slim`) | Single unified deployment (`entra-sim-api` on `127.0.0.1:8030`) with no extra port conflict or third runtime container |

---

## 3. Navigation & Information Architecture

### 3.1 Runtime Portal (`/ui`)
All runtime screens render inside `AppShell` featuring:
- **Top Persistent Banner:** High-visibility amber/slate **`SIMULATOR — SYNTHETIC ENTRA TENANT`** strip showing active Tenant (`demo-enterprise` / `fabrikam-isolated`), OAuth Client ID, Logical Scenario Clock (`2026-04-10T10:00:00Z`), Capability chips (`PIM`, `Telemetry`, `Audit`, `Deleted`), and quick **Sign Out** / **Switch to Admin Console** link.
- **Left Entra Navigation Rail:**
  - `Overview` (`/ui/overview`)
  - **Identity**
    - `All Users` (`/ui/users`)
    - `User Detail` (`/ui/users/:accountId`)
  - **Access & Auth**
    - `Roles & PIM` (`/ui/roles`)
    - `Authentication Methods` (`/ui/authentication-methods`)
    - `Sessions & Tokens` (`/ui/sessions`)
  - **Monitoring & Operations**
    - `Audit Logs` (`/ui/audit-logs`)
    - `Sign-in Activity` (`/ui/sign-in-activity`)
    - `Operations & Exceptions` (`/ui/operations`)

### 3.2 Separate Demo Scenario Admin Console (`/ui/admin`)
Distinct dark-header administrative workspace (`SIMULATOR DEMO ADMIN CONSOLE — RESTRICTED CONTROL PLANE`) with:
- Admin authentication gate (`/ui/admin/login`) validating `ENTRA_ADMIN_API_KEY` solely via server-side BFF cookie (`POST /_admin-ui-auth/login`).
- Cards / sections:
  1. **Scenario Lifecycle & Lock:** Current fixture metadata, active lock toggle, **Seed / Reset Default Scenario (`EMP-10482`)**, Force Reset override confirmation.
  2. **Logical Scenario Clock (`+24h` / `+7d` / `+30d`):** Live `scenario` vs `realtime` mode indicator, preset timeline buttons (`Notice T-24h`, `T0 Offboarding`, `+24h Reconciliation`, `+7d Reconciliation`, `+30d Reconciliation`), custom ISO timestamp editor.
  3. **Capability Profile (`DEC-03`):** Live toggles (`pim_directory_roles`, `sign_in_telemetry`, `audit_read`, `deleted_account_read`) per tenant (`Contoso` / `Fabrikam`).
  4. **Deterministic Fault Injection (§14.5):** Configure operation (`disableAccount`, `revokeAccountSessions`, `removeAccountEntitlement`, `updateMobileAuthMethod`, `removeAccountAuthMethod`, `listAccounts`, etc.), occurrence number, fault mode (`HTTP_429`, `HTTP_503`, `TIMEOUT_AFTER_MUTATION`, `DELAY_PROPAGATION`, `SUCCESS_NO_MUTATION`, `CONFLICT`), retry-after/delay, or clear active rules.
  5. **Reconciliation Drift Injection:** Trigger `ad_sync_reenable`, `recreated_account`, or `post_t0_signin` against an account to test reconciliation checks.
  6. **Runtime Health & Telemetry:** Live `/health` and `/ready` check showing `foreign_keys_on`, `alembic_revision`, DB status, and read-only boundary confirmation.

---

## 4. Security, Authentication & BFF Architecture

### 4.1 Zero Browser Token/Secret Exposure
- The React SPA **never** embeds `client_secret`, **never** embeds `ENTRA_ADMIN_API_KEY`, **never** embeds `ENTRA_QA_ORACLE_KEY`, **never** stores `simtok_...` in `localStorage` or `sessionStorage`, and **never** transmits `Authorization: Bearer` tokens in browser JS state.
- Browser authentication uses strict BFF `HttpOnly`, `SameSite=Lax` cookies plus explicit double-submit CSRF tokens (`X-CSRF-Token`) validated by FastAPI on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`).
- Programmatic callers (Postman, Newman, Python HTTPX, AutomationEdge) continue using `Authorization: Bearer <simtok_...>` and `X-Admin-Api-Key` headers **without** cookies or CSRF headers — existing API behavior is 100% preserved.

### 4.2 BFF & Non-Canonical UI Endpoints (Separate from the 21 Canonical OpenAPI Operations)

| Endpoint | Method | Plane | Purpose |
|---|---|---|---|
| `/_ui-auth/login` | `POST` | Runtime UI | Accepts `{ client_id, client_secret, scope? }`; calls `issue_client_credentials_token`; sets `HttpOnly` cookie `entra_ui_session` + readable `entra_ui_csrf`; returns non-secret session metadata |
| `/_ui-auth/logout` | `POST` | Runtime UI | Requires `X-CSRF-Token`; revokes underlying `OAuthAccessToken` in DB (`revoke_access_token`) and clears `entra_ui_session` / `entra_ui_csrf` |
| `/_ui-auth/session` | `GET` | Runtime UI | Returns active UI session info (`authenticated`, `tenant_id`, `tenant_slug`, `client_id`, `scopes`, `capabilities`, `logical_now`) or `401` |
| `/_ui/overview` | `GET` | Runtime UI | Tenant-scoped summary counts (accounts, roles/PIM, MFA count, exceptions, pending ops) + clock |
| `/_ui/roles` | `GET` | Runtime UI | Tenant-scoped aggregated directory role & PIM assignments (`ENTRA-UI` Roles screen) without requiring per-account N+1 loops; honors `pim_directory_roles` capability |
| `/_ui/auth-methods` | `GET` | Runtime UI | Tenant-scoped authentication methods summary (**strictly omits** `is_default_azure_mfa`) |
| `/_ui/operations` | `GET` | Runtime UI | Tenant-scoped recent `operations` list (`operation_id`, `case_id`, `status`, `outcome`, timestamps) |
| `/_ui/exceptions` | `GET` | Runtime UI | Tenant-scoped durable `exception_records` (`DEC-02` default MFA refusal evidence) |
| `/_ui/sign-ins` | `GET` | Runtime UI | Tenant-scoped historical sign-in telemetry (`sign_in_telemetry` capability gated -> `403 CAPABILITY_UNAVAILABLE` when off) |
| `/_admin-ui-auth/login` | `POST` | Admin UI | Constant-time verifies submitted `admin_api_key` vs `ENTRA_ADMIN_API_KEY`; sets HMAC-SHA256 signed `HttpOnly` `entra_admin_session` + `entra_admin_csrf` |
| `/_admin-ui-auth/logout` | `POST` | Admin UI | Requires `X-CSRF-Token`; clears Admin UI session cookies |
| `/_admin-ui-auth/session` | `GET` | Admin UI | Validates `entra_admin_session` HMAC cookie; returns `{ authenticated: true, role: "admin" }` or `401` |
| `/_admin/state` | `GET` | Admin Plane | Accepts `X-Admin-Api-Key` OR `entra_admin_session`; returns tenant clocks, capability profiles, fixture lock states, and active fault rules (**never** exposes QA truth) |
| `/ui` & `/ui/{path}` | `GET` | SPA Static | Serves built Vite `frontend/dist/index.html` and hashed local assets `/ui/assets/*` |

---

## 5. UI Mutating Action Governance (SupportFlo §11.2)
Every UI-triggered mutation (`disable`, `revoke-sessions`, `entitlements/{id}/remove`, `auth-methods/{id}` PATCH, `auth-methods/{id}/remove`) routes directly through the canonical `/v1/apps/entra/...` API via cookie + `X-CSRF-Token`:
1. Requires explicit user confirmation in `ConfirmDialog` collecting/displaying `case_id`, `task_id`, `execution_id`, `idempotency_key` (pre-populated with traceable UI correlation defaults & editable for tests), and required ownership/policy refs (`expected_owner`, `exit_authority_ref`, `justification`).
2. Displays the exact SupportFlo `OperationResponseEnvelope` (`status`, `outcome`, `operation_id`, `execution_id`, `message_code`, `error_provenance`, `exception_record_id`, `limitations`).
3. If `status === "ACCEPTED"` (`DELAY_PROPAGATION`), shows non-blocking polling progress querying `GET /v1/operations/{operation_id}` until `COMPLETED`.
4. If `409 CONFLICT / DEFAULT_MFA_PHONE_PROTECTED`, shows persistent **Partial / Exception Panel** highlighting the durable `exception_record_id`, explaining Microsoft's default Azure MFA phone restriction (`DEC-02`), and confirming safe containment remains unaffected.
5. Re-fetches affected resources via canonical GET endpoints after mutation so UI state reflects independent DB truth rather than optimistic guesses.

---

## 6. Explicit Non-Goals & Guardrails
- No `S4` account deletion or user restoration buttons in the Runtime Portal UI.
- No group membership or enterprise app-role mutation controls (`ACT-19..22` remain outside confirmed P0 scope).
- No `/beta` Hybrid SOA controls (`ACT-23`).
- No fabricated live session tables (only `Unknown — unobservable`).
- No exposure of `is_default_azure_mfa` or `/_qa/*` data anywhere in runtime or admin UI payloads.
- No external CDN stylesheets, icon fonts, or third-party scripts in production build.
