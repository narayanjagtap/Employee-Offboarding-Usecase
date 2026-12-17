# SupportFlo offboarding Demo V1: platform coverage report

| | |
|---|---|
| Date | 15 December 2026 |
| Baseline | `docs/MainDocument/SupportFlo_Enterprise_Offboarding_Prototype_Design.md` (catalogue §7, tests §18) |
| Scope | 8 platforms: Workday, Active Directory, Entra ID, Microsoft 365 + Purview, Intune, Payroll/Finance, CyberArk PAM (added 15 Dec 2026) (simulators) and the real ServiceNow instance |
| Rule | Each platform does only what its real product supports, checked against the vendor's documentation. An activity its owner platform cannot do is a **documented gap**; it is never moved into another simulator |

## 1. Result

| Check | Result |
|---|---|
| Simulator test suites | Workday 94 (+10) · Entra 35 (+5) · M365/Purview 45 (+21) · Intune 20 (+11) · Payroll 76 (+17) · AD 44 (+16) · Orchestrator 40. All pass |
| End-to-end API run (`SupportFlo_Orchestrator/scripts/e2e_api_check.py`) | Rahul EMP-10482 reset → closed, then an independent read-back of every simulator: **24/24** |
| UI run (`SupportFlo_Orchestrator/scripts/ui_check.cjs`, Playwright) | Sign-in to every portal and the screen that proves each step: **17/17**. Screenshots in `.demo_logs/ui_check/` |
| Live safety probes | AD decoy `rmehta2` blocked (IDENTITY_MISMATCH), held mailbox deletion blocked (LEGAL_HOLD_ACTIVE), BYOD wipe refused even with `forceByodWipe`, M365 cross-tenant 403, Entra/Payroll unauthenticated 401 |

## 2. Activity coverage by platform

IDs are the design doc's §7 catalogue. "Basis" is the real-product capability that the simulator models.

| Platform | Activities covered | Basis (vendor capability) | Added in this pass |
|---|---|---|---|
| **Workday** | 01-06 exit intake, versions, rehire/concurrent/contract-end/emergency/rescind; 34 reassign pending HR tasks; 51 revalidate at T0; 76-77 exit-document tracking and verified personal email | Termination business process (correct/rescind), worker/employment records, inbox delegation, offboarding to-dos and document generation, personal contact data, outbound integration events | Risk-flag form bug fixed (ELEVATED was unusable), confidentiality field, exit-document checklist, verified personal email, demo-clock header, time-windowed faults (outage at T0, T17), event-feed cursor fix (delayed events no longer skipped), tests for emergency/contract-end/backdated/correct-then-rescind |
| **Active Directory** | 09 discover by employeeID / PAM owner (never by name); 10 classification (name collisions flagged AMBIGUOUS, not actionable); 52 disable primary + admin; remove groups (incl. VPN access group); move to Disabled Users OU; 65 read-back | LDAP userAccountControl, group membership, OU move; LDAP result codes 50/32/51 | `observed_at`/`request_id`/`worker_id` on reads, LDAP-shaped faults (TIMEOUT_AFTER_MUTATION, PERMISSION_DENIED, NOT_FOUND, BUSY), eligible-group filter with removed/retained report, reconciliation test-admin re-enable/recreate (T24), opt-in admin key |
| **Entra ID** | 09; 11 SaaS access via enterprise-app (SSO) assignments; 13/56 PIM eligibility and directory roles; 19/64 guests sponsored by the leaver; 53 block sign-in; 54 revoke sessions + MFA methods; 65 read-back | Graph `accountEnabled`, `revokeSignInSessions`, authentication methods, PIM schedules, `DELETE /groups/{id}/members/{id}/$ref`, `DELETE /users/{id}/appRoleAssignments/{id}`, `/users/{id}/sponsors` | Group memberships (dynamic groups cannot be edited by hand: POLICY_BLOCKED), app-role assignments (Salesforce/AWS/ServiceNow SSO), third-party vendor guest with sponsor transfer to the successor, PERMISSION_DENIED fault, fault-mode validation |
| **M365 + Purview** | 18 footprint; 36 Team/Site/M365-group ownership; 40 cancel recurring meetings; 43 holds (incl. unknown/stale status); 44-46 preserve mailbox/OneDrive (async, verified); 47 share selected business documents (personal items refused); 48 remove delegates/forwarding; 50 verify before licence change; 84 licence reclaim blocked by hold | Exchange `Remove-CalendarEvents -CancelOrganizedMeetings`; Exchange refuses to disconnect a held mailbox when its licence is removed; sites under retention cannot be deleted; OneDrive item sharing | Calendar + cancel (preview mode), M365 group, scoped document sharing, deletion guard (always POLICY_BLOCKED in the demo), hold-status freshness, TIMEOUT_AFTER_MUTATION, preservation evidence, retention policies on screen, X-Tenant-Id enforcement |
| **Intune** | 14 discover laptop, corporate mobile, BYOD by worker id; 49 BYOD retire (company data only); 63 lock corporate devices, pending until check-in; 66 serials match ServiceNow assets | remoteLock / retire / wipe applied at next check-in; wipe not supported on personal work-profile devices; status by polling `deviceActionResults` | Corporate mobile MOB-10482 enrolled, laptop model aligned with ServiceNow, `deviceActionResults` on device reads, runtime `forceByodWipe` bypass removed, idempotency key bound to device+command, Retry-After on 429, one-shot faults, `request_id`/`observed_at` |
| **Payroll / Finance** | 20 obligations; 74 recover salary advance/loan in clearance; 75 final settlement (no money movement); 78 clearance record; T31 polling when a callback is lost | Full-and-final settlement with recoveries; completion webhook to subscribers | Salary advance ADV-10482, signed outbound completion webhook (DROP/DUPLICATE faults; polling stays the source of truth), 503/429 faults checked before any write, audit rows carry the SupportFlo case id |
| **CyberArk PAM** | 13 vault users, safe membership, privileged accounts; 56 remove standing privileged access; 60 consumer discovery for a shared credential; 61 rotate only when approved (S3), unknown consumers WAIT (T19); terminate live PSM sessions | PVWA REST v2: Users disable (12.6+), Safe Members delete, Accounts, Change (asynchronous, CPM), dependent accounts, Activities, LiveSessions Terminate; legacy AAM Applications API; Central Credential Provider | New simulator (`CyberArk_Simulator`, port 8070, 36 tests). The orchestrator adds Step 8 vault containment, Step 8b consumer map + HITL #5, Step 8c rotation verified by read-back. CyberArk has no rotation approval and no 'consumers of an account' API: the approval lives in the Control Centre and the map is assembled from what the API exposes |
| **ServiceNow** (real PDI) | 07 parent case (`sc_req_item`); manager KT approval; 66/69 hardware assets and return; 78 asset records; 83 work notes; close Closed Complete | Table API | Not changed |

The orchestrator's Step 8 now also removes Entra groups and SSO app assignments, moves guest sponsorship to the successor, transfers M365 group ownership and cancels the leaver's recurring meetings. Each action is verified by read-back.

## 3. Documented coverage gaps (not faked)

| Gap | Design activity | Why it is not covered in V1 |
|---|---|---|
| Local accounts inside SAP, Salesforce, AWS, GitHub, Jira, Power BI | 12, 15, 17, 30-32, 35, 39, 57-59 | Those platforms are outside the 7-platform scope. Entra removes only the **SSO assignment**; the account inside the application stays (shown in the UI and the event text) |
| VPN live-session disconnect | 55 | AD removes the VPN access group (future authentication fails). Terminating a live tunnel is a VPN-gateway capability |
| CyberArk: Identity Administration APIs of newer Privilege Cloud tenants, dual control requests, discovered accounts | - | Not modelled; the vault User API is used (PAM Self-Hosted / classic Privilege Cloud) |
| Building/parking badge, physical return | 62 | Facilities system, out of scope |
| Courier pickup and tracking | 67, 68 | Courier portal, out of scope; ServiceNow asset return is used instead |
| Mobile subscription, corporate card, travel/expenses, financial approval authority | 71-73, 33 | Telecom, card issuer, Concur and ERP. Payroll does not do these |
| Automation-registry ownership (WF-77), legacy portal | 16, 37, 38, 57 | Out of scope |
| Reassigning a recurring meeting to the successor | 40 (part) | Exchange cannot change a meeting's organiser; meetings are cancelled and the successor creates a new series |
| Intune completion callbacks | 63 (async part) | Real Intune has no push notifications for device actions (Graph change notifications do not list Intune resources). The simulator's callback is labelled "simulator convenience"; the orchestrator verifies by reading the operation |
| Per-session revoke status in Entra | 54 (part), T12 | Graph exposes no session list; `revokeSignInSessions` only resets `signInSessionsValidFromDateTime` and may take minutes. The simulator shows this watermark honestly |
| Licence savings figure | 85 | Graph has no licence prices. This is a SupportFlo reporting function, not built yet |
| Reconciliation at 24 h / 7 d / 30 d | 88-90 | Simulators support it (AD and Entra re-enable/recreate test hooks), but the orchestrator does not schedule it yet |
| Concurrent-employment protection in AD | T07 | AD has no employment concept. Workday reports the concurrent employment; the orchestrator must gate on it |
| Reassigning the leaver's open ServiceNow tickets | 29 | ServiceNow supports it; the orchestrator step is not built yet |
| AutomationEdge workflows | - | Designed (`SupportFlo_AE_Workflows/`) but not built; the `python` executor runs the same steps |

## 4. Vendor documentation checked

- Entra `revokeSignInSessions`: https://learn.microsoft.com/en-us/graph/api/user-revokesigninsessions
- Entra app-role assignment removal: https://learn.microsoft.com/graph/api/user-delete-approleassignments
- Entra guest sponsors: https://learn.microsoft.com/en-us/graph/api/user-post-sponsors and https://learn.microsoft.com/en-us/entra/external-id/b2b-sponsors
- Graph change notifications, supported resources (no Intune): https://learn.microsoft.com/en-us/graph/change-notifications-overview
- Intune retire / wipe: https://learn.microsoft.com/en-us/intune/device-management/actions/retire and https://learn.microsoft.com/de-de/intune/devices-wipe
- Exchange `Remove-CalendarEvents`: https://learn.microsoft.com/powershell/module/exchange/Remove-CalendarEvents
- CyberArk PVWA REST API (Users disable/enable, Safe Members, Accounts Change/Verify/Reconcile, dependent accounts, LiveSessions, Applications): docs.cyberark.com PAM Self-Hosted SDK pages. These pages refuse automated fetches; paths were confirmed from official page titles/excerpts and the psPAS reference (pspas.pspete.dev)
- Purview inactive mailboxes / licence removal under hold: https://learn.microsoft.com/purview/create-and-manage-inactive-mailboxes and https://learn.microsoft.com/en-us/troubleshoot/exchange/user-and-shared-mailboxes/litigation-hold-mailbox-not-turn-into-inactive

## 5. Re-run the checks

```powershell
.\start_demo.ps1                       # all 9 health checks OK
cd SupportFlo_Orchestrator
.venv\Scripts\python scripts\e2e_api_check.py      # drives a full case (uses the real ServiceNow PDI), prints the case id
node scripts\ui_check.cjs <CASE_ID>                 # Playwright UI check + screenshots in .demo_logs\ui_check
```
