# SupportFlo Offboarding: updated Demo V1 architecture

| | |
|---|---|
| Version | 1.2 (decisions taken; simulators and orchestrator built) |
| Date | 14 December 2026 |
| Business baseline | `SupportFlo_Enterprise_Offboarding_Prototype_Design.md` (v1.0, 9 Dec 2026), unchanged |
| New input | "Two-Part Employee Offboarding Automation" prompt (Workflow 1 = Steps 1-6, Workflow 2 = Steps 7-12, 4 HITL checkpoints, 6 email templates) |
| Decision | The two-workflow approach is **adopted inside** the approved V1 architecture. It does not replace it or run alongside it as a second orchestrator |

## 1. Fixed scope (unchanged)

| # | System | Implementation | Port | Changes allowed |
|---|---|---|---|---|
| 1 | Workday (HR source) | `Workday/` simulator | 8040 / UI 3040 | Additive only |
| 2 | Microsoft Entra ID | `MicrosoftEntraID/` simulator | 8030 | Additive only |
| 3 | Microsoft 365 + Purview | `M365PurviewSimulator/` (rebuilt; old compiled folder untouched) | 8020 | Owned by this project |
| 4 | Intune | `Intune_Simulator/` | 5001 | Additive only |
| 5 | Payroll / Finance clearance | `Payrole/` simulator | 8060 | Additive only (Rahul seed already added) |
| 6 | ServiceNow | **Actual ServiceNow instance** (no simulator) | HTTPS | Configuration on the instance only |
| - | AutomationEdge | `t3.automationedge.com`, tenant `NARAYAN_JAGTAP`, agent on this laptop | - | Workflows imported |
| - | SupportFlo Orchestrator + Control Centre | **One** service and **one** UI (the "central UI" of the prompt) | 8000 / 3000 | New |

Not built: a ServiceNow simulator, a second orchestrator or a second UI.

Runtime (15 Dec 2026): all six simulators and the orchestrator run in Docker, one compose project per folder, joined by the external network `supportflo-demo`. `start_demo.ps1 -Local` is the `.venv` fallback for M365, Intune, AD and the orchestrator.

## 2. Comparison: two-workflow prompt vs approved architecture

| Topic | Two-workflow prompt | Approved V1 architecture | Resolution in V1.1 |
|---|---|---|---|
| Who sequences the steps | AE workflows contain all logic | Orchestrator owns the plan; AE executes typed actions | **Split.** AE stage workflows hold the step logic and conditional branches *within* a stage. The orchestrator owns case state, HITL, stage triggering, retries and verification *between* stages. |
| HITL (4 checkpoints) | Pause and resume, no re-run of completed steps | Durable work items plus an approval inbox | Each workflow **ends** at a checkpoint after saving its context. Approving in the Control Centre triggers the next AE stage through AE REST with `Current_Step` (the stage-split decision). |
| Central UI | Manage and watch real-time execution | Control Centre | Same thing. The Control Centre gains a live **Execution** view, a **HITL queue** and an **Inbox** (mail catcher). |
| Workday data (notice period, personal email, new employee, payment status, pending amount, `Offboarding_Status`) | Read from Workday | Workday is authoritative for HR only; finance data belongs to Payroll | Notice period = Workday exit status (effective / T0 passed). New employee = Workday successor (EMP-20002). Payment status and pending amount come **from Payroll**, not Workday. Personal email and `Offboarding_Status` require a small **additive** Workday read/update endpoint (see §6). |
| ServiceNow | Ticket, work notes, manager approval, asset/CMDB | ServiceNow is the ITSM case of record | Use the **real** instance: offboarding record, `work_notes`, `sysapproval_approver` for the manager KT approval, `alm_hardware` for device handover. |
| Active Directory (Step 10) | AD simulator | Added 2026-12-15 (`AD_Simulator`, port 5000) | Step 10 discovers the worker's on-prem accounts by employeeID or the PAM owner attribute (never by name), then disables, removes non-primary groups and moves each to the Disabled Users OU (idempotent, identity-checked), and verifies by read-back: a false success fails the stage (ATTENTION). With `P_AD_BASEURL` empty it falls back to coverage `NOT_CONFIGURED` (design §8.4), never fake success. |
| Intune | Not mentioned | P0 profile (offline laptop, async command) | **Kept.** Step 8 issues the corporate-device lock/retire (BYOD wipe denied). Step 9 cross-checks the ServiceNow asset record against the Intune device state. |
| Payroll (Step 11) | Browser automation: "Pay Remaining Amount", capture transaction ID | Clearance tracking only. The design non-goal is real payment execution | Browser automation on the Payroll simulator portal **submits the simulated final-pay request**. Its operation reference becomes `Payment_Transaction_ID`. Verification is an independent read-back (`/verify`). No money moves. |
| Email (6 templates) | SMTP with placeholders | Notifications through authorised channels | AE sends SMTP to the Control Centre's **built-in mail catcher**. Templates are rendered with placeholders, and every email is visible in the Inbox tab. |
| Simulator auth | One `P_Sim_API_Auth_Token` | Per-simulator OAuth | Each simulator **additionally** accepts one static demo bearer token from `.env`. OAuth keeps working. ServiceNow uses its own credentials (`P_ServiceNow_Username` / `P_ServiceNow_Password`). |

## 3. Conflicts with the business baseline (decision needed)

The prompt's literal order contradicts four safety rules of the design doc. V1.1 proposes the resolution in the last column.

| # | Prompt says | Design doc rule | Proposed V1.1 behaviour |
|---|---|---|---|
| C1 | Revoke access (Step 8) only **after** the manager approves KT (Step 7) | §9.3: "Security track has no dependency on … manager handover"; §6.1: "an unfinished handover cannot delay an approved exit" | Step 8 security containment runs at **T0 regardless of KT**. A KT rejection halts only continuity and closure (Template 3 is still sent). The demo shows the KT halt and the containment side by side. |
| C2 | Notice period incomplete means filter out and **terminate** | §6.2: wait for the effective time (T0) and re-evaluate | Send Template 1 and mark `WAITING_NOTICE_PERIOD`. The record is **re-evaluated** on the next intake run, not discarded. |
| C3 | Deactivate/delete **all** M365 licences | §10.2: an active legal hold denies licence removal | Reclaim is attempted. The simulator returns `POLICY_BLOCKED / LEGAL_HOLD_ACTIVE`, and the licence is shown as **retained**, not failed. |
| C4 | AD deactivation (Step 10) waits for device handover (Step 9) | §9.3: security does not depend on physical asset return | Identity containment is already done in Step 8. Step 10 (AD) does not gate on assets. Device handover gates **settlement and closure** only. |

If you prefer the **literal prompt order** for the demo, the same build supports it with one orchestrator setting (`gating_mode: prompt_literal`). The deviation is then shown in the Control Centre and the final report.

## 4. Architecture

```mermaid
flowchart LR
  subgraph CC[SupportFlo Control Centre :3000]
    Q[Case queue] --- EX[Live execution timeline]
    EX --- H[HITL queue x4]
    H --- IN[Inbox / mail catcher]
    IN --- RP[Evidence and final report]
  end
  subgraph OR[SupportFlo Orchestrator :8000]
    CS[(Case, stage, HITL, event, evidence store)]
    ST[Stage runner + scheduler + retry]
    PG[Policy gate]
    SM[SMTP catcher :2525]
  end
  subgraph AE[AutomationEdge t3 + local agent]
    W1[Workflow 1 stages]
    W2[Workflow 2 stages]
  end
  CC <-->|REST + SSE| OR
  ST -->|AE REST: run stage with Case_ID, Current_Step| AE
  AE -->|step events, stage result| OR
  AE -->|SMTP| SM
  AE --> WD[Workday sim :8040]
  AE --> EN[Entra sim :8030]
  AE --> MP[M365+Purview sim :8020]
  AE --> IT[Intune sim :5001]
  AE -->|REST + browser UI| PY[Payroll sim :8060]
  AE --> SN[(Real ServiceNow)]
```

Responsibilities:

- **AE stage workflows**: call the systems, evaluate the step's own conditions (filter / approved / handed over / paid), send the emails, write ServiceNow work notes, and post a structured event for every step. Each stage ends with a result: `NEXT`, `HITL_n`, `HALTED_<reason>` or `FAILED`.
- **Orchestrator**: persists the case context. Starts each stage through the AE REST API, records its result, and opens HITL tasks. Resumes on approval, schedules re-checks for halted cases (KT pending, device pending), and runs the policy gate (conflicts C1-C4) and independent verification reads. Never re-runs a completed stage.
- **Control Centre**: the single central UI, backed by the orchestrator. It never changes a simulator directly.

## 5. Stage map (prompt steps → AE stages → checkpoints)

| Stage (AE workflow) | Prompt steps | Systems | Ends with |
|---|---|---|---|
| `W1_S1_Intake_Ticket` | 1 fetch pending exits; 2 notice filter (branch B → Template 1, `WAITING_NOTICE_PERIOD`); 3 duplicate check + create ticket | Workday, ServiceNow, SMTP | **HITL #1** ticket review |
| `W1_S2_KT_Initiation` | 4 read `Ticket_Number`/`sys_id`; 5 Template 2 + work note | ServiceNow, SMTP | **HITL #2** KT scheduled |
| `W1_S3_KT_Approval_Request` | 6 manager approval + state `Awaiting KT Approval` | ServiceNow | End of Workflow 1 |
| `W2_S1_Security_Containment` | 8 Entra revoke sessions / block / MFA / groups / roles / apps; M365 delegate to manager, licences (C3); Purview hold + retention; **Intune** corporate-device lock; work notes | Entra, M365, Purview, Intune, ServiceNow | `NEXT` (runs at T0, C1) |
| `W2_S2_KT_Check` | 7 approval state: not approved → Template 3 + `Halted - KT Not Approved` (re-checked on schedule) | ServiceNow, SMTP | `NEXT` or `HALTED_KT` |
| `W2_S3_Device_Handover` | 9 `alm_hardware` + Intune state: pending → Template 4 + `Pending Device Handover` | ServiceNow, Intune, SMTP | **HITL #3** physical inspection, or `HALTED_DEVICE` |
| `W2_S4_Identity_Final` | 10 AD disable / groups / OU move with read-back (or `NOT_CONFIGURED` if AD is not configured), Entra state re-verified | AD, Entra, ServiceNow | **HITL #4** HR/payroll clearance |
| `W2_S5_Settlement` | 11 paid → log; pending → browser automation on the Payroll portal, capture reference, Template 5 | Payroll (REST + UI), ServiceNow, SMTP | `NEXT` |
| `W2_S6_Close` | 12 close ticket (`Closed Complete`), Workday `Offboarding_Status=Completed`, Template 6 | ServiceNow, Workday, SMTP | Case closed (only if the closure rules of design §13.2 pass) |

Every step posts `{Timestamp, Workflow_Name, Employee_ID, Ticket_Number, Step_Name, HITL_Stage, Status, Error_Details}` to `POST /v1/events` on the orchestrator. The same record is written to the AE log inside the step's Try/Catch.

## 6. Additive, non-destructive changes to existing simulators

| Simulator | Change | Why |
|---|---|---|
| All five | Accept one static demo bearer token (`SIM_SHARED_DEMO_TOKEN` in `.env`) next to the existing OAuth | `P_Sim_API_Auth_Token` |
| Workday | `GET /v1/workday/offboarding-requests?status=pending`: a read view joining exit, worker, manager, successor and a synthetic personal email. `PUT /v1/workday/exits/{exit_id}/offboarding-status` | Step 1 attributes, Step 12 update |
| Payroll | Portal screen "Final pay": search employee, show pending amount, **Submit final pay** button, show the operation reference. Uses the existing final-pay service; no new money logic | Step 11 browser automation |
| M365 + Purview | None (built for this) | - |
| Entra, Intune | None beyond the token | - |

Existing data, endpoints and tests are preserved. Each change gets its own tests.

**Implemented (14 Dec 2026), all suites passing:**

| Simulator | What was added | Tests |
|---|---|---|
| Workday | `WD_SIM_SHARED_DEMO_TOKEN` (alias of client `supportflo-ae`, same scopes). `GET /v1/workday/offboarding-requests?status=pending\|all` (employee, manager, new employee, personal and HR email, last working day, `notice_period_completed` = exit EFFECTIVE). `PUT /v1/workday/exits/{exit_id}/offboarding-status` (PENDING / IN_PROGRESS / COMPLETED; COMPLETED refused before the exit is effective). Migration `0002` adds table `supportflo_offboarding_status` (included in scenario reset). Handover data in `app/supportflo/handover.json` | 81/81 |
| Entra | `SIM_SHARED_DEMO_TOKEN` (alias of `sf-contoso-client`) | 30/30 |
| M365 + Purview | `SIM_SHARED_DEMO_TOKEN` | 11/11 |
| Intune | `SIM_SHARED_DEMO_TOKEN`, checked only when a request sends `Authorization`. The built-in portal sends no token, so a request **without** a header is still accepted. This is a known demo limitation | 2/2 |
| Payroll | `SIM_SHARED_DEMO_TOKEN` (alias of `ae-finance-runtime`). `GET /v1/finance/workers/{id}/final-pay-summary` (`final_payment_status` PAID only after verification, `pending_amount` = synthetic reference sum of payable items, `payment_transaction_id`). Portal screen **Final pay** (`#finalpay/{id}`) with element ids `fpEmployeeId`, `fpSearch`, `fpPendingAmount`, `fpPaymentStatus`, `fpPayButton`, `fpTxnId`, `fpMessage`. Reviewer `REV-PAYOPS-01` (role `PAYROLL_OPERATOR`, scope `finance.final_pay.submit` only) | 59/59 |

The shared token is in each simulator's git-ignored `.env` and in `SupportFlo_Orchestrator/.env`.

## 7. ServiceNow (real instance) mapping

| Need | Table / API (Table API `/api/now/table/...`) |
|---|---|
| Offboarding ticket | **`sc_req_item`** under an `sc_request` (decided: the instance's ACLs only allow manager approvals on request items, not incidents); `correlation_id` = Case_ID, `correlation_display` = SF-DEMO |
| Duplicate check | Query open records by correlation id |
| Work notes | `PATCH` `work_notes` |
| Manager KT approval | `sysapproval_approver` (`sysapproval` = ticket `sys_id`, `approver` = manager user; `document_id` is write-protected, so it is not used) |
| Device handover | `alm_hardware` (`assigned_to`, `install_status`, `substatus`) |
| Close | `state` = 3 (Closed Complete), parent request closed complete |

The instance needs demo users (Rahul, Priya, manager Anita) and Rahul's hardware assets: laptop, monitor, charger, mobile and badge. Seeding them is a scripted, reversible step. All records carry a `SF-DEMO` tag.

## 8. Configuration parameters

The prompt's list, plus what the approved scope needs:

`P_Workday_BaseURL, P_EntraID_BaseURL, P_M365_BaseURL, P_Purview_BaseURL, P_Intune_BaseURL, P_Payroll_BaseURL, P_Sim_API_Auth_Token, P_ServiceNow_BaseURL, P_ServiceNow_Username, P_ServiceNow_Password, P_Payroll_Portal_URL, P_Payroll_Username, P_Payroll_Password, P_SMTP_Host, P_SMTP_Port, P_Sender_Email, P_Sender_Password, P_Default_HR_Email, P_HITL_Reviewer_Email, P_Orchestrator_BaseURL, P_Orchestrator_Token, P_Case_ID, P_Current_Step`

`P_AD_BaseURL` (default `http://127.0.0.1:5000`) points at the AD simulator; set it empty and Step 10 reports `NOT_CONFIGURED`. Secrets are `secret=Y` AE parameters with empty defaults and are never logged.

## 9. Build order

1. Shared demo token in the five simulators; Workday and Payroll additive endpoints and screen (with tests).
2. Orchestrator: case and stage store, AE REST client, event ingest, HITL, SMTP catcher, SSE, policy gate C1-C4.
3. Control Centre: queue, live execution, HITL queue, Inbox, case detail, evidence, scenario controls (reset all simulators, fault profile, advance clock).
4. ServiceNow instance setup script plus AE workflows, built with the `ae-automation-designer` and then `ae-workflow-gen` skills: branching, loops and browser steps are needed, which `ae-wf-tool-builder` cannot build. Validate every file, import to AE.
5. End-to-end demo: a healthy run plus faulted runs (Entra/M365 retry, Intune offline, KT rejected, device pending), and a runbook.

## 10. Open items

All three items are decided (14 Dec 2026): design-safe gating (C1-C4); ServiceNow PDI with `sc_req_item`; the additive simulator changes are approved and implemented.

Status: orchestrator built and verified end to end (Steps 1-12, 5 simulators plus the real ServiceNow) with the Python test executor. Control Centre built (served by the orchestrator on :8000; dev server :3000) with live SSE updates, HITL queue, inbox and demo controls. Next: the AE stage workflows and the single end-to-end AE workflow.
