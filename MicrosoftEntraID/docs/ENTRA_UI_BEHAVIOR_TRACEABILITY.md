# Microsoft Entra ID Simulator — UI Behavior & API Traceability Matrix

**Architecture Reference:** [./ENTRA_FRONTEND_UI_DESIGN.md](./ENTRA_FRONTEND_UI_DESIGN.md)  
**Canonical Contract Reference:** [./ENTRA_API_CONTRACT.md](./ENTRA_API_CONTRACT.md)  
**Canonical OpenAPI Spec:** [./ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) (`21` canonical endpoints unchanged)

---

## 1. Screen-to-Endpoint & Microsoft Behavior Traceability

| UI Route | Primary User Intent | Canonical Simulator APIs Used | BFF Read / Auth Support (`_ui*` / `_admin*`) | Official Microsoft Entra Behavior Parity | Classification |
|---|---|---|---|---|---|
| `/ui/login` | Sign into synthetic Entra tenant portal | None directly (token minted via BFF) | `POST /_ui-auth/login`, `GET /_ui-auth/session` | Isolated synthetic client-credentials proxy; prevents secret or Bearer token exposure in browser JS | `VERIFIED (TEST)` |
| `/ui/overview` | Inspect directory posture, clock & capabilities | `GET /v1/apps/entra/accounts` (via drilldown links) | `GET /_ui/overview` | Mirrors Entra Home/Identity Overview metrics grounded in persisted DB state without fabricated stats | `VERIFIED (SF-REQ)` |
| `/ui/users` | Search/filter Member, Guest & Deleted users | `GET /v1/apps/entra/accounts` | None | Matches **Entra ID → Users → All users** & **Deleted users** (`ACT-01..03`, `ACT-16`), gated by `deleted_account_read` | `VERIFIED (MSFT-DOC)` |
| `/ui/users/:accountId` (Overview) | Inspect aliases, hybrid flag, guest state & execute Sign-In Block | `GET /v1/apps/entra/accounts/{id}`, `POST /v1/apps/entra/accounts/{id}/disable`, `GET /v1/operations/{op}` | None | Matches **Block sign-in** (`accountEnabled=false`), hybrid `onPremisesSyncEnabled` warning, B2B guest resource-tenant isolation (`ACT-04`, `ACT-17`) | `VERIFIED (MSFT-DOC)` |
| `/ui/users/:accountId` (Roles & PIM) | Inspect/remove direct standing, active PIM & eligible PIM roles | `GET .../entitlements`, `POST .../entitlements/{eid}/remove` | None | Separates Direct vs Group-inherited standing roles, Active vs Eligible PIM schedules (`ACT-07..12`); blocks direct group-inherited deletion; excludes PIM for Groups | `VERIFIED (MSFT-DOC)` / `DEC-03` |
| `/ui/users/:accountId` (Auth Methods) | Inspect/update/remove MFA methods | `GET .../auth-methods`, `PATCH .../auth-methods/{mid}`, `POST .../auth-methods/{mid}/remove` | None (`is_default_azure_mfa` strictly omitted) | Matches modern **Authentication methods** blade (`ACT-13..15`): `mobile` updated before `alternateMobile` removal, password deletion disabled, `409 DEFAULT_MFA_PHONE_PROTECTED` -> `DEC-02` exception panel | `VERIFIED (MSFT-DOC)` / `DEC-02` |
| `/ui/users/:accountId` (Sessions) & `/ui/sessions` | Inspect cutoff watermark & revoke sessions | `GET .../sessions`, `POST .../revoke-sessions` | None | Preserves Microsoft Graph v1.0 honest limitation (`live_sessions_status=unknown`, `observable=false`), `signInSessionsValidFrom`, 60–90m (75m avg) non-CAE vs CAE notes (`ACT-05`, `ACT-06`) | `VERIFIED (MSFT-DOC)` / `DEC-06` |
| `/ui/roles` | Tenant-wide Directory Roles & PIM explorer | Drilldown to user detail | `GET /_ui/roles` | Enforces `pim_directory_roles` capability (`403 CAPABILITY_DISABLED`); marks candidate Group/AppRole mutations (`ACT-19..22`) out of P0 scope | `VERIFIED (MSFT-DOC)` / `DEC-03` |
| `/ui/authentication-methods` | Tenant-wide MFA & open `DEC-02` exception overview | Drilldown to user detail | `GET /_ui/auth-methods`, `GET /_ui/exceptions` | Never reveals hidden `is_default_azure_mfa` oracle flag (`GAP-06`); surfaces durable `DEC-02` exceptions cleanly | `VERIFIED (TEST)` / `DEC-02` |
| `/ui/audit-logs` | Filterable immutable directory audit events | `GET /v1/apps/entra/audit-events` | None | Mirrors **Monitoring & health → Audit logs** (`ACT-25`); gated by `audit_read` capability (`DEC-03`) | `VERIFIED (MSFT-DOC)` |
| `/ui/sign-in-activity` | Historical sign-in telemetry viewer | `GET /v1/apps/entra/accounts/{id}/sign-ins` (user tab) | `GET /_ui/sign-ins` (tenant feed) | Mirrors **Monitoring & health → Sign-in logs** (`ACT-25`); gated by `sign_in_telemetry` capability (`DEC-03`) | `VERIFIED (MSFT-DOC)` |
| `/ui/operations` | Track `ACCEPTED` async operations & poll completion | `GET /v1/operations/{id}` | `GET /_ui/operations`, `GET /_ui/exceptions` | Reconciles delayed propagation (`ACCEPTED` → `COMPLETED`) & durable `DEC-02` exceptions without optimistic illusions | `VERIFIED (SF-REQ)` |
| `/ui/admin/login` & `/ui/admin` | Isolated Demo Admin Console (Seed/Reset/Clock/Caps/Faults/Drift) | None | `POST /_admin-ui-auth/login`, `GET /_admin/state`, `POST /_admin/scenarios/*`, `PUT /_admin/clock`, `PUT /_admin/capabilities`, `PUT /_admin/faults`, `GET /health`, `GET /ready` | Strictly separated control plane (§14.1); Admin API key validated server-side via HMAC `HttpOnly` cookie; QA Oracle (`/_qa/*`) unreachable | `VERIFIED (SF-REQ)` / `VERIFIED (TEST)` |
