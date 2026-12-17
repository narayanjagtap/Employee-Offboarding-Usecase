# 02 — Workday Worker, Employment and Organizational Data Model

- **Purpose**: Document the exact Workday object hierarchy, identifiers, relationships, effective-dated behavior, and API representations for workers, employments, positions, organizations, statuses, and termination dates.
- **Scope**: All HCM/Staffing entities listed in Research Area 2 (`Worker`, `Employee`, `Contingent Worker`, `WID`, `Employee_ID`, `Employment`, `Position`, `Job`, `Primary Job`, `Additional Job`, `Supervisory Organization`, `Manager`, `Location`, `Company`, `Cost Center`, `Worker Status`, `Termination Reason`, `Hire Date`, `Effective Date`, `Last Day of Work`, `Rehire`).
- **Primary Sources**: `SRC-WD-005`, `SRC-WD-007` (`staffing_v7`, `common_v1`), `SRC-WD-008` (`Human_Resources_v47.1.wsdl`, `Staffing_v47.1.wsdl`), `SRC-WD-011`, `SRC-WD-031`, `SRC-WD-034`, `SRC-WD-035`, `SRC-WD-037`, `SRC-WD-043`, `SRC-WD-044`
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED` via REST OpenAPI 3 (`staffing/v7`, `common/v1`) and SOAP `v47.1` WSDLs/XSDs.

---

## 1. Core Entity Relationship Model

In Workday, a **Person** (`person/v4`) who holds a working relationship is a **Worker** (`Employee` or `Contingent Worker`), and that Worker holds one **Primary Job** (at a `Position`) and zero or more **Additional Jobs** (including International Assignments). **"Employment"** is not a standalone top-level REST resource with a separate `employment_id`; instead, Workday models employment through `Worker` + `Position`/`Job` (`Worker_Employment_Information_Data` containing `Worker_Job_Data` with `Primary_Job` boolean and `Worker_Status_Data`) (`SRC-WD-037`, `SRC-WD-044`).

```mermaid
erDiagram
    PERSON ||--o| WORKER : "person -> worker"
    WORKER ||--|| WORKDAY_ACCOUNT : "optional 0..1 User_Account_Data"
    WORKER ||--|{ JOB_POSITION : "primaryJob (1) + additionalJobs (0..*)"
    SUPERVISORY_ORG ||--|{ JOB_POSITION : "contains"
    SUPERVISORY_ORG }o--o| WORKER : "managed by Manager / Single Assignment Manager"
    JOB_POSITION }o--|| LOCATION : "businessSite / location"
    JOB_POSITION }o--|| COMPANY : "org assignment"
    JOB_POSITION }o--|| COST_CENTER : "org assignment"
    WORKER ||--o{ BP_EVENT : "for / target"
```

---

## 2. Detailed Entity & Identifier Reference

| Concept / Field | Official Meaning & Relationships | Identifiers & Format | Standard vs Tenant-Specific | Official API Representation | Source IDs |
|---|---|---|---|---|---|
| **Worker** | Abstract parent for active/terminated `Employee` or `Contingent Worker` (`workerType`). | `WID` (32-char hex); `Employee_ID` or `Contingent_Worker_ID` (`workerId` in REST); `Universal_ID`; `User_ID` | Standard core object | REST `staffing/v7` `GET /workers/{ID}`, `common/v1` `GET /workers/{ID}`; SOAP `Get_Workers` (`Worker_DataType`) | `SRC-WD-007`, `SRC-WD-011`, `SRC-WD-035`, `SRC-WD-037` |
| **Employee** | Direct payroll/staffing worker (`workerType` = Employee). Terminated via `Terminate_Employee`. | `Employee_ID` (Reference ID), `WID` | Standard | SOAP `Employee_Reference` (`EmployeeObjectIDType`); REST `GET /workers` (`workerType`) | `SRC-WD-007`, `SRC-WD-037`, `SRC-WD-044` |
| **Contingent Worker** | Non-employee contractor/vendor worker (`[C]` in REST descriptors). Ended via `End_Contingent_Worker_Contract`. | `Contingent_Worker_ID` (Reference ID), `WID` | Standard | SOAP `Contingent_Worker_Reference`, `Get_Contingent_Worker`; REST `GET /workers` | `SRC-WD-005`, `SRC-WD-035`, `SRC-WD-037` |
| **Workday ID (`WID`)** | System-generated immutable 32-char lowercase hex UUID unique within a single tenant. | `[0-9a-f]{32}` | Standard (tenant-local value) | `id` in REST JSON; `<wd:ID wd:type="WID">` in SOAP XML | `SRC-WD-011`, `SRC-WD-031`, `SRC-WD-038` |
| **Worker ID / Employee ID** | Human-readable business Reference ID assigned to worker (`Employee_ID` or `Contingent_Worker_ID`). Persists across rehire (`SRC-WD-037` `Hire_Employee`). | `Employee_ID=21005` in REST path; `<wd:ID wd:type="Employee_ID">` in SOAP; `workerId` in `staffing/v7` | Format/prefix is tenant-configurable | `workerId` in `staffing/v7` `workerData`; `Worker_ID` in SOAP `Worker_DataType` | `SRC-WD-007`, `SRC-WD-011`, `SRC-WD-037`, `SRC-WD-044` |
| **Former Worker** | **Important distinction**: In SOAP `Human_Resources`, `Former_Worker` storage tracks individuals previously employed *who were not included as a Workday worker* (legacy data). Terminated Workday employees remain in `Get_Workers` (`Exclude_Inactive_Workers=false` / `includeTerminatedWorkers=true`). | `Former_Worker_ID`, `WID` | Standard | SOAP `Get_Former_Workers` / `Put_Former_Worker`; `Hire_Employee` accepts `Former_Worker_Reference` | `SRC-WD-037`, `SRC-WD-044` |
| **Employment** | Represented via `Worker_Employment_Information_DataType` (`Worker_Job_Data` + `Worker_Status_Data`), not a separate `employment_id` entity. | Identified by `Worker_Reference` + `Position_Reference` (`Position_ID` / `WID`) | Standard | SOAP `Employment_Data` (`Worker_Employment_Information_DataType`); REST `staffing/v7` `primaryJob` + `additionalJobs` | `SRC-WD-007`, `SRC-WD-037`, `SRC-WD-044` |
| **Position & Job** | A job/position held by a worker within a Supervisory Org (`Position Management` uses discrete `Position_Restrictions`; `Job Management` uses headcount). | `Position_ID`, `WID` | Standard (staffing model per Sup Org is tenant-configured) | REST `staffing/v7` `GET /jobs`, `GET /jobs/{ID}` (`jobData` with `Position_ID`, `jobProfile`, `jobType`, `location`, `supervisoryOrganization`); SOAP `Position_Data` (`Position_Detail_DataType`) | `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-044` |
| **Primary Job vs Additional Job (Multiple Jobs)** | A worker has 1 `Primary_Job` (`primaryJob` in REST; `Primary_Job=true` in SOAP) and 0..N `additionalJobs` (created via `Add_Additional_Job`, ended via `End_Additional_Job`, swapped via `Switch_Primary_Job`). Requires tenant setting *"Workers to have multiple jobs"* (`SRC-WD-005`, `SRC-WD-044`). | Each job has its own `Position_ID` / `WID` | Tenant toggle (`Edit Tenant Setup - HCM`) | REST `staffing/v7` `workerData.primaryJob` + `additionalJobs[]`; SOAP `Get_Workers` (`Include_Additional_Jobs=true`) | `SRC-WD-007`, `SRC-WD-037`, `SRC-WD-044` |
| **Supervisory Organization** | Core organizational hierarchy grouping workers and staffing models; inherits BP definitions and role assignments. | `Organization_Reference_ID`, `WID` | Tenant-configured org tree | REST `common/v1` `GET /supervisoryOrganizations`, `staffing/v7` `GET /supervisoryOrganizations/{ID}/members`, `/orgChart` | `SRC-WD-007`, `SRC-WD-035`, `SRC-WD-040` |
| **Manager & Reporting Hierarchy** | Assigned via the `Manager` role (or `Single Assignment Manager`) on a Supervisory Org; `Management_Chain_Data` captures upward hierarchy. | Worker `WID` / `Employee_ID` | Tenant-configured org roles | REST `common/v1` `GET /workers/{ID}/directReports`, `/supervisoryOrganizationsManaged`; SOAP `Include_Management_Chain_Data=true` | `SRC-WD-007`, `SRC-WD-035`, `SRC-WD-037` |
| **Location, Company, Cost Center** | Organizational/site attributes attached to a worker's `Position`. `Company` and `Cost Center` are Organization Types in `Position_Organizations_Data`. | `Location_ID`, `Company_Reference_ID`, `Cost_Center_Reference_ID`, `WID` | Tenant-configured orgs | REST `staffing/v7` `jobData.location`, `organizationAssignmentChanges/{ID}/company`, `/costCenter`; `common/v1` `GET /workers/{ID}/organizations` | `SRC-WD-007`, `SRC-WD-034`, `SRC-WD-035` |
| **Worker Status & Termination Status** | `Worker_Status_Data` tracks `Active` (boolean), `Retired`, `Leave_Status_Data`, `Probation_Status_Data`, and `Termination_Status_Data` (`Terminated` boolean, `Termination_Date`, `Termination_Category`, `Termination_Reason`, `Involuntary_Termination`, `Eligible_For_Rehire_Reference`). | Booleans + Reference IDs / strings | Standard fields; reason codes tenant-configured | SOAP `Get_Workers` -> `Worker_Status_Data`; REST `staffing/v7` `GET /workers?includeTerminatedWorkers=true` | `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-044` |
| **Termination Reason** | Primary, Secondary, and Local (country-specific) reasons driving involuntary/retirement/manager-selectable flags. | `Termination_Subcategory_ID`, `Local_Termination_Reason_ID`, `WID` | Tenant-configured via *Maintain Termination Categories* / *Local Termination Reasons* | SOAP `Terminate_Employee` -> `Primary_Reason_Reference` (required), `Secondary_Reason_Reference`, `Local_Termination_Reason_Reference` | `SRC-WD-005`, `SRC-WD-044` |
| **Hire Date, Effective Date, Last Day of Work** | `Hire_Date` / `Original_Hire_Date` / `Continuous_Service_Date` (`serviceDates`). On termination: `Termination_Date` (effective date = last day of employment), `Last_Day_of_Work` (defaults to termination date, editable), `Pay_Through_Date`. | `xsd:date` (`YYYY-MM-DD`) | Standard | REST `staffing/v7` `GET /workers/{ID}/serviceDates`; SOAP `Worker_Status_Data`, `Terminate_Employee` | `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-032`, `SRC-WD-044` |
| **Rehire** | Hiring a previously terminated worker via `Hire_Employee` (selecting existing pre-hire/worker record) preserves `Employee_ID` unless explicitly changed (`Hire_Employee_Event_Data.Employee_ID` docs: *"For a rehire: Manually enter a unique ID to change the terminated..."*). Eligibility controlled by `Eligible_for_Hire_Reference`. | Existing `Employee_ID` / `WID` + new `Position_ID` | Tenant eligibility rules & BP config | SOAP `Hire_Employee` (`Eligible_for_Hire_Reference` in `Terminate_Employee`) | `SRC-WD-005`, `SRC-WD-044` |

---

## 3. Multiple Jobs / Concurrent Employment vs Full Worker Termination

**Critical Verified Finding** (`SRC-WD-005`, `SRC-WD-007`, `SRC-WD-037`, `SRC-WD-044`):
- In Workday, a worker holding simultaneous positions does so via **Multiple Jobs** (`Primary_Job` + `Additional_Job`(s)), identified by separate `Position_Reference`s under the **same** `Worker` (`Employee_ID` / `WID`).
- **Ending one position (`End_Additional_Job`) does NOT terminate the worker**: `End_Additional_Job` takes `Worker_Reference` + `Position_Reference` and ends only that additional position while the worker remains `Active` in their primary job (or uses `Switch_Primary_Job` if ending the primary job).
- **Terminating the employee (`Terminate_Employee`)** operates at the `Employee_Reference` level (`Import_Terminate_Employee` even includes `End_Additional_Job_Sub_Process`), ending the active employment relationship across the worker unless specific subprocesses/overlap rules apply.
- **Primary Job vs Additional Jobs OpenAPI Schema Confirmation (`SRC-WD-007`)**: In the archived `staffing/v7` OpenAPI specification (`staffing_v7_20261128_oas3.json`), there is **no** `/workers/{ID}/jobs` endpoint. Instead, `GET /workers` and `GET /workers/{ID}` return schema `workerData_c2466b0778c610000d1936006720000e` containing `primaryJob` and `additionalJobs[]` directly, while `GET /jobs` / `GET /jobs/{ID}` (`jobData_1bfa8925c50510000ae4479925510026`) accepts only `effectiveAsOfDay`, `effectiveAsOfMoment`, `limit`, and `offset` (no `worker` query parameter).
- **Note on `POST /workers/{ID}/jobChanges` (`common/v1` & `staffing/v7`)**: Workday explicitly rejects REST `Change Job` without job disambiguation (`400`: *"Worker has additional jobs. This task is not supported for workers with multiple jobs."*, `SRC-WD-034`, `SRC-WD-054`).

---

## 4. Effective-Dated Behavior & SupportFlo Mapping

- Workday staffing entities are **effective-dated**: REST `GET /workers`, `/jobs`, `/serviceDates` accept `effectiveAsOfDay` (local date) and `effectiveAsOfMoment` (millisecond precision), and SOAP `Get_Workers` accepts `Response_Filter/As_Of_Effective_Date` + `As_Of_Entry_DateTime` (`SRC-WD-007`, `SRC-WD-037`).
- **SupportFlo Parity Gap**: SupportFlo's design (`SupportFlo_Enterprise_Offboarding_Prototype_Design.md` §8.1, §14.3) uses a composite `(worker_id, employment_id)` pair (`EMP-10482`, `EMPLOYMENT-10482-IN`) and `/v1/workday/workers/{worker_id}/employments`. In real Workday, there is no separate `employment_id` field; the closest equivalent is `(Worker_ID / WID, Position_ID / job.id)` plus `primaryJob` / `additionalJobs[]`.

---

## 5. Known Limitations, Tenant Dependencies & Unresolved Questions
- **Limitations**: Exact REST response fields for `GET /workers/{ID}` when a worker is terminated (e.g., whether `terminationDate` appears directly in `staffing/v7` `workerData`) were checked in `staffing_v7.json`—`workerData` lists only 8 top-level properties (`id`, `descriptor`, `workerId`, `workerType`, `person`, `prehireId`, `primaryJob`, `additionalJobs`), meaning termination dates/reasons are **not** top-level properties on `staffing/v7` `workerData` and must be read via SOAP `Get_Workers` (`Termination_Status_Data`), `businessProcess/v1` `/events`, or WQL/RaaS (`NOT_FOUND` on `staffing/v7` `workerData`).
- **Tenant Dependencies**: Custom organizations, country-specific local termination reasons, and multiple-jobs tenant opt-in.
- **Unresolved Questions**: `WD-OQ-008` is `PARTIALLY_RESOLVED` (Workday model verified; SupportFlo `employment_id` mapping requires `PRODUCT_DECISION` in Phase 2).
