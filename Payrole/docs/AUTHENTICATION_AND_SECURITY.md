# Authentication and Security

## 1. Planes and credentials
| Plane | Paths | Credential | Notes |
|---|---|---|---|
| Runtime API | `/v1/...` | OAuth2 client-credentials bearer token | token endpoint accepts form, JSON, or HTTP Basic client auth |
| Callbacks | `/v1/finance/callbacks/settlement` | bearer token of a client **bound to a completion source** + HMAC-SHA256 signature + timestamp | per-source signing keys |
| Admin/test | `/_admin/*` | `X-Admin-Key` (≥ 32 chars) | scenarios, faults, clock, advance truth, signing helper |
| QA oracle | `/_qa/*` | `X-QA-Key` (distinct from admin key) | read-only truth for tests |
| UI | `/ui/`, `/_ui/*`, `/v1` via cookie | HMAC-signed HttpOnly `paysim_ui` session cookie (SameSite=Lax; `Secure` when `COOKIE_SECURE=true`) + double-submit CSRF (`paysim_csrf` cookie == `X-CSRF-Token` header) on writes | reviewers sign in with name + demo password; identity bound to the reviewer |

Startup guards (`core/config.py`): refuses `APP_ENV=production`, `ALLOW_REAL_PAYMENTS=true`, `ALLOW_REAL_WORKDAY_ENDPOINTS=true`, and admin/QA/UI secrets that are short or not distinct.

## 2. Seeded clients and scopes
| Client | Tenant | Scopes | Source binding |
|---|---|---|---|
| `ae-finance-runtime` (AutomationEdge) | demo-enterprise | finance.clearance.read, finance.clearance.write, finance.approvals.read, finance.reports.read | — |
| `finance-approval-channel` (Teams/portal) | demo-enterprise | finance.clearance.read, finance.approvals.read, finance.approvals.decide, finance.obligations.write | — |
| `workday-hr-source` (simulated HR feed) | demo-enterprise | finance.hr_events.write, finance.clearance.read | — |
| `payroll-partner-in` (simulated India partner) | demo-enterprise | finance.callbacks.write | `SIM-PAYPARTNER-IN` |
| `workday-native-payroll` (simulated settlement run) | demo-enterprise | finance.callbacks.write | `WORKDAY-NATIVE-PAYROLL` |
| `other-tenant-runtime` | other-enterprise | runtime scopes | — (isolation tests) |

The AutomationEdge runtime client **cannot approve** (no `finance.approvals.decide`) — approvals must come from an authenticated approval channel naming a reviewer.

## 3. Authorisation rules
- Scope check per operation (`403 INSUFFICIENT_SCOPE`).
- Tenant isolation: every query is filtered by the token's tenant; foreign IDs return 404; body `tenant_id` must match (`403 TENANT_MISMATCH`).
- Approvals: reviewer must exist in the tenant (`REVIEWER_NOT_AUTHORISED`), hold the approval's `required_role` (`REVIEWER_ROLE_REQUIRED`), must not be the exiting worker (`SELF_APPROVAL_FORBIDDEN`); UI sessions can act only as themselves (`REVIEWER_IDENTITY_MISMATCH`). Every decision stores actor, role and client.
- Callbacks: source client must match the operation's completion source (`SOURCE_NOT_AUTHORISED_FOR_OPERATION`); references must match (`CALLBACK_REFERENCE_MISMATCH`); signature `sha256=hex(HMAC(key, timestamp + "." + raw_body))` verified in constant time over the **raw bytes**; timestamp within ±300 s (`SIGNATURE_EXPIRED`); rejected attempts are recorded in `rejected_callbacks`.
- A callback never completes a case: only verification with an independent read-back does (BR-16).

## 4. Secret handling
| Secret | Storage | Exposure controls |
|---|---|---|
| Client secrets, UI passwords | argon2 hashes | never returned or logged |
| Access tokens | SHA-256 hash only | opaque `paysim_` prefix, 1 h TTL; never logged |
| Callback HMAC keys, admin/QA keys, UI session secret | environment (`.env`, not committed) | `.gitignore`/`.dockerignore` exclude `.env` |
| Logs | JSON, redaction regex for bearer tokens, `client_secret`, `password`, `access_token`, `secret`; uvicorn access log suppressed | scan: 0 matches for tokens/secrets in container logs (`docs/evidence/log_secret_scan.txt`) |
| Responses/audit | no secrets; test `test_no_secrets_in_responses_or_audit` checks every seeded secret and a live token | |
| Workflow | AE client secret is a `secret=Y` parameter with empty default; ARC native OAuth2 block | |

The development defaults in `config.py` / `.env.example` are **non-production placeholders** for a local simulator; replace them for any shared deployment.

## 5. Data protection and safety
- Only synthetic workers (`is_synthetic=true`) and amounts labelled `SYNTHETIC*` / `EXTERNALLY_SUPPLIED`; `is_native_workday_calculation=false`.
- No payment, bank, tax or Workday connection code exists; guards refuse to enable them.
- Strict input validation (unknown fields rejected, length limits); error details never echo secrets.
- Container runs as a non-root user; port published on 127.0.0.1 only; `Cache-Control: no-store` on all responses.

## 6. Security tests (all passing)
Missing/invalid token, bad client secret, unsupported grant/scope, insufficient scope (runtime approving, partner reading), unauthorised approval (wrong role, unknown reviewer, other-tenant reviewer, missing reviewer), self-approval, tenant isolation (read, list, cross-tenant body), admin/QA plane isolation, unauthorised callbacks (no token, wrong client, no signature, bad/expired signature, wrong source, mismatched references), no secrets in responses/audit/logs, UI CSRF and reviewer identity binding. See `TESTING_AND_VERIFICATION_REPORT.md`.

## 7. Residual risks
- Dev placeholder secrets are known; acceptable only for local, localhost-bound use.
- HTTP (no TLS) locally; terminate TLS in front of the container for remote AE agents.
- SQLite single writer limits throughput (by design for a simulator).
