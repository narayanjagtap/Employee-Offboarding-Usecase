# SupportFlo offboarding demo: presenter runbook

How to start the demo, run Rahul Mehta's offboarding end to end, and show **in each system's own UI** what every step
did. Business baseline: `docs/MainDocument/SupportFlo_Enterprise_Offboarding_Prototype_Design.md`. Architecture:
`docs/SupportFlo_Demo_V1_Architecture.md`.

All people and data are synthetic. Nothing here touches a real employee or a real Microsoft, Workday or payroll system.
ServiceNow is the real developer instance.

## 1. Start (about 2 minutes)

Double-click **`start_demo.bat`** in the project root, or run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_demo.ps1 -Open
```

It starts Docker Desktop if needed, creates the shared Docker network `supportflo-demo`, and runs `docker compose up -d`
for **all seven** projects: Workday, Entra ID, Payroll, M365 + Purview, Intune, Active Directory and the Orchestrator +
Control Centre. It waits until all eight health checks pass, then opens the Control Centre. Logs are written to `.demo_logs\`.

- Every service runs in its own container with a named data volume. The orchestrator reaches the simulators by service
  name (`workday-backend`, `entra-sim-api`, `m365-sim`, `intune-sim`, `payroll-sim`, `ad-sim`). Browser links, the
  AutomationEdge agent and the check scripts still use `127.0.0.1` and the same ports (mail catcher: 127.0.0.1:2525).
- After you change code in any simulator or the orchestrator, start with `-Build` to rebuild the images.
- To stop: `.\stop_demo.ps1` runs `docker compose stop` in all seven folders; containers and data are kept (never `down -v`).
- Fallback: `.\start_demo.ps1 -Local` runs M365, Intune, AD and the Orchestrator in their `.venv` instead (it stops their
  containers first). They then use the data files in their own folders, not the Docker volumes.
- The first Docker start copied the local data of those four services into their volumes once
  (`scripts\docker_import_local_data.ps1`, marker `/data/.imported`); the local files were not changed.

## 2. Where everything is

| System | Portal | Sign in | Shows in the demo |
|---|---|---|---|
| **SupportFlo Control Centre** | http://127.0.0.1:8000 | none | Case, 12 steps, 4 HITL points, live timeline, inbox, links to every portal |
| Workday (HR source) | http://127.0.0.1:3040 | `hr.partner`, `manager.anita`, `scenario.admin`. Passwords are the `WD_CONSOLE_*` values in `SupportFlo_Orchestrator\.env` | Termination `exit-2026-482`, approvals, **SupportFlo offboarding** card (status + ticket written by Steps 3 and 12) |
| Microsoft Entra ID | http://127.0.0.1:8030/ui | client `sf-contoso-client`, secret `simsec-contoso-dev-001` (synthetic dev seed) | Rahul: **Sign-In Blocked**, sessions, roles/PIM removed, MFA removed (one kept by policy), audit log tagged with the case id |
| M365 + Purview | http://127.0.0.1:8020/ui | `sim.admin` / `DemoPass!2026` (dev default) | Legal hold, preservation VERIFIED, delegates and forwarding removed, owners moved to Anita, licences **retained by the hold**, case activity |
| Intune | http://127.0.0.1:5001 | none | Rahul's 2 devices (found by worker id), laptop lock **PENDING** until check-in, BYOD phone retired (personal data kept), command queue with case id and callback status |
| Active Directory (on-prem) | http://127.0.0.1:5000/#offboarding | none | `rmehta` + `rmehta-admin`: disabled (UAC 514), groups removed, moved to the Disabled Users OU; same-name `rmehta2` untouched; audit `#audit/<case id>` |
| CyberArk PAM | http://127.0.0.1:8070/ui | `pam.admin` / `DemoPass!2026` | Vault users disabled, PSM session ended, safe memberships removed, **consumer map** of svc-monitoring, CPM rotation + dependents, audit by case id |
| Payroll | http://127.0.0.1:8060/ui/ | `REV-PAY-01`, `REV-FIN-01`, `REV-HR-01`, `REV-PAYOPS-01`, `SIM-ADMIN` / `DemoPass!2026` | Clearance case, approvals, **Final pay** screen (Step 11), verification |
| ServiceNow (real) | link from the case page | instance account | RITM ticket, work notes, manager KT approval, 5 hardware assets |

You never need to remember a URL during the demo. On the case page, the **See it in each system** card and the
**Open … ↗** chip on every timeline row open the exact record that a step changed, in that system's own UI. They are
links only and never change anything. The **Systems** page lists every portal with its sign-in hint.

Tip: before the demo, sign in once to Workday, Entra, M365 and Payroll in the same browser. Their sessions then stay
open and the deep links land directly on the record.

## 3. Prepare a clean run (before the audience arrives)

1. Control Centre → **Demo controls** → **Reset everything**. This resets all five simulators, re-creates Rahul's
   approved and effective Workday exit, closes old demo tickets in ServiceNow and re-issues his assets.
   Untick "notice period complete" if you want to show the notice-period filter (Template 1) first.
2. First time on a new ServiceNow instance only: **Demo controls** → **ServiceNow setup**.
3. **Systems** page: all six systems should be green, and AutomationEdge should show *authenticated*.

## 4. Talk track: run the case and prove each step

Start the case: **Dashboard** → *Start case* for EMP-10482. Choose the executor: `python` (built-in reference
executor), or `ae_e2e` / `ae_staged` (AutomationEdge workflows).

| # | What SupportFlo does | Where to prove it (open from the timeline row) |
|---|---|---|
| 1-2 | Reads the approved exit and the offboarding data. Notice period complete? | **Workday** → termination `exit-2026-482`: status EFFECTIVE, the approval chain, and the **SupportFlo offboarding** card with the fields SupportFlo read (manager, successor, personal email, last day) |
| 3 | Duplicate check, creates the ticket, sets Workday status IN_PROGRESS | **ServiceNow** ticket (RITM). **Workday** card: IN_PROGRESS + ticket number |
| HITL 1 | Coordinator reviews the ticket | Control Centre → HITL queue (approve) |
| 4-5 | Reads the ticket, sends Template 2 (KT initiation), writes a work note | Control Centre **Inbox**. ServiceNow work notes |
| HITL 2 | KT sessions acknowledged | HITL queue |
| 6 | Requests the manager's KT approval | ServiceNow → **Manager KT approval** (state requested) |
| 8 | **Security containment** at T0, not waiting for KT (decision C1) | **Entra** user page: *Sign-In Blocked*, roles/PIM gone, MFA removed. One phone factor is kept by policy and shown, not hidden. Entra **Audit log**: every action carries the case id. **M365 + Purview**: legal hold → preservation VERIFIED → delegates/forwarding removed → Team/Site owner now Anita Desai; OneDrive business files shared with Anita Desai (Rahul stays the OneDrive owner for retention) → licences **RETAINED (legal hold)**, the reclaim attempt is shown as blocked. **Intune**: BYOD retired, laptop lock **PENDING** (device offline). **Payroll**: clearance case opened |
| 8 (CyberArk) | Vault users rmehta + rmehta-admin found through AD ownership (rmehta2 untouched) → disabled → Rahul's live PSM session terminated → direct safe memberships removed → personal admin credential rotated by the CPM. Group-inherited access is shown, not hidden | **CyberArk** `#users`, `#sessions`, `#safes`, `#audit/<case id>` |
| 8b / HITL 5 | Consumer map of the shared `svc-monitoring` credential (2 applications, Windows service + scheduled task). If an unknown consumer exists the rotation WAITS (Demo controls → CyberArk → *Add unknown consumer*, test T19). Otherwise the PAM owner approves the rotation (S3). Rejecting records an exception; the case still closes | **CyberArk** `#consumers/21_5`. HITL queue |
| 8c | CPM changes the password (asynchronous), SupportFlo waits and verifies the master and both dependents. Closure waits until this is verified or declined | **CyberArk** `#accounts/21_5`: status succeeded, new lastModifiedTime; dependents succeeded |
| 7 | KT approved? If not: Template 3, *Halted - KT Not Approved*; re-checked every 30 s | ServiceNow approval. Approve it there, or use the *Approve* demo shortcut |
| 9 | Devices returned? If not: Template 4, *Pending Device Handover* | ServiceNow **Hardware assets**. Intune: click **Check-In (Online)** on CORP-LAP-10482 (the laptop is plugged in at the IT desk): the lock completes, Intune calls back, and the timeline shows *Intune callback – remoteLock … COMPLETED, verified by reading the operation* |
| HITL 3 | Physical inspection sign-off | HITL queue |
| 10 | On-prem AD: discover Rahul's accounts by **employeeID** and the **PAM owner attribute** (never by name) → disable → remove groups → move to *Disabled Users* OU → read-back; Entra read-back verified | **AD** `#offboarding`: rmehta and rmehta-admin *Disabled / UAC 514*, only *Domain Users*, new DN; amber **rmehta2** "same name, different worker" untouched. `#audit/<case id>`: before → after per action. Entra user page still *Sign-In Blocked* |
| HITL 4 | HR / payroll clearance | HITL queue |
| 11 | Final settlement: waits for finance approvals, then *Pay Remaining Amount*, then waits for partner confirmation and independent verification | **Payroll**: clearance case approvals → **Final pay** screen (amount, button, transaction id) → status PAID / VERIFIED |
| 12 | Closes the ticket (Closed Complete), sets Workday COMPLETED, sends Template 6 | ServiceNow ticket closed. **Workday** card: COMPLETED + ticket. Inbox |

The human steps (manager approval, device return, finance approvals, partner payment) can be done in the real system's
UI. The **Demo shortcuts** on the case page do the same thing in one click. The workflows never use them.

## 5. "How does the simulator do X?": answers to show live

| Question | Show |
|---|---|
| How is the user's access actually removed? | Entra user page: *Block Sign-In* and *Revoke Sessions* are the same operations the workflow called. The Roles, PIM and Authentication Methods tabs each have *Remove*. The audit log shows workflow actions with case id `OFF-…` |
| Why is one MFA method still there? | Entra audit: the default MFA phone cannot be deleted by policy (`policy_blocked`). This is reported, not hidden |
| Why weren't the licences removed? | M365 → Licences: *RETAINED (legal hold)* with the blocked reclaim attempt. Purview → Legal holds: `hold-lit-2026-017`. Design rule C3: a hold overrides licence removal |
| Show me the mailbox handover. | M365 → Exchange mailboxes: delegates and forwarding cleared. OneDrive & Teams: Team/Site owner now Anita Desai; the OneDrive is shared with Anita Desai and Rahul stays its owner for retention. The audit log shows before → after |
| Can you do it by hand? | M365 portal action buttons (Preserve, Remove delegation, Transfer, Reclaim) go through the same policy, so *Reclaim* is blocked under the hold. Intune: Lock / Retire / Wipe; BYOD wipe is refused unless the policy toggle allows it |
| The laptop is offline. What now? | Intune: the lock is queued **PENDING**. Click **Check-In (Online)** on CORP-LAP-10482 and the command completes. Accepted is not the same as done |
| How does AD know which accounts are Rahul's? | AD → Offboarding: *Worker link* column. rmehta matches by employeeID, the admin account by the PAM owner attribute; rmehta2 has the same name but a different worker id. Click *Disable* on rmehta2: blocked with IDENTITY_MISMATCH, nothing changes |
| What if AD says "done" but didn't do it? | AD → Fault Injection: `SUCCESS_NO_MUTATION` on `move`. Step 10 reads every account back, catches it, and the case goes to **ATTENTION**; *Retry* is safe (idempotent) and completes |
| How is the payment made? | Payroll → Final pay: the same button the AE browser automation clicks (element ids `fpPayButton`, `fpTxnId`). No money moves. Verification is an independent read-back |
| What did Workday get back? | Workday termination → SupportFlo offboarding card: IN_PROGRESS after Step 3, COMPLETED after Step 12, with the ticket number |

## 6. Faulted run (optional, the main differentiator)

- **M365 transient failure**: M365 → *Scenario & faults*, add `HTTP_503` on `transfer`. The orchestrator retries
  automatically (honouring Retry-After) and the step still succeeds. Proof is in M365: the fault row shows *fired*, and
  the audit log has the transfer. The Control Centre timeline shows only the final result, not each retry.
- **Offline laptop**: keep CORP-LAP-10482 offline. Security containment still completes and the lock stays PENDING. At
  closure the case records it on the ticket as *WAITING_EXTERNAL* instead of hiding it.
- **AD false success**: AD → *Fault Injection* → `SUCCESS_NO_MUTATION` on `disable`. Step 10's read-back fails the stage
  (ATTENTION, "still enabled"); press *Retry* and it completes.
- **KT rejected**: *Reject* on the case page. Template 3 is sent and continuity halts. Containment is not affected (C1).
- **Devices not returned**: *Re-issue*. Step 9 halts with Template 4, and settlement waits (C4).

## 7. Known limits (say them before you are asked)

- AD is a simulator on port 5000. To run without it, set `P_AD_BASEURL: ""` in `SupportFlo_Orchestrator\compose.yaml` (or `P_AD_BASEURL=` in `.env` with `-Local`):
  Step 10 is then shown as **NOT_CONFIGURED**, never as fake success.
- The Entra user page takes a few seconds to load the first time.
- The AutomationEdge stage workflows are designed (`SupportFlo_AE_Workflows/SupportFlo_Offboarding-design.md`). Until they
  are built and imported, run the case with the `python` executor, which performs the same steps and endpoints.
- Workday holds HR e-mail addresses (`@demo-enterprise.example`); Entra, M365, Intune and AD share the Microsoft-tenant
  sign-in `rahul.mehta@contoso.sim`. Every system matches him by worker id `EMP-10482`, never by name or e-mail.
- The AD and Intune portals also show their older generic demo users (`bank.corp`); the offboarding views focus on Rahul.

## 8. Coverage and automated checks

What each platform covers, the vendor-documentation basis and the documented gaps are in
`docs/SupportFlo_Demo_V1_Coverage_Report.md`. To check the whole stack before a demo, run
`SupportFlo_Orchestrator\scripts\e2e_api_check.py` (API, 24 checks) and then `node scripts\ui_check.cjs <case id>`
(UI, 17 checks, screenshots in `.demo_logs\ui_check`).
