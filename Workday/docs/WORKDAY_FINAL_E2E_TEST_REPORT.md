# Workday Simulator v1 — Final E2E Test Report

Date: 2026-12-14. Environment: Windows 11, Docker 29.8, local only, synthetic data only. Every result below was actually executed; nothing is extrapolated.

## Summary

| Suite | Command | Result |
|---|---|---|
| Backend (pytest, `workday_sim_test` DB) | `cd backend && . scripts/devenv.sh test && PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests -q` | **78 passed**, 0 failed (184 s) |
| Frontend unit (Vitest) | `cd frontend && npx vitest run` | **8 passed** |
| Frontend typecheck and build | `npx tsc -b && npx vite build` | clean / built |
| Browser E2E (Playwright, Chromium) | `bash scripts/e2e.sh` | **14 passed, 4 skipped (by design)**, 0 failed |
| Docker Compose stack | `docker compose up -d --build` | 5 services up; backend and frontend healthy |
| Persistence | restart db, backend, worker; recount rows | 91 audit rows and 4 terminations before and after |
| Live AutomationEdge / Workday | — | **Not run** (no authorized environment; not claimed) |

## Backend breakdown (78)

| File | Tests | Covers |
|---|---:|---|
| `test_e2e_rahul.py` | 2 | Rahul EMP-10482: SOAP Terminate_Employee → manager and HR approvals → EXIT_APPROVED event → canonical exit → clock advance → EFFECTIVE, account expired; duplicate-name disambiguation (EMP-10483) |
| `test_soap.py` | 16 | 15 v47.1 operations; XSD-validated requests and responses; faults (HTTP 500, Validation/Processing); empty output for Update_Workday_Account; WS-Security; SOAP 1.2 rejection; validate-only |
| `test_rest_native.py` | 11 | staffing/v7, common/v1, businessProcess/v1, WQL; responses validated against archived Workday OAS |
| `test_security.py` | 11 | token/domain/constrained-org/BP-policy authorization order; constrained ISU sees only SUP-FIN; CSRF; secrets never stored in plaintext or returned on replay; QA API off unless enabled |
| `test_integrations.py` | 8 | outbox event feed ordering, signed webhooks, retries, imports (accepted ≠ completed), reconciliation |
| `test_ae_compat.py` | 4 | AutomationEdge-style generic HTTP: token, poll events, fetch exit by employment_id, reassign with Idempotency-Key |
| `test_bulk_500.py` | 1 | 500-row import: submit 0.89 s, background processing 62.8 s, all items reach a BP |
| `test_smoke.py` | 7 | health, OAuth, WSDL subset, canonical endpoints |
| `test_unit.py` | 18 | next-day 00:00:01 local rule, DST gap/fold, date-only never converted to midnight UTC, WID/reference-ID formats, audit hash chain |

## Playwright (6 tests × 3 viewports)

| Test | 1440 | 768 | 390 |
|---|---|---|---|
| Login responsive, bad credentials rejected | pass | pass | pass |
| Viewer: read-only nav, worker list and detail, no horizontal overflow | pass | pass | pass |
| Rahul through the UI: HR partner initiates → manager.anita approves → HR approves and completes → APPROVED and EXIT_APPROVED | pass | skip* | skip* |
| Security admin: OAuth client secret shown exactly once | pass | skip* | skip* |
| Auditor: hash chain verified | pass | pass | pass |
| Scenario admin: clock advance; dashboard responsive | pass | pass | pass |

\* State-changing flows run once (desktop) so that runs stay repeatable; layout is covered at every viewport. Global setup resets the tenant to `planned-manager-v1` before each run.

## Defects found and fixed during testing

- `yearsOfService` returned as a string; actor references missing `id`; `remainingSteps.step` and `dueDate` had the wrong types. Found by OAS validation.
- Generated secrets would have been saved in idempotency records. Now redacted.
- Bulk fixture employment IDs collided with Rahul's.
- Duplicate webhook name gave HTTP 500. Now 409 `SIM-CONFLICT-CONSTRAINT` / `SIM-WEBHOOK-NAME-TAKEN`.
- Playwright first run: 4 failures, all in test selectors (the header user name is hidden at 390 px; a label-wrapped `<select>` had no exact accessible name). Fixed, then 14/14 passed.

## Not verified

- Live AutomationEdge Server and real Workday tenants: not executed, by policy and for lack of an authorized environment.
- Backup restore drill (`pg_restore` into a fresh database): the backup endpoint and CLI exist, but a full restore was not exercised.
- Browsers other than Chromium.
