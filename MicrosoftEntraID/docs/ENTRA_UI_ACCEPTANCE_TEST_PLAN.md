# Microsoft Entra ID Simulator — UI Acceptance Test Plan (`ENTRA-UI-TST-01` to `ENTRA-UI-TST-38`)

**Architecture Baseline:** [./ENTRA_FRONTEND_UI_DESIGN.md](./ENTRA_FRONTEND_UI_DESIGN.md)  
**Target Origin:** `http://127.0.0.1:8030` (`entra-sim-api` multi-stage Docker deployment)

---

## 1. Test Case Matrix (`ENTRA-UI-TST-01` – `ENTRA-UI-TST-38`)

| Test ID | Area | Preconditions | Execution & Assertions | Layer |
|---|---|---|---|---|
| `ENTRA-UI-TST-01` | Runtime Auth Guard | Unauthenticated browser | Navigating to `/ui/overview` redirects to `/ui/login`; `SIMULATOR` banner visible | Playwright |
| `ENTRA-UI-TST-02` | Invalid Login Rejection | Seeded tenant | Submitting invalid secret shows visible error alert & stays on `/ui/login` | Playwright |
| `ENTRA-UI-TST-03` | HttpOnly BFF Cookie Login | Seeded tenant | Valid synthetic client login mints `HttpOnly` `entra_ui_session` + `entra_ui_csrf`; zero tokens in `localStorage`/`sessionStorage`/DOM | Playwright + pytest |
| `ENTRA-UI-TST-04` | CSRF Mutation Enforcement | Logged-in cookie session | Browser mutations attach `X-CSRF-Token`; missing/mismatched CSRF rejects with `403 CSRF_VALIDATION_FAILED` | Vitest + pytest |
| `ENTRA-UI-TST-05` | Deep Route SPA Reload | Authenticated session | Navigating directly or reloading `/ui/users/{rahul_id}` serves `200 text/html` without losing UI state | Playwright + HTTP |
| `ENTRA-UI-TST-06` | Runtime Logout Revocation | Authenticated session | Clicking `Sign Out` calls `/_ui-auth/logout`, revokes underlying token in SQLite, clears cookies, and redirects to `/ui/login` | Playwright + pytest |
| `ENTRA-UI-TST-07` | Overview Telemetry Accuracy | Seeded baseline | Overview displays live DB counts (active accounts, blocked, guests, hybrid, roles, PIM, MFA, exceptions, ops) & logical clock | Playwright |
| `ENTRA-UI-TST-08` | User Search by `worker_id` | Rahul `EMP-10482`, Decoy `EMP-10483` | Filtering `/ui/users` by `EMP-10482` isolates Rahul Mehta and excludes Decoy `EMP-10483` | Playwright |
| `ENTRA-UI-TST-09` | User Search by Alias/Type | Seeded users | Filter by alias, `Member`/`Guest`, and `soft_deleted` lifecycle container returns accurate rows | Playwright |
| `ENTRA-UI-TST-10` | Decoy Isolation | Offboarding actions on Rahul | Inspecting `EMP-10483` after Rahul containment verifies sign-in remains `Allowed` | Playwright |
| `ENTRA-UI-TST-11` | Member Sign-In Block (`ACT-04`) | Rahul active (`sign_in_allowed=true`) | `ConfirmDialog` -> `POST .../disable` -> `COMPLETED` banner -> badge updates to `Sign-In Blocked` | Playwright |
| `ENTRA-UI-TST-12` | Sessions Unknown State (`ACT-06`) | Active user | Sessions view displays `live_sessions_status=UNKNOWN`, `observable=false`, watermark, and 60–90m / CAE residual notes (zero fake session rows) | Playwright |
| `ENTRA-UI-TST-13` | Session Revocation (`ACT-05`) | Active user | `ConfirmDialog` -> `POST .../revoke-sessions` -> `COMPLETED` banner -> watermark updates cleanly | Playwright |
| `ENTRA-UI-TST-14` | Standing Direct Role Removal (`ACT-09`) | Rahul standing assignments | Direct role row allows removal -> `COMPLETED`; group-inherited role row clearly shows `Group-Inherited (Blocked Directly)` | Playwright |
| `ENTRA-UI-TST-15` | Active PIM Schedule Removal (`ACT-10`) | Rahul active PIM role | PIM tab removes active PIM schedule via `removeEntitlement` and refreshes empty/revoked state | Playwright |
| `ENTRA-UI-TST-16` | Eligible PIM Schedule Removal (`ACT-11`) | Rahul eligible PIM role | PIM tab removes eligible PIM schedule separately via `removeEntitlement` | Playwright |
| `ENTRA-UI-TST-17` | MFA Path A `PATCH mobile` (`ACT-14`) | Rahul mobile + `alternateMobile` | Updating `mobile` phone via `PATCH` succeeds (`COMPLETED`) without exposing `is_default_azure_mfa` | Playwright |
| `ENTRA-UI-TST-18` | MFA Safe Deletion (`alternateMobile` + `email`) | Post-`PATCH` mobile state | Removing `alternateMobile` and `email` succeed (`COMPLETED`) | Playwright |
| `ENTRA-UI-TST-19` | `DEC-02` Default Azure MFA Exception UI | Default mobile remaining | Deleting default mobile triggers `409 DEFAULT_MFA_PHONE_PROTECTED`, renders `dec02-exception-panel` with `exception_record_id`, while prior safe containment remains intact | Playwright + Vitest |
| `ENTRA-UI-TST-20` | Password Deletion Guard (`ACT-15`) | Password method row | Password row shows `Delete Unsupported (MSFT Spec)` rather than invalid delete action | Playwright |
| `ENTRA-UI-TST-21` | Hidden Oracle Non-Leakage (`GAP-06`) | Any runtime UI or Admin UI call | DOM, `GET /_ui/auth-methods`, `GET /v1/apps/entra/accounts/{id}/auth-methods`, and `GET /_admin/state` never include `is_default_azure_mfa` | Playwright + pytest |
| `ENTRA-UI-TST-22` | Guest Non-Destructive Containment (`ACT-17`) | Guest user `EMP-G` | Guest detail displays `external_user_state` and B2B home-tenant authority notice; S4 guest delete remains absent | Playwright |
| `ENTRA-UI-TST-23` | Soft-Deleted Read-Only Container (`ACT-16`) | `deleted_account_read=true` | Switching to `Deleted Users (Read-Only)` shows soft-deleted user without S4 restore/purge buttons | Playwright |
| `ENTRA-UI-TST-24` | Tenant-Wide Roles Explorer | Seeded baseline | `/ui/roles` lists standing, active PIM, and eligible PIM assignments with kind & membership origin badges | Playwright |
| `ENTRA-UI-TST-25` | Tenant-Wide Auth Methods & Exception Log | Active methods + exception | `/ui/authentication-methods` displays registered methods and any `DEC-02` exception panels | Playwright |
| `ENTRA-UI-TST-26` | Tenant-Wide Sessions Control | Seeded users | `/ui/sessions` switches users cleanly, preserves `Unknown`, and executes `revoke-sessions` | Playwright |
| `ENTRA-UI-TST-27` | Audit Logs Viewer (`ACT-25`) | Containment mutations executed | `/ui/audit-logs` displays actor, case ID, operation ID, activity, scenario timestamp, and result | Playwright |
| `ENTRA-UI-TST-28` | Sign-in Activity Viewer (`ACT-25`) | Telemetry capability enabled | `/ui/sign-in-activity` renders historical sign-in status filters and failure codes (`50057`) | Playwright |
| `ENTRA-UI-TST-29` | Async Operations & Exceptions Ledger | Any operations / exceptions | `/ui/operations` lists operations and supports manual status polling via `GET /v1/operations/{id}` | Playwright + Vitest |
| `ENTRA-UI-TST-30` | Runtime/Admin/QA Cross-Plane Block | Active Runtime cookie session | Calling `/_admin/state`, `/_admin-ui-auth/session`, or `/_qa/accounts/{id}/truth` returns `401` | Playwright + pytest |
| `ENTRA-UI-TST-31` | Admin Console Invalid Auth Block | Unauthenticated `/ui/admin/login` | Submitting wrong Admin API key displays explicit error banner and stays locked | Playwright |
| `ENTRA-UI-TST-32` | Admin Console Separate Cookie Auth | Valid Admin API key | Logs into `/ui/admin`, shows distinct `DEMO ADMIN CONSOLE` header, never exposes key in DOM/network responses | Playwright + pytest |
| `ENTRA-UI-TST-33` | Capability Disabled Honest Gating (`DEC-03`) | Admin toggles telemetry & PIM OFF | `/ui/sign-in-activity` and `/ui/roles` display `CapabilityUnavailablePanel` instead of mock metrics | Playwright |
| `ENTRA-UI-TST-34` | Delayed Propagation `ACCEPTED` -> `COMPLETED` Polling | Admin injects `DELAY_PROPAGATION` fault | Block Sign-In returns `ACCEPTED` -> Admin advances clock `+120s` -> clicking `Poll Operation` updates status to `COMPLETED` & account badge to `Blocked` | Playwright |
| `ENTRA-UI-TST-35` | Multi-Tenant UI Isolation | Authenticate as `sf-fabrikam-client` | Contoso records (`EMP-10482`) do not appear in Fabrikam overview or users list | pytest (+ API) |
| `ENTRA-UI-TST-36` | Bundle Zero-Secret & Zero-CDN Verification | Production Docker `/ui/assets/*.js` | No `simsec-`, `dev_admin_key`, `dev_qa_oracle_key`, and zero external HTTP requests during browser sessions | Playwright + Python |
| `ENTRA-UI-TST-37` | Responsive Viewports (Desktop/Tablet/Mobile) | Logged-in portal | `1440x900`, `768x1024`, and `390x844` render cleanly; mobile hamburger drawer button appears and opens navigation | Playwright |
| `ENTRA-UI-TST-38` | Keyboard Modal Accessibility & Zero Runtime Errors | Complete browser E2E run | `Escape` closes dialogs, `role="dialog"` / `role="alert"` semantics present, zero `pageerror` / HTTP `>= 500` errors | Vitest + Playwright |
