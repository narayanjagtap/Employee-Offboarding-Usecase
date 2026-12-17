# SupportFlo_Offboarding - Design Plan

- Requirement: Run the SupportFlo Demo V1 employee offboarding (Rahul Mehta, EMP-10482) in AutomationEdge: Workflow 1
  (Steps 1-6) and Workflow 2 (Steps 7-12), 4 HITL checkpoints, 6 email templates, P_* parameters, Try/Catch with
  structured logging. Each stage can be run on its own (orchestrator `ae_staged` mode) or as one end-to-end
  workflow (`ae_e2e` mode). Actions go against the 5 simulators and the real ServiceNow; the Control Centre shows
  every step live. Business baseline: `SupportFlo_Enterprise_Offboarding_Prototype_Design.md`; architecture:
  `docs/SupportFlo_Demo_V1_Architecture.md`; reference behaviour: `SupportFlo_Orchestrator/app/stages.py`.
- Shape: COMPLEX. 9 stages, more than 150 steps in total, 4 human waits and re-check loops.
- Multi-file: REQUIRED. It must be published with an input form (the orchestrator passes P_* values); the stages
  must run separately and in sequence; and the shared pieces (email, result reporting, HITL wait) have several callers.
- Design shapes applied:
  - Dispatch-by-name: one main file runs `WF_<P_Current_Step>.psw` in STAGE mode.
  - Execution ledger: the orchestrator's stage-runs are the ledger. Each stage registers itself and reports its
    outcome; a completed stage is never re-run.
  - Long-job monitor: bounded HITL and gate polling with Delay and a time limit.
  - Audit trail + central error handler: every step posts the 8-field event to `/v1/events`, keyed by run id.
  - Cross-file error propagation + failure funnel: every stage sets one outcome variable; all failures go to one
    result-report child.
  - Idempotent reruns: idempotency keys on every simulator write, a duplicate-ticket check, and reuse of an
    existing approval.

## Orchestration

```
Offboarding_E2E_Orchestrator.psp   (MAIN, published once)
 ├─ P_Run_Mode = STAGE  -> WF_<P_Current_Step>.psw -> WF_Report_Stage_Result.psw     (orchestrator drives order)
 └─ P_Run_Mode = E2E    -> design-safe sequence, AE drives order:
      W1_S1 ─HITL1─> W2_S1 (containment at T0, C1) -> W2_S4 ─HITL4─>
      W1_S2 ─HITL2─> W1_S3 -> W2_S2 (re-check until KT approved) ->
      W2_S3 (re-check until devices returned) ─HITL3─> W2_S5 (re-check until PAID; only after HITL3 + HITL4, C4) -> W2_S6
```

In E2E mode, the main file does three things around every stage:

1. Before the stage, `WF_Begin_Stage` registers the stage run and loads the case context.
2. After the stage, `WF_Report_Stage_Result` reports the outcome.
3. On `HITL_n`, `WF_Wait_For_HITL` polls the Control Centre decision until it is APPROVED or REJECTED, or the
   timeout is reached.

Rules for the gates:

- **HALTED_\* / WAITING_NOTICE_PERIOD:** the main file waits `P_Recheck_Seconds` and runs the same stage again,
  bounded by `P_Max_Rechecks` x `P_Recheck_Seconds` (C2: the record is re-evaluated, not discarded).
- **REJECTED:** the main file stops with Diverted.

## Files

| File | Type | Main? | Responsibility |
|---|---|---|---|
| Offboarding_E2E_Orchestrator.psp | psp | yes | Input form; STAGE: SEV dispatch on P_Current_Step; E2E: 9 stages in C1/C4 order, HITL waits, bounded re-check loops |
| WF_Begin_Stage.psw | psw | no | Shared: register stage run (reuses the RUNNING run), load case context into Global SF_*, "stage started" event |
| WF_Report_Stage_Result.psw | psw | no | Shared: POST result (outcome + HITL payload); P_Force_Outcome=FAILED on the failure path |
| WF_Send_Template_Email.psw | psw | no | Shared: T1-T6 (text copied from app/templates.py), Switch/Case on P_Template_ID, send-once key, Mail over SMTP |
| WF_Wait_For_HITL.psw | psw | no | Shared (E2E): get/create task for P_Checkpoint, Loop + Delay poll until decision or P_HITL_Max_Polls |
| WF_Recheck_Wait.psw | psw | no | Shared (E2E): Delay P_Recheck_Seconds, count re-checks against P_Max_Rechecks |
| WF_W1_S1_Intake_Ticket.psw | psw | no | Steps 1-3: Workday exit, notice filter (T1 -> WAITING_NOTICE_PERIOD), duplicate check, Insert sc_request + RITM, Workday IN_PROGRESS -> HITL_1 |
| WF_W1_S2_KT_Initiation.psw | psw | no | Steps 4-5: fetch ticket, T2, work note -> HITL_2 |
| WF_W1_S3_KT_Approval_Request.psw | psw | no | Step 6: reuse or Insert sysapproval_approver, ticket state 2 / approval requested -> NEXT |
| WF_W2_S1_Security_Containment.psw | psw | no | Step 8 runner: executes S1a-S1i in order |
| WF_W2_S1a_Entra_Sign_In_Block.psw | psw | no | Resolve account, revoke sessions, block sign-in |
| WF_W2_S1b_Entra_Roles.psw | psw | no | Remove Active/Eligible roles; blocked ones recorded |
| WF_W2_S1c_Entra_MFA.psw | psw | no | Remove MFA methods (alternateMobile first, password skipped); kept-by-policy recorded |
| WF_W2_S1d_Purview_Preservation.psw | psw | no | Legal holds; preserve mailbox + OneDrive (RET-OFFBOARDING-7Y) |
| WF_W2_S1e_M365_Delegation.psw | psw | no | Remove mailbox delegation; transfer OneDrive/Teams/SharePoint to the manager (non-fatal) |
| WF_W2_S1f_M365_Licences.psw | psw | no | Preservation read-back; reclaim licences, LEGAL_HOLD -> RETAINED (C3) |
| WF_W2_S1g_Intune_Devices.psw | psw | no | Corporate remoteLock, BYOD retire (never wipe) |
| WF_W2_S1h_Finance_Clearance.psw | psw | no | HR event (workday-hr-source client) + open clearance |
| WF_W2_S1i_Containment_Summary.psw | psw | no | Security_Summary + work note -> NEXT (FAILED if any earlier sub-workflow failed) |
| WF_W2_S2_KT_Check.psw | psw | no | Step 7: approved -> NEXT, else T3 (once per state) -> HALTED_KT |
| WF_W2_S3_Device_Handover.psw | psw | no | Step 9: alm_hardware + Intune cross-check -> HITL_3, or T4 (once per pending set) -> HALTED_DEVICE |
| WF_W2_S4_Identity_Final.psw | psw | no | Step 10: AD NOT_CONFIGURED + Entra read-back -> HITL_4 |
| WF_W2_S5_Settlement.psw | psw | no | Step 11: PAID -> T5 -> NEXT; READY -> pay remaining -> HALTED_PAYMENT_VERIFICATION; FINAL_PAY_* -> HALTED_PAYMENT_VERIFICATION; else HALTED_FINANCE |
| WF_W2_S6_Close.psw | psw | no | Step 12: RITM state 3 + parent request closed, Workday COMPLETED, T6 -> NEXT |

Each stage file follows the same pattern:

1. Load the case context (`GET /v1/cases/{id}/context`).
2. Do its steps, each in a Try/Catch and each logged to `/v1/events`.
3. Write new values back (`PATCH /v1/cases/{id}/context`).
4. Set the outcome (and the HITL payload JSON) as variables for the main file, then end with Set Workflow Result.

## Requirement traceability

| # | Requirement | File / step | Notes |
|---|---|---|---|
| 1 | Fetch approved offboarding request from Workday | W1_S1: Workday REST | Bearer shared token |
| 2 | Notice period filter; T1 if incomplete | W1_S1 -> WAITING_NOTICE_PERIOD, WF_Send_Template_Email(T1) | C2: re-evaluated, T1 sent once |
| 3 | Create ServiceNow ticket | W1_S1: ServiceNow Input (dup check), Insert Record (sc_request, sc_req_item) | RITM, so approvals pass the instance ACLs |
| H1 | HITL 1 post-ticket review | Main: Report HITL_1 -> Wait_For_HITL(1) | |
| 4 | Fetch ticket details | W1_S2: ServiceNow Input | |
| 5 | KT initiation email T2 + work note | W1_S2: Send_Template_Email(T2), ServiceNow Update Record | |
| H2 | HITL 2 KT scheduled | Main: Wait_For_HITL(2) | |
| 6 | Manager KT approval request, ticket awaiting approval | W1_S3: Insert Record sysapproval_approver, Update Record | Reuses an existing approval |
| 7 | KT approval check; T3 + halt if not approved | W2_S2 | Re-checked by the main loop |
| 8 | Revoke access: Entra, M365, Purview, Intune | W2_S1 + S1a-S1d | Runs at T0 after HITL 1 (C1) |
| 9 | Device handover check; T4 if pending | W2_S3: ServiceNow Input alm_hardware | |
| H3 | HITL 3 device inspection | Main: Wait_For_HITL(3) | |
| 10 | On-prem AD deactivation | W2_S4: event NOT_CONFIGURED + Entra read-back | No AD system in scope (approved) |
| H4 | HITL 4 pre-settlement clearance | Main: Wait_For_HITL(4) | Gates settlement with HITL 3 (C4) |
| 11 | Final settlement, pay remaining, T5 | W2_S5 | |
| 12 | Close ticket, Workday Completed, T6 | W2_S6 | |
| L | Structured log (Timestamp, Workflow_Name, Employee_ID, Ticket_Number, Step_Name, HITL_Stage, Status, Error_Details) | Every step -> POST /v1/events | Shown live in the Control Centre |

Requirements left unmapped: none.

## Parameters (inputs)

| Name | Kind | Secret? | Default | Notes |
|---|---|---|---|---|
| P_Run_Mode | runtime | no | E2E | E2E or STAGE (the orchestrator sends it) |
| P_Case_ID, P_Run_ID, P_Current_Step | runtime | no | - | P_Run_ID only in STAGE mode; E2E registers a run per stage |
| P_Employee_ID, P_Exit_ID, P_Ticket_Number, P_Ticket_Sys_ID | runtime | no | - | sent by the orchestrator |
| P_Orchestrator_BaseURL | config | no | http://127.0.0.1:8000 | the AE agent runs on the demo laptop |
| P_Orchestrator_Token | config | yes | - | ORCH_API_TOKEN |
| P_Sim_Token | config | yes | - | SIM_SHARED_DEMO_TOKEN |
| P_Workday_URL / P_Entra_URL / P_M365_URL / P_Intune_URL / P_Payroll_URL | config | no | :8040 / :8030 / :8020 / :5001 / :8060 | |
| P_Payroll_HR_Client | Credential | yes | - | Username = workday-hr-source, Password = client secret |
| P_SN_Instance_URL | config | no | https://dev483544.service-now.com | |
| P_SN_Credential | Credential | yes | - | Username / Password |
| P_SN_Ticket_Table | config | no | sc_req_item | |
| P_SMTP_Credential | Credential | no | - | Parameter1 = 127.0.0.1, Parameter2 = 2525 (mail catcher) |
| P_Mail_From | config | no | offboarding@demo-enterprise.example | |
| P_Recheck_Seconds, P_Max_Rechecks | config | no | 30, 480 | E2E re-check loop (count is per run, across stages) |
| P_HITL_Poll_Seconds, P_HITL_Max_Polls | config | no | 15, 2880 | E2E HITL wait |

## Result convention

- **Complete:** the stage did its job (outcome NEXT or HITL_n); in E2E mode, the case is closed.
- **Diverted:** a graceful gate (WAITING_NOTICE_PERIOD or HALTED_*); in E2E mode, a HITL rejection or a wait timeout.
- **Failure:** a hard error. The outcome is FAILED, it is reported to the orchestrator, and the Control Centre shows
  ATTENTION with a Retry.

## Error handling

- Every external call sits in a Try/Catch. The Catch posts a FAILED event (step name, HTTP status or error code,
  no secrets) and sets the outcome to FAILED.
- Non-critical steps (work notes, Workday IN_PROGRESS, delegation transfer) are logged and the stage continues.
  This matches `stages.py`.
- All failures go to `WF_Report_Stage_Result`.

## Assumptions & TODOs

- **Email templates (user decision):** T1-T6 live inside the AE workflows (`WF_Send_Template_Email`). The text is
  copied from `SupportFlo_Orchestrator/app/templates.py`, so both executors send identical mail. A Mail step cannot add
  the X-SupportFlo-Case header, so the mail catcher gets an additive fallback: it links a message to its case by the
  ticket number or employee id in the subject.
- **Orchestrator changes (additive):**
  - `ae_staged` calls the same published workflow with `P_Run_Mode=STAGE` (setting `AE_WORKFLOW_NAME`).
  - `ae_params` adds `P_Run_Mode`.
- **AE REST:** the execute and status endpoints are confirmed against the tenant at import.
- **[TODO] AE agent:** it must be updated and running (it shows PENDING_UPDATE). It must run on the demo laptop so
  that the 127.0.0.1 endpoints are reachable.
- **Process Studio (verified, PS 8.5.0):** `D:\Applications\Process-Studio-NARAYAN_JAGTAP\process-studio`. The project is
  created at `ps-workspace/SupportFlo_Offboarding` so Process Studio opens it directly.
- **Packaging (user decision):** one project, published once as Offboarding_E2E_Orchestrator.

## Acceptance checks

- Every stage psw has Try/Catch on each REST/ServiceNow step, one event post per step, and a Set Workflow Result on
  every terminal branch.
- The main file's STAGE branch runs only `WF_${P_Current_Step}.psw`, then reports the result.
- The E2E branch order matches the diagram:
  - HITL waits are bounded.
  - The re-check loops have a Delay and a time limit.
  - Settlement runs only after HITL 3 and HITL 4 are approved.
- No secret appears in a log, an event, a result or the notepad.
- The E2E demo run on the tenant ends with RITM Closed Complete, Workday COMPLETED and T2-T6 in the Inbox.
- Final acceptance: every file opens and saves in Process Studio dev mode.

## As built (14 Dec 2026)

- Project `ps-workspace/SupportFlo_Offboarding` (MainFile Offboarding_E2E_Orchestrator.psp): 24 files, generated, validated
  (0 errors; only R8 "inherited parameter" warnings), project check clean, then sealed. Readable copies are not kept;
  the generator lives outside the repo.
- Every stage psw: one Try/Catch block; outcome and HITL payload set as Global variables (SF_Outcome, SF_Result_JSON),
  failures go to a rail that logs a FAILED event and sets SF_Outcome=FAILED. ServiceNow reads use the Table API
  (AdvancedRestClient, Basic auth from P_SN_Credential); inserts/updates use the ServiceNow steps.
- The main process reports every stage result through WF_Report_Stage_Result (outcome read from the Global variable), so a
  stage failure is always reported before the run ends.
- Orchestrator (additive): AE_WORKFLOW_NAME (default Offboarding_E2E_Orchestrator) is executed for every stage with
  P_Run_Mode=STAGE and for E2E with P_Run_Mode=E2E. The mail catcher links AE mail (no custom headers) to the case by
  ticket number / employee id and infers the template from the subject.
- Not yet verified against the live AE tenant: publishing, agent run, and the AE REST execute/status calls.

## Handoff

<!-- ae-design-handoff:v1 | shape: COMPLEX | main: Offboarding_E2E_Orchestrator.psp -->

Author with ae-workflow-gen: the main file first, then the shared children, then the stages. Validate each file with
the bundled validator, run `--project` at the end, then seal.
