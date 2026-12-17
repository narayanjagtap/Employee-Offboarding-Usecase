# Architecture

## 1. Position in SupportFlo
```
SupportFlo (coordinator) ──► AutomationEdge (workflow executor, ARC step) ──► Payroll & Finance Clearance Simulator (target app)
                                                                                 ▲
             simulated Workday HR feed (hr-events) ─────────────────────────────┤
             simulated payroll sources (partner IN / native settlement) ── signed callbacks
```
The simulator is the *target application*. It does not orchestrate SupportFlo steps: it holds clearance state, enforces business rules and exposes canonical operations.

## 2. Components (required separation of concerns)
| # | Concern | Module |
|---|---|---|
| 1 | API / integration layer | `app/api/runtime.py` (canonical `/v1`), `app/api/platform.py` (token, health, admin, QA, UI support), `app/api/deps.py` (auth, scopes, envelope, idempotent write wrapper), `app/api/schemas.py` (strict contracts) |
| 2 | Employee & termination reference | `app/services/references.py` |
| 3 | Payroll clearance workflow | `app/services/cases.py` (state machine, discovery, HR change handling) |
| 4 | Payroll input management | `app/services/inputs.py` |
| 5 | Approval engine | `app/services/approvals.py` |
| 6 | Financial obligation tracker | `app/services/obligations.py` |
| 7 | Settlement status engine | `app/services/final_pay.py` |
| 8 | External payroll-provider adapter | `app/services/provider.py` (simulated partner, fault injection) |
| 9 | Callback handler | `app/services/callbacks.py` |
| 10 | Verification service | `app/services/verification.py` |
| 11 | Audit service | `app/services/common.audit` → `audit_events` |
| 12 | Database | `app/models.py`, `app/core/database.py`, Alembic |
| 13 | Admin/testing UI | `app/web/` (static, 12 screens), served at `/ui/` |
| — | Cross-cutting | `core/config.py` (guards), `core/security.py` (argon2, HMAC, session signing), `core/logging.py` (JSON + redaction), `core/clock.py` (demo clock), `services/idempotency.py`, `services/views.py` (read models) |

## 3. Request flow (write)
1. Middleware sets correlation id; adds `X-Simulator`, `Cache-Control: no-store`.
2. `deps.principal` authenticates (bearer token hash lookup, or UI session cookie + CSRF).
3. `deps.write` checks scope, then `run_idempotent` in **one transaction** (`unit_of_work`, `BEGIN IMMEDIATE`): look up key → replay or execute domain function → store response.
4. Domain services change state only through `cases.set_status` (validates against `ALLOWED_TRANSITIONS`) and write audit rows in the same transaction.
5. Failure → rollback; rejection audit written in a separate transaction.

## 4. Key design decisions
| Decision | Reason |
|---|---|
| Canonical simulator API, no Workday wire emulation | No AE Workday connector; SupportFlo §14.3; avoid inventing Workday contracts |
| Country payroll **profiles** | US-only behaviour cannot leak globally (BR-7/8) |
| Provider adapter boundary | Partner API unknown (UNVERIFIED); boundary is explicit and fault-injectable |
| Callback = report, verification = truth | BR-16: COMPLETED only after independent read-back |
| Payroll truth changed only by admin `advance` (simulated settlement run / partner) | Tests can make the callback disagree with truth |
| SQLite WAL + `BEGIN IMMEDIATE`, single worker | Serialised writers give concurrency safety without extra infrastructure; `with_for_update` keeps PostgreSQL path |
| Idempotency records + natural dedup (one case per termination, one job per client ref, one event per event_id) | No duplicate side effects under retries or races |

## 5. Deployment view
Single container `payroll-sim` (Python 3.11-slim, non-root user, uvicorn 1 worker) with volume `payroll_sim_data:/data` for the SQLite file; port `127.0.0.1:8060`; healthcheck `/ready`. Migrations run at startup.
