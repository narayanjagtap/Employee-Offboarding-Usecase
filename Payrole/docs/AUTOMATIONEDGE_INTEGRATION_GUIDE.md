# AutomationEdge Integration Guide

## 1. Status
| Item | Status |
|---|---|
| Native Workday payroll connector in AE | **Not available** (none installed) |
| Integration mechanism | Process Studio **Advanced REST Client (ARC)** step → simulator canonical REST API — VERIFIED as a configuration |
| Delivered workflow | `automationedge/Payroll_Clearance_Sim_Integration/WF_Finance_Initiate_Clearance.psw` (+ `.project`), Process Studio 8.5.0, validator: 0 errors / 0 warnings, **sealed** (open in Process Studio) |
| Request shapes accepted by simulator | VERIFIED (replayed exactly: Basic-auth token, JSON body, derived Idempotency-Key, replay) |
| Live AE workflow execution | **BLOCKED** — no AE Server installed, agents stopped, Process Studio headless runner (`Pan`) disabled by vendor |

No claim of live AutomationEdge compatibility is made until the run in §5 is executed and its result captured.

## 2. Connection configuration
| Setting | Value |
|---|---|
| Base URL | `http://127.0.0.1:8060` (Docker binds localhost only; for an AE agent on another host, publish on a reachable interface behind TLS) |
| Protocol | HTTP locally; ARC keeps SSL verification **on** when an HTTPS endpoint is used |
| Auth | ARC `authType = OAUTH2`, grant `CLIENT_CRED`, Access token URL `${p_base_url}/v1/oauth/token`, client ID `ae-finance-runtime`, client secret from a `secret=Y` parameter (or AE Credential); client authentication "Send as Basic Auth header" (body also supported) |
| Scopes | runtime client receives `finance.clearance.read finance.clearance.write finance.approvals.read finance.reports.read` |
| Timeout | `requestTimeoutSeconds = 60` (ARC default) |
| Retry | ARC has no Retry-After support; on `RETRYABLE_ERROR` (500/503) or `UNKNOWN_OUTCOME` (504) use a bounded loop with fixed delay, **re-using the same Idempotency-Key** (and `POST .../final-pay/retry` for final pay) |

## 3. Delivered workflow `WF_Finance_Initiate_Clearance`
Steps (Process Studio display names): Start → **Advanced REST Client** `ARC_Initiate_Clearance` (POST `/v1/finance/clearances`, JSON body from parameters, header `Idempotency-Key: AE-${p_supportflo_case_id}-finance-initiate-v1`) → **JSON Input** `JI_Read_Initiate_Envelope` (`$.status`, `$.message_code`, `$.clearance.clearance_id`) → **Filter rows** `FR_Initiate_Accepted` (status IN `COMPLETED;ALREADY_IN_DESIRED_STATE`) → **Modified Java Script Value** `MJSV_Build_Status_Url` → **Advanced REST Client** `ARC_Read_Clearance_Status` (GET) → **JSON Input** `JI_Read_Clearance_State` → **Filter rows** `FR_Status_Read_Ok` → **Set Workflow Result** (Complete with `clearance_id`, `initiate_result`, `case_status`, `finance_state`). Rejections end in Failure carrying the simulator error envelope; transport errors follow error hops to Failure (`CONNECTION_FAILURE`).

Parameters:
| Name | Kind | Default |
|---|---|---|
| p_base_url | configuration | `http://127.0.0.1:8060` |
| p_client_id | configuration | `ae-finance-runtime` |
| p_client_secret | configuration, **secret** | empty — set in AE |
| p_worker_id, p_employment_id, p_authority_ref, p_supportflo_case_id | runtime | — |
| p_execution_id | runtime, optional | — |

## 4. Input/output mapping for all FIN-ACT operations
| Action | ARC method + URL | Body / params | Parse (JSONPath) | Success when |
|---|---|---|---|---|
| FIN-ACT-01 | POST `${p_base_url}/v1/finance/clearances` | worker_id, employment_id, authority_ref, supportflo_case_id, execution_id | `$.clearance.clearance_id`, `$.status`, `$.message_code` | status ∈ COMPLETED, ALREADY_IN_DESIRED_STATE |
| FIN-ACT-02 | GET `.../clearances/{id}` | — | `$.status`, `$.finance_state`, `$.next_actions` | HTTP 200 |
| FIN-ACT-03 | GET `.../clearances/{id}/payroll-inputs` | — | `$.items[*]`, `$.note` | 200 and no `note` |
| FIN-ACT-04 | POST `.../payroll-input-end-requests/submit` | `{}` | `$.approval.approval_id` | ACCEPTED / ALREADY |
| FIN-ACT-05/06 | GET/POST obligations, `.../resolve` | see API_CONTRACTS | `$.obligation.status` | COMPLETED |
| FIN-ACT-07 | GET `/v1/finance/approvals?clearance_id=..&status=PENDING` | — | `$.items[*].approval_id` | 200 |
| FIN-ACT-08 | POST `/v1/finance/approvals/{id}/decision` (approval-channel client only) | decision, reviewer_id, comment | `$.approval.status` | COMPLETED |
| FIN-ACT-09 | POST `.../final-pay` | `{}` | `$.operation_id`, `$.status` | ACCEPTED (202) / ALREADY |
| FIN-ACT-10 | GET `/v1/operations/{operation_id}` | — | `$.status`, `$.verified` | poll until COMPLETION_REPORTED / FAILED |
| FIN-ACT-12 | POST `.../verify` | — | `$.verification.outcome` | PASS |
| FIN-ACT-13 | GET `.../report` | — | `$.overall_clearance_status`, `$.final_report` | CLEARED and true |

**Callback handling:** AE workflows have no inbound listener. The completion callback (FIN-ACT-11) is sent by the payroll source to the simulator (or to SupportFlo), not to AE. AE confirms completion by polling FIN-ACT-10 and then calling FIN-ACT-12. A callback alone never completes a case.

**Error handling:** branch on the envelope `status`, not only the HTTP code: `PERMISSION_DENIED`/`POLICY_BLOCKED`/`CONFLICT`/`NOT_FOUND` → Failure, no retry; `RETRYABLE_ERROR` → bounded retry; `UNKNOWN_OUTCOME` → read state (`GET` operation / `final-pay/retry`), never blind resubmission.

## 5. How to execute live (to lift BLOCKED)
1. Start the simulator (`docker compose up -d --wait`).
2. Copy `automationedge/Payroll_Clearance_Sim_Integration` into a Process Studio workspace; open `WF_Finance_Initiate_Clearance.psw` in Process Studio 8.5.0 (dev mode).
3. Set `p_client_secret` (dev value is in `.env`), runtime params e.g. `EMP-1003`, `EMPLOYMENT-1003-IN`, `HRAPP-1003-IN`, `OFF-2026-01003`.
4. Run. Expected: Complete; outputs `clearance_id=FCL-…`, `case_status=AWAITING_PAYROLL_REVIEW`, `finance_state=PENDING_APPROVAL`. Re-run: same `clearance_id` (idempotent).
5. Capture the run log/screenshot into `docs/evidence/ae/` and the simulator audit (`GET /v1/finance/clearances/{id}/audit` shows actor `ae-finance-runtime`).
6. For AE Server execution: publish the workflow, set the secret parameter in AE, run on a started agent.
