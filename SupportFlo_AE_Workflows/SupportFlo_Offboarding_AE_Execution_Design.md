# SupportFlo_Offboarding – AE-only execution: design and activity mapping

| | |
|---|---|
| Date | 16 December 2026 |
| Status | **Approved 16 Dec 2026 – implementation in progress** |
| Requirement | AutomationEdge is the only engine that executes platform activities. The SupportFlo orchestrator / Control Centre only monitors. The 5 HITL checkpoints are approved outside the monitoring UI. |
| Replaces | Nothing. `SupportFlo_Offboarding-design.md` (14 Dec build) stays as history; this document describes version 2 |
| Shape | COMPLEX – one published `.psp` (`Offboarding_E2E_Orchestrator`, modes STAGE / E2E) orchestrating stage and child `.psw` files |
| Design shapes applied | Failure funnel (every stage reports FAILED before ending), check-before-write + idempotency keys (safe retry), audit ledger (every step posts an event), poll-until-terminal async waits, human approval in the system of record (ServiceNow) |

---

## 1. Target architecture

```
                 EXECUTION (AutomationEdge only)                               MONITORING (read-only)
AE schedule / AE UI ─► Offboarding_E2E_Orchestrator.psp ─► stage + child .psw ─► Workday, ServiceNow, AD, Entra,
                        (STAGE or E2E)                                           M365/Purview, Intune, Payroll, CyberArk
                                │  events, results, context, HITL status (AE → orchestrator API)
                                ▼
                SupportFlo orchestrator (store + sequencing of AE stage runs only) ─► Control Centre (view only)
Approvers ─► ServiceNow "My Approvals" (HITL #1–#5) ◄── AE creates the approval and polls it
```

Rules:
1. Every call that reads or changes a platform for the offboarding is made by an AE workflow.
2. The orchestrator never calls a platform for the offboarding. It stores what AE reports and, in STAGE mode, decides which AE stage to trigger next. Triggering AE counts as orchestration, not execution.
3. The Control Centre has no buttons that start, approve, re-run or change anything. It shows progress, stage, platform activity, timestamps, results, errors, pending states, approval status (with a link to the ServiceNow approval) and verification evidence.
4. HITL approvals happen in ServiceNow, recorded against the offboarding ticket. Nothing can bypass them.
5. The Python executor (`stages.py`, `pam.py`) stays in the code for the automated test suite, but it **cannot be selected** when `ORCH_EXECUTION_ENGINE=ae`. That is the demo setting.

---

## 2. Inventory: what runs where today

### 2.1 AE workflows (14 Dec build, 24 files)

| File | Covers | Behind the current Python reference? |
|---|---|---|
| WF_W1_S1_Intake_Ticket | Steps 1–3 | Case registration is missing (the orchestrator creates the case after its own Python Workday lookup) |
| WF_W1_S2_KT_Initiation, WF_W1_S3_KT_Approval_Request | Steps 4–6 | Up to date |
| WF_W2_S1_Security_Containment + S1a–S1i | Step 8 | Missing: Entra groups, SSO apps, guest sponsors; Purview operation wait; M365 group transfer; meeting cancellation; new Intune discovery/command contract; **all CyberArk** |
| WF_W2_S2_KT_Check | Step 7 | Up to date |
| WF_W2_S3_Device_Handover | Step 9 | Uses the old Intune discovery path; no re-read of Intune operations |
| WF_W2_S4_Identity_Final | Step 10 | **AD is a NOT_CONFIGURED stub** |
| WF_W2_S5_Settlement | Step 11 | Payroll-input-end request and payment verification are missing (today the Control Centre scenario buttons do them in Python) |
| WF_W2_S6_Close | Step 12 | No CyberArk closure gate; no final Intune operation read |
| WF_Wait_For_HITL | HITL 1–4 | Polls the **Control Centre** decision. Must move to ServiceNow; HITL #5 missing |
| Shared: Begin_Stage, Report_Stage_Result, Send_Template_Email, Recheck_Wait | – | Up to date |

### 2.2 Python code that touches platforms today (all must stop in AE mode)

| # | Where | What it does | New owner |
|---|---|---|---|
| P1 | `stages.py` all stages (`python` executor) | Every step 1–12 | AE (already, or added below) |
| P2 | `pam.py` W2_S1b / W2_S1c (`PYTHON_NATIVE_STAGES`, run in Python **even in ae_staged**) | CyberArk 8 / 8b / 8c | AE (new) |
| P3 | `engine.start_case`, `intake_scan` | Reads Workday to find the approved exit, creates the case | AE W1_S1 discovers; registers the case through a new AE API call |
| P4 | `engine.decide` via Control Centre | HITL approve / reject | ServiceNow approval, polled by AE, reported to the orchestrator |
| P5 | `stages.handle_intune_callback` | Reads the Intune operation after a callback | Callback becomes record-only; AE verifies by reading the operation |
| P6 | `/api/workday/requests` | Lists Workday requests for the UI | Removed from the UI in AE mode |
| P7 | `scenario.py` + Control Centre Scenario page | Reset, ServiceNow demo setup, KT approve/reject, devices returned, Payroll approvals and partner confirmation (**plus payment verify**), Intune check-in, CyberArk unknown-consumer toggle, Workday exit preparation | Removed from the UI. Human actions are done in each platform's own UI during the demo. Data reset moves to a CLI script (§6). Payment verify moves to AE |
| P8 | `/api/systems` | Health pings of each system | Kept: infrastructure health, not an offboarding activity (flagged for your OK) |

---

## 3. Activity → AE workflow mapping (complete)

Legend: **=** already in AE · **+** add to an existing AE file · **new** new AE file. V = independent read-back verification. A = asynchronous wait.

| # | Activity | Platform | AE file (v2) | Change | Verification / wait |
|---|---|---|---|---|---|
| 1 | Discover approved exit for the employee (or scan all pending) | Workday | WF_W1_S1_Intake_Ticket | = / + scan mode | – |
| 2 | Register the case with the monitor (new `POST /v1/cases`) | Orchestrator API | WF_W1_S1_Intake_Ticket | + | – |
| 3 | Notice-period filter, T1, re-evaluate | Workday, SMTP | WF_W1_S1 | = | A: recheck loop |
| 4 | Duplicate ticket check | ServiceNow | WF_W1_S1 | = | – |
| 5 | Create REQ + RITM (catalogue item) | ServiceNow | WF_W1_S1 | = | V: sys_id check |
| 6 | Workday offboarding status IN_PROGRESS | Workday | WF_W1_S1 | = (+ read-back) | V |
| 7 | **HITL #1** post-ticket review | ServiceNow approval | WF_HITL_Request + WF_HITL_Wait | new | A: poll approval |
| 8 | Read ticket, T2, work note | ServiceNow, SMTP | WF_W1_S2 | = | – |
| 9 | **HITL #2** KT sessions acknowledged | ServiceNow approval | WF_HITL_* | new | A |
| 10 | Manager KT approval request, ticket state | ServiceNow | WF_W1_S3 | = | – |
| 11 | Entra: resolve, revoke sessions, block sign-in | Entra | WF_W2_C01_Entra_Sign_In_Block | = (renamed) | V in W2_S4 |
| 12 | Entra: remove roles / PIM | Entra | WF_W2_C02_Entra_Roles | = | V: re-list |
| 13 | Entra: remove MFA methods | Entra | WF_W2_C03_Entra_MFA | = | V: re-list |
| 14 | Entra: remove group memberships (dynamic = POLICY_BLOCKED, recorded) | Entra | WF_W2_C04_Entra_Groups | new | V: re-list |
| 15 | Entra: remove SSO app assignments | Entra | WF_W2_C05_Entra_App_Assignments | new | V: re-list |
| 16 | Entra: move guest sponsorship to the successor | Entra | WF_W2_C06_Entra_Guest_Sponsors | new | V: read sponsors |
| 17 | Purview: legal holds | Purview | WF_W2_C07_Purview_Preservation | = | – |
| 18 | Purview: preserve mailbox + OneDrive | Purview | WF_W2_C07 | = | A: **poll operation to COMPLETED/FAILED** (new) |
| 19 | M365: remove delegates / forwarding | M365 | WF_W2_C08_M365_Delegation | = | – |
| 20 | M365: transfer OneDrive / Team / Site / **M365 group** ownership | M365 | WF_W2_C08 | + M365_GROUP | – |
| 21 | M365: cancel organised meetings | M365 | WF_W2_C09_M365_Meetings | new | V: read organised meetings |
| 22 | Purview: verify preservation, then reclaim licences (retained under hold) | M365/Purview | WF_W2_C10_M365_Licences | = | V: preservation read-back |
| 23 | Intune: discover devices by worker id | Intune | WF_W2_C11_Intune_Devices | + new path | – |
| 24 | Intune: corporate lock / BYOD retire with identity check, case id, idempotency key; record operations | Intune | WF_W2_C11 | + | Operations saved as `Intune_Ops` |
| 25 | CyberArk: resolve vault users through AD ownership (never by name) | AD + CyberArk | WF_W2_C12_CyberArk_Vault_Users | new | – |
| 26 | CyberArk: disable vault users | CyberArk | WF_W2_C12 | new | V: read user |
| 27 | CyberArk: terminate live PSM sessions | CyberArk | WF_W2_C13_CyberArk_Sessions | new | V: re-list sessions |
| 28 | CyberArk: snapshot safe access, remove direct safe memberships, record group-inherited access | CyberArk | WF_W2_C14_CyberArk_Safe_Access | new | V: re-list members |
| 29 | CyberArk: classify exposed credentials (personal / shared / use-only); start CPM change of the personal credential | CyberArk | WF_W2_C15_CyberArk_Credentials | new | Verified in 8b |
| 30 | Payroll: relay exit (HR event) + open clearance (with case id) | Payroll | WF_W2_C16_Finance_Clearance | = (+ case id) | – |
| 31 | Containment summary + ticket work note (now including groups, apps, meetings, CyberArk) | ServiceNow | WF_W2_C17_Containment_Summary | + | – |
| 32 | CyberArk 8b: verify personal rotation | CyberArk | WF_W2_S1b_PAM_Credentials | new | A+V: poll CPM status |
| 33 | CyberArk 8b: consumer map (dependents, application safe members + authentications, retrieval activities) | CyberArk | WF_W2_S1b | new | – |
| 34 | Unknown consumer → HALTED_PAM_CONSUMERS (T19), re-checked | CyberArk | WF_W2_S1b | new | A: recheck loop |
| 35 | **HITL #5** shared credential rotation (S3) | ServiceNow approval | WF_HITL_* | new | A |
| 36 | CyberArk 8c: CPM change of shared credential | CyberArk | WF_W2_S1c_PAM_Rotate | new | A+V: poll CPM, compare lastModifiedTime |
| 37 | CyberArk 8c: verify dependents updated | CyberArk | WF_W2_S1c | new | V |
| 38 | HITL #5 rejected → PAM_Status DECLINED (exception recorded, containment stays) | Orchestrator API | WF_HITL_Wait / main | new | – |
| 39 | KT approval check, T3, halt / continue | ServiceNow, SMTP | WF_W2_S2 | = | A: recheck loop |
| 40 | Assets in ServiceNow, T4, halt | ServiceNow, SMTP | WF_W2_S3 | = | A: recheck loop |
| 41 | Intune: device state + re-read of the Step 8 operations | Intune | WF_W2_S3 | + new path, op re-read | V |
| 42 | **HITL #3** physical device inspection | ServiceNow approval | WF_HITL_* | new | A |
| 43 | AD: discover accounts by employeeID / PAM owner | AD | WF_W2_S4_Identity_Final (child WF_W2_I01_AD_Deactivate) | new | – |
| 44 | AD: disable, remove groups, move to Disabled Users OU (idempotent, identity-checked) | AD | WF_W2_I01 | new | V: read-back each account; mismatch → FAILED |
| 45 | Entra read-back (sign-in blocked) | Entra | WF_W2_S4 | = | V |
| 46 | **HITL #4** pre-settlement clearance | ServiceNow approval | WF_HITL_* | new | A |
| 47 | Payroll: submit payroll-input-end request when the clearance asks for it | Payroll | WF_W2_S5_Settlement | + | – |
| 48 | Payroll: final-pay summary, pay remaining amount | Payroll | WF_W2_S5 | = | – |
| 49 | Payroll: verify payment once the partner reports completion | Payroll | WF_W2_S5 | + | V: verify + re-read summary |
| 50 | T5, work note | SMTP, ServiceNow | WF_W2_S5 | = | – |
| 51 | Closure gate: wait while PAM_Status is not final | Orchestrator context | WF_W2_S6_Close | + | A: recheck loop |
| 52 | Final read of Intune operations (pending = WAITING_EXTERNAL, recorded) | Intune | WF_W2_S6 | + | V |
| 53 | Close RITM + REQ, Workday COMPLETED, T6 | ServiceNow, Workday, SMTP | WF_W2_S6 | = | V: read closed ticket |
| 54 | Re-checks of halted gates (notice, KT, device, finance, PAM consumers, PAM closure gate) | – | E2E: main psp loop · STAGE: orchestrator re-triggers the AE stage | = / + | – |
| 55 | Retry of a failed stage (all writes idempotent) | – | Main psp: retry up to `P_Stage_Max_Retries` | new | – |

Nothing executes in Python in AE mode. Items 1–55 are all AE.

Human actions that stay human, done in each platform's own UI during the demo (no Control Centre buttons):

| Action | Where |
|---|---|
| Resign / approve the exit | Workday console (hr.partner, manager.anita) |
| Manager KT approval | ServiceNow |
| HITL #1–#5 approvals | ServiceNow → My Approvals |
| Mark assets returned | ServiceNow (`alm_hardware`) |
| Payroll / Finance / HR clearance approvals, obligations | Payroll portal (reviewer logins) |
| Payroll partner confirms payment | Payroll portal → External processing (admin) |
| Device comes online / checks in | Intune portal |
| Unknown-consumer scenario (T19) | CyberArk portal admin panel |

---

## 4. HITL design (ServiceNow approvals)

For checkpoint *n*, AE creates (only if it doesn't already exist) a **catalog task** (`sc_task`) under the offboarding RITM: "SupportFlo HITL #n – <title>", with the evidence in the description. It then creates a **`sysapproval_approver`** record on that task for the configured approver.

- The approver approves or rejects in ServiceNow.
- `WF_HITL_Wait` polls `sysapproval_approver?sysapproval=<task sys_id>` until approved, rejected or timed out. It closes the task, then reports the decision to the orchestrator (new AE-auth endpoint), which shows it read-only.
- Because each approval sits on its own task, the KT approval check (which queries approvals on the RITM) is not affected.
- **STAGE mode (changed during implementation, 16 Dec):** after a stage ends with HITL_n, the same AE run opens the approval, reads it `P_HITL_Stage_Polls` times (default 1) and ends; it does **not** block for hours. Afterwards the orchestrator's ticker asks AutomationEdge, every `ORCH_HITL_CHECK_SECONDS` (default 60), to read each pending approval once: it triggers the main workflow with `P_Current_Step=HITL_CHECK`, which runs `WF_HITL_Wait` with one read and reports any decision. The orchestrator still never reads ServiceNow itself and never decides. **Why:** several approvals can be open at once in STAGE mode (HITL #1, #4 and #5 together); one blocked AE job per approval would starve the agent's threads. `P_Current_Step=HITL_REQUEST` re-opens a missing approval (recovery only). On APPROVED the orchestrator triggers the resume stage, exactly as before. HITL #3 and #4 both still gate settlement (decision C4).
- **E2E mode:** the master waits in place, as it does today.
- **Rejection:** HITL #1–#4 rejected ends Diverted (case ATTENTION). HITL #5 rejected = PAM_Status DECLINED, a recorded exception; the case continues.

---

## 5. Files (v2)

Containment children are renamed from `WF_W2_S1a…S1i` to `WF_W2_C01…C17`, because `WF_W2_S1b/S1c` are now the CyberArk stage workflows. The generator rewrites every reference.

| File | Status | Job |
|---|---|---|
| Offboarding_E2E_Orchestrator.psp (main) | changed | Adds stages W2_S1b, W2_S1c; HITL request/wait for #1–#5 in both modes; stage retry; E2E order below |
| WF_Begin_Stage, WF_Report_Stage_Result, WF_Send_Template_Email, WF_Recheck_Wait | changed (context keys) / same | – |
| WF_HITL_Request | new (replaces part of WF_Wait_For_HITL) | Create sc_task + approval idempotently; report pending |
| WF_HITL_Wait | new (replaces WF_Wait_For_HITL) | Poll the approval, close the task, report the decision |
| WF_Wait_Async_Operation | new | Generic poll-until-terminal (URL, JSON field, terminal values, interval, limit). Used for Purview operations and the CyberArk CPM |
| WF_W1_S1…W1_S3 | W1_S1 changed | Case registration, scan mode |
| WF_W2_S1_Security_Containment | changed | Runs C01–C17 |
| WF_W2_C01…C17 | 9 renamed, 8 new | See §3 rows 11–31 |
| WF_W2_S1b_PAM_Credentials | new | 8b: re-runs C12–C15 if containment is missing or unverified, then P01 + P02; outcome NEXT / HALTED_PAM_CONSUMERS / HITL_5 |
| WF_W2_P01_PAM_Verify_Personal | new | 8b: waits for the CPM and verifies each personal credential rotation (read-back) |
| WF_W2_P02_PAM_Consumer_Map | new | 8b: consumer map of each shared credential (dependents, registered applications + authentications, retrieval activities), rotation plan |
| WF_W2_D01_Intune_Ops_Refresh | new | Steps 9 and 12: re-reads every Intune operation of the case |
| WF_Register_Case | new | Registers the case from the approved Workday exit when no case id is given |
| WF_Stage_Retry | new | Wait + count for the retry of a FAILED stage (both modes) |
| WF_W2_S1c_PAM_Rotate | new | 8c |
| WF_W2_S2_KT_Check | same | – |
| WF_W2_S3_Device_Handover | changed | Intune path + operation re-read |
| WF_W2_S4_Identity_Final + WF_W2_I01_AD_Deactivate | changed + new | AD Step 10 |
| WF_W2_S5_Settlement | changed | Input-end request, payment verify |
| WF_W2_S6_Close | changed | PAM gate, Intune final read |

As built: **42 files** (24 before). WF_Wait_For_HITL and the old S1a–S1i files are retired (copies in `backup_v1_deployed_2026-12-16/`).

**E2E order:** W1_S1 → HITL1 → W2_S1 (containment, incl. CyberArk) → W2_S1b → [HITL5 → W2_S1c] → W2_S4 → HITL4 → W1_S2 → HITL2 → W1_S3 → W2_S2 → W2_S3 → HITL3 → W2_S5 → W2_S6.

Security-first, as in C1: the shared-credential approval is handled right after containment. Trade-off: in E2E the KT emails wait until the PAM owner decides. STAGE mode runs these in parallel.

---

## 6. Orchestrator and Control Centre changes (no duplicate orchestrator; no simulator logic changes)

1. `ORCH_EXECUTION_ENGINE=ae|python` (new; demo `.env` = `ae`). In `ae`:
   - The `python` executor and Python-native stages are refused.
   - `PYTHON_NATIVE_STAGES` is not used.
   - The re-check ticker re-triggers halted `ae_staged` stages (AE does the work).
2. New AE-auth endpoints:
   - `POST /v1/cases`: AE registers the case it discovered.
   - `POST /v1/hitl/{task_id}/decision`: AE reports the ServiceNow decision. This runs the existing advance / C4 logic.
   - HITL records get `external_ref` (sc_task number, approval sys_id, link).
3. Intune callback: recorded as an unverified notice only. No Intune read by Python.
4. In `ae` mode the mutating `/api/...` endpoints return 403: start case, intake scan, recheck, stage run, HITL decision, scenario.
   - Scenario/reset functions stay available only to a CLI script, `scripts/demo_data.ps1` (admin key), for preparing demo data before a session. That is test-data preparation, not offboarding execution.
5. Control Centre: all execution and mutation buttons removed.
   - The HITL queue becomes read-only: status, approver, and a link to the ServiceNow approval.
   - The Scenario page is removed, and the Workday request list is hidden.
   - The case view adds an AE request id and verification evidence per step.
6. Tests: new orchestrator tests for the guards and the new endpoints. Existing Python-executor tests stay (engine=python in tests).

---

## 7. Parameters (new, on the main file)

| Name | Kind | Secret | Default | Notes |
|---|---|---|---|---|
| P_AD_URL | config | no | http://127.0.0.1:5000 | Empty = Step 10 NOT_CONFIGURED |
| P_CyberArk_URL | config | no | http://127.0.0.1:8070 | Empty = CyberArk NOT_CONFIGURED |
| P_HITL_Approver_1 … _5 | config | no | [TODO] ServiceNow user names | One per checkpoint role |
| P_Intune_Callback_URL | config | no | (empty) | Empty = no callback; AE verifies by polling |
| P_Stage_Max_Retries / P_Stage_Retry_Seconds | config | no | 2 / 30 | Failed-stage retry |
| P_Async_Poll_Seconds / P_Async_Max_Polls | config | no | 3 / 40 | Purview and CPM waits |
| P_Employee_ID | runtime | no | – | Now optional in E2E: empty = scan Workday for pending exits |

Existing tokens and credentials are unchanged, and the shared simulator token covers AD and CyberArk too (to be confirmed while authoring). No secret goes in any file.

---

## 8. Result convention and error handling

- **Complete:** the stage or case finished.
- **Diverted:** HITL #1–#4 rejected, or a wait limit reached.
- **Failure:** a step failed after retries, reported to the orchestrator first (failure funnel).
- **Inside each file:** one Try/Catch region; the failing step name goes into the event.
- **Partial results are not failures:** non-critical partial results (a dynamic group, a policy-kept MFA factor, a licence retained under hold) are recorded as PARTIAL / RETAINED, as today.
- **Read-back mismatches are failures:** AD, CyberArk and the Entra block fail the stage, so it goes to ATTENTION and is retried.
- **Idempotency:**
  - Every platform write carries an idempotency key `<case>-<activity>-<object>`.
  - ServiceNow inserts are check-before-insert: ticket, KT approval, HITL task and approval.
  - Emails use send-once keys.

---

## 9. Test plan (after implementation)

1. **Static checks:** the validator on every file plus `--project` (cross-file references), seal, and the JS syntax and stub runs.
2. **Orchestrator:** pytest, including the new guard and endpoint tests.
3. **Live (Docker up, project published in AE):**
   - Single STAGE runs: W2_S4 (AD), W2_S1 (containment incl. CyberArk), W2_S1b with the unknown consumer on (expect HALTED), then off (expect HITL #5).
   - A full STAGE run for Rahul.
   - An E2E run for Rahul.
   - Negative runs: HITL rejected; device offline (PENDING → WAITING_EXTERNAL); an AD fault to check that the retry is idempotent.
4. **Evidence:** the existing `e2e_api_check.py` (31 read-backs) and `ui_check.cjs`, run after the AE-driven case, prove the platforms changed. Plus a check that the orchestrator log has **no** Python platform call.

---

## 10. Decisions (user, 16 Dec 2026)

1. **HITL approvers:** role users. `sfdemo.hr.partner` approves #1, #2 and #4; new demo users `sfdemo.it.asset` (#3) and `sfdemo.pam.owner` (#5) are added by the demo-data script. Configurable per checkpoint in AE.
2. **Demo-data reset:** CLI script `scripts/demo_data.ps1` (admin key). During the demo, human actions happen in each platform's own UI.
3. **Health pings (P8):** kept in the monitor (infrastructure health only).

## 11. Assumptions

- ServiceNow accepts `sysapproval_approver` on `sc_task` through the Table API, as it already does on `sc_req_item` for the KT approval. This will be checked on the PDI first.
- AE's Workflow Executor runs once per input row (used for per-operation polling). This will be checked against the Process Studio anatomy while authoring.
- The live AE tests need you to publish the regenerated project in Process Studio and to start Docker Desktop.


---

## 12. Implementation record (16 Dec 2026)

- Generator: `generator/defs_v2_shared.py` (registration, HITL request/wait, async wait, stage retry) and `generator/defs_v2_stages.py` (C04–C07, C09, C11–C15, D01, P01, P02, W2_S1b, W2_S1c, I01, W2_S3–W2_S6); `defs_stages.py` keeps W1_S1–W1_S3, C01–C03, C08, C10, C16, C17, W2_S1, W2_S2; `defs_main.py` is the v2 main file. Build: `py build.py <out_dir>`.
- Static checks on the build: JS syntax 318/318 scripts OK; script run on mock data: only the intended fail branches throw; AE validator `--project`: 42 files, 0 errors (warnings are the pass-all-parameters R8 pattern and one R12 size note on WF_Begin_Stage). Sealed: 42/42.
- Orchestrator: 56/56 tests pass, incl. the new `test_stage_hitl_check_asks_ae_to_read_servicenow`.
- **Not yet done:** live runs against the simulators, ServiceNow and the AE server (individual stages, full STAGE, E2E, negative paths). These need Docker Desktop running and the project published in Process Studio.
