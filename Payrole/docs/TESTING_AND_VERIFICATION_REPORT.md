# Testing and Verification Report

Run date: 2026-12-14. All numbers below are from executed runs; evidence files are in `docs/evidence/`.

## 1. Summary
| Suite | Tool | Executed | Passed | Failed | Evidence |
|---|---|---|---|---|---|
| Scenario tests (S01–S15 + S11b, S14b) | pytest 9.1.1 | 16 | 16 | 0 | `pytest_run.txt` |
| Security tests | pytest | 10 | 10 | 0 | `pytest_run.txt` |
| Reliability (idempotency, state machine, failures, persistence, concurrency) | pytest | 19 | 19 | 0 | `pytest_run.txt` |
| Contract / API compatibility | pytest | 9 | 9 | 0 | `pytest_run.txt` |
| **Automated total** | | **54** | **54** | **0** | 1 warning (Starlette deprecation notice, not a failure) |
| Postman E2E against Docker container | Newman 6.2.3 | 49 requests / 89 assertions | 89 | 0 | `newman_run_1.txt` |
| Container restart persistence | Docker + curl | 1 | 1 | 0 | `docker_restart_persistence.txt` |
| UI browser check (12 screens + 8 case tabs + actions) | Playwright-core + Edge headless | 22 checks + 8 tab-content checks | all | 0 | `ui_browser_check.txt`, `ui/*.png` |
| Log secret scan | grep on container logs | 8 patterns | 0 matches | — | `log_secret_scan.txt` |
| Schema vs models | Alembic autogenerate compare | 26 tables | no diff | — | §6 |
| AE workflow static validation | ae-ps-validate | 1 file + project | 0 errors / 0 warnings | — | §7 |
| **Live AutomationEdge workflow run** | — | **not executed** | — | — | **BLOCKED** (§7) |

The overall result is **not** reported as 100 % complete because the required live AutomationEdge execution (Phase 8B) could not be run.

## 2. Coverage by Phase 8 category
| Category | Tests |
|---|---|
| A Functional | employee lookup (`test_reference_reads`), termination validation (S11, S13, `test_failure_inputs`), initiation (S01), discovery (S02, `test_failed_discovery_is_not_zero_results`), input ending (S02), approval creation/rejection (S04, S05), obligations (S03), final-pay initiation (S04, S12), external processing (S06, S07, S14), status retrieval (S06), callback reception/verification (S07–S09), final clearance (S15) |
| B State transitions | `test_transition_table_rules` (allowed edges, 9 forbidden edges incl. FAILED→COMPLETED, only AWAITING_SETTLEMENT→COMPLETED, every non-terminal → CANCELLED), `test_invalid_operation_transitions_rejected`, `test_final_pay_result_denied_stays_in_progress`, `test_manual_hold_and_resume`, `test_new_mandatory_obligation_reopens_finance_approval`, `test_on_demand_cannot_be_cancelled_before_review_completes` |
| C Security | 10 tests in `test_security.py` (see `AUTHENTICATION_AND_SECURITY.md` §6); employee/case mismatch: S09, S13 |
| D Idempotency | `test_initiation_idempotent_and_dedup`, `test_repeated_writes_have_single_effect` (input submit, approval, final pay), S08 (callbacks), S14 (retry reconciles, no duplicate provider job), Newman replay |
| E Persistence | `test_state_survives_restart` (new app instance on same DB: case, approvals, processing, inputs, audit, token) + Docker restart check |
| F Failures | invalid employee/employment/missing authority/unknown fields (`test_failure_inputs`), missing payroll profile (S12), ineligible/invalid end dates (`test_ineligible_input_and_end_date_validation`), invalid approval (security), rejected settlement (S14b, S05), provider timeout (S14), missing callback (S06), duplicate & invalid callbacks (S08, S09), conflicting termination (S10), provider status unavailable (`test_provider_status_unavailable_is_unknown_not_success`), database failure (`test_database_failure_reports_unknown_outcome`: rollback + RETRYABLE_ERROR) |
| G Concurrency | 8 parallel initiations → 1 case; 6 conflicting decisions → 1 winner; 6 duplicate callbacks → 1 applied |
| H API compatibility | `test_contract.py` (OpenAPI inventory of 37 operations, envelope fields, correlation id, error shape, pagination, reports, HR events, admin catalogue), Newman E2E (request, response, error, state change, verification per FIN-ACT) |

## 3. Business-rule traceability (prompt §12)
| BR | Rule | Enforced in | Test evidence | Status |
|---|---|---|---|---|
| 1 | Case belongs to valid tenant | tenant-scoped queries, tenant FK | `test_tenant_isolation` | VERIFIED |
| 2 | Valid employee + employment | `cases.resolve_context` | `test_failure_inputs` | VERIFIED |
| 3 | Worker ID alone does not scope concurrent employments | employment_id required, ownership check | S13 | VERIFIED |
| 4 | Duplicate termination events → no duplicate cases | unique (tenant, termination) + dedup; HR event dedup | `test_initiation_idempotent_and_dedup`, concurrency test, `test_hr_event_new_termination_and_duplicate` | VERIFIED |
| 5 | No processing with invalid/unauthorised termination | authority + status + version checks | S11, S13, `test_failure_inputs` | VERIFIED |
| 6 | Input ending follows eligibility + approval | `is_eligible`, PAYROLL_INPUT_END approval | S02 | VERIFIED |
| 7 | Final pay follows country profile | `final_pay.initiate` modes | S12 | VERIFIED |
| 8 | US behaviour not global | IN has no NATIVE_ON_DEMAND | S12 (CAPABILITY_UNAVAILABLE) | VERIFIED |
| 9 | External vs native distinguished | `source`, `payroll_model`, completion source | S01, S02, S07, contract reads | VERIFIED |
| 10 | No monetary payment executed | no payment code; config guard | config guard + code review | VERIFIED |
| 11 | Synthetic values identified | `amount_basis`, `is_synthetic`, `is_native_workday_calculation=false`, `data_notice` | contract tests, report | VERIFIED |
| 12 | Approvals authorised & auditable | `approvals.resolve_reviewer`, decision history, audit | `test_unauthorised_approval`, `test_self_approval_forbidden` | VERIFIED |
| 13 | Rejected ≠ approved | REJECTED blocks final pay; report EXCEPTION | S05 | VERIFIED |
| 14 | Callbacks authenticated | token + source + HMAC + timestamp | S09, `test_unauthorised_callback_paths` | VERIFIED |
| 15 | Duplicate callbacks no duplicate effects | unique event key | S08, concurrent duplicate test | VERIFIED |
| 16 | Completion independently verified | verification read-back | S06, S07, `test_spoofed_completion_without_provider_truth_fails_verification` | VERIFIED |
| 17 | Failed queries ≠ zero results | discovery FAILED/INCOMPLETE; verify UNKNOWN | `test_failed_discovery_is_not_zero_results`, `test_provider_status_unavailable_is_unknown_not_success` | VERIFIED |
| 18 | Pending obligations visible | obligations API, report `unresolved_items`, outstanding report | S03, `test_reports_available` | VERIFIED |
| 19 | No close with unresolved mandatory items | approval preconditions + verification | S03, S05, `test_new_mandatory_obligation_reopens_finance_approval` | VERIFIED |
| 20 | Termination changes invalidate future work safely | ON_HOLD, supersede, revalidate, rescind handling | S10, S11, S11b, on-demand cancel test | VERIFIED |
| 21 | Important state persists | SQLite + Alembic | `test_state_survives_restart`, Docker restart | VERIFIED |
| 22 | No secrets/PII in logs | redaction, hashes, synthetic data | `test_no_secrets_in_responses_or_audit`, log scan | VERIFIED |
| 23 | Defined error response per operation | envelope + codes | contract tests, `API_CONTRACTS.md` §1.2 | VERIFIED |
| 24 | Every operation has an automated test | — | OpenAPI inventory test + scenario/Newman coverage of each FIN-ACT | VERIFIED |
| 25 | Every compatibility claim has evidence | `COMPATIBILITY_MATRIX.md`, evidence register | — | VERIFIED (claims limited to evidence; live AE = BLOCKED) |

## 4. Defects found and fixed during testing
| # | Defect | Fix |
|---|---|---|
| 1 | Re-discovery superseded an already APPLIED end request with an unchanged date | keep it and update its termination version |
| 2 | Provider reject/timeout at submit raised `INVALID_STATE_TRANSITION APPROVED → FAILED` (S14) | added edge (APPROVED, FAILED) |
| 3 | 405 / unknown-route errors bypassed the envelope (Starlette `HTTPException`) | handler registered for Starlette's exception class |
| 4 | Test expectation errors (resume target state; UI tab check timing) | tests corrected, behaviour unchanged |

## 5. Reproduce
```bash
cd Payrole/backend && .venv/Scripts/python -m pytest -o addopts="" -v
cd Payrole && docker compose up -d --build --wait && curl -X POST -H "X-Admin-Key: <ADMIN_API_KEY>" http://127.0.0.1:8060/_admin/reset
npx newman@6 run postman/Payroll_Clearance_E2E.postman_collection.json -e postman/Payroll_Simulator_Local.postman_environment.json
```

## 6. Schema verification
`alembic upgrade head` on an empty database, then `compare_metadata` against the ORM: 26 tables, diff `[]`.

## 7. AutomationEdge verification
| Check | Result |
|---|---|
| Workflow `WF_Finance_Initiate_Clearance.psw` validation (`ae-ps-validate`, file + `--project`) | 0 errors, 0 warnings |
| Sealed for delivery (`ae-ps-seal`) | OK |
| Simulator accepts the workflow's exact requests (Basic-auth token, body with empty optional execution_id, derived Idempotency-Key, replay) | VERIFIED by direct replay |
| Workflow executed by AutomationEdge | **NOT EXECUTED — BLOCKED** (no AE Server; agents stopped; Process Studio `Pan` prints "This functionality is no longer available!") |
