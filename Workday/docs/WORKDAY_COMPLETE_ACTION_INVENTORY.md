# Workday Simulator — Complete Action Inventory (Stage 02)

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Stage**: Stage 02 — Blueprint (no application code)
- **Last Updated**: 2026-12-14
- **Status**: `PROPOSED_ENGINEERING_DECISION_PENDING_REVIEW`
- **Inputs**: [`source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md`](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) (SF), [`kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`](./kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md), [`WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md`](./WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md) (`WD-REQ-*`), archived specs under [`Official documentation links/specifications/`](./Official%20documentation%20links/specifications/MANIFEST.md).
- **Companion documents**: API IDs (`API-*`) are defined in [`WORKDAY_COMPLETE_API_CONTRACT.md`](./WORKDAY_COMPLETE_API_CONTRACT.md); tables in [`WORKDAY_DATA_MODEL_AND_STATE_MACHINE.md`](./WORKDAY_DATA_MODEL_AND_STATE_MACHINE.md); tests in [`WORKDAY_TEST_STRATEGY.md`](./WORKDAY_TEST_STRATEGY.md).

---

## 1. How to Read This Inventory

### 1.1 Classification values

| Class | Meaning |
|---|---|
| `P0_REQUIRED` | Needed by the SupportFlo P0 flagship flow or a P0 acceptance scenario (`T01`–`T36`). Must ship in the first release. |
| `P0_SUPPORTING` | Not called directly by SupportFlo P0, but required to make a P0 behaviour truthful, testable or operable (e.g. auth, audit, read-back). Must ship in the first release. |
| `TENANT_CONFIGURABLE` | Behaviour that real Workday leaves to tenant configuration; modelled through the **Tenant Simulation Profile**. Ships in the first release with a documented default. |
| `SIMULATOR_SPECIFIC` | Exists only in the simulator (canonical facade, admin, QA, clock, faults). Never presented as native Workday. |
| `OUT_OF_SCOPE` | Deliberately not built. Recorded so nobody adds it silently. |
| `FUTURE_ENHANCEMENT` | Valid Workday behaviour, not needed for P0. May be added after P0 passes. |

An action can carry two classes (e.g. `P0_REQUIRED` + `TENANT_CONFIGURABLE`).

### 1.2 Surface prefixes

| Prefix | Surface | Defined in |
|---|---|---|
| `API-AUTH-*` | Simulated OAuth 2.0 token endpoint | Contract §4 |
| `API-CAN-*` | SupportFlo canonical facade `/v1/workday/*` (`SIMULATOR_SPECIFIC`) | Contract §5 |
| `API-WD-STF/COM/BP/WQL-*` | Native Workday REST subset (`staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1`) | Contract §6 |
| `API-SOAP-*` | Native Workday SOAP WWS `v47.1` subset | Contract §7 |
| `API-CON-*` | Browser console API (HR operations + admin), session auth | Contract §8 |
| `API-QA-*` | QA oracle API, separate key, disabled by default | Contract §9 |
| `API-SYS-*` | Health / version | Contract §10 |

### 1.3 SupportFlo references used

Activities from SF §7 (`01`, `02`, `04`, `06`, `34`, `51` are the Workday activities; `03`, `79`, `80`, `88`–`90` consume Workday data). Acceptance scenarios `T01`–`T36` from SF §18.1 — **no new acceptance IDs are invented**. Where a behaviour has no SupportFlo scenario, the test is a simulator test (`WDT-*` in the test strategy).

> **Correction recorded in Stage 02**: the Phase 1 traceability matrix cites some SupportFlo scenario IDs that do not match SF §18.1 (e.g. it lists `T27`–`T30` for bulk; SF uses `T22`; concurrent employment is `T07`, not `T12`–`T14`). This inventory uses the SF §18.1 IDs. The traceability matrix has been annotated accordingly.

---

## 2. Summary Counts

Counts are computed from the class column of §3–§8 (an action with two classes is counted under both, so class columns do not sum to the action count).

| Group | Actions | `P0_REQUIRED` | `P0_SUPPORTING` | `TENANT_CONFIGURABLE` | `SIMULATOR_SPECIFIC` | mentions `FUTURE_ENHANCEMENT` |
|---|---:|---:|---:|---:|---:|---:|
| A. Worker & employment (`WD-ACT-001`–`013`) | 13 | 10 | 3 | 1 | 1 | 1 (native `Hire_Employee` only) |
| B. Exit management (`014`–`025`) | 12 | 12 | 0 | 1 | 2 | 0 |
| C. Business Process management (`026`–`036`) | 11 | 6 | 4 | 2 | 0 | 1 |
| D. Workday account (`037`–`041`) | 5 | 4 | 1 | 1 | 0 | 0 |
| E. Integration & operations (`042`–`056`) | 15 | 7 | 8 | 1 | 2 | 0 |
| F. Simulator operations (`057`–`064`) | 8 | 0 | 3 | 1 | 7 | 2 (`062` native variant, `064`) |
| **Total** | **64** | **39** | **19** | **7** | **12** | — |

**Release scope**: 62 of 64 actions are in the first release. Two are not built: `WD-ACT-035` (delegation) and `WD-ACT-064` (extra native SOAP writes). Further out-of-scope items are listed in §8.1.

---

## 3. Group A — Worker and Employment

| ID | Action / business purpose | SF req. | Workday capability (source) | Native operation | Simulator endpoint(s) | AuthN / AuthZ | Request → Response (summary) | Business rules | DB impact | Errors | Tests | Class / priority |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `WD-ACT-001` | **Worker listing** — find workers for discovery, reconciliation and UI search | Act. 02, 88–90; `WD-REQ-02`, `13` | REST `staffing/v7 GET /workers` (`limit` ≤100, `includeTerminatedWorkers`, `search`, `email`) `SRC-WD-007`, `SRC-WD-053` | `GET /staffing/v7/workers`; SOAP `Get_Workers` | `API-WD-STF-01`, `API-SOAP-HR-01`, `API-CON-11` | Bearer; domain `Worker Data: Public Worker Reports` (View) / SOAP `Get` | query → `{total, data[workerData]}` | Terminated workers hidden unless `includeTerminatedWorkers=true`; constrained ISSG filters by org | Read `workers`, `worker_jobs` | 400 bad paging, 401, 403 | WDT-STF-01..04, `T26` | `P0_SUPPORTING` |
| `WD-ACT-002` | **Worker detail** — authoritative worker record | Act. 02; `WD-REQ-02` | `staffing/v7 GET /workers/{ID}`; `common/v1 GET /workers/{ID}` `SRC-WD-007`, `SRC-WD-035` | same | `API-WD-STF-02`, `API-WD-COM-01`, `API-CAN-03`, `API-CON-12` | Bearer; as above | `{ID}` (WID or `Employee_ID=EMP-10482`) → `workerData` / `workerProfile` | ID accepts 32-hex WID or reference-ID form (`SRC-WD-031`) | Read | 404 unknown/not visible | WDT-STF-05, `T01`, `T08` | `P0_REQUIRED` |
| `WD-ACT-003` | **Employee identification** — resolve `Employee_ID` ↔ WID | Act. 02; SF §8.3 rule 1 | `Employee_ID` reference ID type (`EmployeeReferenceEnumeration`: `WID`, `Employee_ID`) `SRC-WD-044` | SOAP `Employee_Reference/ID@type` | All worker endpoints | as above | ref → resolved worker | Only `WID`/`Employee_ID` accepted for employees; name never authorises | `worker_identifiers` | 404 / SOAP `Client.validationError` | WDT-ID-01, `T08` | `P0_REQUIRED` |
| `WD-ACT-004` | **Contingent worker identification** | Act. 02; `CONTRACT_END_APPROVED` | `Contingent_WorkerReferenceEnumeration` (`WID`, `Contingent_Worker_ID`) `SRC-WD-044` | SOAP `Contingent_Worker_Reference` | as above + `API-SOAP-STF-03` | as above | ref → worker (`workerType=Contingent Worker`) | Employees cannot be ended via contingent op and vice versa | `workers.worker_type` | validation fault | WDT-ID-02 | `P0_REQUIRED` |
| `WD-ACT-005` | **Worker status** — Active / terminated, hire dates | Act. 02, 51; `WD-REQ-07` | SOAP `Worker_Status_Data` (`Active`, `Termination_Status_Data`) `SRC-WD-044`; REST lacks termination date `SRC-WD-007` | `Get_Workers` | `API-SOAP-HR-01`, `API-CAN-03/04`, `API-CON-12` | as above | → `Active`, `Terminated`, `Termination_Date` … | Status is **computed** from completed, non-rescinded terminations and the clock; see data model §6 | Read + temporal sweep | — | WDT-TMP-01..06, `T01`, `T03` | `P0_REQUIRED` |
| `WD-ACT-006` | **Primary job retrieval** | Act. 06 | `workerData.primaryJob` (`Position_ID`) `SRC-WD-007` | `GET /staffing/v7/workers/{ID}` | `API-WD-STF-02`, `API-CAN-04` | as above | → `primaryJob{id, Position_ID, …}` | Exactly one active primary job per active worker | `worker_jobs.is_primary` | — | WDT-JOB-01 | `P0_REQUIRED` |
| `WD-ACT-007` | **Additional jobs retrieval** | Act. 06; `T07` | `workerData.additionalJobs[]`; no `/workers/{ID}/jobs` path `SRC-WD-007` | same; SOAP `Include_Additional_Jobs` | `API-WD-STF-02`, `API-SOAP-HR-01`, `API-CAN-04` | as above | → `additionalJobs[]` | Additional jobs only if tenant profile `multiple_jobs_enabled=true` (`SRC-WD-005`) | `worker_jobs` | — | WDT-JOB-02, `T07` | `P0_REQUIRED` + `TENANT_CONFIGURABLE` |
| `WD-ACT-008` | **Position and job details** | Act. 02, 06 | `staffing/v7 GET /jobs`, `GET /jobs/{ID}` (`jobData`, `Position_ID`) `SRC-WD-007` | same | `API-WD-STF-03/04`, `API-CON-13` | domain `Worker Position: View` | → `jobData` | — | `positions`, `worker_jobs` | 404 | WDT-JOB-03 | `P0_SUPPORTING` |
| `WD-ACT-009` | **Supervisory organization** | Act. 02, 34 | `common/v1 GET /supervisoryOrganizations/{ID}` `SRC-WD-041` | same | `API-WD-COM-03`, `API-CON-17/18` | domain `Reports: Organization` | → `{manager, name, code, workers}` | Manager is the org's manager role holder | `supervisory_organizations` | 404 | WDT-ORG-01 | `P0_SUPPORTING` |
| `WD-ACT-010` | **Manager relationship** — who approves / who is the successor context | Act. 02, 34; SF §8.1 `manager_id` | Manager derived from supervisory org (`SRC-WD-041`); `directReports` `SRC-WD-007` | `GET /common/v1/workers/{ID}/directReports` | `API-WD-COM-02`, `API-CAN-03`, `API-CAN-10` | domain `Reports: Manager` | → manager ref, direct reports | Manager = manager of worker's primary-job org; for an org manager, the next org up | Derived (no table) | — | WDT-ORG-02, `T10` | `P0_REQUIRED` |
| `WD-ACT-011` | **Concurrent employment** — is another employment still active? | Act. 06, 51; `T07` | Primary + additional jobs; `Job_Overlap_Allowed` on terminate `SRC-WD-044` | `Get_Workers` / `GET /workers/{ID}` | `API-CAN-01` (`other_active_employments`), `API-CAN-04` | Bearer canonical read | → list of other active employments | Terminating one job of a multi-job worker leaves the worker Active (`End_Additional_Job` semantics) | `worker_jobs` | — | `T07`, WDT-JOB-04 | `P0_REQUIRED` |
| `WD-ACT-012` | **Rehire history** — detect rehire before/after T0 | Act. 06, 51; `T06`, `T24`; `EMPLOYMENT_REACTIVATED` | `Hire_Employee` with former worker keeps `Employee_ID` `SRC-WD-044`; terminated workers stay in `Get_Workers` | SOAP `Hire_Employee` (**not built**, see `WD-ACT-064`) | `API-CAN-01` (`rehired_after_exit`), `API-CAN-04`, `API-CON-27` (UI rehire) | console role `HR_PARTNER` | rehire → new job, `EMPLOYMENT_REACTIVATED` event | Rehire creates a **new job + new canonical employment**; worker WID/Employee_ID unchanged | `worker_jobs`, `outbox_events` | 409 if worker active | `T06`, `T24`, WDT-RHR-01..03 | `P0_REQUIRED` (UI/admin path); native SOAP `FUTURE_ENHANCEMENT` |
| `WD-ACT-013` | **Employment identifier mapping** — SupportFlo `employment_id` ↔ Workday job | Act. 02; SF §8.1, §8.3; `WD-OQ-008` | No native employment entity `SRC-WD-007`, `SRC-WD-044` | none | `API-CAN-01/04`; alias stored on job | — | `EMPLOYMENT-10482-IN` ↔ job WID / `Position_ID` | 1:1 alias per job assignment; immutable once issued; never exposed on native surfaces | `worker_jobs.employment_id` (unique per tenant) | 404 / 409 mismatch | WDT-MAP-01..03, `T07` | `P0_REQUIRED` + `SIMULATOR_SPECIFIC` |

---

## 4. Group B — Exit Management

Throughout this group, **"exit"** is the canonical SupportFlo concept (`exit_id`); in Workday it is a **Termination business process event** plus its result on the worker. The simulator stores one `terminations` row per exit with immutable `termination_versions`.

| ID | Action / business purpose | SF req. | Workday capability (source) | Native operation | Simulator endpoint(s) | AuthN / AuthZ | Request → Response | Business rules | DB impact | Errors | Tests | Class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `WD-ACT-014` | **Approved exit intake** — make an approved exit available to SupportFlo | Act. 01; SF §8.1; `T01`, `T02` | No generic webhook; push = tenant Orchestrate/Integration step; pull = events / `Get_Workers` transaction log / WQL `SRC-WD-017`, `SRC-WD-037`, `SRC-WD-043` | none for push | `API-CAN-WH-01` (push), `API-CAN-05` (poll) | Webhook HMAC; feed bearer `supportflo.events.read` | → SF §8.1 JSON | Emitted only when Termination BP reaches `SUCCESSFULLY_COMPLETED`; delivery delay per profile | `outbox_events` | delivery retries | `T01`, `T02`, WDT-EVT-01..06 | `P0_REQUIRED` + `TENANT_CONFIGURABLE` (delay) |
| `WD-ACT-015` | **Exit detail retrieval** (`hr.get_exit`) | Act. 02, 51; SF §11.1 | Composite of BP event + worker status (no native exit resource) | `GET /businessProcess/v1/events/{ID}` + `Get_Workers` | `API-CAN-01`, `API-CAN-02` | Bearer `supportflo.exits.read` | `exit_id`, `employment_id` → current version, status, approval ref, effective time, employment checks | `employment_id` must match the exit (SF §8.1); mismatch → 409 | Read | 404, 409 | `T01`, `T03`, `T04`, `T06`, `T17` | `P0_REQUIRED` + `SIMULATOR_SPECIFIC` |
| `WD-ACT-016` | **Exit update** (`EXIT_UPDATED`) — termination date changes | Act. 03, 51; `T04`, `T05` | Completed termination: **UI-only `Correct Termination`** (no REST/SOAP) `SRC-WD-005`; in-progress: send back / cancel `SRC-WD-043` | none (completed); BP sendBack/cancel (in progress) | `API-CON-23` (UI correct); event `EXIT_UPDATED` via `API-CAN-WH-01/05` | console `HR_PARTNER` | new dates → new `source_version` | Increments `source_version`; old version kept; status-change event delivery delay per profile (`SRC-WD-018`, ~15 min) | `termination_versions`, `outbox_events` | 409 stale version | `T04`, `T05`, WDT-EXIT-03 | `P0_REQUIRED` |
| `WD-ACT-017` | **Exit rescission** (`EXIT_RESCINDED`) | Act. 51; `T03`, `T30`, `T33` | REST `POST /events/{ID}/rescind`; SOAP `Rescind_Business_Process`; only completed + rescindable (`A219`, `A2444`, `A2443`) `SRC-WD-043`, `SRC-WD-045` | both | `API-WD-BP-07`, `API-SOAP-INT-03`, `API-CON-24` | BP policy `RESCIND` on Termination | comment → event status `Rescinded` | Rescind restores worker to Active (if effective already passed, status recomputed); emits `EXIT_RESCINDED` | `bp_events`, `terminations`, `outbox_events` | `A219` not completed; `A2443` no permission | `T03`, `T30`, `T33`, WDT-BP-07 | `P0_REQUIRED` |
| `WD-ACT-018` | **Exit cancellation** (in-progress BP) | `T03` | REST `POST /events/{ID}/cancel` (works on awaiting participation); SOAP `Cancel_Business_Process` (fails if awaiting participation) `SRC-WD-043`, `SRC-WD-045` | both | `API-WD-BP-06`, `API-SOAP-INT-02`, `API-CON-25` | BP policy `CANCEL` | comment → `Canceled` | No `EXIT_*` event (exit was never approved); canonical status `CANCELED` | `bp_events`, `terminations` | SOAP fault when awaiting participation (fidelity rule) | `T03`, WDT-BP-06a/b | `P0_REQUIRED` |
| `WD-ACT-019` | **Termination initiation** | `T01`, `T02`; HR persona | SOAP `Staffing.Terminate_Employee` only (no REST) `SRC-WD-044` | `Terminate_Employee` | `API-SOAP-STF-01`, `API-CON-20` | SOAP ISU (WS-Security or Bearer); console `HR_PARTNER`; BP policy `INITIATE` | `Terminate_Employee_Request` → `Terminate_Employee_Event_Response/Event_Reference` | Creates BP event; **does not** terminate the worker; ISU-initiated skips initiation-step validations (`SRC-WD-044`) | `terminations`, `bp_events`, `bp_event_steps` | `Client.validationError` (pending termination, bad reason, inactive worker) | `T01`, WDT-SOAP-01..06 | `P0_REQUIRED` |
| `WD-ACT-020` | **Termination BP tracking** | Act. 51; `T15`, `T16` | `GET /events/{ID}`, step lists; SOAP `Get_Event_Detail` `SRC-WD-043`, `SRC-WD-045` | both | `API-WD-BP-02..05`, `API-SOAP-INT-01`, `API-CON-31` | BP view | event ID → status + steps | Submission ≠ completion (`WD-OQ-006`) | Read | 404 | WDT-BP-02..05 | `P0_REQUIRED` |
| `WD-ACT-021` | **Termination completion** | `T01` | BP reaches `Successfully Completed` after approvals/to-dos (or `Auto_Complete=true`) `SRC-WD-044` | approve steps | `API-WD-BP-11`, `API-CON-33` | BP policy `APPROVE` | → event `SUCCESSFULLY_COMPLETED` | On completion: freeze version, run service steps (e.g. `Terminate User Account`), emit `EXIT_APPROVED` | `bp_events`, `terminations`, `workday_accounts`, `outbox_events` | — | `T01`, WDT-BP-11 | `P0_REQUIRED` |
| `WD-ACT-022` | **Future-effective termination** | `T01`, `T04` | Worker stays Active until `00:00:01` the day after `Termination_Date` in worker TZ `SRC-WD-005` | — | temporal sweep (worker process); visible on all reads | — | — | Never flip status at submission or BP completion if effective time is in the future | `workers` (materialised status) | — | WDT-TMP-01..06, `T01`, `T04` | `P0_REQUIRED` |
| `WD-ACT-023` | **Immediate termination** (urgent / backdated) | `T02`, `T05` | Termination date ≤ today → worker terminated once BP completes `SRC-WD-005` | `Terminate_Employee` | as `WD-ACT-019` | as above | — | Backdated: status recomputed immediately; audit records **actual** processing time, logical effective date kept separately (SF §8.1) | as above | — | `T02`, `T05` | `P0_REQUIRED` |
| `WD-ACT-024` | **Contingent worker contract end** (`CONTRACT_END_APPROVED`) | SF §8.1 event types | SOAP `Staffing.End_Contingent_Worker_Contract` (`Contract_End_Date`) `SRC-WD-044` | same | `API-SOAP-STF-03`, `API-CON-20` (worker type aware) | as `WD-ACT-019` | → `End_Contingent_Worker_Contract_Response/Event_Reference` | Uses BP type `END_CONTINGENT_WORKER_CONTRACT` | as `WD-ACT-019` | validation fault for employees | WDT-SOAP-07 | `P0_REQUIRED` |
| `WD-ACT-025` | **Termination date correction** — with real API limits | `T04` | **No REST, no SOAP** for completed BP; UI `Correct Termination` only `SRC-WD-005`, `SRC-WD-044` | **none** | `API-CON-23` only (console UI) | console `HR_PARTNER` + BP policy `CORRECT` | new date → new version + `EXIT_UPDATED` | Runtime APIs **must not** expose correction (fidelity); documented limitation | `termination_versions` | 409 | `T04`, WDT-EXIT-04 | `P0_REQUIRED` (UI) + `SIMULATOR_SPECIFIC` (canonical event) |

Additional emergency rule (`EMERGENCY_EXIT_APPROVED`, SF §10.4): the HR console marks a termination `urgency=EMERGENCY`; on completion the canonical event type is `EMERGENCY_EXIT_APPROVED`. This flag is `SIMULATOR_SPECIFIC` (no native Workday field), covered by `WD-ACT-019`/`021`, tests `T02`.

---

## 5. Group C — Business Process Management

| ID | Action | SF req. | Workday capability (source) | Native operation | Simulator endpoint(s) | AuthN / AuthZ | Request → Response | Business rules | DB impact | Errors | Tests | Class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `WD-ACT-026` | **BP event retrieval** (list by worker) | Act. 01, 34, 51 | `GET /events?worker=` — exactly one worker param, else blank `SRC-WD-007` | same | `API-WD-BP-01`, `API-CON-30` | `Core Navigation`, `Public Business Processes` + BP view | `worker`, `status[]`, dates → `{total,data[eventDetails]}` | Missing `worker` → empty collection (fidelity) | Read | 400 | WDT-BP-01 | `P0_REQUIRED` |
| `WD-ACT-027` | **BP status** | Act. 51 | `GET /events/{ID}` `status`, `effectiveDate`, `completedDate` `SRC-WD-043` | same; SOAP `Get_Event_Detail` | `API-WD-BP-02`, `API-SOAP-INT-01` | as above | → `eventDetails` | Status descriptors per data model §5 | Read | 404 | WDT-BP-02 | `P0_REQUIRED` |
| `WD-ACT-028` | **In-progress steps** | Act. 34 | `GET /events/{ID}/inProgressSteps` `SRC-WD-043` | same | `API-WD-BP-03` | as above | → `stepsInProgressView[]` | — | Read | — | WDT-BP-03 | `P0_REQUIRED` |
| `WD-ACT-029` | **Completed steps** | evidence | `GET /events/{ID}/completedSteps` | same | `API-WD-BP-04` | as above | → `completedStepsView[]` | — | Read | — | WDT-BP-04 | `P0_SUPPORTING` |
| `WD-ACT-030` | **Remaining steps** | evidence | `GET /events/{ID}/remainingSteps` | same | `API-WD-BP-05` | as above | → `remainingStepView[]` | — | Read | — | WDT-BP-05 | `P0_SUPPORTING` |
| `WD-ACT-031` | **Approval tasks** (pending steps for a person) | Act. 17, 34; `WD-REQ-05` | `GET /eventSteps` (steps for **processing person** only); `inboxTasks` self only `SRC-WD-042`, `SRC-WD-043` | `GET /businessProcess/v1/eventSteps` | `API-WD-BP-08/09`, `API-CAN-06`, `API-CON-32` | as above | → steps awaiting caller (native) / awaiting worker (canonical) | Native returns caller's steps only; canonical cross-worker view is `SIMULATOR_SPECIFIC` | Read | — | WDT-BP-08, `T10` | `P0_REQUIRED` |
| `WD-ACT-032` | **HR step reassignment** (Act. 34) | Act. 34; `WD-REQ-06` | REST `POST /eventSteps/{ID}/reassign`; SOAP `Reassign_Business_Process_Step` (no DocuSign steps) `SRC-WD-043`, `SRC-WD-045` | both | `API-WD-BP-10`, `API-SOAP-INT-04`, `API-CAN-07`, `API-CON-36` | BP policy `REASSIGN`; new assignee must hold step role | `addAssignees/removeAssignees/comment` → 201 | Reject if assignee lacks role; idempotent on same final assignee set | `bp_step_assignees`, `bp_event_history` | 403, 400 | `T10`, `T18`, WDT-BP-10 | `P0_REQUIRED` + `TENANT_CONFIGURABLE` |
| `WD-ACT-033` | **Approve / deny** | `T01`, `T27` | `POST /eventSteps/{ID}/approve`, `/deny` `SRC-WD-007` | both REST | `API-WD-BP-11/12`, `API-CON-33/34` | BP policy `APPROVE` | `comment` → 201 | Deny ends event `DENIED` (no `EXIT_*` event) | `bp_event_steps`, `bp_events` | 403, 409 not awaiting | WDT-BP-11/12 | `P0_REQUIRED` |
| `WD-ACT-034` | **Send back** | `T04` (in-progress change) | `POST /eventSteps/{ID}/sendBack` (`reason*`, `to*`) `SRC-WD-007` | REST | `API-WD-BP-13`, `API-CON-35` | BP policy `APPROVE` | `reason`, `to` → 201 | Returns event to an earlier step; event stays `IN_PROGRESS` | as above | 400 invalid `to` | WDT-BP-13 | `P0_SUPPORTING` |
| `WD-ACT-035` | **Delegation** | — | SOAP `Get/Put_Business_Process_Delegation`; Extend custom BPs do not support delegation `SRC-WD-045`, `SRC-WD-057` | SOAP | none | — | — | Not needed by any SF scenario | — | — | — | `FUTURE_ENHANCEMENT` |
| `WD-ACT-036` | **BP history** | SF §17.2 evidence | Event history in `Get_Event_Detail`, `completedSteps`, comments `SRC-WD-045` | both | `API-CON-31`, `API-WD-BP-04` | BP view | → ordered history | Append-only | `bp_event_history` | — | WDT-BP-14 | `P0_SUPPORTING` + `TENANT_CONFIGURABLE` (step set) |

---

## 6. Group D — Workday Account

| ID | Action | SF req. | Workday capability (source) | Native operation | Simulator endpoint(s) | AuthN / AuthZ | Request → Response | Business rules | DB impact | Errors | Tests | Class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `WD-ACT-037` | **Workday account retrieval** | Act. 65, 79 (Workday read-back) | SOAP `Get_Workday_Account`; `Get_Workers` `User_Account_Data` `SRC-WD-044` | SOAP | `API-SOAP-HR-02`, `API-SOAP-HR-01`, `API-CAN-08`, `API-CON-41` | SOAP `Get`; canonical read | → `User_Name`, `Account_Disabled`, `Account_Expiration_Date` | Effective disabled = `Account_Disabled` OR expiration ≤ now | Read | — | WDT-ACC-01 | `P0_REQUIRED` |
| `WD-ACT-038` | **Workday account disablement** | `WD-REQ-10` | SOAP `Update_Workday_Account` (`Account_Disabled=true`) `SRC-WD-044` | SOAP | `API-SOAP-HR-03`, `API-CON-42` | SOAP `Put` + contextual security; console `SECURITY_ADMIN`/`HR_ADMIN` | → empty response (no response element in WSDL) | Disabling invalidates the worker's refresh tokens (`SRC-WD-026`) — modelled as flag only (no worker OAuth sessions in P0) | `workday_accounts` | validation fault unknown user | WDT-ACC-02 | `P0_REQUIRED` |
| `WD-ACT-039` | **Account expiration** | `WD-REQ-10`; `T01` | `Account_Expiration_Date` (`xsd:dateTime`; SOAP responses in Pacific Time) `SRC-WD-044`, `SRC-WD-062` | SOAP | `API-SOAP-HR-03`, `API-CON-44` | as above | dateTime → stored UTC | Stored UTC; SOAP serialises with offset (profile `soap_datetime_zone`, default `America/Los_Angeles`) | `workday_accounts.expires_at` | — | WDT-ACC-03 | `P0_REQUIRED` |
| `WD-ACT-040` | **Account-state verification** (read-back) | SF §11.2, Act. 65 | read operations above | — | `API-CAN-08`, `API-SOAP-HR-02` | read | → observed state + `observed_at` | Read reflects persisted state (no cache) | Read | — | `T14`, WDT-ACC-04 | `P0_SUPPORTING` |
| `WD-ACT-041` | **Configurable `Terminate User Account` step** | `WD-OQ-002` | Termination does **not** disable the account unless the BP includes `Terminate User Account` `SRC-WD-005` | — | tenant profile + BP definition (`API-CON-A10..A13`) | admin | — | Default profile: step **included**; on BP completion sets `Account_Expiration_Date` = effective instant (modelling choice, see data model §7) | `bp_definitions`, `workday_accounts` | — | WDT-ACC-05/06 (both settings) | `TENANT_CONFIGURABLE` + `P0_REQUIRED` |

---

## 7. Group E — Integration and Operations

| ID | Action | SF req. | Workday capability (source) | Native operation | Simulator endpoint(s) | AuthN / AuthZ | Request → Response | Business rules | DB impact | Errors | Tests | Class |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `WD-ACT-042` | **Workday event intake (push to SupportFlo)** | Act. 01; SF §8.1 | Orchestrate/Integration step push `SRC-WD-017` (tenant-configured) | none | `API-CAN-WH-01` | HMAC-SHA256 signed; per-subscription secret | SF §8.1 payload | At-least-once; `event_id` stable across retries; ordered per `exit_id` by `source_version` | `outbox_events`, `webhook_deliveries` | subscriber non-2xx → retry with backoff | `T25` (spoof side is SupportFlo's), WDT-EVT-01..04 | `P0_REQUIRED` + `TENANT_CONFIGURABLE` |
| `WD-ACT-043` | **Event polling** | Act. 01, `T17` | Pull: BP events / transaction log / WQL `SRC-WD-037`, `SRC-WD-043` | `GET /businessProcess/v1/events`, `Get_Workers` | `API-CAN-05`, `API-WD-BP-01`, `API-SOAP-HR-01` (`Transaction_Log_Criteria_Data`) | Bearer | `after_sequence`, `limit` → events + `next_after_sequence` | Monotonic per-tenant sequence; replay-safe | `outbox_events` | 400 bad cursor | WDT-EVT-05/06 | `P0_REQUIRED` |
| `WD-ACT-044` | **Change detection** | Act. 03, 88–90 | `Transaction_Log_Criteria_Data`, `Include_Transaction_Log_Data` `SRC-WD-037`; `initiatedOnOrAfter` | SOAP / REST | `API-SOAP-HR-01`, `API-CAN-09` | Bearer | `since` → changed workers | Includes rescinded/corrected entries (`Transaction_Log_Corrected_And_Rescinded_Data`) | `audit_events`/`termination_versions` | — | WDT-CHG-01 | `P0_SUPPORTING` |
| `WD-ACT-045` | **Reconciliation** (Workday side) | Act. 88–90; `T24` | WQL / `Get_Workers` snapshot `SRC-WD-028`, `SRC-WD-037` | `POST /wql/v1/data` | `API-WD-WQL-01/02`, `API-CAN-09`, `API-CON-70..72` | Bearer / console `INTEGRATION_ADMIN` | → roster snapshot; reconciliation findings | Three checks: event delivery, derived-status consistency, roster export (data model §4.12) | `reconciliation_runs`, `reconciliation_findings` | — | `T24`, WDT-REC-01..03 | `P0_SUPPORTING` |
| `WD-ACT-046` | **Bulk termination / import** | `T22` | SOAP `Import_Terminate_Employee` → `Import_Process_Reference` (async) `SRC-WD-044`, `SRC-WD-063`; `batch/v1` cannot terminate `SRC-WD-024` | `Import_Terminate_Employee` | `API-SOAP-STF-02`, `API-CON-63` (CSV upload) | SOAP `Put` + BP `INITIATE`; console `HR_ADMIN` | N × `Terminate_Employee_Information_HV` → `Put_Import_Process_Response` | Accept ≠ complete; per-item BP events; chunk size from profile (default 25) | `import_processes`, `import_items`, `import_messages` | partial failures recorded per item | `T22`, WDT-IMP-01..05 | `P0_REQUIRED` |
| `WD-ACT-047` | **Import process tracking** | `T22` | `Get_Import_Processes`, `Get_Import_Process_Messages` (`Integrations`) `SRC-WD-045` | SOAP | `API-SOAP-INT-05/06`, `API-CON-60..62` | SOAP `Get` | import ref → status, messages | Status only `Completed` when every item reached a terminal item state | Read | — | WDT-IMP-03/04 | `P0_REQUIRED` |
| `WD-ACT-048` | **Authentication** | SF §17.1 | OAuth client credentials (`Authorization: ID <base64>`), WS-Security `user@tenant` `SRC-WD-025`, `SRC-WD-026` | token endpoint | `API-AUTH-01`, SOAP header | — | → bearer token (60 min) | See security architecture | `oauth_clients`, `oauth_tokens`, `integration_system_users` | 401, SOAP `Client.authenticationError` | WDT-AUTH-01..08 | `P0_SUPPORTING` |
| `WD-ACT-049` | **Permission-denied handling** | `T26`, `T29` | REST `Report/Task` View/Modify vs SOAP `Integration` Get/Put; BP policy `SRC-WD-013`, `SRC-WD-040` | — | all runtime endpoints | domain + BP policy | → 403 / SOAP fault / `A2443` | Never leak existence across tenant (`T29` → 404) | `audit_events` | 403, 404 | `T26`, `T29`, WDT-AUTHZ-01..06 | `P0_REQUIRED` |
| `WD-ACT-050` | **Validation errors (warning / critical)** | `T23` (data as untrusted), BP | REST `errors[]`, `wd-warning-action`, `X-Validate-Only`; Warning vs Critical `SRC-WD-039`, `SRC-WD-073` | — | REST + SOAP | — | → 400 `VALIDATION_ERROR_MODEL_REFERENCE` / `Client.validationError` | Critical blocks; Warning blocks unless `wd-warning-action` permits (simulator honours header) | — | 400 / 500 fault | WDT-VAL-01..05 | `P0_SUPPORTING` |
| `WD-ACT-051` | **SOAP faults** | `T13`, `T26` | HTTP 500 `SOAP-ENV:Fault` (`Client.authenticationError`, `Client.validationError`, `Server.error`) `SRC-WD-025` | — | all SOAP | — | → fault XML | Fault codes per contract §7.9 | — | — | WDT-SOAP-F01..05 | `P0_SUPPORTING` |
| `WD-ACT-052` | **HTTP errors (429/5xx)** | `T13`, `T17` | 429 / 503 / 504; SOAP throttling = HTTP 500 `SRC-WD-033`, `SRC-WD-039` | — | all runtime | — | → error + `Retry-After` (REST) | Fault rules + rate limiter | `fault_rules` | — | `T13`, `T17`, WDT-FLT-01..04 | `P0_REQUIRED` |
| `WD-ACT-053` | **Timeouts** | `T15`, `T16` | `wd-request-timeout` (max 30 min); 499/503/`S38` `SRC-WD-039` | header | all REST | — | → 499/503 | Fault mode `TIMEOUT_AFTER_COMMIT` commits then delays/drops | `fault_rules` | — | `T15`, `T16`, WDT-FLT-05 | `P0_REQUIRED` |
| `WD-ACT-054` | **Retries** (server-side safety) | `T13`, `T15` | Workday gives no idempotency guarantee (not evidenced) | — | all mutations | — | — | Retried native mutations behave by state (e.g. second rescind → `A219`-style error); canonical mutations honour `Idempotency-Key` | `idempotency_records` | — | `T13`, `T15` | `P0_SUPPORTING` |
| `WD-ACT-055` | **Idempotency** | SF §11.2, §18.2 "duplicate logical effects = 0" | Not a native Workday feature | — | `Idempotency-Key` (canonical + console + optional native); `wd-external-request-id` dedupe for SOAP when profile enables it | — | same key + same body → stored response; different body → 422 | Keys scoped per tenant + principal + operation; 24 h TTL | `idempotency_records` | 422 key reuse | WDT-IDEM-01..05 | `P0_SUPPORTING` + `SIMULATOR_SPECIFIC` |
| `WD-ACT-056` | **Audit logging** | SF §17.2 | `Get_Workday_Account_Signons` exists natively; full audit is simulator's own | — | `API-CON-80`, `API-QA-*` | console `AUDITOR` | → audit events | Append-only, hash-chained, secrets redacted | `audit_events` | — | WDT-AUD-01..04 | `P0_SUPPORTING` + `SIMULATOR_SPECIFIC` |

---

## 8. Group F — Simulator Operations

| ID | Action | SF req. | Simulator endpoint(s) | AuthN / AuthZ | Business rules | DB impact | Tests | Class |
|---|---|---|---|---|---|---|---|---|
| `WD-ACT-057` | **Scenario clock** (freeze, set, advance) | SF §14.6 | `API-CON-A04..A07`, `API-QA-06` | `SCENARIO_ADMIN`; QA key | Logical time drives effective-dating, event `occurred_at`, BP due dates; real time kept on audit `recorded_at`; clock never moves backwards in a run unless reset | `scenario_clocks`, `clock_changes` | WDT-CLK-01..05 | `SIMULATOR_SPECIFIC` + `P0_SUPPORTING` |
| `WD-ACT-058` | **Scenario seed / reset** | SF §14.6, §15.2 | `API-CON-A01..A03`, `API-QA-05` | `SCENARIO_ADMIN`; QA key with `seed` scope | Deterministic fixture + version + SHA-256; reset creates new `run_id`; confirmation token required when run active | all tenant tables | WDT-SCN-01..04 | `SIMULATOR_SPECIFIC` + `P0_SUPPORTING` |
| `WD-ACT-059` | **Fault injection** | SF §14.5 | `API-CON-A40..A44`, `API-QA-03` | `SCENARIO_ADMIN` | Rule = surface + operation + target + occurrence + mode; never exposed to runtime clients | `fault_rules`, `fault_injection_log` | WDT-FLT-* | `SIMULATOR_SPECIFIC` + `P0_SUPPORTING` |
| `WD-ACT-060` | **Tenant simulation profile** | `WD-OQ-002`, `005`, `012` | `API-CON-A10/A11` | `SCENARIO_ADMIN` | Versioned; changes audited; affects only new BP events | `tenant_profiles` | WDT-PRF-01..03 | `TENANT_CONFIGURABLE` + `SIMULATOR_SPECIFIC` |
| `WD-ACT-061` | **QA oracle reads** | SF §14.1 | `API-QA-01..07` | QA API key (disabled unless `QA_API_ENABLED=true`) | Read-only truth; never available to runtime/agent credentials | Read | WDT-QA-01..03 | `SIMULATOR_SPECIFIC` |
| `WD-ACT-062` | **End additional job** (concurrent employment ends) | `T07` | `API-CON-26` (UI) | `HR_PARTNER` | Ends one job; worker remains Active if a job remains; emits `EXIT_APPROVED` for that `employment_id` only (canonical) | `worker_jobs`, `outbox_events` | `T07`, WDT-JOB-05 | `SIMULATOR_SPECIFIC` (native `End_Additional_Job` SOAP is `FUTURE_ENHANCEMENT`) |
| `WD-ACT-063` | **Health / readiness / version** | SF §20 runbook step 1 | `API-SYS-01..03`, `API-CON-A50/A51` | none (live/ready); admin for detail | Ready only when DB reachable and migrations at head | — | WDT-SYS-01 | `SIMULATOR_SPECIFIC` |
| `WD-ACT-064` | **Native SOAP `Hire_Employee`, `End_Additional_Job`, `Assign_Roles`, `Change_Job`** | — | none | — | Large XSDs; equivalent effects available via console (`API-CON-26/27`) and canonical (`API-CAN-11`) | — | — | `FUTURE_ENHANCEMENT` |

### 8.1 Explicitly out of scope

| Item | Reason |
|---|---|
| Payroll, compensation, benefits, absence, recruiting, learning, talent | Not in SupportFlo Workday scope (SF §4 row "Workday") |
| Workday Studio / EIB runtime, Orchestrate designer | Push is modelled by the outbound webhook; no tooling replica |
| GraphQL, Extend apps, `batch/v1`, `person/v4` writes | Not needed; `batch/v1` cannot terminate (`SRC-WD-024`) |
| Authorization Code / PKCE / refresh-token OAuth grants | No SupportFlo or AE use; client credentials covers runtime (revisit as `FUTURE_ENHANCEMENT`) |
| RaaS custom reports | Reports are 100 % tenant-authored (`SRC-WD-016`); WQL subset covers reconciliation. Marked `FUTURE_ENHANCEMENT` (fixed sample report) in decision `WD-DEC-001` |
| Real Workday login for employees | Account state is data; the simulator never authenticates employees |

---

## 9. Activity-to-Action Map (SupportFlo Workday Activities)

| SF activity | Purpose | Primary actions | Canonical call (SupportFlo/AE) | Native alternative | Scenarios |
|---|---|---|---|---|---|
| `01` Receive approved exit | Intake | `WD-ACT-014`, `042`, `043` | webhook `API-CAN-WH-01` or poll `API-CAN-05` | `GET /businessProcess/v1/events?worker=`; `Get_Workers` transaction log | `T01`, `T02`, `T17` |
| `02` Validate approval and employment | Authority + identity | `WD-ACT-002`, `003`, `005`, `013`, `015` | `API-CAN-01` (`exit_id` + `employment_id`) | `GET /events/{ID}` + `GET /staffing/v7/workers/{ID}` | `T01`, `T08` |
| `04` Resolve time zone and country policy | T0 instant | `WD-ACT-015`, data model §6 | `API-CAN-01` (`effective_at`, `effective_timezone`, `country`) | `Get_Workers` (location) + date-only `Termination_Date` | `T05` |
| `06` Concurrent employment, transfer, rehire | Scope | `WD-ACT-006`, `007`, `011`, `012` | `API-CAN-04`; `API-CAN-01` flags | `GET /staffing/v7/workers/{ID}` (`additionalJobs[]`) | `T06`, `T07` |
| `34` Reassign HR approvals and reporting responsibilities | Continuity | `WD-ACT-031`, `032`, `010` | `API-CAN-06`, `API-CAN-07`, `API-CAN-10`, `API-CAN-11` | `POST /businessProcess/v1/eventSteps/{ID}/reassign`; SOAP `Reassign_Business_Process_Step` | `T10`, `T18`, `T27` |
| `51` Revalidate latest HR status and effective time | T0 gate | `WD-ACT-015`, `005`, `011`, `012`, `017` | `API-CAN-01` at T0 | `GET /events/{ID}` + `GET /workers/{ID}` (+ `wql/v1` with `offset=0`) | `T03`, `T04`, `T06`, `T17`, `T33` |
