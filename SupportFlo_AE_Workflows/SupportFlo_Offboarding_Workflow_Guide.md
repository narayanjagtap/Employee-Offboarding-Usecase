# SupportFlo Employee Offboarding — AutomationEdge Workflow Guide (Demo V1)

What every workflow in the `SupportFlo_Offboarding` Process Studio project does, what it needs, and what you should see
when it runs: in the Control Centre, in each system, and in the mailbox.

| | |
|---|---|
| Project | `ps-workspace\SupportFlo_Offboarding` (Process Studio 8.5.0) |
| Published workflow | **Offboarding_E2E_Orchestrator** (main file `Offboarding_E2E_Orchestrator.psp`) |
| Files | 1 process + 23 workflows, sealed (open and edit them in Process Studio) |
| Business baseline | `SupportFlo_Enterprise_Offboarding_Prototype_Design.md`; design plan `SupportFlo_Offboarding-design.md` |
| Demo persona | Rahul Mehta, **EMP-10482**, manager Anita, successor (New_Employee) from Workday |
| Status | Built 14 Dec, validated (0 errors), sealed. **Not yet run on the AE agent** — section 11 lists what to verify. **Behind the 15 Dec orchestrator changes** (AD simulator and extra Entra/M365 steps) — see section 14. |

---

## Contents

1. [Big picture](#1-big-picture)
2. [The two run modes](#2-the-two-run-modes)
3. [Files](#3-files)
4. [Parameters (the AE input form)](#4-parameters-the-ae-input-form)
5. [Shared workflows](#5-shared-workflows)
6. [Stage workflows — steps and expected output](#6-stage-workflows--steps-and-expected-output)
7. [HITL checkpoints](#7-hitl-checkpoints)
8. [Email templates T1–T6](#8-email-templates-t1t6)
9. [End-to-end expected result for Rahul](#9-end-to-end-expected-result-for-rahul)
10. [Errors, results and logging](#10-errors-results-and-logging)
11. [Setup checklist and first test plan](#11-setup-checklist-and-first-test-plan)
12. [Troubleshooting](#12-troubleshooting)
13. [Known limits](#13-known-limits)
14. [Gap against the current reference implementation (15 Dec)](#14-gap-against-the-current-reference-implementation-15-dec)

---

## 1. Big picture

```
            Workday sim        Entra ID sim     M365 / Purview sim    Intune sim     Payroll sim     ServiceNow (dev483544)
              :8040               :8030              :8020               :5001          :8060          real instance
                 \                  |                  |                   |              |               /
                  \_________________|______ AutomationEdge agent _________|______________|______________/
                                          (Offboarding_E2E_Orchestrator)
                                                     |  events, context, stage results, HITL polling
                                                     v
                                   SupportFlo Orchestrator :8000  ── mail catcher 127.0.0.1:2525
                                                     |
                                              Control Centre (UI)
```

- **AutomationEdge does the work.** Every call to Workday, Entra, M365/Purview, Intune, Payroll and ServiceNow is a step
  in these workflows.
- **The orchestrator keeps the case.** It stores the case context, receives every step as an event, owns the HITL tasks,
  and (in STAGE mode) decides which stage runs next.
- **The Control Centre shows it live.** Every step appears on the case's Execution timeline as it happens; HITL tasks
  appear in the Inbox; every email lands in the Mail inbox.
- **Workflow 1 = Steps 1–6** (intake, ticket, KT). **Workflow 2 = Steps 7–12** (containment, checks, settlement, close).
  The Control Centre labels every event with one of these two names.

---

## 2. The two run modes

The same published workflow runs in two modes, chosen by `P_Run_Mode`.

### STAGE mode — the orchestrator drives (normal demo)

Started by the orchestrator when a case's executor is **ae_staged**. Each AE run does exactly one stage:

```
START → Is STAGE mode? → SF_Current_Stage = P_Current_Step → WF_Begin_Stage
      → find the stage (9 checks) → WF_<stage> → WF_Report_Stage_Result → Complete
```

The orchestrator then decides what is next, so tracks run **in parallel** like the business design:

| When this finishes … | … with outcome | the orchestrator starts |
|---|---|---|
| W1_S1 Intake & Ticket | HITL_1 | **W2_S1 Containment immediately (T0, decision C1)**, and waits for HITL 1 |
| HITL 1 approved | — | W1_S2 KT Initiation |
| W2_S1 Containment | NEXT | W2_S4 Identity Final |
| HITL 2 approved | — | W1_S3 KT Approval Request |
| W1_S3 KT Approval Request | NEXT | W2_S2 KT Check |
| W2_S2 KT Check | NEXT | W2_S3 Device Handover |
| HITL 3 **and** HITL 4 approved | — | W2_S5 Settlement (decision C4) |
| W2_S5 Settlement | NEXT | W2_S6 Close |
| W2_S6 Close | NEXT | case CLOSED |
| any stage | HALTED_* / WAITING_* | re-checks the stage on its timer |

### E2E mode — one AE run does everything

Started by the orchestrator when the case executor is **ae_e2e** (or manually from AE with `P_Run_Mode=E2E`). The
process runs the stages **one after another** in this fixed order:

```
1 W1_S1 Intake & Ticket ......... expects HITL_1 → wait for HITL 1
2 W2_S1 Security Containment .... expects NEXT
3 W2_S4 Identity Final .......... expects HITL_4 → wait for HITL 4
4 W1_S2 KT Initiation ........... expects HITL_2 → wait for HITL 2
5 W1_S3 KT Approval Request ..... expects NEXT
6 W2_S2 KT Check ................ expects NEXT     (re-checks while HALTED_KT)
7 W2_S3 Device Handover ......... expects HITL_3 → wait for HITL 3 (re-checks while HALTED_DEVICE)
8 W2_S5 Settlement .............. expects NEXT     (re-checks while HALTED_FINANCE / HALTED_PAYMENT_VERIFICATION)
9 W2_S6 Close ................... expects NEXT → run ends Complete
```

For every stage the process does: **set stage → Begin → run stage → Report → compare the outcome**:

| Outcome reported | What the E2E process does next |
|---|---|
| the expected one (NEXT or HITL_n) | NEXT → next stage; HITL_n → wait for the decision (section 7) |
| `HALTED_*` or `WAITING_NOTICE_PERIOD` | `WF_Recheck_Wait` (default 30 s), then runs the **same stage again** |
| re-check limit reached | ends **Diverted** — "Re-check limit reached while …" |
| HITL rejected / timed out | ends **Diverted** — "HITL decision REJECTED/TIMEOUT" |
| `FAILED` | ends **Failure** with the stage and error |

> Because E2E is one sequence, the KT track (rows 4–6) only starts after HITL 4 is approved. In STAGE mode those
> tracks overlap. Use STAGE mode when you want to show the parallel tracks; E2E when you want one AE run to show.

---

## 3. Files

| File | Called by | Job |
|---|---|---|
| **Offboarding_E2E_Orchestrator.psp** | AE (published) | Input form; STAGE dispatch or the E2E sequence |
| WF_Begin_Stage.psw | main | Register the stage run, load the case into variables |
| WF_Report_Stage_Result.psw | main | Send the stage outcome to the orchestrator |
| WF_Send_Template_Email.psw | stages | The six email templates, send once, log the send |
| WF_Wait_For_HITL.psw | main (E2E) | Wait for a Control Centre decision |
| WF_Recheck_Wait.psw | main (E2E) | Wait and count re-checks |
| WF_W1_S1_Intake_Ticket.psw | main | Steps 1–3 |
| WF_W1_S2_KT_Initiation.psw | main | Steps 4–5 |
| WF_W1_S3_KT_Approval_Request.psw | main | Step 6 |
| WF_W2_S1_Security_Containment.psw | main | Step 8 runner → the nine files below |
| WF_W2_S1a_Entra_Sign_In_Block.psw … WF_W2_S1i_Containment_Summary.psw | W2_S1 | Step 8 parts a–i |
| WF_W2_S2_KT_Check.psw | main | Step 7 |
| WF_W2_S3_Device_Handover.psw | main | Step 9 |
| WF_W2_S4_Identity_Final.psw | main | Step 10 |
| WF_W2_S5_Settlement.psw | main | Step 11 |
| WF_W2_S6_Close.psw | main | Step 12 |

Every file has a note on its canvas (About / Params / Output / Errors) that repeats its part of this guide.

---

## 4. Parameters (the AE input form)

All are on the main process; children inherit them.

### Sent by the orchestrator at every launch

| Parameter | Example | Meaning |
|---|---|---|
| `P_Run_Mode` | `STAGE` / `E2E` | Which mode (default E2E) |
| `P_Case_ID` | `OFF-10482-5407` | SupportFlo case |
| `P_Run_ID` | `run-…` | Stage run (STAGE mode only) |
| `P_Current_Step` | `W2_S2_KT_Check` | Stage to run (STAGE mode only) |
| `P_Employee_ID` | `EMP-10482` | Employee |
| `P_Exit_ID` | `exit-2026-482` | Approved Workday exit |
| `P_Ticket_Number` / `P_Ticket_Sys_ID` | `RITM0010002` / sys_id | Ticket, once created |

### Configuration — set once in AE

| Parameter | Default | Set to |
|---|---|---|
| `P_Orchestrator_BaseURL` | http://127.0.0.1:8000 | keep |
| `P_Orchestrator_Token` 🔒 | — | `ORCH_API_TOKEN` from `SupportFlo_Orchestrator\.env` |
| `P_Sim_Token` 🔒 | — | `SIM_SHARED_DEMO_TOKEN` from the same file |
| `P_Workday_URL`, `P_Entra_URL`, `P_M365_URL`, `P_Intune_URL`, `P_Payroll_URL` | :8040, :8030, :8020, :5001, :8060 | keep |
| `P_Payroll_HR_Client` (Credential) 🔒 | — | Username `workday-hr-source`, Password = its client secret |
| `P_SN_Instance_URL` | https://dev483544.service-now.com | keep |
| `P_SN_Credential` (Credential) 🔒 | — | ServiceNow user / password |
| `P_SN_Ticket_Table` | sc_req_item | keep |
| `P_SMTP_Credential` (Credential) | — | Parameter1 `127.0.0.1`, Parameter2 `2525` |
| `P_Mail_From` | offboarding@demo-enterprise.example | keep |
| `P_Recheck_Seconds` / `P_Max_Rechecks` | 30 / 480 | E2E re-check loop (480 × 30 s = 4 h) |
| `P_HITL_Poll_Seconds` / `P_HITL_Max_Polls` | 15 / 2880 | E2E HITL wait (2880 × 15 s = 12 h) |

🔒 = secret; no value is stored in any workflow file.

---

## 5. Shared workflows

### 5.1 WF_Begin_Stage — before every stage

| # | Step | Expected output |
|---|---|---|
| 1 | POST `/v1/cases/{case}/stage-runs` with the stage | a run id (in STAGE mode, the run the orchestrator already opened) |
| 2 | GET `/v1/cases/{case}/context` | the case details |
| 3 | Save as global variables `SF_<Key>` | Employee_Name, Personal_Email, Manager_Email, Ticket_Sys_ID, Clearance_ID, … (36 keys) |
| 4 | Reset `SF_Outcome = FAILED`, `SF_Stage_Failed = N` | a stage that ends without reporting counts as failed |
| 5 | Event **"AE stage workflow started"** (STARTED) | first line of the stage on the Execution timeline |

### 5.2 WF_Report_Stage_Result — after every stage

Posts `{outcome, hitl:{payload} | detail}` to `/v1/stage-runs/{run}/result`. With `P_Force_Outcome=FAILED` it reports a
failure (used by the main process when Begin or a wait fails).

**Expected:** the Control Centre shows **"Stage result – <OUTCOME>"** (SUCCESS / HALTED / FAILED), the case track
updates (section 9), and for HITL_n the review task appears in the Inbox.

### 5.3 WF_Send_Template_Email

| Param | Meaning |
|---|---|
| `P_Template_ID` | T1_… to T6_… |
| `P_Once_Key` / `P_Once_Value` | optional "send once": skip if the case context already has key = value |

Steps: read the case → **already sent?** → pick the template (Switch/Case) → fill placeholders → **Mail** (SMTP) →
event → save the once-key.

**Expected:**
- New situation → mail in the Control Centre Mail inbox, linked to the case, plus event
  **"Send email T2 (Kt Initiation)"** with *To … ; CC …* (SUCCESS).
- Same situation again (re-check) → no mail, event **SKIPPED** "Already sent for this situation".
- Unknown template id → FAILED (programming error, not expected in normal runs).

### 5.4 WF_Wait_For_HITL (E2E only)

Gets (or creates) the task for checkpoint *n*, logs **"HITL #n – <title>" WAITING**, then polls every
`P_HITL_Poll_Seconds`. Ends with `SF_HITL_Decision` = **APPROVED**, **REJECTED** or **TIMEOUT** and logs
**"HITL #n decision seen by AE"**.

### 5.5 WF_Recheck_Wait (E2E only)

Waits `P_Recheck_Seconds`, counts the attempt, logs **"Re-check <stage>" — "Re-check 3 of 480 after 30 s"** (INFO), and
sets `SF_Recheck_Exhausted = Y` once the count passes `P_Max_Rechecks`.

---

## 6. Stage workflows — steps and expected output

Conventions for every stage:
- Each row in "Steps" is one event on the Control Centre timeline (Step_Name in **bold**), with its system.
- **Outcome** = what the stage reports. **Context saved** = keys written to the case (shown on the case page).
- All work happens inside one Try/Catch; any failure → see section 10.

### 6.1 W1_S1 Intake & Ticket — Steps 1–3 (Workflow 1)

| # | Step | System | What happens |
|---|---|---|---|
| 1 | **Step 1 – Fetch offboarding request** | Workday | Reads approved exits for the employee and picks `P_Exit_ID`. Detail: "Rahul Mehta \| exit EFFECTIVE \| last day …" |
| 2 | Save context | Orchestrator | Employee, manager, HR, successor, personal email, dates |
| 3 | **Step 2 – Notice period filter** | Workday | Complete → SUCCESS. Not complete → HALTED "…will be re-evaluated (decision C2)" |
| 4a | *(not complete)* **Send email T1** | SMTP | Once per case (`T1_Sent`) |
| 4b | *(complete)* **Step 3a – Duplicate ticket check** | ServiceNow | Looks for an active RITM with `correlation_id = case id` |
| 5 | *(none found)* create `sc_request` + **Step 3b – Create offboarding ticket** | ServiceNow | RITM under the request: short description "Employee offboarding – Rahul Mehta (EMP-10482)", employee details in the description, `correlation_display = SF-DEMO`, catalog item "Employee Offboarding (SupportFlo Demo)", first work note |
| 6 | **Update Workday offboarding status** | Workday | `IN_PROGRESS` with the ticket number (idempotent) |
| 7 | **HITL #1 – Post-ticket creation review** | Control Centre | WAITING |

| Outcome | When | Control Centre |
|---|---|---|
| **HITL_1** | ticket exists or was created | Continuity track **TICKET_REVIEW**; Inbox task "Post-ticket creation review" (ticket number, link, employee summary) |
| **WAITING_NOTICE_PERIOD** | notice period not complete | Case status **WAITING_NOTICE_PERIOD**; T1 in the Mail inbox |

**Context saved:** all Workday fields, `Ticket_Number`, `Ticket_Sys_ID` (also shown in the case header), `T1_Sent`.
**Re-running is safe:** the duplicate check reuses the open ticket; Workday status uses an idempotency key.

### 6.2 W1_S2 KT Initiation — Steps 4–5

| # | Step | System |
|---|---|---|
| 1 | **Step 4 – Fetch ticket details** — "RITM… (state …)" | ServiceNow |
| 2 | **Send email T2 (Kt Initiation)** — to Rahul and the successor, CC HR and manager | SMTP |
| 3 | **ServiceNow work note** — "KT initiation email (Template 2) sent to …" | ServiceNow |
| 4 | **HITL #2 – KT sessions scheduled / acknowledged** | Control Centre |

**Outcome HITL_2** → Continuity **KT_INITIATED**; Inbox task with ticket, employee, successor, last working day.

### 6.3 W1_S3 KT Approval Request — Step 6

| # | Step | System |
|---|---|---|
| 1 | Existing approval on the RITM? (`sysapproval_approver`, `sysapproval = ticket`) | ServiceNow |
| 2 | None → find the manager user by email → create the approval: state *requested*, comment "Please approve Knowledge Transfer completion for Rahul Mehta to …" — **Step 6 – Create manager KT approval** | ServiceNow |
| 3 | **Set ticket state – Awaiting KT Approval** — RITM state 2, approval *requested*, work note "Workflow 1 complete; handed over to Workflow 2." | ServiceNow |

**Outcome NEXT** → Continuity **AWAITING_KT_APPROVAL**. The manager now sees the approval in ServiceNow
(My Approvals). **Context saved:** `KT_Approval_Sys_ID`. Requires a ServiceNow user whose email = Manager_Email
(created by the ServiceNow demo setup); otherwise FAILED with that message.

### 6.4 W2_S1 Security Containment — Step 8 (Workflow 2)

Runs at T0 (decision C1): it does not wait for KT. The runner calls nine parts in order.

| Part | Steps on the timeline | System | Expected result for Rahul | Fails the stage? |
|---|---|---|---|---|
| a Sign-in block | **Entra – Resolve account**, **Entra – Revoke sign-in sessions**, **Entra – Block sign-in (accountEnabled=false)** | Entra ID | Sessions revoked; sign-in blocked | Yes |
| b Roles | **Entra – Remove directory roles & PIM assignments** — "Removed n: … \| Not removed: …" | Entra ID | Active and eligible roles removed; anything the directory refuses (e.g. group-inherited) listed as *Not removed* → PARTIAL | Yes, if the list call fails |
| c MFA | **Entra – Revoke MFA methods** — secondary phone first, password untouched | Entra ID | Methods removed; ones kept by policy listed → PARTIAL | Yes, if the list call fails |
| d Preservation | **Purview – Check legal holds**, **Purview – Apply retention / preserve mailbox**, **… onedrive** | Purview | Holds listed; mailbox + OneDrive under RET-OFFBOARDING-7Y | Yes |
| e Delegation | **M365 – Remove mailbox delegates & forwarding**, **M365 – Delegate onedrive / team / sharepoint site to manager** | M365 | Delegation removed; content handed to the manager | No — failures logged FAILED, stage continues |
| f Licences | **Purview – Verify preservation (read-back)**, **M365 – Reclaim licences** | M365 / Purview | Licences reclaimed; with a legal hold → **RETAINED** "Retained by policy (decision C3)" | Yes, if the list call fails |
| g Devices | **Intune – remoteLock \<device\>** (corporate) / **Intune – retire \<device\>** (BYOD), **Intune – Device actions summary** | Intune | Lock / retire queued or done; offline device → PENDING. Never a wipe | No — per device |
| h Finance | **Payroll – Relay approved exit (HR event)**, **Payroll – Open finance clearance** | Payroll | Clearance opened (finance starts at T0) | No — logged |
| i Summary | **ServiceNow work note** "Access revocation complete (Step 8) …" | ServiceNow | Summary on the ticket | Stage → FAILED if a, b, c, d or f failed |

**Outcome NEXT** → Security track **CONTAINED**, Finance track **CLEARANCE_OPEN**.
**Context saved:** `Entra_Account_ID`, `Entra_UPN`, `Entra_Roles_Removed/Blocked`, `Entra_MFA_Removed/Blocked`,
`Purview_Holds`, `Purview_All_Verified`, `Licences_Reclaimed/Retained`, `Intune_Summary`, `Clearance_ID`,
`Security_Summary` (shown to the HITL 4 reviewer). All calls carry idempotency keys, so a re-run does not repeat changes.

### 6.5 W2_S2 KT Check — Step 7

| Manager approval in ServiceNow | Steps | Outcome |
|---|---|---|
| **approved** | **Step 7 – Fetch manager KT approval**, work note "KT Approved by Manager." | **NEXT** → Continuity **KT_APPROVED** |
| requested / rejected / none | same fetch, **Send email T3** (once per approval state), work note "Halted – KT Not Approved …", **KT gate** HALTED "security containment is not affected (C1)" | **HALTED_KT** → Continuity **HALTED_KT_NOT_APPROVED**, re-checked |

**Context saved:** `KT_Status` (APPROVED / REQUESTED / REJECTED), `T3_Sent_For`.
**To move on in the demo:** approve the KT approval in ServiceNow; the next re-check reports NEXT.

### 6.6 W2_S3 Device Handover — Step 9

| # | Step | System |
|---|---|---|
| 1 | **Step 9 – Fetch assigned assets** — assets tagged `SFD-10482*` in `alm_hardware` | ServiceNow |
| 2 | **Intune – Device state cross-check** — "Laptop: retired / offline; …" (information) | Intune |

| Assets | Steps | Outcome |
|---|---|---|
| any not *Retired / In stock* (install_status ≠ 6, 7) | save Pending_Devices, **Send email T4** to the personal email (once per pending list), work note "Pending Device Handover: …" | **HALTED_DEVICE** → Devices **PENDING_HANDOVER**, re-checked |
| all returned | work note "IT Devices Verified as Returned.", **HITL #3** | **HITL_3** → Devices **RETURNED_INSPECTION**; Inbox task with the asset list and checklist (laptop condition, charger, ID badge, damage) |

**To move on in the demo:** set the assets to *In stock* / *Retired* in ServiceNow.

### 6.7 W2_S4 Identity Final — Step 10

| # | Step | System | Status |
|---|---|---|---|
| 1 | **Step 10 – Deactivate on-prem AD account** | Active Directory | **NOT_CONFIGURED** — the AE build predates the AD simulator (section 14); the risk of AD sync re-enabling cloud sign-in is flagged for the reviewer |
| 2 | **Entra – Verify containment (read-back)** — "sign_in_allowed=false lifecycle=…" | Entra ID | SUCCESS |
| 3 | work note (sign-in verified blocked, or a WARNING if not) | ServiceNow | SUCCESS |
| 4 | **HITL #4 – Pre-settlement HR & payroll clearance** | Control Centre | WAITING |

**Outcome HITL_4** → Identity **VERIFIED_AD_NOT_CONFIGURED**; Inbox task shows sign-in state, AD coverage, the security
summary, device status and clearance id. **Context saved:** `Identity_Verified`.

### 6.8 W2_S5 Settlement — Step 11 (only after HITL 3 and HITL 4, decision C4)

**Step 11 – Check final payment status** reads the Payroll final-pay summary and saves `Final_Payment_Status`,
`Pending_Amount` (currency + amount, e.g. "INR 123,456.50"), `Clearance_ID`, `Payment_Transaction_ID`.

| Payroll state | Steps | Outcome → Finance track |
|---|---|---|
| **PAID** | **Send email T5**, work note "Final payment completed and verified. Payment_Transaction_ID …" | **NEXT** → **PAID_VERIFIED** |
| **READY_FOR_FINAL_PAY** | **Pay Remaining Amount (Payroll portal action, API path)**, save the transaction id, work note "Final pay submitted …" | **HALTED_PAYMENT_VERIFICATION** → **PAYMENT_SUBMITTED** (re-check until PAID) |
| **FINAL_PAY_\*** (in progress) | **Payment verification** HALTED | **HALTED_PAYMENT_VERIFICATION** |
| anything else | **Finance clearance gate** HALTED with the blocking reason | **HALTED_FINANCE** → **AWAITING_PAYROLL_APPROVALS** |

The usual sequence is: HALTED_FINANCE (approvals pending in Payroll) → HALTED_PAYMENT_VERIFICATION (paid, awaiting
partner confirmation) → NEXT with T5. The payment is simulated — no money moves.

### 6.9 W2_S6 Close — Step 12

| # | Step | System |
|---|---|---|
| 1 | Close the RITM: state **3 (Closed Complete)**, work note "Offboarding completed by SupportFlo Demo V1." | ServiceNow |
| 2 | **Step 12a – Close ticket (Closed Complete)** (read-back) | ServiceNow |
| 3 | Close the parent `sc_request` (closed_complete) | ServiceNow |
| 4 | **Step 12b – Workday Offboarding_Status = Completed** | Workday |
| 5 | **Send email T6** | SMTP |

**Outcome NEXT** → Closure **CLOSED**; the case becomes **CLOSED** ("Case closed – All tracks complete").

---

## 7. HITL checkpoints

| # | Title | Reviewer | Opened by | Evidence shown | After **Approve** |
|---|---|---|---|---|---|
| 1 | Post-ticket creation review | HR / IT Coordinator | W1_S1 | ticket number + link, employee summary | KT Initiation (W1_S2) |
| 2 | KT sessions scheduled / acknowledged | HR / Coordinator | W1_S2 | ticket, employee, successor, last day | KT Approval Request (W1_S3) |
| 3 | Physical device inspection sign-off | IT Asset Admin | W2_S3 | asset list, inspection checklist | Settlement, once HITL 4 is also approved |
| 4 | Pre-settlement HR & payroll clearance | HR / Payroll Officer | W2_S4 | Entra sign-in state, AD NOT_CONFIGURED, security summary, devices, clearance | Settlement, once HITL 3 is also approved |

Decisions are made in the Control Centre **Inbox** (Approve / Reject with a comment). **Reject** → the case needs
attention (STAGE) or the AE run ends Diverted (E2E). Security containment is never undone by a rejection.

---

## 8. Email templates T1–T6

All sent from `offboarding@demo-enterprise.example` through the mail catcher (127.0.0.1:2525); nothing leaves the
laptop. The text is identical to `SupportFlo_Orchestrator\app\templates.py`.

| ID | Sent by | When | To | CC | Subject | Sent once per |
|---|---|---|---|---|---|---|
| T1 | W1_S1 | Notice period not complete | Rahul (work) | HR, manager | Action Required: Notice Period Not Completed – Rahul Mehta (EMP-10482) | case |
| T2 | W1_S2 | KT starts | Rahul, successor | HR, manager | Knowledge Transfer (KT) Initiation – Rahul Mehta \| Ticket #RITM… | stage run |
| T3 | W2_S2 | KT not approved | Rahul, successor | manager, HR | Action Required: Knowledge Transfer (KT) Not Completed – … | approval state |
| T4 | W2_S3 | Devices pending | Rahul (**personal**) | manager, HR | Action Required: Company Device Handover Pending – … | pending device list |
| T5 | W2_S5 | Final pay PAID | Rahul (personal) | HR | Final Settlement Payment Completed Successfully – … | case |
| T6 | W2_S6 | Case closed | Rahul (personal) | HR, manager | Offboarding Process Completed Successfully – Thank You, Rahul Mehta! | stage run |

From T4 on, mail goes to the **personal** address because the corporate mailbox is already contained (Step 8).
AE mail carries no SupportFlo headers; the mail catcher links it to the case by the ticket number or employee id in
the subject/body and recognises the template by its subject.

---

## 9. End-to-end expected result for Rahul

### Control Centre case tracks

| Track | Values during the run | Final |
|---|---|---|
| Continuity (KT) | TICKET_REVIEW → KT_INITIATED → AWAITING_KT_APPROVAL → (HALTED_KT_NOT_APPROVED) → KT_APPROVED | KT_APPROVED |
| Security | → CONTAINED | CONTAINED |
| Identity | → VERIFIED_AD_NOT_CONFIGURED | VERIFIED_AD_NOT_CONFIGURED |
| Devices | (PENDING_HANDOVER) → RETURNED_INSPECTION | RETURNED_INSPECTION |
| Finance | CLEARANCE_OPEN → (AWAITING_PAYROLL_APPROVALS) → (PAYMENT_SUBMITTED) → PAID_VERIFIED | PAID_VERIFIED |
| Closure | → CLOSED | CLOSED |

Case status moves between RUNNING, AWAITING_REVIEW (HITL pending), HALTED (a gate is waiting) and ends **CLOSED**.

### State in each system at the end

| System | Expected final state |
|---|---|
| **Workday** | Exit offboarding status **COMPLETED** (passed through IN_PROGRESS) with the ticket number |
| **ServiceNow** | RITM **Closed Complete**, parent request closed; manager approval *approved*; work notes for Steps 3, 5, 6, 7, 8, 9, 10, 11, 12; assets returned |
| **Entra ID** | Sign-in blocked, sessions revoked, roles/PIM removed (blocked ones listed), MFA removed except policy-kept methods |
| **M365 / Purview** | Mailbox + OneDrive preserved (RET-OFFBOARDING-7Y), delegation removed, content transferred to the manager, licences reclaimed or **RETAINED** under legal hold |
| **Intune** | Corporate devices locked, BYOD retired (no wipe) |
| **Payroll** | Clearance opened at T0; final pay **PAID** with a transaction id |
| **Mail inbox** | T2, T6 always; T1, T3, T4 only if those gates were hit; T5 when paid — each once |
| **AE** | STAGE: one Complete request per stage run. E2E: one request ending **Complete** |

### What a typical timeline looks like (abridged)

```
AE stage workflow started                 AutomationEdge   STARTED   W1_S1_Intake_Ticket
Step 1 - Fetch offboarding request        Workday          SUCCESS   Rahul Mehta | exit EFFECTIVE | last day 2026-12-11
Step 2 - Notice period filter             Workday          SUCCESS   Notice period completed (exit effective)
Step 3a - Duplicate ticket check          ServiceNow       SUCCESS   No open ticket
Step 3b - Create offboarding ticket       ServiceNow       SUCCESS   Created RITM00100xx (sc_req_item under REQ00100xx)
Update Workday offboarding status         Workday          SUCCESS   IN_PROGRESS
HITL #1 - Post-ticket creation review     Control Centre   WAITING
Stage result - HITL_1                     Orchestrator     SUCCESS
AE stage workflow started                 AutomationEdge   STARTED   W2_S1_Security_Containment
Entra - Block sign-in (accountEnabled=false)  Entra ID     SUCCESS
M365 - Reclaim licences                   M365             RETAINED  Retained by policy (decision C3): …
Intune - remoteLock <laptop>              Intune           PENDING   PENDING - device offline
…
Step 12b - Workday Offboarding_Status = Completed  Workday  SUCCESS
Send email T6 (Offboarding Completed)     SMTP             SUCCESS
Case closed                               Orchestrator     SUCCESS   All tracks complete
```

---

## 10. Errors, results and logging

### Structured log (every event)

`case_id, run_id, Workflow_Name, stage, Step_Name, System, HITL_Stage, Status, detail, Error_Details, Employee_ID,
Ticket_Number`, plus the orchestrator timestamp. Status values: STARTED, SUCCESS, PARTIAL, RETAINED, PENDING, SKIPPED,
WAITING, HALTED, NOT_CONFIGURED, INFO, FAILED.

### When a step fails

1. The stage's Catch records the error and the failing step name.
2. Event **"<failing step>"** with Status **FAILED**, System AutomationEdge, and the error text (HTTP code + first part
   of the response, never a secret).
3. Outcome **FAILED** is reported → stage run FAILED, case status **ATTENTION**; the Control Centre offers **Retry**.
4. The AE request ends **Failure** (stage workflow result) — STAGE mode; in E2E the run ends Failure after reporting.

Failures in the shared steps (Begin, waits) go to `EWF_Report_Failure` (reports FAILED) → Failure. If the orchestrator
itself cannot be reached, the AE request fails and the orchestrator shows the stage as still running — see section 12.

### AE workflow result

| Result | Meaning |
|---|---|
| **Complete** | STAGE: the stage reported its outcome (including HITL_n / HALTED_*). E2E: case closed |
| **Diverted** | E2E: HITL rejected or timed out, or the re-check limit reached |
| **Failure** | A step failed (already reported to the orchestrator), or Begin/Report failed |

---

## 11. Setup checklist and first test plan

**Before the first run**
- [ ] Docker stack up: Workday :8040 (console :3040), Entra :8030, M365/Purview :8020, Intune :5001, Payroll :8060
- [ ] Orchestrator :8000 running (mail catcher :2525); Control Centre opens
- [ ] ServiceNow demo setup done (catalog item, manager user, `SFD-10482*` assets)
- [ ] Workday: exit for EMP-10482 started and approved (hr.partner → manager.anita → hr.partner)
- [ ] AE: project published as **Offboarding_E2E_Orchestrator**; tokens and the three credentials set (section 4)
- [ ] AE agent `Narayan@LAPTOP-I5HPCQ9R` Running and assigned to the workflow

**First runs (in this order)**

| # | Test | Pass when |
|---|---|---|
| 1 | STAGE `W2_S4_Identity_Final` on Rahul's case (read-mostly) | Events appear; AD NOT_CONFIGURED; HITL 4 task in the Inbox; AE request Complete |
| 2 | STAGE `W1_S2_KT_Initiation` | T2 in the Mail inbox linked to the case; work note on the RITM; HITL 2 task |
| 3 | Full STAGE run from a fresh case | All tracks reach their final values (section 9) |
| 4 | E2E run (`P_Run_Mode=E2E`) | One AE request; HITL waits resume after Approve; ends Complete |

Not verified yet: Process Studio's handling of the Mail step from a credential, the ServiceNow Insert/Update steps
against dev483544, and the AE workflow-status REST call. These are covered by tests 1–3.

---

## 12. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Control Centre: "AE execute … rejected: InvalidWorkflowConfiguration" | Workflow not published under the exact name | Publish as `Offboarding_E2E_Orchestrator` (or set `AE_WORKFLOW_NAME`) |
| AE request queued, nothing runs | Agent not running / not assigned | Start the agent; assign the workflow |
| First event fails "Register stage run: HTTP 401" | Wrong `P_Orchestrator_Token` | Copy `ORCH_API_TOKEN` again |
| Simulator steps fail with HTTP 401 | Wrong `P_Sim_Token` | Copy `SIM_SHARED_DEMO_TOKEN` again |
| ServiceNow steps fail | `P_SN_Credential` wrong or PDI asleep | Wake the instance; re-enter the credential |
| "no ServiceNow user with email …" / "no assets tagged SFD-…" | Demo setup missing | Run the ServiceNow demo setup |
| "Workday exit … is not approved or not found" | Exit not approved, or a different exit id | Finish the Workday approvals; start a new case |
| Mail not in the inbox | SMTP credential wrong, or catcher down | Parameter1 127.0.0.1 / Parameter2 2525; orchestrator running |
| Mail in the inbox but not linked to the case | Subject has no ticket/employee id matching a case | Check the case's ticket number |
| Stage shows RUNNING forever | AE run died before reporting | Check the AE request log; use Retry in the Control Centre |
| Gate never clears | The condition is still true in the source system | Approve KT in ServiceNow / return assets / complete Payroll approvals |

---

## 13. Known limits

- **AD:** the AE build records Step 10 as NOT_CONFIGURED. Since 15 Dec an AD simulator (:5000) is part of Demo V1 and
  the orchestrator's own Step 10 uses it — see section 14.
- **E2E is sequential** (section 2); STAGE mode shows the parallel tracks.
- **Re-check limit is per E2E run**, counted across all stages, not per stage.
- **Empty lists:** if Entra/M365/Intune returns no items for a list (e.g. no devices), that part logs a summary with
  nothing removed; preservation and delegation log nothing at all.
- **Payroll HR event / clearance / M365 delegation / Intune commands** are logged but do not fail the stage, matching
  the reference implementation; Entra, Purview preservation and licence listing do.
- **Payments are simulated.** No money moves; T5 says so.
- **Editing:** files are sealed. Open them in Process Studio, or ask for a regenerate from the generator so the change
  stays repeatable.

---

## 14. Gap against the current reference implementation (15 Dec)

The AE workflows were generated on 14 Dec from `SupportFlo_Orchestrator\app\stages.py` as it was then. On 15 Dec the
demo gained an **AD simulator** (port 5000) and the reference stages gained more steps. The Python executor does these;
**the AE workflows do not yet**:

| Stage | Missing in AE | Effect in an AE run |
|---|---|---|
| W2_S4 (Step 10) | Discover AD accounts by worker id, disable each, move to *OU=Disabled Users*, read back and fail on a mismatch (`P_AD_BASEURL`) | Step 10 shows NOT_CONFIGURED instead of real AD deactivation |
| W2_S1 (Step 8) | Entra: remove **group memberships**, remove **enterprise app (SSO) assignments**, move the **sponsor of guest** accounts to the manager | Those Entra objects stay assigned |
| W2_S1 (Step 8) | M365: **cancel recurring meetings** organised by the leaver + read-back | Meetings stay on calendars |
| W2_S1 (Step 8) | Purview: wait on the **preservation operation** before reading back | Read-back may show PARTIAL if preservation is still running |
| W2_S1 (Step 8) | Intune: completion confirmed by **callback + independent read** | AE logs the command's immediate status (PENDING / COMPLETED) |

Everything else (Steps 1–7, 9, 11, 12, HITL, emails, logging) matches. All simulator ports are still published on
127.0.0.1, so the parameter defaults remain correct with the Docker stack; the AD simulator would add one parameter
(`P_AD_URL`, default http://127.0.0.1:5000).

To close the gap: regenerate the affected workflows (W2_S4, the W2_S1 parts) from the generator, re-validate and
re-seal, then republish. Until then, run the demo's Step 8 and Step 10 with the Python executor if those parts must be
shown, or present them as AE-covered with the limits above.
