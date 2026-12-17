# SupportFlo Employee Offboarding: complete AutomationEdge execution walkthrough and technical audit

**Date:** 16 Dec 2026.

**Scope:** an analysis and documentation task. No workflow, code, configuration or data was changed to produce this document. Nothing was published, enabled, run or reset.

**Sources of truth inspected:**
- **Process Studio workspace:** `D:\Applications\Process-Studio-NARAYAN_JAGTAP\process-studio\ps-workspace\SupportFlo_Offboarding` (42 sealed files).
- **Workflow generator source:** `SupportFlo_AE_Workflows/generator/` (`defs_main.py`, `defs_shared.py`, `defs_stages.py`, `defs_v2_shared.py`, `defs_v2_stages.py`, `flow.py`, `lib.py`). The deployed files are generated from this source, so it is the readable form of the sealed files.
- **Orchestrator:** `SupportFlo_Orchestrator/app` (`engine.py`, `main.py`, `stages.py`, `store.py`, `scenario.py`, `demo_data.py`, `ae_client.py`, `config.py`), `compose.yaml`.
- **Control Centre:** `SupportFlo_Orchestrator/control_centre/src`.
- **Seed data:**
  - `Workday/backend/app/supportflo/handover.json`
  - `Workday/backend/app/fixtures/planned-manager-v1.json`
  - `DEMO_PEOPLE` and `DEMO_ASSETS` in `scenario.py`
- **Design documents:**
  - `docs/MainDocument/SupportFlo_Enterprise_Offboarding_Prototype_Design.md` (main design)
  - `SupportFlo_AE_Workflows/SupportFlo_Offboarding_AE_Execution_Design.md` (AE execution design)
  - `SupportFlo_AE_Workflows/SupportFlo_Offboarding_Workflow_Guide.md` (workflow guide)

**Status tags used throughout:**

| Tag | Meaning |
|---|---|
| **IMPLEMENTED** | Present in the generated workflow or the source code; checked statically only |
| **DESIGNED** | Described in a design document, with no matching implementation |
| **NOT IMPLEMENTED** | Neither built nor planned in the implementation |
| **BLOCKED** | Cannot proceed until an external dependency is resolved |
| **NEEDS VERIFICATION** | Present, but its runtime behaviour has not been proven |

> **Important:** none of the 42 workflows has ever executed on the AutomationEdge agent (§11). Every IMPLEMENTED item below means "present in the workflow definition and passed static checks". It does not mean "proven in a live run".

---

## 1. Overall architecture

### 1.1 Responsibilities as implemented

| Component | What it does in the AE-driven demo | Evidence | Status |
|---|---|---|---|
| **AutomationEdge** (published main workflow + 41 child workflows) | All platform reads and writes: Workday, ServiceNow, AD, Entra, M365/Purview, Intune, Payroll, CyberArk, SMTP. It also handles HITL approval creation and polling in ServiceNow, async polling, retries and read-back verification | generator `defs_*.py`; every platform call is an `AdvancedRestClient` (REST) step or a `ServiceNow_InsertRecord`/`UpdateRecord` step inside a `.psw` | IMPLEMENTED |
| **SupportFlo Orchestrator** (FastAPI, port 8000) | Receives events, stage results, context and HITL decisions from AE, and persists them. **In STAGE mode it also selects and triggers the next AE stage run** through the AE REST API. It never calls a platform for offboarding work | `engine.py` `run_stage` / `_advance` / `recheck` / `poll_hitl_in_ae`; `ExecutionRefused` guards; `ORCH_EXECUTION_ENGINE: ae` in `compose.yaml` | IMPLEMENTED |
| **Control Centre** (React UI) | Read-only display: cases, timeline, stages, HITL status with an "Open in ServiceNow" link, emails, system health | `control_centre/src/pages/*`; every mutating `/api/*` route has the `monitor_only` guard (403 when `ae_only`) | IMPLEMENTED |
| **ServiceNow PDI** (dev483544) | Ticket (REQ/RITM), KT approval, HITL catalog tasks and approvals, hardware assets | AE `ServiceNow_*` steps and Table API REST calls | IMPLEMENTED (catalog flow: BLOCKED, see §3.B) |
| **Simulators** (Workday 8040, AD 5000, Entra 8030, M365/Purview 8020, Intune 5001, Payroll 8060, CyberArk 8070) | Target platforms | — | — |

**Answer to "is the orchestrator coordinating or only receiving status?"**
- **STAGE mode:** it coordinates. It decides which stage runs next and calls `POST /aeengine/rest/execute`. It does **not** execute business operations; every platform action happens inside the AE run it triggers. It also triggers short AE runs that read pending ServiceNow approvals (`HITL_CHECK`), and AE runs that re-check halted stages.
- **E2E mode:** it only receives status. The AE main workflow sequences everything itself.

This is a real difference from the wording "Control Centre is monitoring only":
- The **UI** is monitoring only.
- The **orchestrator service** is the STAGE-mode sequencer.

### 1.2 Diagram

```mermaid
flowchart LR
  subgraph AE[AutomationEdge t3 - agent on the demo laptop]
    MAIN[Offboarding_E2E_Orchestrator.psp<br/>P_Run_Mode STAGE / E2E]
    CH[41 child .psw workflows]
    MAIN --> CH
  end
  subgraph PLAT[Platforms]
    WD[Workday 8040]
    SN[(ServiceNow PDI)]
    AD[AD 5000]
    EN[Entra 8030]
    M3[M365 + Purview 8020]
    IN[Intune 5001]
    PY[Payroll 8060]
    CA[CyberArk 8070]
    SMTP[SMTP catcher 2525]
  end
  CH -- REST / ServiceNow steps --> PLAT
  CH -- events, results, context, HITL refs --> ORCH[SupportFlo Orchestrator 8000<br/>/v1/* Bearer token]
  ORCH -- STAGE mode only: AE REST execute<br/>next stage / HITL_CHECK / re-check --> MAIN
  ORCH -- SSE /api/stream --> CC[Control Centre UI<br/>read-only]
  APPROVER((Approvers)) -- My Approvals --> SN
```

### 1.3 File count: 42 compared with 24

| Fact | Value | Status |
|---|---|---|
| Files in the Process Studio workspace | **42** (41 `.psw` + 1 `.psp`), all sealed (none start with `<?xml`), timestamp 16-Dec 11:42 | IMPLEMENTED (verified) |
| Previous deployment (14 Dec, v1) | 24 files, backed up to `SupportFlo_AE_Workflows/backup_v1_deployed_2026-12-16/` | — |
| Why it grew | The v2 rebuild (16 Dec) moved all execution into AE. Step 8 split into 17 children (C01–C17, replacing S1a–S1i). New: CyberArk stages W2_S1b/S1c with P01/P02, AD child I01, Intune refresh D01, plus shared `WF_Register_Case`, `WF_HITL_Request`, `WF_HITL_Wait`, `WF_Wait_Async_Operation`, `WF_Stage_Retry`. `WF_Wait_For_HITL` and S1a–S1i were retired | — |
| Where "24" still appears | `SupportFlo_Offboarding_Workflow_Guide.md/.pdf` (still describes v1: `WF_Wait_For_HITL`, S1a–S1i) and `SupportFlo_Offboarding-design.md` | Outdated documents |
| `SupportFlo_Project_Current_State.md` | **Not found** anywhere in the repository | NEEDS VERIFICATION (the file referred to may not have been saved) |

---

## 2. Complete end-to-end process flow (business view)

**Demo subject (seed data):**

| Item | Value |
|---|---|
| Employee | Rahul Mehta, **EMP-10482** |
| Manager | Anita Desai (EMP-20001) |
| Successor | **Priya Nair (EMP-20002)**, from `handover.json` `successor_worker_id` |
| Exit type | Resignation (`TERM_VOLUNTARY_RESIGNATION` in the Workday fixture) |
| Personal email | rahul.mehta@personal.example |
| ServiceNow assets | `SFD-10482-*`: laptop, charger, monitor, mobile, badge |

`C16` sends `termination_type:"Resignation"` to Payroll as a **hard-coded** value; it is not read from Workday. That is NEEDS VERIFICATION for other exit types.

**Step map:**

| Step | Activity | Stage workflow | HITL |
|---|---|---|---|
| 1–3 | Approved exit → notice filter → ServiceNow REQ/RITM → Workday IN_PROGRESS | `WF_W1_S1_Intake_Ticket` | #1 Post-ticket review |
| 8 | Security containment at T0 (Entra, M365, Purview, Intune, CyberArk, Payroll clearance) | `WF_W2_S1_Security_Containment` (C01–C17) | — |
| 8b | CyberArk personal-rotation check, shared-credential consumer map | `WF_W2_S1b_PAM_Credentials` | #5 Shared credential rotation |
| 8c | Approved CPM rotation and verification | `WF_W2_S1c_PAM_Rotate` | — |
| 10 | AD deactivation and Entra read-back | `WF_W2_S4_Identity_Final` (+ `I01`) | #4 Pre-settlement clearance |
| 4–5 | Ticket details, T2 KT initiation | `WF_W1_S2_KT_Initiation` | #2 KT acknowledged |
| 6 | Manager KT approval request (on the RITM) | `WF_W1_S3_KT_Approval_Request` | — |
| 7 | KT approval check, T3 | `WF_W2_S2_KT_Check` | — |
| 9 | Device handover (ServiceNow assets + Intune re-read), T4 | `WF_W2_S3_Device_Handover` | #3 Device inspection |
| 11 | Final settlement, T5 | `WF_W2_S5_Settlement` | — |
| 12 | PAM gate, Intune final read, close RITM/REQ, Workday COMPLETED, T6 | `WF_W2_S6_Close` | — |

The rows are in E2E order. STAGE mode runs several tracks in parallel (§4).

---

## 3. Step-by-step explanation of every operation

Shared conventions apply to every workflow below. All are IMPLEMENTED, as defined in `flow.py`.

**Workflow skeleton**
- Every `.psw` is `StartWorkflow → Try_Main → … → Catch_Main`.
- The Catch rail builds a FAILED event, POSTs it to `/v1/events`, sets `SF_Outcome=FAILED`, `SF_Error` and `SF_Stage_Failed=Y`, and ends `Failure`.
- `WF_HITL_Wait`, `WF_Wait_Async_Operation`, `WF_Recheck_Wait` and `WF_Stage_Retry` use no Try around their loop or delay. A failure there ends the workflow with an error.

**Platform calls**
- Each call is an `AdvancedRestClient` step:
  - Simulators: Bearer `${P_Sim_Token}`.
  - Orchestrator: Bearer `${P_Orchestrator_Token}`.
  - ServiceNow: Basic `P_SN_Credential`.
  - Payroll token call: Basic `P_Payroll_HR_Client`.
- A script step after each call checks the HTTP status with `ok()`/`fail()`.

**Events and context**
- After almost every call, a step POSTs an event JSON to `{P_Orchestrator_BaseURL}/v1/events`. The fields are case_id, run_id, Workflow_Name, stage, Step_Name, System, Status, detail, Error_Details, HITL_Stage, Employee_ID and Ticket_Number.
- State that later stages need is written with `PATCH /v1/cases/{case}/context` and, inside one run, with `SetPSVariables` globals (`SF_*`).

**Idempotency**
- Writes carry an `Idempotency-Key` header of the form `<CaseID>-<purpose>`.
- Entra writes carry the body envelope `env(task)`, whose `idempotency_key` is `<CaseID>-<task>`.

### Phase A: Workday exit intake

| # | Operation | Workflow / step | Status |
|---|---|---|---|
| A1 | **How AE gets the exit:** by **polling**, not by event. The first step of every run is `WF_Register_Case`. If no `P_Case_ID` is given, it GETs `{P_Workday_URL}/v1/workday/offboarding-requests?status=pending[&employee_id=P_Employee_ID]` and takes the first row whose `offboarding_status` is not `COMPLETED` | `WF_Register_Case` → `ARC_Workday_Pending_Exits` | IMPLEMENTED |
| A2 | **Case registration:** `POST /v1/cases` with employee_id, exit_id, name, executor (`ae_e2e` for E2E, otherwise `ae_staged`) and a context (Exit_ID, Employee_ID, Employment_ID, department, last day, Exit_Status, Approval_Ref). Idempotent per exit: an open case for the same exit is returned | `ARC_Register_Case`; `engine.register_case` | IMPLEMENTED |
| A3 | **Employee identification:** by Worker ID (`employee_id`). W1_S1 re-reads `offboarding-requests?status=all&employee_id=EMP` and selects the row whose `exit_id` equals `P_Exit_ID`/`SF_Exit_ID` | `WF_W1_S1_Intake_Ticket` `MJSV_Check_Workday_Request` | IMPLEMENTED |
| A4 | **Validation:** the exit must be present in the Workday list, otherwise the step throws "not approved or not found". The full exit record goes into the case context: Approval_Ref, Source_Version, Exit_Status, Employment_ID, manager, HR, successor, personal email | same | IMPLEMENTED. There is no explicit check of employment status, authority or effective date beyond "present in the approved list": NOT IMPLEMENTED (design §6.1 "valid employment and authority") |
| A5 | **Notice period:** `notice_period_completed == "true"` → continue. Otherwise send T1 (`WF_Send_Template_Email`, once per case through `T1_Sent`) and end with `WAITING_NOTICE_PERIOD` | `FR_Notice_Completed`, `WE_Send_T1` | IMPLEMENTED. Re-evaluation: E2E yes (re-check loop); **STAGE no**, see §12 G4 |
| A6 | **Duplicate or outdated events:** case registration is idempotent per exit; the ticket duplicate check is by `correlation_id = Case ID`; `Source_Version` is stored | `engine.register_case`, `ARC_SN_Duplicate_Check` | IMPLEMENTED (duplicates). Version comparison is NOT IMPLEMENTED |
| A7 | **Exit rescinded or updated:** Workday emits `EXIT_RESCINDED`/`EXIT_UPDATED` (canonical API), but the AE workflows do not consume Workday events and have no rescind branch. A rescinded exit that leaves the pending list makes W1_S1 fail ("not approved or not found"); later stages are not cancelled | — | **NOT IMPLEMENTED** (design §6.1 "Cancel or reschedule stale work") |
| A8 | **Data passed on:** the case context (orchestrator DB) is the hand-over between workflows and runs. `WF_Begin_Stage` loads 49 context keys (`CTX_KEYS`) into `SF_*` globals at the start of every stage | `WF_Begin_Stage` | IMPLEMENTED |

### Phase B: ServiceNow request

**Existing behaviour (IMPLEMENTED in `WF_W1_S1_Intake_Ticket`):**
1. **Duplicate check:** `GET /api/now/table/{P_SN_Ticket_Table=sc_req_item}?sysparm_query=correlation_id=<CaseID>^active=true`. If found, the existing RITM is reused.
2. **Requested-for:** `GET sys_user?email=<Employee_Email>`.
3. **REQ:** `ServiceNow_InsertRecord` on **`sc_request`** with short_description "Employee offboarding - Rahul Mehta (EMP-10482)", description (12 key fields), `correlation_id=<CaseID>`, `correlation_display=SF-DEMO` and `requested_for`.
4. **Catalog item lookup:** `GET sc_cat_item?name=Employee Offboarding (SupportFlo Demo)`. The item is created by `demo_data.ps1 sn-setup` if allowed; otherwise `cat_item` stays empty.
5. **RITM:** `ServiceNow_InsertRecord` on **`sc_req_item`** with `request=<REQ sys_id>`, `cat_item`, state 1, the same correlation id and a work note. It fails if no sys_id is returned.
6. **Stored:** `Ticket_Number` and `Ticket_Sys_ID`, via a context PATCH (the orchestrator also stores them on the case row).
7. **Workday update:** `PUT {P_Workday_URL}/v1/workday/exits/{exit}/offboarding-status` with `{employment_id, status:IN_PROGRESS, ticket_number}`, Idempotency-Key `<CaseID>-wd-in-progress`. Then a **read-back** `GET offboarding-requests?status=all&employee_id=` checks `offboarding_status == IN_PROGRESS`. The event is PARTIAL if it does not match.
8. **SCTASK:** catalog tasks are created **only for HITL checkpoints** (`WF_HITL_Request`, §6). No fulfilment SCTASKs are created.
9. **Approvals linked to the process:**
   - The KT approval (manager): `sysapproval_approver` with `sysapproval=<RITM>`, `source_table=sc_req_item`.
   - HITL approvals: `sysapproval=<SCTASK>`, `source_table=sc_task`.

**How this differs from a real catalog request:**
- AE writes `sc_request` and `sc_req_item` directly through the Table API and the ServiceNow connector steps.
- It does **not** order through the Service Catalog API, and no catalog flow or workflow runs on the RITM.
- The ServiceNow team's **Catalog Request Flow is pending**. This document does not assume what it will do. Status: **BLOCKED**.

The risks when that flow arrives (NEEDS VERIFICATION once it exists):
- If the flow creates its own approvals on the RITM, `WF_W1_S3` looks up `sysapproval_approver?sysapproval=<RITM>` with limit 1 and could pick up a flow approval as the "existing KT approval".
- `WF_W2_S2` treats **any** approved approval on the RITM as "KT approved".
- If the flow creates the REQ/RITM itself, step 3 to step 5 above would need to switch to the catalog order API.
- If the flow changes RITM states, W1_S3 (sets state 2) and W2_S6 (sets state 3 and reads back state 3) could conflict.

### Phase C: Human approval checkpoints

See §6 for the per-checkpoint detail.

**Approvers:** the configured users are `P_HITL_Approver_1..5` = `sfdemo.hr.partner`, `sfdemo.hr.partner`, `sfdemo.it.asset`, `sfdemo.hr.partner`, `sfdemo.pam.owner`.
- The HR user is **`sfdemo.hr.partner`, not `sfdemo.hr`**.
- All three users are defined in `scenario.DEMO_PEOPLE` and created by `scripts/demo_data.ps1 sn-setup`.
- Whether they **exist on the PDI today** has not been checked (no ServiceNow call was made for this audit): NEEDS VERIFICATION. `WF_HITL_Request` fails with "ServiceNow user … not found" if one is missing.

### Phase D: Security containment (Step 8)

`WF_W2_S1_Security_Containment` runs 17 children **in sequence**, through Workflow Executor steps that pass rows through unchanged.

> **NEEDS VERIFICATION (runtime):**
> - When a child ends `Failure`, its failure rail sets `SF_Stage_Failed=Y`. `C17` then throws "A containment step failed earlier" and the stage ends FAILED, so the stage is retried.
> - Whether the Executor step itself raises an error into W2_S1's Catch, which would skip the remaining children, depends on the Process Studio runtime and has not been observed.

#### Microsoft Entra ID

| Order | Workflow | Operations (API) | Verification | Status |
|---|---|---|---|---|
| 1 | `WF_W2_C01_Entra_Sign_In_Block` | GET `/v1/apps/entra/accounts?worker_id=EMP-10482` → `account_id`, UPN. POST `/{id}/revoke-sessions` (env + expected_owner + expected_worker_id). POST `/{id}/disable` (+ `exit_authority_ref`). Sets `SF_Entra_Account_ID`/`UPN` | Response status only; independent read-back happens in **W2_S4** (`sign_in_allowed=false`) | IMPLEMENTED |
| 2 | `WF_W2_C02_Entra_Roles` | GET `/entitlements` (Active/Eligible, which covers PIM eligibility). POST `/entitlements/{id}/remove` each, with `expected_assignment_kind`. Refusals are recorded as "Not removed" | No re-list | IMPLEMENTED; read-back NOT IMPLEMENTED (planned "re-list" was not added) |
| 3 | `WF_W2_C03_Entra_MFA` | GET `/auth-methods` (not password), sorted so the secondary phone goes first. POST `/auth-methods/{id}/remove` each. Methods kept by policy are recorded | No re-list | IMPLEMENTED; read-back NOT IMPLEMENTED |
| 4 | `WF_W2_C04_Entra_Groups` | GET `/groups`. POST `/groups/{id}/remove` (env + expected_owner + expected_worker_id + justification). Dynamic groups (409 POLICY_BLOCKED) are recorded as not removable | Re-list GET `/groups`: anything left must be recorded as not removable, otherwise PARTIAL | IMPLEMENTED |
| 5 | `WF_W2_C05_Entra_App_Assignments` | GET `/app-assignments`. POST `/app-assignments/{id}/remove`. Local accounts inside the apps are recorded as out of scope | Re-list | IMPLEMENTED |
| 6 | `WF_W2_C06_Entra_Guest_Sponsors` | GET `/sponsored-guests`. Per guest: POST `/{guest}/sponsors` `{successor_worker_id = New_Employee_ID (else Manager_ID), replace_sponsor_worker_id: EMP-10482}` (no justification, which the schema rejects) | GET `/{guest}/sponsors`: successor present **and** leaver absent | IMPLEMENTED |

#### Microsoft 365 and Purview

| Order | Workflow | Operations | Verification | Status |
|---|---|---|---|---|
| 7 | `WF_W2_C07_Purview_Preservation` | GET `/v1/purview/workers/EMP/holds` (stores `Purview_Holds`). GET `/v1/m365/workers/EMP/footprint`. Selects MAILBOX/ONEDRIVE **owned by EMP-10482** (co-owned resources are listed, not touched). POST `/v1/m365/resources/{id}/preserve` `{expected_worker_id, policy_ref RET-OFFBOARDING-7Y}`, Idempotency-Key `<case>-pres-<id>` | **Async wait:** `WF_Wait_Async_Operation` on `/v1/operations/{op}`, field `state`, pending `^(ACCEPTED|RUNNING|PENDING)$`, every `P_Async_Poll_Seconds` (3 s) up to `P_Async_Max_Polls` (40) | IMPLEMENTED. A still-pending operation is logged PENDING and does **not** halt the stage |
| 8 | `WF_W2_C08_M365_Delegation` | From the footprint (MAILBOX, ONEDRIVE, TEAM, SHAREPOINT_SITE, M365_GROUP) **owned by EMP**: the mailbox gets POST `/mailboxes/{id}/remove-delegation`; the others get POST `/resources/{id}/transfer` `{successor_worker_id = **Manager_ID** (Anita), approval_ref}` | Response only | IMPLEMENTED. Note: ownership goes to the **manager**, not the successor Priya (§12 G10). Read-back NOT IMPLEMENTED |
| 9 | `WF_W2_C09_M365_Meetings` | POST `/workers/EMP/calendar/cancel-organized-meetings` `{expected_worker_id}`, Idempotency-Key `<case>-cal-cancel` | GET `/calendar/organized-meetings`: count where `state != CANCELLED` | IMPLEMENTED |
| 10 | `WF_W2_C10_M365_Licences` | GET `/v1/purview/workers/EMP/preservation` (read-back of preservation, `all_verified`). GET `/licenses` where `state == ASSIGNED`. POST `/licenses/{id}/reclaim` each; refusals (legal hold) are recorded as RETAINED | Preservation read-back yes; licence re-list no | IMPLEMENTED. **Gap:** licences are reclaimed even when preservation is not `all_verified` (only an event says PARTIAL). The design's "verify preservation **before** reclaiming" relies on the simulator refusing; NEEDS VERIFICATION |

#### Microsoft Intune

| Order | Workflow | Operations | Status |
|---|---|---|---|
| 11 | `WF_W2_C11_Intune_Devices` | GET `/v1/intune/devices?worker_id=EMP-10482`. Per device: company → `remoteLock`, personal → `retire` (**wipe is never sent**, and the simulator returns 403 for a BYOD wipe). POST `/v1/intune/devices/{id}/commands` `{command, expected_worker_id, case_id, execution_id, callbackUrl if P_Intune_Callback_URL}`, Idempotency-Key `<case>-intune-<dev>-<action>`. A 202 response carries `operation_id` and `COMPLETED` (online) or `PENDING` (offline). Operations are merged into `Intune_Ops` (context + `SF_Intune_Ops`) | IMPLEMENTED |
| — | Offline devices | Stay `PENDING`; no false success. Re-read independently by **`WF_W2_D01_Intune_Ops_Refresh`** (GET `/v1/operations/{op}` for each recorded op) in W2_S3 (Step 9) and W2_S6 (Step 12) | IMPLEMENTED |
| — | Callback | `P_Intune_Callback_URL` is empty by default, so no callback is requested. If configured, the orchestrator's `/api/callbacks/intune` only **records** an unverified INFO event (`record_intune_callback`) and never reads Intune | IMPLEMENTED |

#### CyberArk

| Order | Workflow | Operations | Verification | Status |
|---|---|---|---|---|
| 12 | `WF_W2_C12_CyberArk_Vault_Users` | If `P_CyberArk_URL` is empty → `PAM_Status=NOT_CONFIGURED`. Otherwise: GET AD `/v1/ad/accounts?worker_id=EMP` (owned sAMAccountNames) and GET `/PasswordVault/API/Users?search=<last name>&ExtendedDetails=true`. Match **by AD ownership** (fallback: business email when there is no AD URL); component users are skipped; same-name results are listed and **not touched**. Per user: POST `/Users/{id}/disable` | GET `/Users/{id}`: `enableUser == false`; a mismatch is added to `PAM_Problems` → `CONTAINMENT_NOT_VERIFIED` | IMPLEMENTED |
| 13 | `WF_W2_C13_CyberArk_Sessions` | GET `/LiveSessions`; for the leaver's users with `IsLive`, POST `/LiveSessions/{id}/Terminate` | Re-list `/LiveSessions` | IMPLEMENTED |
| 14 | `WF_W2_C14_CyberArk_Safe_Access` | GET `/Safes`; per safe, GET `/Safes/{id}/Members`. Snapshot of direct and group access with Retrieve/Use (`PAM_Access`). DELETE direct memberships (404 = already removed). Group-inherited access is recorded (it ends with the AD group removal in Step 10) | Per-safe member re-list | IMPLEMENTED |
| 15 | `WF_W2_C15_CyberArk_Credentials` | Safes where the leaver had **Retrieve**: GET `/Accounts?filter=safeName eq X`; per account GET `/dependentAccounts`. Classification: **personal** (`platformAccountProperties.Owner == EMP` and 0 dependents) → POST `/Accounts/{id}/Change` now; otherwise **shared**. Use-only safes are recorded as "no rotation needed". Sets `PAM_Personal`, `PAM_Shared`, `PAM_Status` (`CONTAINED` / `CONTAINMENT_NOT_VERIFIED`) | Personal rotation verified in 8b (P01) | IMPLEMENTED |
| 8b | `WF_W2_S1b_PAM_Credentials` | If `PAM_Status` is empty or `CONTAINMENT_NOT_VERIFIED`, re-runs C12–C15. Gate: still not verified → work note + FAILED (retry); NONE/NOT_CONFIGURED → NEXT. Otherwise runs **`WF_W2_P01_PAM_Verify_Personal`** (CPM wait on `secretManagement.status`, pending `^inProcess$`, then `succeeded` and `lastModifiedTime` greater than before) and **`WF_W2_P02_PAM_Consumer_Map`** (registered apps + `/Authentications`, all vault users, per shared account: dependents, safe members that are registered apps with Retrieve, `/Activities` retrievals classified as app / vault user / leaver / **UNKNOWN**) | UNKNOWN consumer → `WAITING_CONSUMERS` → outcome **HALTED_PAM_CONSUMERS** (re-checked); all attributed → `AWAITING_APPROVAL` → **HITL_5**; no shared secret → NEXT | IMPLEMENTED |
| 8c | `WF_W2_S1c_PAM_Rotate` (runs after HITL #5 is approved) | Per plan account: GET before (`lastModifiedTime`), POST `/Change`, async wait for the CPM, GET after, GET `/dependentAccounts` | `succeeded` and `lastModifiedTime` greater than before, and every dependent updated after "before". Any mismatch → `PAM_Status=FAILED`, work note, stage FAILED (retry re-runs the change) | IMPLEMENTED |
| — | HITL #5 rejected | The orchestrator sets `PAM_Status=DECLINED` and track `ROTATION_DECLINED_EXCEPTION`; containment stays in force; the case continues | — | IMPLEMENTED |
| — | Every CyberArk call | Header `X-SupportFlo-Case-Id: <CaseID>` for the CyberArk audit trail | — | IMPLEMENTED |

#### Payroll and finance

| Order | Workflow | Operations | Status |
|---|---|---|---|
| 16 | `WF_W2_C16_Finance_Clearance` | POST `/v1/oauth/token` (client credentials `P_Payroll_HR_Client`). POST `/v1/finance/hr-events` `TERMINATION_APPROVED` (event id `evt-<exit>-v<version>`; 409 counts as success). POST `/v1/finance/clearances` `{worker_id, employment_id, authority_ref, supportflo_case_id}`, Idempotency-Key `<case>-clearance` → `Clearance_ID`. Failures are **logged, not fatal** | IMPLEMENTED |
| — | Outstanding obligations (advances, loans) | AE does **not** list or reconcile obligations. The Payroll simulator tracks them and exposes `next_actions` (`RESOLVE_OBLIGATION:…`, `AWAIT_APPROVAL:…`); reviewers resolve them in the **Payroll portal**. W2_S5 reads them and waits | NOT IMPLEMENTED in AE (by design: human / payroll-system action); W2_S5 only reports what is outstanding |
| 17 | `WF_W2_C17_Containment_Summary` | GET case context → `Security_Summary` (Entra, M365, Purview, Intune ops, CyberArk, finance) → context PATCH + ServiceNow work note "Access revocation complete (Step 8)…" → outcome **NEXT**. It throws if any earlier child failed | IMPLEMENTED |

```mermaid
flowchart TD
  S1[WF_W2_S1_Security_Containment] --> C01[C01 Entra sign-in block] --> C02[C02 roles/PIM] --> C03[C03 MFA] --> C04[C04 groups + re-list] --> C05[C05 SSO apps + re-list] --> C06[C06 guest sponsors + read-back]
  C06 --> C07[C07 Purview holds + preserve<br/>async wait] --> C08[C08 delegation / transfer] --> C09[C09 cancel meetings + read-back] --> C10[C10 preservation read-back + licences]
  C10 --> C11[C11 Intune lock / retire] --> C12[C12 CyberArk vault users + read-back] --> C13[C13 PSM sessions + re-list] --> C14[C14 safe access + re-list] --> C15[C15 classify, personal Change]
  C15 --> C16[C16 Payroll HR event + clearance] --> C17[C17 summary + SN work note → NEXT]
  C07 -.-> WA[WF_Wait_Async_Operation]
```

### Phase E: Active Directory and final identity verification (Step 10)

Stage `WF_W2_S4_Identity_Final` calls `WF_W2_I01_AD_Deactivate`. All IMPLEMENTED unless marked.

1. **Not configured:** `P_AD_URL` empty → coverage `NOT_CONFIGURED`, an explanatory event, and no AD calls.
2. **Discovery:** GET `{P_AD_URL}/v1/ad/accounts?worker_id=EMP-10482`. The AD simulator matches by `employeeID` or the PAM owner attribute, and returns `account_type` (normal or admin) and `match_method`. Discovery is **never by name**, so same-name accounts of other workers are never returned or touched. Protection against those accounts comes from the simulator's matching **plus** `expected_worker_id` on every write; the simulator answers 409 on an identity mismatch.
3. **Per account, in order:**
   1. POST `/{sam}/disable`
   2. POST `/{sam}/remove-groups`
   3. POST `/{sam}/move` with `target_ou = OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim`

   Each body carries `{expected_worker_id, exit_authority_ref, case_id, execution_id}` and an Idempotency-Key `<case>-ad-<sam>-<op>`. A 504 (outcome unknown) is logged as PENDING and settled by the read-back.
4. **Independent read-back:** GET `/{sam}`. `enabled == false`; the DN or OU is the Disabled OU; `memberOf` contains only the primary group. Any gap → work note + **FAILED** ("AD reported success but read-back shows …") → stage retry (safe, because every write is idempotent).
5. **Entra cross-check:** GET `/v1/apps/entra/accounts/{SF_Entra_Account_ID}` → `sign_in_allowed == false`. A FAILED event is raised if it is not blocked, but the **stage still continues to HITL #4** (NEEDS VERIFICATION: is this the intended severity?).
6. **Results:** a work note with the AD and Entra result, then outcome **HITL_4** (pre-settlement clearance), with an identity track of `AD_DISABLED_VERIFIED` or `VERIFIED_AD_NOT_CONFIGURED`.

### Phase F: Knowledge transfer and business continuity

| Step | Workflow | Behaviour | Status |
|---|---|---|---|
| 4–5 | `WF_W1_S2_KT_Initiation` (after HITL #1 is approved) | GET the RITM; send **T2** (KT initiation, to the employee and successor, CC HR and manager); work note; outcome **HITL_2** | IMPLEMENTED |
| 6 | `WF_W1_S3_KT_Approval_Request` (after HITL #2 is approved) | Find an existing approval on the RITM, else find the manager by email in `sys_user` and insert `sysapproval_approver` `{sysapproval=RITM, source_table=sc_req_item, approver=Anita, state=requested}`; set RITM state 2 and `approval=requested`, work note "Awaiting KT Approval"; outcome NEXT | IMPLEMENTED |
| 7 | `WF_W2_S2_KT_Check` | Reads approvals on the RITM. Approved → work note, NEXT. Requested or rejected → **T3** (once per approval state, key `T3_Sent_For`), work note, **HALTED_KT** (re-checked) | IMPLEMENTED. A rejected KT approval just stays halted: there is no escalation or re-request (NOT IMPLEMENTED) |
| Interaction with security | KT never gates containment: W2_S1 starts right after W1_S1 / HITL #1 in STAGE mode (decision C1). In E2E it runs before KT by order | IMPLEMENTED |

### Phase G: Device handover (Step 9)

`WF_W2_S3_Device_Handover`, run after W2_S2 returns NEXT:
1. GET ServiceNow `alm_hardware?asset_tagSTARTSWITHSFD-10482` and evaluate whether each asset is returned (`install_status` 6 or 7). It throws if there are no assets (seed missing).
2. `WF_W2_D01_Intune_Ops_Refresh` re-reads every Intune operation of Step 8. That read is the verification of any device callback.
3. GET `/v1/intune/devices?worker_id` for a state cross-check event.
4. **Something still pending:** context `Device_Handover_Status=PENDING`, **T4** to the personal email (once per pending set, key `T4_Sent_For`), work note, **HALTED_DEVICE** (re-checked).
5. **Everything returned:** work note "IT Devices Verified as Returned", then **HITL_3** (evidence: assets, Intune commands, checklist).

All IMPLEMENTED. Physical return never delays containment, because Step 8 locks and retires devices at T0 regardless of where the hardware is.

### Phase H: Final settlement and closure

**Settlement**, `WF_W2_S5_Settlement`:
- **When it runs:** STAGE: only when HITL #3 **and** #4 are approved (`engine._maybe_settlement`). E2E: by order.
- **Inputs read:**
  - GET `/v1/finance/workers/EMP/final-pay-summary`: `final_payment_status`, `payment_stage`, amount and `clearance_id`.
  - GET `/v1/finance/clearances/{id}`: `next_actions`.
- **Branches:**

| Branch | Condition | Action | Outcome |
|---|---|---|---|
| PAID | `final_payment_status == PAID` | T5 (once, `T5_Sent`) + work note | NEXT |
| READY | `payment_stage == READY_FOR_FINAL_PAY` | POST `/clearances/{id}/final-pay` (Idempotency-Key `<case>-final-pay`) → transaction id + work note | HALTED_PAYMENT_VERIFICATION |
| VERIFY | `next_actions` contains `VERIFY_CLEARANCE` (the partner reported completion) | POST `/verify` + read-back of the summary. PAID → T5 + note | NEXT; otherwise HALTED_PAYMENT_VERIFICATION |
| WAITPAY | `payment_stage` starts with `FINAL_PAY_` (in progress) | Event | HALTED_PAYMENT_VERIFICATION |
| SUBMIT | `next_actions` contains `SUBMIT_PAYROLL_INPUT_END_REQUESTS` | POST `/payroll-input-end-requests/submit` (Idempotency-Key `<case>-input-end`; 409 tolerated) + note | HALTED_FINANCE |
| BLOCKED | anything else | Event listing `AWAIT_APPROVAL:`/`RESOLVE_OBLIGATION:` items | HALTED_FINANCE |

All branches IMPLEMENTED. Payroll reviewers and the payroll partner act in the Payroll portal. That human activity is outside AE by design.

**Closure**, `WF_W2_S6_Close`:
1. **PAM gate:** `PAM_Status` must be one of ROTATED_VERIFIED, DECLINED, NONE, NO_SHARED_SECRET or NOT_CONFIGURED (or empty). Otherwise **HALTED_PAM_ROTATION**.
2. D01 final Intune read. Pending commands are written into the close note as WAITING_EXTERNAL; they do **not** hold closure.
3. `ServiceNow_UpdateRecord` on the RITM: `state=3` plus the close note. Read-back GET: it throws unless `state == 3`.
4. `ServiceNow_UpdateRecord` on `sc_request`: `request_state=closed_complete`, `state=3`. There is **no read-back** of the REQ (NOT IMPLEMENTED).
5. PUT Workday offboarding-status `COMPLETED` (Idempotency-Key `<case>-wd-completed`), then a read-back that must show `COMPLETED`; otherwise a FAILED event.
6. **T6** (completion email; not once-guarded). Outcome **NEXT** → the orchestrator sets the case to `CLOSED`.

---

## 4. STAGE execution flow

**Who starts it:**
- In AE-only mode, the orchestrator refuses `start_case` and `intake_scan` (403), and the Control Centre has no start button.
- The **first** STAGE run must therefore be started **in AutomationEdge**, manually or by an AE schedule: `P_Run_Mode=STAGE`, `P_Current_Step=W1_S1_Intake_Ticket`, `P_Case_ID` empty (optionally `P_Employee_ID=EMP-10482`).
- This is not documented in the runbook yet (§12 G5).

**One stage run inside AE** (`Offboarding_E2E_Orchestrator.psp`, STAGE row):
1. `SEV_Is_HITL_Check` / `SEV_Is_HITL_Request`: no.
2. `EWF_Register_Case`: registers the case or uses `P_Case_ID`.
3. `SEV_Is_Stage_Mode`: yes.
4. `SVAR_Stage_From_Param` (`SF_Current_Stage = P_Current_Step`).
5. `EWF_Begin_Stage`: POST `/v1/cases/{id}/stage-runs` (reuses the RUNNING run the orchestrator created), GET context into `SF_*`, event "AE stage workflow started".
6. `SEV_Is_<stage>` chain → `EWF_Stage_<stage>` (the stage `.psw`).
7. `SEV_Stage_Failed`:
   - **FAILED:** `EWF_Stage_Retry` (wait `P_Stage_Retry_Seconds`=30, count). If retries are left, back to Begin_Stage; else report.
   - **Otherwise:** report.
8. `EWF_Report_Stage`: POST `/v1/stage-runs/{run}/result` `{outcome, detail | hitl.payload, tracks}`.
9. If the outcome is `HITL_n`: `EWF_Stage_HITL_Request` (`WF_HITL_Request`, `P_HITL_Max_Polls=${P_HITL_Stage_Polls}`=1) creates the ServiceNow task and approval, reads once, and ends.
10. `WR_Stage_Complete`.

**What the orchestrator does with the result** (`engine.handle_result` → `_advance` / `decide`):

| Stage result | Orchestrator action |
|---|---|
| W1_S1 `HITL_1` | Starts **W2_S1** at once (C1) and creates HITL task #1 |
| HITL #1 approved (reported by AE) | Starts W1_S2 |
| W1_S2 `HITL_2` → approved | Starts W1_S3 |
| W1_S3 `NEXT` | Starts W2_S2 |
| W2_S1 `NEXT` | Starts **W2_S4** and **W2_S1b** in parallel |
| W2_S1b `HITL_5` → approved | Starts W2_S1c. Rejected → DECLINED, then re-run W2_S6 if it was halted on PAM |
| W2_S1b / W2_S1c `NEXT` | `_maybe_close` (re-runs W2_S6 if halted) |
| W2_S2 `NEXT` | Starts W2_S3 |
| W2_S3 `HITL_3`, W2_S4 `HITL_4` → approved | `_maybe_settlement`: W2_S5 once **both** are approved |
| W2_S5 `NEXT` | Starts W2_S6 |
| W2_S6 `NEXT` | Case `CLOSED` |
| `HALTED_*` | Case `HALTED`. The **ticker** (every `ORCH_RECHECK_SECONDS`=30) re-triggers the halted stage in AE through `recheck()` |
| `WAITING_NOTICE_PERIOD` | Case `WAITING_NOTICE_PERIOD`. **Not re-checked** (§12 G4) |
| `FAILED` (after AE-side retries) | Case `ATTENTION`. No automatic re-run |
| Any HITL `REJECTED` (#1–#4) | Case `ATTENTION`. Nothing further starts |

**Where every subsequent execution request originates:** `engine.run_stage` → `AEClient.execute(AE_WORKFLOW_NAME, ae_params)`, i.e. `POST https://t3.automationedge.com/aeengine/rest/execute`. The parameters are P_Run_Mode, P_Case_ID, P_Run_ID, P_Current_Step, P_Employee_ID, P_Exit_ID, P_Ticket_Number, P_Ticket_Sys_ID and P_Orchestrator_BaseURL. Tokens and credentials are **not** sent; they are set on the published AE workflow.

**How approvals pause and resume in STAGE mode:** the stage run ends after opening the approval. Every 60 s (`ORCH_HITL_CHECK_SECONDS`) per pending task, the ticker's `poll_hitl_in_ae()` triggers a short AE run with `P_Current_Step=HITL_CHECK` and the task references. That run takes the main file's `EWF_HITL_Check` path: `WF_HITL_Wait` with **one** read. When a decision is found, the run closes the SCTASK and posts `/v1/hitl/{task}/decision`, and the orchestrator starts the resume stage (table above). The orchestrator never reads ServiceNow itself.

```mermaid
sequenceDiagram
  participant Op as Operator / AE schedule
  participant AE as AE main (STAGE)
  participant O as Orchestrator
  participant SN as ServiceNow
  Op->>AE: run STAGE, P_Current_Step=W1_S1
  AE->>O: POST /v1/cases (register)
  AE->>O: POST /stage-runs, GET context
  AE->>AE: WF_W1_S1 (Workday, SN REQ/RITM, Workday IN_PROGRESS)
  AE->>O: POST /stage-runs/{id}/result HITL_1
  AE->>SN: WF_HITL_Request: sc_task + sysapproval_approver (1 read)
  O->>AE: execute STAGE W2_S1 (containment, C1)
  loop every 60 s per pending HITL
    O->>AE: execute HITL_CHECK
    AE->>SN: read approval once
  end
  SN-->>AE: approved
  AE->>O: POST /v1/hitl/{task}/decision APPROVED
  O->>AE: execute STAGE W1_S2 (resume stage)
```

---

## 5. E2E execution flow

**How it starts:**
- From AutomationEdge with `P_Run_Mode=E2E` (`P_Case_ID` empty). `WF_Register_Case` registers the case with `executor=ae_e2e`.
- The orchestrator's `_launch_e2e` exists but is unreachable in AE-only mode, because `start_case` is refused.

**How it runs:**
- One AE run executes every stage in this order:
  `W1_S1 →(HITL #1)→ W2_S1 → W2_S1b →(HITL #5)→ W2_S1c → W2_S4 →(HITL #4)→ W1_S2 →(HITL #2)→ W1_S3 → W2_S2 → W2_S3 →(HITL #3)→ W2_S5 → W2_S6`
- Each row of the main file runs: `SVAR` → `EWF_E2E_Begin_*` → `EWF_E2E_Run_*` → retry check (`WF_Stage_Retry`, back to SVAR) → `EWF_E2E_Report_*` → expected-outcome check.

**Outcome handling:**

| Outcome | Next step |
|---|---|
| Expected outcome | Next row |
| `HITL_n` | `EWF_E2E_HITL_n` = `WF_HITL_Request` (`P_Checkpoint=n`) **waits in the same run**, up to `P_HITL_Max_Polls` (2880) × `P_HITL_Poll_Seconds` (15 s), about 12 h |
| #1–#4 APPROVED | Next row |
| #1–#4 REJECTED or TIMEOUT | `WR_Diverted_Rejected` |
| #5 APPROVED | W2_S1c |
| #5 REJECTED | Skips W2_S1c, goes to W2_S4 |
| #5 TIMEOUT | `WR_Diverted_Timeout` |
| W2_S1b `NEXT` | Skips HITL #5 / W2_S1c |
| `HALTED_*` or `WAITING_NOTICE_PERIOD` | `WF_Recheck_Wait` (`P_Recheck_Seconds`=30), then **re-run the same stage**; after `P_Max_Rechecks` (480) → `WR_Diverted_Timeout` |
| Any other result, e.g. FAILED after retries | `WR_Failed_Stage` |
| End of the last row | `WR_E2E_Complete` |

**Progress reporting** works exactly as in STAGE mode: events, context PATCHes, stage-run registration and results. The orchestrator does **not** advance an `ae_e2e` case (`handle_result` skips `_advance`) and does not trigger anything on HITL decisions.

**Precise differences:**

| Aspect | STAGE | E2E |
|---|---|---|
| Sequencer | Orchestrator (`_advance`, `decide`, ticker) | AE main workflow |
| AE runs per case | Many (one per stage, re-check, `HITL_CHECK`) | One long run |
| Parallelism | W2_S1 starts with HITL #1; W2_S4 and W2_S1b in parallel; KT and devices in parallel with security | Strictly sequential; KT waits for HITL #5 and #4 |
| HITL wait | Opens the approval, 1 read, ends; later reads in `HITL_CHECK` runs | Waits in place (WF_HITL_Wait loop) |
| Halted re-check | Orchestrator ticker every 30 s (only while the case status is `HALTED`) | `WF_Recheck_Wait` loop inside the run |
| Notice-period re-check | **None** | Yes |
| HITL #1–#4 reject | Case ATTENTION; nothing runs | Run ends Diverted; case ATTENTION |
| Settlement gate (C4) | HITL #3 **and** #4 approved | By order (both precede W2_S5) |

```mermaid
flowchart TD
  ST([AE run E2E]) --> REG[WF_Register_Case] --> S11[W1_S1] -->|HITL_1| H1{WF_HITL_Request #1}
  H1 -->|APPROVED| S21[W2_S1 containment] --> S1b[W2_S1b PAM]
  S1b -->|HITL_5| H5{HITL #5}
  S1b -->|NEXT| S24
  H5 -->|APPROVED| S1c[W2_S1c rotate] --> S24[W2_S4 AD + identity]
  H5 -->|REJECTED| S24
  S24 -->|HITL_4| H4{HITL #4} -->|APPROVED| S12[W1_S2 KT T2] -->|HITL_2| H2{HITL #2} -->|APPROVED| S13[W1_S3 KT approval] --> S22[W2_S2 KT check]
  S22 --> S23[W2_S3 devices] -->|HITL_3| H3{HITL #3} -->|APPROVED| S25[W2_S5 settlement] --> S26[W2_S6 close] --> DONE([Complete])
  H1 & H2 & H3 & H4 -->|REJECTED / TIMEOUT| DIV([Diverted])
  S22 & S23 & S25 & S26 & S1b -.->|HALTED_*| RC[WF_Recheck_Wait → re-run stage]
```

---

## 6. The five HITL approval flows

**Common mechanism (IMPLEMENTED):**
- **`WF_HITL_Request`:**
  1. POST `/v1/cases/{id}/hitl` `{checkpoint, approver}` gets or creates the monitor task and returns the evidence payload, title and role.
  2. Find `sc_task` with `request_item=<RITM>^short_descriptionSTARTSWITH"SupportFlo HITL #n "`. If found, reuse it and its latest approval (a retry or re-run).
  3. If not found: find `sys_user` by `user_name=P_HITL_Approver_n`; insert **`sc_task`** (request_item = RITM, short description "SupportFlo HITL #n - <title> (Rahul Mehta)", description with the evidence); insert **`sysapproval_approver`** (`sysapproval=<sc_task>`, `source_table=sc_task`, approver, `state=requested`).
  4. POST the external_ref (task number and sys_id, approval sys_id, approver, URL) to the monitor and log WAITING.
  5. Call `WF_HITL_Wait`.
- **`WF_HITL_Wait`:** loop of delay `P_HITL_Poll_Seconds`, then GET `sysapproval_approver?sysapproval=<sc_task>` (newest). `approved` → APPROVED; `rejected` → REJECTED; polls ≥ limit → TIMEOUT.
  - **When decided:** update the sc_task (`state` 3 Closed Complete or 4 Closed Incomplete, plus a work note), POST `/v1/hitl/{task}/decision` `{decision, by=sys_updated_by}`, log the event and set `SF_HITL_Decision`.
  - **Timeout:** logged, except a quiet one-read timeout in STAGE mode.
- **Approval channel:** the approver uses ServiceNow **My Approvals**. The Control Centre HITL page shows status, evidence and an "Open in ServiceNow" link. It has no approve button, and the `/api/hitl/{id}/decision` route returns 403 in AE-only mode.
- **No bypass:** the only decision path into the orchestrator is AE's `/v1/hitl/{id}/decision` (Bearer token), carrying the state read from ServiceNow.
  - NEEDS VERIFICATION: the `demo_data` CLI `hitl` command (test tooling) can set a ServiceNow approval state directly. That simulates the approver acting in ServiceNow, and it is still read by AE.

| # | Why | Approver (configured) | Raised by | Resume after approval (STAGE / E2E) | Reject | Timeout / no response |
|---|---|---|---|---|---|---|
| 1 | Post-ticket creation review (correct employee, ticket and dates before KT emails) | `sfdemo.hr.partner` (HR / IT Coordinator) | W1_S1 outcome HITL_1 | W1_S2 / next row (W2_S1 already started in STAGE) | STAGE: case ATTENTION (continuity track REJECTED_AT_HITL_1); E2E: Diverted | STAGE: keeps polling every 60 s, **no limit** (NEEDS VERIFICATION: no escalation); E2E: about 12 h → Diverted |
| 2 | KT sessions scheduled / acknowledged | `sfdemo.hr.partner` (HR / Coordinator) | W1_S2 → HITL_2 | W1_S3 / next row | as #1 | as #1 |
| 3 | Physical device inspection sign-off | `sfdemo.it.asset` (IT Asset Admin) | W2_S3 → HITL_3 | Settlement once #4 is also approved / next row | ATTENTION (closure track) / Diverted | as #1 |
| 4 | Pre-settlement HR & payroll clearance | `sfdemo.hr.partner` (HR / Payroll) | W2_S4 → HITL_4 | Settlement once #3 is also approved / next row (W1_S2) | ATTENTION / Diverted | as #1 |
| 5 | Shared privileged credential rotation (risk S3) | `sfdemo.pam.owner` (PAM Owner / Security) | W2_S1b → HITL_5 | W2_S1c / W2_S1c | `PAM_Status=DECLINED`, recorded exception, case **continues** | STAGE: polls on; E2E: Diverted |

```mermaid
sequenceDiagram
  participant AE as AE (stage or HITL_CHECK run)
  participant O as Orchestrator
  participant SN as ServiceNow
  participant A as Approver
  AE->>O: POST /v1/cases/{id}/hitl {checkpoint, approver}
  AE->>SN: find / insert sc_task "SupportFlo HITL #n"
  AE->>SN: insert sysapproval_approver (requested)
  AE->>O: external_ref + WAITING event
  A->>SN: My Approvals: approve / reject
  loop WF_HITL_Wait
    AE->>SN: GET approval state
  end
  AE->>SN: close sc_task (3 / 4) + work note
  AE->>O: POST /v1/hitl/{task}/decision
  O-->>O: STAGE: start resume stage / E2E: record only
```

---

## 7. Complete parent–child workflow invocation map

Common inputs: every child receives all parameters of the main file (`pass_all_parameters=Y`) and the `SF_*` globals of the run. Only the extra mapped parameters are listed.

| Seq | Parent | Child | Platform | Operation | Extra input | Output / result | Next |
|---|---|---|---|---|---|---|---|
| 0a | Main (P_Current_Step=HITL_CHECK) | WF_HITL_Wait | ServiceNow / Orch | One read of a pending approval | P_Task_ID, P_SN_Task, P_SN_Task_No, P_N, P_HITL_Max_Polls=1 | SF_HITL_Decision; decision POST | WR_HITL_Checked |
| 0b | Main (P_Current_Step=HITL_REQUEST) | WF_HITL_Request | ServiceNow | Re-open a missing approval (recovery) | P_Checkpoint, P_HITL_Max_Polls=P_HITL_Stage_Polls | as above | WR_HITL_Requested |
| 1 | Main | WF_Register_Case | Workday / Orch | Discover the exit, register the case | P_Employee_ID, P_Run_Mode | SF_Case_ID, SF_Employee_ID | SEV_Is_Stage_Mode |
| 2 | Main (each stage) | WF_Begin_Stage | Orch | Stage-run registration, context load | SF_Current_Stage | SF_Run_ID, SF_* context, SF_Outcome=FAILED | stage workflow |
| 3 | Main | WF_W1_S1_Intake_Ticket | Workday, SN, SMTP | Steps 1–3 | — | HITL_1 / WAITING_NOTICE_PERIOD | Report |
| 3.1 | W1_S1 | WF_Send_Template_Email | SMTP / Orch | T1 (notice not complete) | P_Template_ID=T1, once T1_Sent | mail + event | outcome |
| 4 | Main | WF_W1_S2_KT_Initiation | SN, SMTP | Steps 4–5 | — | HITL_2 | Report |
| 4.1 | W1_S2 | WF_Send_Template_Email | SMTP | T2 | T2 | — | work note |
| 5 | Main | WF_W1_S3_KT_Approval_Request | SN | Step 6 | — | NEXT | Report |
| 6 | Main | WF_W2_S1_Security_Containment | — | Runs C01–C17 in order | — | NEXT (set by C17) | Report |
| 6.1–6.6 | W2_S1 | C01 … C06 | Entra | §3.D | — | context + events | next child |
| 6.7 | W2_S1 | C07 Purview_Preservation | M365/Purview | holds + preserve | — | Purview_Holds | C08 |
| 6.7.1 | C07 (per resource, loop) | WF_Wait_Async_Operation | M365 | Wait for the preservation op | P_Poll_URL, Field=state, Pending regex, Label | SF_Poll_Value/Status | event |
| 6.8–6.10 | W2_S1 | C08, C09, C10 | M365/Purview | delegation, meetings, licences | — | context | next |
| 6.11 | W2_S1 | C11 Intune_Devices | Intune | lock / retire | — | Intune_Ops | C12 |
| 6.12–6.15 | W2_S1 | C12, C13, C14, C15 | AD (read) + CyberArk | vault containment | — | PAM_* | C16 |
| 6.16 | W2_S1 | C16 Finance_Clearance | Payroll | HR event + clearance | — | Clearance_ID | C17 |
| 6.17 | W2_S1 | C17 Containment_Summary | Orch, SN | Summary + work note | — | SF_Outcome=NEXT | (end) |
| 7 | Main | WF_W2_S1b_PAM_Credentials | CyberArk | Step 8b | — | NEXT / HALTED_PAM_CONSUMERS / HITL_5 / FAILED | Report |
| 7.1 | W2_S1b (conditional: status empty or not verified) | C12 → C13 → C14 → C15 | CyberArk | Re-containment | — | PAM_Status | gate |
| 7.2 | W2_S1b | WF_W2_P01_PAM_Verify_Personal | CyberArk | Personal rotation verification | — | events | P02 |
| 7.2.1 | P01 (per account) | WF_Wait_Async_Operation | CyberArk | CPM wait | Field=secretManagement.status, Pending=^inProcess$ | — | read-back |
| 7.3 | W2_S1b | WF_W2_P02_PAM_Consumer_Map | CyberArk | Consumer map | — | PAM_Rotation_Plan, PAM_Status | decision |
| 8 | Main (after HITL #5 approved) | WF_W2_S1c_PAM_Rotate | CyberArk | Step 8c | — | NEXT / FAILED | Report |
| 8.1 | W2_S1c (per account) | WF_Wait_Async_Operation | CyberArk | CPM wait | as 7.2.1 | — | verify |
| 9 | Main | WF_W2_S2_KT_Check | SN, SMTP | Step 7 | — | NEXT / HALTED_KT | Report |
| 9.1 | W2_S2 (not approved) | WF_Send_Template_Email | SMTP | T3 | once T3_Sent_For | — | outcome |
| 10 | Main | WF_W2_S3_Device_Handover | SN, Intune | Step 9 | — | HITL_3 / HALTED_DEVICE | Report |
| 10.1 | W2_S3 | WF_W2_D01_Intune_Ops_Refresh | Intune | Operation re-read | — | SF_Intune_Ops, SF_Intune_Pending | cross-check |
| 10.2 | W2_S3 (pending) | WF_Send_Template_Email | SMTP | T4 | once T4_Sent_For | — | outcome |
| 11 | Main | WF_W2_S4_Identity_Final | AD, Entra, SN | Step 10 | — | HITL_4 / FAILED | Report |
| 11.1 | W2_S4 | WF_W2_I01_AD_Deactivate | AD | disable / groups / move / read-back | — | SF_AD_Coverage, SF_AD_Summary | Entra read-back |
| 12 | Main | WF_W2_S5_Settlement | Payroll, SN, SMTP | Step 11 | — | NEXT / HALTED_FINANCE / HALTED_PAYMENT_VERIFICATION | Report |
| 12.1 | W2_S5 (PAID / verified) | WF_Send_Template_Email | SMTP | T5 | once T5_Sent | — | outcome |
| 13 | Main | WF_W2_S6_Close | SN, Intune, Workday, SMTP | Step 12 | — | NEXT / HALTED_PAM_ROTATION | Report |
| 13.1 | W2_S6 | WF_W2_D01_Intune_Ops_Refresh | Intune | Final read | — | pending list | close |
| 13.2 | W2_S6 | WF_Send_Template_Email | SMTP | T6 | — | — | outcome |
| R1 | Main (outcome FAILED) | WF_Stage_Retry | — | Wait 30 s, count | — | SF_Retry_Exhausted | Begin_Stage (retry) or Report |
| R2 | Main (E2E, HALTED / WAITING) | WF_Recheck_Wait | — | Wait 30 s, count | — | SF_Recheck_Exhausted | re-run stage or Diverted |
| R3 | Main (after each stage; failure path with P_Force_Outcome=FAILED) | WF_Report_Stage_Result | Orch | Result POST | P_Force_Outcome | — | next / end |
| H1 | Main (STAGE, outcome HITL_n) | WF_HITL_Request | SN | Open the approval, 1 read | P_Checkpoint="", P_HITL_Max_Polls=P_HITL_Stage_Polls | — | WR_Stage_Complete |
| H2 | Main (E2E rows with HITL) | WF_HITL_Request | SN | Open the approval and wait | P_Checkpoint=n | SF_HITL_Decision | next row / Diverted |
| H3 | WF_HITL_Request | WF_HITL_Wait | SN, Orch | Poll the approval | P_Task_ID, P_SN_Task, P_SN_Task_No, P_N, P_HITL_Max_Polls | decision | — |

**Retired v1 workflows:** `WF_Wait_For_HITL` and `WF_W2_S1a`…`S1i` are no longer deployed. Copies are in `backup_v1_deployed_2026-12-16/`.

---

## 8. Data flow and parameter mapping

### 8.1 Identifier correlation

| Identifier | Origin | Carried as | Used for |
|---|---|---|---|
| Worker ID `EMP-10482` | Workday request | `P_Employee_ID` → `SF_Employee_ID` → `EMP` in scripts | Every platform lookup (`worker_id=`); `expected_worker_id` on every write (Entra, M365, Intune, AD) |
| Employment ID | Workday | context `Employment_ID` | Workday status PUT; Payroll HR event and clearance |
| Exit ID / Approval_Ref | Workday | `P_Exit_ID`, context | Case idempotency (one open case per exit); `exit_authority_ref` / `authority_ref` / `approval_ref` on writes; Payroll event id |
| Case ID | Orchestrator `new_case_id()` on registration | `P_Case_ID` → `SF_Case_ID` (`CID()`) | ServiceNow `correlation_id`; every Idempotency-Key prefix; Entra envelope; Intune and AD `case_id`; Payroll `supportflo_case_id`; CyberArk `X-SupportFlo-Case-Id` header; all monitor URLs |
| Run ID | Orchestrator stage run | `P_Run_ID` / `SF_Run_ID` | Event and result correlation; `execution_id` on writes |
| Ticket number / sys_id | ServiceNow RITM | context `Ticket_Number`, `Ticket_Sys_ID` | Work notes, approvals, HITL tasks, Workday `ticket_number`, close |
| Device ID / operation ID | Intune | context `Intune_Ops` {op → device, action, status} | D01 re-read; callback matching |
| Approval reference | ServiceNow sc_task + `sysapproval_approver` | monitor task `external_ref` | HITL_CHECK parameters, Control Centre link |
| Clearance ID | Payroll | context `Clearance_ID` | W2_S5 |

### 8.2 Worked example: blocking Rahul's Entra sign-in

1. **Input:** in STAGE mode the orchestrator calls AE execute with `P_Run_Mode=STAGE, P_Current_Step=W2_S1_Security_Containment, P_Case_ID=<case>, P_Run_ID=<run>, P_Employee_ID=EMP-10482, …`.
2. **Context load:** `WF_Begin_Stage` → `GET /v1/cases/<case>/context` → `SF_Employee_ID=EMP-10482`, `SF_Approval_Ref`, `SF_Exit_ID`, …
3. **First child:** `WF_W2_S1` runs `WF_W2_C01_Entra_Sign_In_Block`.
4. **Resolve the account:** `GET {P_Entra_URL}/v1/apps/entra/accounts?worker_id=EMP-10482` (Bearer `P_Sim_Token`) → `account_id` and UPN.
5. **Write:** `POST …/accounts/<account_id>/disable` with body `{case_id, task_id:"disable", execution_id:"<run>-disable", idempotency_key:"<case>-disable", plan_revision:1, expected_owner:<UPN>, expected_worker_id:"EMP-10482", exit_authority_ref:<Approval_Ref>}`.
6. **Response:** 2xx `{status:…}`. An event "Entra - Block sign-in (accountEnabled=false)" SUCCESS is POSTed to `/v1/events`, stored, and pushed over SSE to the Control Centre timeline.
7. **State for later stages:** `PATCH /v1/cases/<case>/context {Entra_Account_ID, Entra_UPN}` and `SetPSVariables SF_Entra_Account_ID`.
8. **Independent verification:** later, `WF_W2_S4` → `GET …/accounts/<Entra_Account_ID>` → `sign_in_allowed=false` → event "Entra - Verify containment (read-back)".
9. **Stage outcome:** C17 sets `SF_Outcome=NEXT`, and `WF_Report_Stage_Result` POSTs `/v1/stage-runs/<run>/result {outcome:"NEXT", detail:<security summary>}`. The orchestrator stores it and advances (STAGE).

### 8.3 Per-stage summary

| Stage | Input | Called interfaces | Stored / returned | Hand-over to the next stage |
|---|---|---|---|---|
| W1_S1 | Workday row | Workday GET/PUT, SN sys_user / sc_cat_item / sc_request / sc_req_item | Context: exit + ticket; result: ticket and employee | Ticket_Sys_ID in context |
| W2_S1 | Context | Entra, M365/Purview, Intune, AD (read), CyberArk, Payroll, SN work note | Entra_*, Purview_*, Licences_*, Intune_Ops, PAM_*, Clearance_ID, Security_Summary | Context |
| W2_S1b / c | PAM_* | CyberArk | PAM_Rotation_Plan, PAM_Status | Context + HITL #5 |
| W1_S2 / S3 / W2_S2 | Ticket, manager email | SN, SMTP | KT_Approval_Sys_ID, KT_Status | RITM approval |
| W2_S3 | Ticket, Intune_Ops | SN alm_hardware, Intune | Device_Handover_Status, Pending_Devices | HITL #3 |
| W2_S4 | Entra_Account_ID | AD, Entra, SN | AD_Accounts, AD_Summary, AD_Coverage, Identity_Verified | HITL #4 |
| W2_S5 | Clearance_ID | Payroll, SN, SMTP | Final_Payment_Status, Payment_Transaction_ID, T5_Sent | — |
| W2_S6 | PAM_Status, Intune_Ops | Intune, SN, Workday, SMTP | Case CLOSED | — |

Credentials are referenced only by configuration name: `P_Sim_Token`, `P_Orchestrator_Token` (secret parameters), and `P_SN_Credential`, `P_Payroll_HR_Client`, `P_SMTP_Credential` (AE Credential parameters). None has a value in the workflow files.

---

## 9. Real-time Control Centre monitoring flow

| Element | Implementation | Status |
|---|---|---|
| AE output | Event JSON per step (`/v1/events`), stage start (`/v1/cases/{id}/stage-runs`), stage result (`/v1/stage-runs/{run}/result`), context PATCH, HITL create / external_ref / decision | IMPLEMENTED |
| Authentication | Bearer `ORCH_API_TOKEN`, checked with `hmac.compare_digest` | IMPLEMENTED |
| Persistence | SQLite (`store.py`): `events` (ts, case, run, workflow, stage, step, system, hitl_stage, status, detail, error, employee, ticket, data), `stage_runs`, `cases` (context JSON, tracks, status), `hitl_tasks` (with `external_ref`), `emails` | IMPLEMENTED |
| Live update | `store.add_event` → `bus.publish` → SSE `/api/stream` → `control_centre/src/live.tsx` (EventSource) refreshes the Dashboard, CaseDetail, Execution and HitlQueue pages. Events get "open in system" deep links (`ui_links.EventEnricher`, no platform call) | IMPLEMENTED |
| Errors and pending states | Event `Status` FAILED / PENDING / WAITING / HALTED / PARTIAL / RETAINED / BLOCKED / NOT_CONFIGURED with `Error_Details`; run status COMPLETED / HALTED / FAILED; case status RUNNING / AWAITING_REVIEW / HALTED / WAITING_NOTICE_PERIOD / ATTENTION / CLOSED; per-track badges (continuity, security, devices, identity, pam, finance, closure) | IMPLEMENTED |
| Verification evidence | Shown as separate "(read-back)" events (e.g. "AD - Verify svc… (read-back)", "Verify … rotated (read-back)") carrying the values read back from the platform, distinct from the write event | IMPLEMENTED |
| Emails | The AE Mail step sends to the SMTP catcher (`P_SMTP_Credential` → 127.0.0.1:2525, served by the orchestrator); the Inbox page shows the captured mail | IMPLEMENTED; NEEDS VERIFICATION that the AE agent reaches 127.0.0.1:2525 |
| Health | `/api/systems` makes read-only `/health` pings and one ServiceNow `sys_user` limit-1 read (kept by user decision, 16 Dec); `/api/automationedge` reads AE agent status | IMPLEMENTED |

**AE success compared with actual platform state:**
- A write event's SUCCESS means "the platform API accepted the request with 2xx".
- The **actual state** is shown only by the read-back events: Workday IN_PROGRESS / COMPLETED, Entra groups / apps / sponsors re-list, meetings, Purview preservation, Intune operation re-read, CyberArk user / session / membership / CPM read-backs, AD read-back, Entra sign-in read-back, RITM state 3, Payroll summary after verify.
- Operations **without** a read-back: Entra roles and MFA, M365 delegation / transfer, licence reclaim result, Payroll HR event and clearance, REQ close, emails.

---

## 10. Error handling, retries and wait states

| Outcome | Produced by | Next (STAGE) | Next (E2E) | Status |
|---|---|---|---|---|
| Success (NEXT / HITL_n) | stage | `_advance` / HITL flow | next row / HITL wait | IMPLEMENTED |
| Waiting for approval | HITL_n | HITL_CHECK every 60 s | in-run wait, about 12 h | IMPLEMENTED |
| Waiting for notice period | W1_S1 | **no re-check** | re-check every 30 s | E2E IMPLEMENTED; STAGE NOT IMPLEMENTED |
| Waiting for an offline device | C11 PENDING op | not halting; re-read in W2_S3 / W2_S6; closure records WAITING_EXTERNAL | same | IMPLEMENTED |
| Waiting for devices returned | W2_S3 HALTED_DEVICE | ticker re-check | re-check loop | IMPLEMENTED |
| Waiting for preservation | C07 async wait ≤ 40 × 3 s | logged PENDING; stage continues | same | IMPLEMENTED (no halt) |
| Waiting for CyberArk consumers / rotation | W2_S1b HALTED_PAM_CONSUMERS, W2_S6 HALTED_PAM_ROTATION | ticker re-check | re-check loop | IMPLEMENTED |
| Waiting for final payment / finance | W2_S5 HALTED_PAYMENT_VERIFICATION / HALTED_FINANCE | ticker re-check | re-check loop | IMPLEMENTED |
| Partial completion | PARTIAL / RETAINED / BLOCKED events (roles, MFA, groups, apps, licences, meetings) | stage still NEXT | same | IMPLEMENTED (partial items are recorded, not retried) |
| Failed stage | any thrown error → Catch → FAILED | `WF_Stage_Retry` ×2 (30 s), then case ATTENTION | same, then `WR_Failed_Stage` | IMPLEMENTED |
| Rejected approval | #1–#4 / #5 | ATTENTION / DECLINED exception | Diverted / continue | IMPLEMENTED |
| Timeout | HITL limit, re-check limit (480) | HITL: none in STAGE | Diverted | IMPLEMENTED |
| Recovery | All writes idempotent (keys or pre-checks); HITL task and approval reused; ticket and case reused | — | — | IMPLEMENTED; NEEDS VERIFICATION live |

**Known counter behaviours (NEEDS VERIFICATION):**
- `SF_Recheck_Count` is **not reset between stages** in E2E, so 480 re-checks is a budget for the whole run, not per stage.
- `SF_Retry_Count` resets only when a different stage fails.
- In STAGE mode, halted stages are re-checked only while the case status is `HALTED`. If a HITL task is pending, the case status is `AWAITING_REVIEW` (`_case_status` precedence), so for example a `HALTED_KT` re-check pauses until all pending approvals are decided.

---

## 11. Readiness and licensing status

| State | Fact (16 Dec 2026) | Status |
|---|---|---|
| Files that exist | 42 in the Process Studio workspace; the generator reproduces exactly these 42 | Verified |
| Sealed | 42 / 42 (0 failed) | Verified |
| Static checks | JS syntax 318/318; mock script run OK (only intended fail branches throw); AE validator `--project`: 0 errors | Verified |
| Deployed to the PS workspace | 42 | Verified |
| Published to the AE server | A workflow named **"Offboarding"** appears in the AE Workflow list (files updated 16-Dec-2026 12:07, after the 11:42 deployment), per the user's screenshot | NEEDS VERIFICATION that it is this 42-file v2 build |
| Enabled | **No.** Enabling fails: "You have exceeded the total number of step units allowed by your current license" | **BLOCKED** |
| Assigned to the agent | No (requires enabled) | **BLOCKED** |
| Executed on the AE agent | **Never** (neither v1 nor v2) | NOT EXECUTED |
| Orchestrator tests | 56/56 pass (unit level, no AE) | Verified |

**Licensing:**
- The licence (Customer C586024, valid until 15-Jan-2027) allows **1,000 Step Units**, with 1 agent worker thread.
- This build has about **1,252** steps and entries (main 179; the largest children are W2_S5 61, W1_S1 47, W2_S1c / I01 / C14 42 each). The v1 build had 619.
- The exact AE metering formula is not published. "Metering Units" per workflow are what each enabled workflow consumes from the Step Units pool.

**Blocked until the allowance is raised** (or the workflows are slimmed):
- Enabling the workflow and assigning it to the agent.
- Every live test: individual stages, full STAGE, E2E, HITL approval round-trips in ServiceNow, async waits, retries, the negative paths (HITL reject, unknown CyberArk consumer, offline device, AD fault).
- Measuring real AE behaviour of the WorkflowExecutor error propagation (§3.D) and the loops.

**Other readiness items** (NEEDS VERIFICATION, not blocked by the licence):
- **Workflow name mismatch:** the orchestrator triggers `AE_WORKFLOW_NAME`, which defaults to **`Offboarding_E2E_Orchestrator`**. `.env` does not set it, but the AE catalogue shows **"Offboarding"**. STAGE-mode dispatch (`run_stage`, `HITL_CHECK`, re-checks) will be rejected until one of the two names is aligned.
- The published workflow's secret and credential parameters (`P_Sim_Token`, `P_Orchestrator_Token`, `P_SN_Credential`, `P_Payroll_HR_Client`, `P_SMTP_Credential`) must be filled in AE.
- The AE agent must reach the 127.0.0.1 URLs (agent on the same laptop as Docker).
- ServiceNow demo users and assets must exist (`demo_data.ps1 sn-setup`).
- The orchestrator must be running with `ORCH_EXECUTION_ENGINE=ae` (set in `compose.yaml`; the code default is `python`).

---

## 12. Known gaps, discrepancies and dependencies

| ID | Finding | Compared | Status |
|---|---|---|---|
| G1 | **Licence:** 1,252 steps compared with 1,000 Step Units, so the workflow cannot be enabled | — | BLOCKED |
| G2 | **AE workflow name:** orchestrator `Offboarding_E2E_Orchestrator` compared with the catalogue name "Offboarding" | config compared with the AE server | NEEDS VERIFICATION / fix before STAGE tests |
| G3 | **ServiceNow Catalog Request Flow** pending. AE writes REQ/RITM directly; flow approvals or states could collide with the KT approval lookup (`sysapproval=RITM`, limit 1 / "any approved") and the RITM state changes | AE design §3 compared with the SN team | BLOCKED (dependency) |
| G4 | **Notice-period re-evaluation in STAGE mode** is missing. The ticker only re-checks `HALTED` cases, and `intake_scan` is refused in AE-only mode. It needs an AE schedule or a manual re-run | main design C2 compared with `engine.start_ticker` | NOT IMPLEMENTED |
| G5 | **The first STAGE run** must be started in AE (manual or scheduled); nothing polls Workday automatically for new exits. Not in the runbook | AE design compared with the runbook | NEEDS VERIFICATION / document |
| G6 | **Orchestrator role:** in STAGE mode it is the sequencer (triggers AE runs). It performs no platform operations, but it is not "status only" | user requirement compared with `engine._advance` | IMPLEMENTED as designed; wording to clarify |
| G7 | **Exit rescind or update** is not handled (no cancellation of stale work, no version comparison) | main design §6.1 / §9.4 | NOT IMPLEMENTED |
| G8 | **Missing read-backs:** Entra roles and MFA re-list; M365 delegation / transfer; licence state after reclaim; `sc_request` close; Payroll clearance creation | AE design §3 (planned "re-list" for C02/C03) | NOT IMPLEMENTED |
| G9 | **Licence reclaim is not gated on verified preservation** (C10 reclaims even when `all_verified=false`) | main design (preserve before removal) | NEEDS VERIFICATION (the simulator may refuse) |
| G10 | **Ownership transfer target:** M365 transfer goes to the **manager** (Anita); guest sponsors go to the **successor** (Priya) | design wording "authorised successor" | NEEDS VERIFICATION (business decision) |
| G11 | **Finance obligations:** AE does not discover or reconcile advances and loans; it relies on Payroll `next_actions` and portal reviewers. `termination_type` is hard-coded "Resignation" | prompt Phase D | NOT IMPLEMENTED in AE (by design) / NEEDS VERIFICATION |
| G12 | **STAGE-mode HITL** has no timeout or escalation (polls every 60 s indefinitely). E2E times out after about 12 h → Diverted, and a TIMEOUT on #1–#4 ends in `WR_Diverted_Rejected` (the result label says "HITL decision TIMEOUT") | AE design §4 | NEEDS VERIFICATION |
| G13 | **STAGE HITL design refinement** (`HITL_CHECK` runs) deviates from the original "same AE run waits"; recorded in the AE design doc §4 | AE design | IMPLEMENTED (documented deviation) |
| G14 | **Halted re-check pauses while any HITL is pending** (case status precedence) | `engine._case_status` | NEEDS VERIFICATION (may delay KT, device and finance re-checks) |
| G15 | E2E re-check budget is global (`SF_Recheck_Count` not reset per stage) | — | NEEDS VERIFICATION |
| G16 | **Child-failure propagation** inside W2_S1 (whether later children still run after one fails) is not observed live | — | NEEDS VERIFICATION |
| G17 | Entra sign-in read-back failure in W2_S4 is only an event; the stage still raises HITL #4 | — | NEEDS VERIFICATION (severity) |
| G18 | **HR approver name:** configured `sfdemo.hr.partner`, not `sfdemo.hr`. The users' existence on the PDI is unchecked | prompt compared with `scenario.DEMO_PEOPLE` | NEEDS VERIFICATION |
| G19 | **Python still able to touch platforms**, outside the offboarding run: (a) `scripts/demo_data.ps1` / `app.demo_data` (reset, sn-setup, KT / HITL / device / payroll / Intune / CyberArk test switches); test tooling only, not exposed in the UI; (b) the Python executor code still exists (`stages.py`, `pam.py`) and is active if `ORCH_EXECUTION_ENGINE` is not `ae`; (c) the `/api/systems` health pings (read-only). In AE-only mode every UI and API execution route returns 403 | requirement "no Python execution" | IMPLEMENTED with these documented exceptions |
| G20 | **Stale text:** the `stages.py` docstring still says the PAM stages "have no AutomationEdge workflow yet"; the Workflow Guide (.md/.pdf) and `SupportFlo_Offboarding-design.md` describe v1 (24 files, Control Centre approvals) | docs compared with code | Documentation outdated |
| G21 | `SupportFlo_Project_Current_State.md` (the 24-file status document) is not present in the repository | — | NEEDS VERIFICATION |
| G22 | The REQ close has no read-back, and T6 is not send-once (a retry of W2_S6 after the email could resend it) | — | NOT IMPLEMENTED / minor |
| G23 | A KT approval rejected by the manager stays `HALTED_KT` with T3; no escalation or new approval round | main design | NOT IMPLEMENTED |

---

## 13. Simplified execution sequence

1. **Start:** someone (or an AE schedule) runs the published AE workflow. **E2E** handles everything in one run; **STAGE** runs one stage, and the orchestrator triggers the rest.
2. **Register:** AE reads the approved Workday exit for EMP-10482 and registers a case with the SupportFlo monitor (Case ID = the correlation key everywhere).
3. **Intake (W1_S1):** notice check (T1 and wait if not complete), ServiceNow REQ + RITM (correlation = Case ID), Workday → IN_PROGRESS (read back). → **HITL #1** in ServiceNow.
4. **Containment at T0 (W2_S1):** Entra (sessions, sign-in, roles, MFA, groups, apps, guest sponsors) → Purview holds + preservation (async wait) → M365 delegation, meetings, licences → Intune lock / retire → CyberArk vault users, sessions, safe access, credentials → Payroll clearance → summary work note.
5. **CyberArk 8b/8c:** personal rotation verified; shared credentials get a consumer map. Unknown consumer → wait. Otherwise **HITL #5** (PAM owner) → approved: CPM rotation verified with dependents. Rejected: recorded exception.
6. **Identity (W2_S4):** AD accounts found by worker ID → disable, remove groups, move to the Disabled OU → read-back; Entra sign-in read-back. → **HITL #4**.
7. **Continuity:** T2 KT email → **HITL #2** → manager KT approval on the RITM → check (T3 and wait until approved).
8. **Devices (W2_S3):** ServiceNow assets returned? Intune operations re-read. Pending → T4 and wait; returned → **HITL #3**.
9. **Settlement (W2_S5, after #3 and #4):** Payroll next actions → input-end submit → pay remaining amount → verify → T5.
10. **Close (W2_S6):** wait for a final CyberArk state → final Intune read → RITM Closed Complete (read back) + REQ closed → Workday COMPLETED (read back) → T6 → case CLOSED.
11. **Throughout:** every step posts an event to the monitor; the Control Centre shows it live; approvals happen only in ServiceNow; failed stages retry twice (idempotent); waits are re-checked.

---

## Short summary

AutomationEdge runs every platform action through one published main workflow (`Offboarding_E2E_Orchestrator.psp`) and 41 child workflows. Each child calls the simulators or ServiceNow over REST, checks the response, reads important changes back, and posts an event to the SupportFlo orchestrator. The orchestrator stores those events and streams them to the read-only Control Centre.

**E2E mode:** one AE run sequences all eleven stages. It waits in place for each ServiceNow approval and re-checks halted gates.

**STAGE mode:** AE runs one stage per execution. The orchestrator picks the next stage and triggers the next AE run. It also triggers short AE runs that read pending approvals. It never performs a platform operation itself.

The five approvals are ServiceNow catalog tasks with approval records for role users. They are created, polled, closed and reported by AE.

The design is complete in the files and passes static validation, but it has **never run**. Enabling it is blocked by the 1,000 Step Unit licence (the build needs about 1,252). Before live testing, the AE workflow name ("Offboarding" compared with `Offboarding_E2E_Orchestrator`) must be aligned and the pending ServiceNow catalog flow reconciled. The gaps in §12 (notably STAGE notice-period re-check, exit rescind handling and a few missing read-backs) are known.
