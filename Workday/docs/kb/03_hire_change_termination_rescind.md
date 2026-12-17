# 03 — Workday Employee Lifecycle and Termination Business Process

- **Purpose**: Document the 12 Workday employee lifecycle processes and provide a deep-dive specification of the `Terminate Employee` Business Process (initiation, approvals, To-Dos, dates, status transitions, corrections, rescissions, Workday Account impact, and security).
- **Scope**: Research Areas 3 and 4 (`Hire Employee`, `Change Job`, `Add Additional Job`, `End Additional Job`, `Terminate Employee`, `Rescind Termination`, `Correct Termination`, `Change Termination Date`, `Rehire Employee`, `Reactivate Employment`, `Change Manager`, `Reassign Pending Business Process Tasks`).
- **Primary Sources**: `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-008`, `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-034`, `SRC-WD-037`, `SRC-WD-038`, `SRC-WD-040`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-045`
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED` for BP mechanics, REST `businessProcess/v1`, and SOAP `v47.1` operations; `OFFICIAL_TENANT_SPECIFIC` for configurable BP steps/approvals.

---

## 1. Lifecycle Processes Comparison Matrix

| # | Process | Purpose & Preconditions | Initiating Actor / Validations | Effective Dating & Consequences | REST Support | SOAP Support (`v47.1`) | Evidence |
|---|---|---|---|---|---|---|---|
| 1 | **Hire Employee** | Hires new/existing pre-hire (`Applicant`) into a position/job (`SRC-WD-038`, `SRC-WD-044`). Requires Sup Org + Position/Requisition. | HR/Recruiter/ISU. Validates unique `Employee_ID`, mutex between pre-hire ID and new applicant data (`SRC-WD-038`). | `Hire_Date`, `First_Day_of_Work`. Creates `Worker` (`Active=true`) and optional `Create Workday Account` step. | `NOT_FOUND` (no Hire endpoint in OAS3) | `Staffing`: `Hire_Employee`, `Import_Hire_Employee` | `SRC-WD-007`, `SRC-WD-038`, `SRC-WD-044` |
| 2 | **Change Job** | Transfer, promotion, demotion, lateral move on active worker (`SRC-WD-044`). Blocked if pending conflicting staffing/merit events (`SRC-WD-034`). | Manager/HR/ISU. `common/v1` REST fails if worker has additional jobs (`SRC-WD-034`). | `Effective_Date` >= last staffing/org change (`SRC-WD-034`, `SRC-WD-044`). Updates position/org/title/manager. | `common/v1` `POST /workers/{ID}/jobChanges`; `staffing/v7` `POST /workers/{ID}/jobChanges` + `POST /jobChanges/{ID}/submit` | `Staffing`: `Change_Job`, `Import_Change_Job` | `SRC-WD-007`, `SRC-WD-034`, `SRC-WD-044` |
| 3 | **Add Additional Job** | Adds concurrent job to active employee (`Edit Tenant Setup - HCM` multi-job enabled). | HR/Manager/ISU. Requires `Worker_Reference`, `Organization_Reference`, `Position_Details`. | `Conversion_Position_Start_Date` / `First_Day_of_Work`. Adds entry in `additionalJobs` while keeping `Primary_Job`. | `NOT_FOUND` | `Staffing`: `Add_Additional_Job`, `Import_Add_Additional_Job` | `SRC-WD-007`, `SRC-WD-044` |
| 4 | **End Additional Job** | Ends a secondary/additional job without terminating primary employment. Blocked if pending actions on position (`SRC-WD-044`). | HR/Manager/ISU. Contextual security applies (`SRC-WD-044`). | `End_Additional_Job_Date`. Ends only target position; worker remains `Active` if primary remains. | `NOT_FOUND` | `Staffing`: `End_Additional_Job`, `Bulk_Import_End_Additional_Job` | `SRC-WD-007`, `SRC-WD-044` |
| 5 | **Terminate Employee** *(also `End Contingent Worker Contract`)* | Ends active employment relationship (`SRC-WD-005`). Supports Manager/HR initiation, employee `Submit Resignation`, or Severance Worksheet. | HR/Manager/Employee/ISU. Requires `Employee_Reference`, `Termination_Date`, `Primary_Reason_Reference`. | `Termination_Date` = last day of employment; status flips to terminated at **00:00:01** next day in worker's timezone (`SRC-WD-005`). | `NOT_FOUND` | `Staffing`: `Terminate_Employee`, `Import_Terminate_Employee`, `End_Contingent_Worker_Contract` | `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-044` |
| 6 | **Rescind Termination** | Reverses a **Successfully Completed** BP event (`SRC-WD-018`, `SRC-WD-043`, `SRC-WD-045`). Cannot rescind if `status` != `Successfully Completed` or BP policy disallows (`A219`, `A2444`). | BP Admin / authorized role; requires `comment`. | Reverses completed termination & triggers any configured `Rescind` orchestration (`SRC-WD-018`). Note: `SRC-WD-005` warns rescinding wipes entered data. | `businessProcess/v1`: `POST /events/{ID}/rescind` (`Events` REST API) | `Integrations`: `Rescind_Business_Process` | `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-018`, `SRC-WD-043`, `SRC-WD-045` |
| 7 | **Correct Termination** | Corrects entered data (e.g., termination date, reopening closed position) on a completed BP without re-entering all data (`SRC-WD-005`). | Authorized BP security group (UI task; note: `Correct_*` SOAP ops exist for Hire/Change_Job/Contract, **not** Terminate). | Chronological/out-of-order staffing date constraints apply (tenant BP config). | `NOT_FOUND` | `NOT_FOUND` in `Staffing_v47.1` / `Integrations_v47.1` (UI task verified in `SRC-WD-005`) | `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-044` |
| 8 | **Change Termination Date** | Handled via **Correct Termination** (for completed events) or **Cancel** + re-initiate / **Send Back** (for in-progress events) (`SRC-WD-005`, `SRC-WD-043`). | Same as Correct/Cancel/Send Back. | Updates `Termination_Date`; triggers `Correct` orchestration if configured (`SRC-WD-018`). | `POST /events/{ID}/cancel` or `/eventSteps/{ID}/sendBack` (in-progress) | `Cancel_Business_Process` / `Send_Back_Business_Process` (in-progress) | `SRC-WD-005`, `SRC-WD-043`, `SRC-WD-045` |
| 9 | **Rehire Employee** | Re-hires a terminated worker using `Hire Employee` with existing pre-hire/former worker reference (`SRC-WD-005`, `SRC-WD-044`). Subject to `Eligible_for_Hire_Reference`. | HR/Recruiter/ISU. Must not duplicate personal fields when supplying `Former_Worker_Reference` (`SRC-WD-038`). | New `Hire_Date`; retains `Employee_ID` unless overridden (`SRC-WD-044`). | `NOT_FOUND` | `Staffing`: `Hire_Employee` | `SRC-WD-005`, `SRC-WD-038`, `SRC-WD-044` |
| 10 | **Reactivate Employment** | Workday does **not** have a standalone `Reactivate Employment` BP in verified catalogs; reversing an exit uses **Rescind Termination** (`POST /events/{ID}/rescind` / `Rescind_Business_Process`) or **Rehire** via `Hire_Employee`. | — | — | `POST /events/{ID}/rescind` (for rescission) | `Rescind_Business_Process` / `Hire_Employee` | `SRC-WD-007`, `SRC-WD-044`, `SRC-WD-045` |
| 11 | **Change Manager** | Changes reporting hierarchy by either moving a worker into another Supervisory Org (`Change Job`) or reassigning the `Manager` role on a Supervisory Org (`Assign Roles` / `Assign Organization Roles`). | HR/BP Admin/Manager. | Effective-dated (`Assign_Roles.Effective_Date`); updates `directReports` & `Manager` role routing. | `staffing/v7` `POST /workers/{ID}/jobChanges` (transfer worker) | `Staffing`: `Assign_Roles`, `Assign_Organization_Roles`, `Change_Job` | `SRC-WD-007`, `SRC-WD-044` |
| 12 | **Reassign Pending BP Tasks** | Reassigns `Awaiting Action` inbox/BP steps from a departing worker to a new eligible assignee (`SRC-WD-005`, `SRC-WD-043`, `SRC-WD-045`). | BP Admin / authorized user; new assignee must hold required roles (`SRC-WD-045`). | Immediate step reassignment; DocuSign eSignature steps cannot be reassigned (`SRC-WD-045`). | `businessProcess/v1`: `POST /eventSteps/{ID}/reassign` | `Integrations`: `Reassign_Business_Process_Step`; UI `Manage Business Processes for Worker` | `SRC-WD-005`, `SRC-WD-043`, `SRC-WD-045` |

---

## 2. Lifecycle & Status Separation Diagram

Workday strictly separates **four distinct statuses** that must never be conflated in the simulator (`SRC-WD-005`, `SRC-WD-037`, `SRC-WD-043`, `SRC-WD-044`):
1. **Business Process Event Status** (`In Progress`, `Successfully Completed`, `Canceled`, `Rescinded`, `Process Terminated` when denied)
2. **Worker / Employment Effective Status** (`Active=true` up until `23:59:59` on `Termination_Date` in worker's timezone; `Active=false` / `Terminated=true` at `00:00:01` the following day)
3. **Position / Additional Job Status** (`Primary_Job` vs `Additional_Job`, `Close_Position` flag)
4. **Workday User Account Status** (`Account_Disabled` boolean, `Account_Expiration_Date` Pacific Time)

```mermaid
stateDiagram-v2
    state "Business Process Event (Terminate Employee)" as BP {
        [*] --> InProgress: Initiate / Submit\n(SOAP Terminate_Employee or UI)
        InProgress --> InProgress: Approvals / To-Dos / Reviews\n(or Send Back / Reassign)
        InProgress --> Canceled: Cancel_Business_Process\nor POST /events/{id}/cancel
        InProgress --> ProcessTerminated: Deny_Business_Process\nor POST /eventSteps/{id}/deny
        InProgress --> SuccessfullyCompleted: All required steps complete\n(or Auto_Complete=true)
        SuccessfullyCompleted --> Rescinded: Rescind_Business_Process\nor POST /events/{id}/rescind
        SuccessfullyCompleted --> Corrected: Correct Termination (UI)
    }

    state "Worker & Account Effective State" as STATE {
        ActiveWorker: Worker Active=true\n(Up to 23:59:59 on Termination_Date\nin Worker Timezone)
        TerminatedWorker: Worker Active=false, Terminated=true\n(From 00:00:01 day after Termination_Date)
        AccountActive: Workday Account Enabled
        AccountDisabled: Workday Account Disabled/Expired\n(ONLY if Terminate User Account step\nor Update_Workday_Account ran)

        ActiveWorker --> TerminatedWorker: Effective Midnight Passed\nAND BP Successfully Completed
        TerminatedWorker --> ActiveWorker: BP Rescinded or Worker Rehired
        AccountActive --> AccountDisabled: Separate BP Service Step\nor Update_Workday_Account
    }
```

---

## 3. Deep Dive: Workday `Terminate Employee` Business Process

1. **Initiation Channels** (`SRC-WD-005`, `SRC-WD-044`):
   - **UI Tasks**: `Terminate Employee` (Related Actions → `Job Change > Terminate Employee`), employee self-service `Submit Resignation` (linked via `Review Worker Initiated Termination` step), or via `Severance Worksheet`.
   - **SOAP API**: `Staffing` (`v47.1`) `Terminate_Employee` or high-volume `Import_Terminate_Employee` (and `End_Contingent_Worker_Contract` for contractors).
2. **Guided Editor & Template Sections** (`SRC-WD-005`):
   - `Reason` (`Primary_Reason_Reference` required; `Secondary_Reason_Reference`, `Local_Termination_Reason_Reference` optional/localized), `Notice Period`, `Details`, `Regrettable`, `Eligibility` (`Eligible_for_Hire_Reference`), `Position Details` (`Close_Position`, `Job_Overlap_Allowed`).
   - Sections can be hidden/secured per security group via Business Process Templates (`Section Groups` + `Task Security`).
3. **Submission vs Completion (`Business_Process_Parameters`)** (`SRC-WD-044`):
   - **Critical Verified Answer**: Submitting `Terminate_Employee` via SOAP **does NOT automatically complete the Business Process** unless `Business_Process_Parameters/Auto_Complete = true` (and `Run_Now = true` for synchronous completion before response). The documentation explicitly states: *"If no options are submitted (or the options are submitted as 'false') then the business process is simply initiated as if it were submitted on-line with approvals, reviews, notifications and to-do's in place."* Note also: *"If the Initiator is an Integration System User, any validations you configured on the Initiation step are ignored."* (`SRC-WD-044`).
   - The response returns only `Event_Reference` (`WID` / `Event_ID`), **not** the final worker status.
4. **Approvals, To-Dos, Reviews & Subprocesses** (`SRC-WD-005`, `SRC-WD-044`, `SRC-WD-045`):
   - Tenant-configurable steps include Approvals, Reviews, Questionnaires (exit interviews), To-Dos, `Manage Business Processes for Worker` (or `Auto-Manage Business Processes Service`), `Assign Roles`, `End Additional Job`, `Request One-Time Payment`, `Review COBRA Eligibility`, `Review Payroll Interface Event`, and `Orchestration Service` (`SRC-WD-005`, `SRC-WD-017`, `SRC-WD-044`).
5. **Immediate vs Future-Effective Termination** (`SRC-WD-005`):
   - Even when the Termination Business Process reaches `Successfully Completed` prior to `Termination_Date`, the worker **remains active in Workday until midnight at the end of `Termination_Date` in the worker's time zone** (becoming terminated at `00:00:01` the next calendar day).
   - Example from `SRC-WD-005`: A termination date of March 28 takes effect at `12:00 AM (00:00:01)` on March 29 in the employee's time zone; a London worker appears terminated 5 hours before a New York worker.
6. **Impact on Workday User Account (Resolved Key Question `WD-OQ-002`)** (`SRC-WD-005`, `SRC-WD-044`):
   - **Termination does NOT inherently disable the Workday login account.**
   - `SRC-WD-005` explicitly states: *"You have the ability to deny a worker access to the Workday system. That activity is separate from the Termination event... The Termination business process can include the automatic disabling of a Workday account by including the **Terminate User Account** step in the Termination business process. Once you add the step to the business process, you still need to configure it."*
   - Programmatically, `Human_Resources/Update_Workday_Account` exposes `Account_Disabled` (`boolean`) and `Account_Expiration_Date` (`dateTime`, Pacific Time) independently of `Terminate_Employee`.
7. **Rescission, Cancellation, Correction & Reassignment** (`SRC-WD-005`, `SRC-WD-018`, `SRC-WD-043`, `SRC-WD-045`):
   - **In-Progress**: Cancel via `POST /events/{ID}/cancel` or SOAP `Cancel_Business_Process` (note: SOAP `Cancel_Business_Process` returns a validation error if the BP is awaiting a participation step—requiring `Mass Cancel Business Processes` or UI Cancel, `SRC-WD-045`).
   - **Completed**: Reverse via `POST /events/{ID}/rescind` or SOAP `Rescind_Business_Process` (if permitted by BP security policy).
   - **Reassigning Pending Tasks**: Inspect worker's BP events via `GET /events?worker=...` + `GET /events/{ID}/inProgressSteps` (`businessProcess/v1`) or SOAP `Get_Event_Detail`; reassign via `POST /eventSteps/{ID}/reassign` or SOAP `Reassign_Business_Process_Step` (`SRC-WD-043`, `SRC-WD-045`). Note that `GET /workers/{id}/inboxTasks` (`common/v1`) only accesses the *authenticated token user's* own My Tasks (`SRC-WD-042`).
8. **Security Requirements** (`SRC-WD-005`, `SRC-WD-040`):
   - Template-driven BPs require **both** Business Process Security Policy permissions (Initiation, Approval, Rescind, Correct, Cancel, Reassign) **and** Domain Security Policy permissions for each template section (`View` / `Modify`).

---

## 4. Known Limitations, Tenant Dependencies & Unresolved Questions
- **Limitations**: Exact step-by-step sub-process configuration of any customer's `Termination` BP (e.g., whether `Terminate User Account`, manager approval, or `Orchestration Service` is enabled) is `OFFICIAL_TENANT_SPECIFIC`.
- **Unresolved Questions**: `WD-OQ-002`, `WD-OQ-006`, and `WD-OQ-009` are `PARTIALLY_RESOLVED` / `TENANT_VERIFICATION_REQUIRED` (Workday platform rules are verified; exact target tenant BP definition must be simulated/configurable).
- **Implementation Implications**: The simulator must model **BP Event state** separately from **Worker effective employment state** and **Workday Account enabled state**, support `Auto_Complete` vs multi-step `In Progress` workflows, evaluate effective termination at midnight in worker timezone (or SupportFlo `T0`), and support Cancel (`In Progress`) vs Rescind (`Successfully Completed`).
