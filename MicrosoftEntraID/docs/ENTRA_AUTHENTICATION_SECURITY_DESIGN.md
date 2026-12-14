# Microsoft Entra ID Simulator — Authentication, Authorization & Security Design (`Phase 5`)

> **Isolation Mandate (`DEC-01`)**: Simulator runtime authentication is **strictly isolated** from real Microsoft Entra production authentication (`https://login.microsoftonline.com`) and production Graph resources. Never configure real tenant secrets, client assertions, or production certificates inside this simulator.  
> **Approval Status**: Recommended design below is **`PROJECT-CANONICAL [RECOMMENDED — PENDING STAKEHOLDER APPROVAL IN DEC-01]`**.

---

## 1. Authentication Mechanism Evaluation (`Part 5 §15`)

| Evaluation Criterion | Option 1: **Isolated OAuth 2.0 Client Credentials + Opaque SHA-256-Hashed Bearer Tokens** | Option 2: Isolated OAuth 2.0 Client Credentials + Local `RS256` JWT & JWKS | Option 3: Pre-Provisioned Static Service API Tokens |
| :--- | :--- | :--- | :--- |
| **1. `ARC 6.5-R4.7` Compatibility** | **Native fit** — works with ARC's `OAuth 2.0` `Client Credentials` UI (`Access Token URL`, `Client ID`, `Client Secret`) AND upstream `POST /v1/oauth/token` + `Bearer Token` (`${SIM_ACCESS_TOKEN}`) pattern. | Native fit (`ARC` passes opaque/JWT strings identically), no `ARC` advantage because clients don't parse simulator tokens. | Fails `OAuth 2.0 Client Credentials` step config in `ARC 6.5-R4.7` (`Client Secret` / token URL flow untested cleanly). |
| **2. Decoupled Token URL** | Explicit `POST /v1/oauth/token` isolated from `/v1/apps/entra/...` cleanly mirrors `Access Token URL` decoupling (`GAP-05`). | Explicit `/v1/oauth/token` + `/.well-known/jwks.json`. | No token endpoint. |
| **3. Client ID / Secret Management** | Strong — per-tenant registered `client_id` + salted-hashed `simsec_...` secrets stored in DB. | Strong — same client table, plus RSA private key volume management (`/data/keys`). | Weak — long-lived bearer strings without client exchange lifecycle. |
| **4. `Bearer` Header Support** | Standard `Authorization: Bearer simtok_...`. | Standard `Authorization: Bearer eyJ...`. | Custom header or static Bearer. |
| **5. Tenant Binding** | Authoritative DB lookup (`oauth_access_tokens.tenant_id` joined to `simulator_clients.tenant_id`). | `tid` claim inside signed JWT (still needs DB revocation check unless stateless). | Static tenant mapping. |
| **6. Scope Enforcement** | Instant DB-backed `scopes` array per client/token. | Scope claim inside JWT (`roles`/`scp`). | Coarse global key or static scope. |
| **7. Token Expiry** | DB `expires_at` (`3600`s default) checked transactionally on every call. | `exp` claim verified in JWT signature check. | Often perpetual or manual expiry only. |
| **8. Instant Revocation** | **Immediate (`O(1)`)** — updating `revoked_at` on `oauth_access_tokens` revokes token instantly! | Stateless JWTs remain valid until `exp` unless a DB revocation blocklist is ALSO queried (negating stateless benefit). | Requires deleting/rotating client credential directly. |
| **9. Credential Rotation** | Clean — rotate `secret_hash` (or support dual active secret window) without restarting app. | Requires rotating both client secrets AND RSA signing keys (`kid` JWKS rollover). | Disruptive live secret replacement. |
| **10. Runtime Simplicity** | **Highest OAuth compliance/simplicity ratio** — uses Python stdlib `secrets` + `hashlib.sha256`, zero asymmetric PEM key files/volume permissions issues on Windows/Docker. | Adds RSA key generation, `/data/keys` persistence, `PyJWT`/`cryptography` overhead without providing Graph wire compatibility (per `DEC-01`). | Simplest, but loses realistic OAuth token expiry & acquisition testing (`ENTRA-TST-18`). |
| **11. Security** | Strong — raw token shown once on issue; only `SHA-256` digest stored in SQLite (`oauth_access_tokens`); leak of DB dump cannot forge usable Bearer tokens. | Strong if private key protected; leaked signing key compromises all tenants. | Weaker — static secret sits in memory/config long-term. |

### Final Authentication Recommendation (`DEC-01`)
**RECOMMENDED (`PENDING APPROVAL`): Option 1 — Isolated OAuth 2.0 Client Credentials with Opaque SHA-256-Hashed Bearer Tokens (`simtok_...`)**.
- Satisfies `ARC 6.5-R4.7` OAuth 2.0 `Client Credentials` AND upstream token-fetch patterns cleanly (`GAP-19` single fetch per workflow run into `${SIM_ACCESS_TOKEN}`), guarantees instant revocation & DB-enforced tenant binding, and avoids pointless IdP/JWKS complexity in a non-Graph canonical simulator.

---

## 2. Detailed Specification of Recommended Isolated OAuth Mechanism (`Pending Phase 5 Sign-Off`)

| Specification Dimension | Recommended Design |
|---|---|
| **Local Token Endpoint** | `POST /v1/oauth/token` (`Content-Type: application/x-www-form-urlencoded`, plus optional HTTP Basic client auth fallback per `ARCClientAuthentication`). |
| **Supported Grant Type** | **`client_credentials` ONLY** (Authorization Code, Password Grant, Refresh Token grants rejected with `400 unsupported_grant_type`). |
| **Client Registration & Secret Storage** | Seeded/registered in `simulator_clients`: `client_id` (e.g., `simcli_supportflo_entra`), synthetic `client_secret` prefixed **`simsec_...`**, hashed at rest using salted `Argon2id` or `PBKDF2-HMAC-SHA256` (never plaintext stored!). |
| **Scope Request & Validation** | Accepts optional space-delimited `scope` string; if omitted/`.default`, grants client's registered default scopes; requesting an unauthorized scope fails `400 invalid_scope`. |
| **Access Token Generation & Hashing** | Generates `simtok_` + `secrets.token_urlsafe(32)` (`256`-bit entropy). Inserts **`sha256(raw_token)`** (`hex`) into `oauth_access_tokens` with `tenant_id`, `client_id`, granted `scopes`, and `expires_at = utcnow() + 3600s`. Raw token returned once and never logged/stored. |
| **Token Expiry & Revocation** | `expires_in: 3600` (configurable env `SIM_TOKEN_TTL_SECONDS`, default `3600`; configurable short TTL in tests for `ENTRA-TST-18`). No refresh token issued (`client_credentials` parity). Revocable immediately via `/_admin/...` setting `revoked_at`. |
| **Authentication Failure Responses** | Token endpoint: `400`/`401` (`invalid_client`, `unsupported_grant_type`, `invalid_scope`). Runtime API with missing/malformed/expired/revoked Bearer token: `401 Unauthorized` (`status: "PERMISSION_DENIED"`, `message_code: "UNAUTHORIZED_TOKEN"`, `WWW-Authenticate: Bearer`). |
| **Token Logging & Redaction** | Structured log filter strips `Authorization` headers, `client_secret`, and `access_token` JSON fields unconditionally (`***REDACTED***`). Audit events log `actor_client_id` & `token_id` UUID only. |

---

## 3. Tenant Isolation & Authorization Matrix (`Part 5 §16`)

### 3.1 Non-Bypassable Tenant Resolution Rule
1. Authentication middleware hashes incoming Bearer token -> looks up active row (`revoked_at IS NULL AND expires_at > real_utcnow()`) in `oauth_access_tokens` joined with `simulator_clients` (`status == 'active'`) and `tenants` (`status == 'active'`).
2. Produces immutable `TenantContext(tenant_id, client_id, scopes, capability_profile)` injected into every domain service call.
3. **Every domain SQL query includes `WHERE tenant_id = :ctx_tenant_id`** alongside explicit target resource IDs (`account_id`, `entitlement_id`, `operation_id`). Cross-tenant lookups return `404 NOT_FOUND` (without leaking existence across tenants) or `403 PERMISSION_DENIED` if an optional body `tenant_id` conflicts with token context!

### 3.2 Canonical Scope Catalog & Enforcement (`Least Privilege`)

| Operation Group | Canonical Endpoint | Required Scope | Additional Policy / Capability Guard |
|---|---|---|---|
| **Account Read & Search** | `GET /v1/apps/entra/accounts`, `/{id}` | `entra.accounts.read` | Optional `?lifecycle_state=soft_deleted` checks capability `deleted_account_read`. |
| **Session Watermark Read** | `GET /v1/apps/entra/accounts/{id}/sessions` | `entra.accounts.read` | Always returns `observable: false`, `live_sessions_status: "unknown"`. |
| **Disable Account / Guest** | `POST /v1/apps/entra/accounts/{id}/disable` | `entra.accounts.disable` | Enforces `expected_worker_id` match if supplied; never executes destructive `S4` deletion. |
| **Revoke Sessions** | `POST /v1/apps/entra/accounts/{id}/revoke-sessions` | `entra.sessions.revoke` | Advances `sign_in_sessions_valid_from`; logs B2B/non-CAE constraints honestly. |
| **Role / PIM Discovery** | `GET /v1/apps/entra/accounts/{id}/entitlements` | `entra.entitlements.read` | PIM assignment rows gated by tenant capability `pim_directory_roles` (`DEC-03`). |
| **Role / PIM Removal** | `POST .../entitlements/{eid}/remove` | `entra.pim_roles.revoke` *(or `entra.roles.revoke` for standing)* | Refuses group-inherited roles (`POLICY_BLOCKED`); rejects PIM if `pim_directory_roles=false`. |
| **MFA Discovery & Verify** | `GET /v1/apps/entra/accounts/{id}/auth-methods` | `entra.auth_methods.read` *(+ optional `entra.auth_methods.unmasked` for phone visibility)* | Rejects arbitrary query options; never returns `is_default_azure_mfa` (`GAP-06`). |
| **MFA Update / Remove** | `PATCH .../auth-methods/{mid}` & `POST .../remove` | `entra.auth_methods.delete` | Enforces `mobile`/`alternateMobile` dependency & `DEC-02` default-phone refusal. |
| **Audit Events** | `GET /v1/apps/entra/audit-events` | `entra.audit.read` | Checks tenant capability `audit_read` (`DEC-03`). |
| **Sign-In Telemetry** | `GET /v1/apps/entra/accounts/{id}/sign-ins` | `entra.signins.read` | Checks tenant capability `sign_in_telemetry` (`DEC-03` -> `403 CAPABILITY_DISABLED`). |
| **Shared Async Poll** | `GET /v1/operations/{operation_id}` | Any valid tenant runtime scope (`entra.operations.read` or read scope matching creator tenant) | Filtered strictly by `tenant_id == ctx.tenant_id`. |

---

## 4. Administrative & QA Plane Separation (`Part 5 §17`, SupportFlo §14.1 `L796`)

| Control Plane | URL Prefix | Authentication Mechanism | Permitted Actions | Runtime Agent Access |
|---|---|---|---|---|
| **Runtime Offboarding Plane** | `/v1/oauth/token`, `/v1/apps/entra/...`, `/v1/operations/...` | Isolated OAuth Bearer Token (`simtok_...`, tenant-bound scopes) | Account read/disable, session watermark, PIM/role read/remove, MFA read/update/remove, audit/telemetry reads | **Allowed** (`Integration A` / SupportFlo) |
| **Admin Scenario Plane** | `/_admin/...` (`/seed`, `/reset`, `/clock`, `/faults`, `/clients`, `/capabilities`) | Dedicated Admin header (`X-Admin-Api-Key` compared constant-time against `ENTRA_ADMIN_API_KEY` env secret) | Synthetic fixture seed/reset, scenario clock control, deterministic fault injection, tenant capability toggles | **STRICTLY FORBIDDEN (`401`/`403`)** |
| **QA Verification Oracle** | `/_qa/...` (`/truth/{account_id}`, `/exceptions`, `/fault-hits`) | Dedicated QA Oracle header (`X-QA-Oracle-Key` compared constant-time against `ENTRA_QA_ORACLE_KEY`) | Inspect hidden ground-truth state (`is_default_azure_mfa`, exact seed state, fault hit log) | **STRICTLY FORBIDDEN (`401`/`403`)** |
| **Health Probes** | `/health`, `/ready` | Unauthenticated liveness & DB connectivity readiness (returns status booleans only; zero sensitive config) | Container health checks (`compose.yaml`) | Read-only health status only |
