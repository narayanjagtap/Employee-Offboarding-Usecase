# Workflow Documentation

## 1. Core end-to-end business workflow (prompt §10)
| Step | What happens | Operation | Rule(s) |
|---|---|---|---|
| 1 Approved exit received | HR feed records an APPROVED termination (version, authority ref, dates; Workday defaults for last day / pay-through) | `POST /v1/finance/hr-events` | BR-4, BR-20 |
| 2 Validate employee & termination | worker ↔ employment ownership, authority ref, termination APPROVED and current, payroll profile configured | FIN-ACT-01 | BR-1,2,3,5,7 |
| 3 Discover payroll records | inputs read from the native store or the partner adapter; failure ⇒ `discovery_status=FAILED`, coverage `INCOMPLETE`, case stays INITIATED with `RETRY_DISCOVERY` | FIN-ACT-01/03, `/discovery` | BR-17 |
| 4 End eligible ongoing inputs | native: proposed end (Workday eligibility + default date) → review approval → applied, later pay results REQUIRES_RECALCULATION; partner: EXTERNAL_PENDING, carried in provider job | FIN-ACT-03/04/08 | BR-6, BR-9 |
| 5 Initiate final pay / external processing | US: On Demand (period rule, result review); IN: provider job; unsupported mode ⇒ CAPABILITY_UNAVAILABLE | FIN-ACT-09 | BR-7, BR-8, BR-9, BR-10 |
| 6 Review financial obligations | obligations stay visible; finance approval blocked while mandatory items unresolved; new mandatory item reopens finance approval | FIN-ACT-05/06 | BR-18, BR-19 |
| 7 Approval workflow | payroll, finance, HR clearance (+ input-end, final-pay-result) by named reviewers with roles; self-approval forbidden; rejection ⇒ REJECTED, resubmission creates a new revision | FIN-ACT-07/08 | BR-12, BR-13 |
| 8 Track processing | `/v1/operations/{id}`; partner states ACCEPTED → PROCESSING → COMPLETED/FAILED; timeout ⇒ UNKNOWN_OUTCOME, reconciled on retry | FIN-ACT-10, retry | BR-15 |
| 9 Authorised completion callback | bearer + bound source + HMAC + timestamp; dedup by event_id; stale versions ignored; ⇒ COMPLETION_REPORTED only | FIN-ACT-11 | BR-14, BR-15 |
| 10 Independent verification | 10 read-back checks; PASS ⇒ COMPLETED; source unavailable ⇒ UNKNOWN | FIN-ACT-12 | BR-16, BR-19 |
| 11 Final clearance | report CLEARED + `final_report: true` only after PASS; otherwise pending items listed | FIN-ACT-13 | BR-11, BR-19 |

## 2. Case state machine
States: INITIATED, VALIDATING, AWAITING_PAYROLL_REVIEW, AWAITING_FINANCE_APPROVAL, AWAITING_HR_APPROVAL, APPROVED, PROCESSING, AWAITING_EXTERNAL_PAYROLL_RESULT, AWAITING_SETTLEMENT_COMPLETION, COMPLETED, REJECTED, ON_HOLD, FAILED, CANCELLED. Terminal: COMPLETED, CANCELLED. Every change goes through `cases.set_status`, which rejects edges outside this table with `409 INVALID_STATE_TRANSITION`.

| From | Allowed to |
|---|---|
| INITIATED | VALIDATING, AWAITING_PAYROLL_REVIEW, AWAITING_FINANCE_APPROVAL, AWAITING_HR_APPROVAL, APPROVED, REJECTED, ON_HOLD, CANCELLED |
| VALIDATING | INITIATED, AWAITING_PAYROLL_REVIEW, AWAITING_FINANCE_APPROVAL, AWAITING_HR_APPROVAL, APPROVED, REJECTED, ON_HOLD, CANCELLED |
| AWAITING_PAYROLL_REVIEW / AWAITING_FINANCE_APPROVAL / AWAITING_HR_APPROVAL | each other, APPROVED, INITIATED, REJECTED, ON_HOLD, CANCELLED |
| APPROVED | PROCESSING, AWAITING_EXTERNAL_PAYROLL_RESULT, FAILED (provider rejected / timed out at submit), back to an AWAITING_* state (new mandatory item), INITIATED, REJECTED, ON_HOLD, CANCELLED |
| PROCESSING (native On Demand under review) | AWAITING_SETTLEMENT_COMPLETION, REJECTED (result denied), FAILED, ON_HOLD, CANCELLED |
| AWAITING_EXTERNAL_PAYROLL_RESULT | AWAITING_SETTLEMENT_COMPLETION, FAILED, ON_HOLD, CANCELLED |
| AWAITING_SETTLEMENT_COMPLETION | **COMPLETED (verification PASS only)**, FAILED, ON_HOLD, CANCELLED |
| REJECTED | resubmission paths (AWAITING_*, APPROVED, PROCESSING), INITIATED, ON_HOLD, CANCELLED |
| FAILED | retry paths (APPROVED, PROCESSING, AWAITING_EXTERNAL_PAYROLL_RESULT), ON_HOLD, CANCELLED |
| ON_HOLD | back to any working state after revalidate/resume, FAILED, REJECTED, CANCELLED |
| COMPLETED, CANCELLED | none |

Only `AWAITING_SETTLEMENT_COMPLETION → COMPLETED` reaches COMPLETED (asserted by `test_transition_table_rules`). Status after each change is recomputed from the underlying records (`compute_status`): hold → ON_HOLD; processing state → PROCESSING / AWAITING_EXTERNAL / AWAITING_SETTLEMENT / REJECTED / FAILED; else discovery, rejections, then the first pending approval in payroll → finance → HR order.

### Finance-facing views
| Case status | `finance_state` (spec OPEN → PENDING_APPROVAL → CLEARED) | `hr_finance_track` |
|---|---|---|
| INITIATED, VALIDATING | OPEN | PENDING |
| AWAITING_* approvals | PENDING_APPROVAL | PENDING |
| APPROVED, PROCESSING, AWAITING_EXTERNAL…, AWAITING_SETTLEMENT… | PENDING_SETTLEMENT | PENDING |
| COMPLETED | CLEARED | CLEARED |
| REJECTED, FAILED, ON_HOLD | EXCEPTION | EXCEPTION |
| CANCELLED | CANCELLED | CANCELLED |

## 3. Sub-entity lifecycles
| Entity | States |
|---|---|
| Input end request | PROPOSED → SUBMITTED → APPLIED; INFO_REQUESTED, REJECTED, SUPERSEDED, REVERSAL_REQUIRED (applied then rescinded); partner: EXTERNAL_PENDING → EXTERNAL_CONFIRMED |
| Approval | PENDING → APPROVED / REJECTED / INFO_REQUESTED; SUPERSEDED on HR change; resubmit = new revision |
| Obligation | OPEN → UNDER_REVIEW → RESOLVED / WAIVED |
| Processing (native) | AWAITING_RESULT_REVIEW → AWAITING_SETTLEMENT → COMPLETION_REPORTED → VERIFIED; RESULT_DENIED |
| Processing (external) | SUBMITTED → ACCEPTED → PROCESSING → COMPLETION_REPORTED → VERIFIED |
| Processing (both) | FAILED, UNKNOWN_OUTCOME, SUPERSEDED, CANCELLED |
| Provider job (partner truth) | ACCEPTED → PROCESSING → COMPLETED / FAILED / CANCELLED |
| Pay result | IN_PROGRESS → COMPLETED (review approved); REQUIRES_RECALCULATION → RECALCULATED; settlement NOT_SETTLED → SETTLED |
| Callback event outcome | APPLIED, DUPLICATE_IGNORED, STALE_IGNORED, RECORDED_ONLY (rejected ones go to `rejected_callbacks`) |

## 4. HR change handling
- **TERMINATION_CHANGED (new version):** case → ON_HOLD `TERMINATION_CHANGED`, `revalidation_required`; open approvals and unapplied end requests SUPERSEDED; applied end requests kept if the date is unchanged; callbacks for the superseded operation are RECORDED_ONLY. `POST /revalidate {termination_version}` re-runs discovery with the new dates.
- **TERMINATION_RESCINDED:** no in-flight processing ⇒ case CANCELLED, open work superseded, applied input ends marked REVERSAL_REQUIRED with residual actions. In-flight processing ⇒ ON_HOLD `TERMINATION_RESCINDED_IN_FLIGHT`, provider cancel requested (or, for native On Demand under review, residual "cannot be cancelled until review completes"); cancel is refused (`IN_FLIGHT_OUTCOME_UNKNOWN`) until the outcome is known; a CANCELLED callback then closes the case.

## 5. The 15 demonstration scenarios
| ID | Scenario | Seed | Expected outcome (asserted in `test_scenarios.py`) |
|---|---|---|---|
| S01 | Normal exit (IN partner) | EMP-1001 | full flow → verify PASS → CLEARED |
| S02 | Payroll inputs need review (US native) | EMP-1002 | eligible inputs proposed with Workday default end date; approval applies ends; later result REQUIRES_RECALCULATION |
| S03 | Outstanding dues | EMP-1003 | finance approval blocked (OUTSTANDING_OBLIGATIONS) until resolved/waived |
| S04 | Final-pay approval pending | EMP-1004 | On Demand result IN_PROGRESS awaiting "Review On Demand Calculation" |
| S05 | Approval rejected | EMP-1005 | case REJECTED, report not CLEARED; resubmission revision |
| S06 | Partner pending, no callback | EMP-1006 | AWAITING_EXTERNAL_PAYROLL_RESULT; verify FAIL |
| S07 | Successful external completion | EMP-1007 | callback → COMPLETION_REPORTED → verify PASS |
| S08 | Duplicate callback | EMP-1007 | DUPLICATE_IGNORED, single side effect |
| S09 | Invalid callback | EMP-1006 | bad / expired signature, unauthorised source, reference mismatch, unknown operation and malformed body rejected and logged; case unchanged (stale versions: `test_out_of_order_callback_ignored`) |
| S10 | Termination changed | EMP-1010 | ON_HOLD, work superseded, revalidate |
| S11 | Termination rescinded (+S11b in flight) | EMP-1011 / EMP-1014 | CANCELLED / ON_HOLD + provider cancel |
| S12 | Unsupported country / capability | EMP-1012 (BR), EMP-1006, EMP-1009 | PAYROLL_PROFILE_NOT_CONFIGURED, CAPABILITY_UNAVAILABLE, ON_DEMAND_PERIOD_RULE |
| S13 | Multiple employments | EMP-1013 (IN + US) | only the requested employment is affected |
| S14 | External failure (+S14b) | EMP-1014 | timeout after accept → UNKNOWN_OUTCOME → retry reconciles existing job; reject/503 → retry |
| S15 | Complete clearance report | EMP-1001 | CLEARED only after PASS verification |

Load any scenario: `POST /_admin/scenarios/{S01..S15}/load` (resets business data, keeps the audit log).
