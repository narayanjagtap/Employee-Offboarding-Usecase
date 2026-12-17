# 05 — Workday SOAP Web Services (WWS)

- **Purpose**: Document Workday Web Services (SOAP) architecture, versions, WSDL/XSD schemas, authentication, pagination, faults, and operation-level comparison against REST for employee offboarding.
- **Scope**: Production WWS `v47.1` (`Human_Resources`, `Staffing`, `Integrations`, `Identity_Management`, `External_Integrations`, `Notification`), `soap_services.json`, `soap_versions.json`, and WSDL/XSD inspection.
- **Primary Sources**: `SRC-WD-006`, `SRC-WD-008`, `SRC-WD-009`, `SRC-WD-020`, `SRC-WD-025`, `SRC-WD-026`, `SRC-WD-030`, `SRC-WD-037`, `SRC-WD-044`, `SRC-WD-045`
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED` from `v47.1` WSDLs and operation docs on `community.workday.com`.

---

## 1. SOAP Service Catalog & Versioning Discrepancy Note

- **Catalog vs Production Version**:
  - `developer.workday.com/bundles/soap-api-explorer/soap_versions.json` (`SRC-WD-009`) lists 68 historical versions ending at **`v40.1`** (2023-05-05).
  - Meanwhile, the official **Public Web Services API Directory** (`SRC-WD-006`, `SRC-WD-044`) on `community.workday.com` is actively updated and publishes up to **`v47.1`** (`v9` through `v47.1`).
- **Endpoint Pattern** (`SRC-WD-030`, `SRC-WD-037`):
  - `https://{tenantHostname}/ccx/service/{tenant}/{ServiceName}/{version}` (e.g., `/ccx/service/gms/Staffing/v47.1`).
  - WSDL retrieval supports combining multiple services with `+`: `/ccx/service/{tenant}/Staffing+Human_Resources?wsdl` (`SRC-WD-030`).
  - Versionless requests default to `v15` (until `v15` EOL) and are strongly discouraged (`SRC-WD-030`).

---

## 2. Verified Key SOAP Services & Operations (`v47.1`)

| Service (`v47.1`) | Total Ops | Offboarding-Relevant Operations | Request / Response & Reference IDs | Key Verified Details |
|---|---|---|---|---|
| **Staffing** | 147 | `Terminate_Employee`, `Import_Terminate_Employee`, `End_Contingent_Worker_Contract`, `Hire_Employee`, `Import_Hire_Employee`, `Change_Job`, `Add_Additional_Job`, `End_Additional_Job`, `Bulk_Import_End_Additional_Job`, `Switch_Primary_Job`, `Assign_Roles`, `Get_Workers`, `Get_Notice_Periods_for_Worker` | Uses `Employee_Reference` / `Worker_Reference` (`WID`, `Employee_ID`, `Contingent_Worker_ID`), `Business_Process_Parameters` (`Auto_Complete`, `Run_Now`, `Discard_On_Exit_Validation_Error`, `Comment_Data`). Returns `Event_Reference` (or `Import_Process_Reference` for `Import_*`). | `Terminate_Employee` requires `Employee_Reference`, `Termination_Date` (`date`), `Primary_Reason_Reference`; optional `Last_Day_of_Work`, `Pay_Through_Date`, `Resignation_Date`, `Notification_Date`, `Eligible_for_Hire_Reference`, `Close_Position`, `Job_Overlap_Allowed`, subprocesses. **No `Correct_Termination` op exists in WSDL.** |
| **Human_Resources** | 322 | `Get_Workers`, `Get_Employee`, `Get_Contingent_Worker`, `Get_Former_Workers`, `Get_Worker_Event_History`, `Get_Workday_Account`, `Update_Workday_Account`, `Add_Workday_Account` | `Get_Workers_Request` supports `Request_References`, `Request_Criteria` (`Transaction_Log_Criteria_Data`, `Exclude_Inactive_Workers`, `Organization_Reference`), `Response_Filter` (`As_Of_Effective_Date`, `As_Of_Entry_DateTime`, `Page`, `Count` 1–999), `Response_Group`. | `Get_Workers` returns `Worker_Status_Data` (`Active`, `Termination_Status_Data`), `Employment_Data` (`Worker_Job_Data` with `Primary_Job`), `User_Account_Data`, and `Transaction_Log_Corrected_And_Rescinded_Data`. `Update_Workday_Account` sets `Account_Disabled` and `Account_Expiration_Date` (Pacific Time). `Get_Former_Workers` is for non-Workday historical hires only. |
| **Integrations** | 34 | `Rescind_Business_Process`, `Cancel_Business_Process`, `Approve_Business_Process`, `Deny_Business_Process`, `Send_Back_Business_Process`, `Reassign_Business_Process_Step`, `Get_Event_Detail`, `Get_Business_Process_Delegations`, `Put_Business_Process_Delegation` | Takes `Event_Reference` (`WID` / `Event_ID`) or `Event_Record_Reference` (`WID` / `IID`) + `Comment` / `Reason`. | `Cancel_Business_Process` **cannot** cancel BPs awaiting a participation step (`SRC-WD-045`). `Reassign_Business_Process_Step` cannot reassign DocuSign steps. `Get_Event_Detail` retrieves event state, process history, and remaining steps. |
| **Identity_Management** | 2 | `Get_Workday_Account_Signons` | `From_DateTime`, `To_DateTime`, `User_Name` regex, `Workday_Account_Reference` | Audits user sign-on activity. |
| **External_Integrations** | 1 | `Receive_Launch_Integration_Event` | `Launch_Integration_Event_Data` (`Integration_Event_Reference`, `Parent_Event_Reference`, `Sent_On`, `Document_ID`) | Outbound integration launch payload schema. |

---

## 3. SOAP Authentication, Headers, Pagination & Faults

- **Authentication** (`SRC-WD-025`, `SRC-WD-026`, `SRC-WD-030`, `SRC-WD-039`):
  - Traditional WWS integrations use **WS-Security UsernameToken** (`{username}@{tenant}`, e.g. `ISU_benefits@my_tenant`, `SRC-WD-025`), X.509 certificate auth, or OAuth 2.0 via API Client / WCP API Gateway (`SRC-WD-026`, `SRC-WD-039`).
  - SOAP operations require **Integration Permissions** (`Get` / `Put`) on Domain Security Policies (`SRC-WD-013`).
- **Headers** (`SRC-WD-039`):
  - `wd-external-request-id`, `wd-external-application-id`, `wd-external-originator-id` (max 50 chars logged).
  - `X-Validate-Only: 1` (validates without persisting; available `v27.0+`, returns `<wd:Validate_Only>1</wd:Validate_Only>`).
  - `wd-request-timeout` (milliseconds).
- **Pagination** (`SRC-WD-020`, `SRC-WD-037`, `SRC-WD-044`):
  - Request uses `Response_Filter` (`Page`, `Count` up to 999 or 100 depending on service; best practice: pin `As_Of_Effective_Date` + `As_Of_Entry_DateTime` so Workday caches the snapshot).
  - Cache persists 2 hours between pages / 30 min after last page (`SRC-WD-033`).
  - Response returns `Response_Results` (`Total_Results`, `Total_Pages`, `Page_Results`, `Page`).
- **SOAP Faults** (`SRC-WD-025`):
  - Returned with **HTTP 500 Internal Server Error** and `<SOAP-ENV:Fault>`:
    - `SOAP-ENV:Client.authenticationError` (invalid username/password or missing `@tenant`)
    - `SOAP-ENV:Client.validationError` (invalid ID, EOL version, invalid version string missing `v` prefix)
    - `SOAP-ENV:Server.error` (missing tenant in username: `Customer id was not specified`)
    - `ns0:Server` (bad service/endpoint URL)
  - High-load throttling on SOAP also returns **HTTP 500** (`SRC-WD-033`).

---

## 4. Operation-Level Comparison: REST vs SOAP

| Capability | REST API | SOAP WWS (`v47.1`) | Winner / Simulator Guidance |
|---|---|---|---|
| Read worker + employment + termination status | `staffing/v7` `GET /workers` (lacks termination date/reason fields) | `Human_Resources` / `Staffing` `Get_Workers` (full `Termination_Status_Data`, `Primary_Job`, `User_Account_Data`, `Transaction_Log`) | **SOAP** is richer; REST requires supplementing with `businessProcess/v1` or WQL |
| Initiate `Terminate Employee` | **None** | `Staffing`: `Terminate_Employee`, `Import_Terminate_Employee` | **SOAP only** (or UI) |
| Disable / expire `Workday Account` | **None** | `Human_Resources`: `Update_Workday_Account` | **SOAP only** (or BP `Terminate User Account` step / UI) |
| Add / End Additional Job | **None** | `Staffing`: `Add_Additional_Job`, `End_Additional_Job`, `Switch_Primary_Job` | **SOAP only** |
| Inspect BP event status & steps | `businessProcess/v1` `GET /events/{ID}`, `/inProgressSteps`, `/completedSteps`, `/remainingSteps` | `Integrations`: `Get_Event_Detail` | **Both** (REST is cleaner JSON) |
| Cancel / Rescind BP | `businessProcess/v1` `POST /events/{ID}/cancel`, `/rescind` | `Integrations`: `Cancel_Business_Process`, `Rescind_Business_Process` | **Both** (REST `cancel` works on awaiting participation steps where SOAP `Cancel_Business_Process` errors) |
| Reassign BP Step | `businessProcess/v1` `POST /eventSteps/{ID}/reassign` | `Integrations`: `Reassign_Business_Process_Step` | **Both** |
| Bulk terminations | `batch/v1` (max 375 subrequests, **no** terminate REST op to call inside it) | `Staffing`: `Import_Terminate_Employee` | **SOAP Import** (or EIB) |

---

## 5. Known Limitations, Tenant Dependencies & Unresolved Questions
- **Limitations**: Detailed `Constrained Security Support by Selected Operations` table on Community (`SRC-WD-049`) is `OFFICIAL_GATED`.
- **Unresolved Questions**: `WD-OQ-001` & `WD-OQ-011` (whether AutomationEdge uses SOAP WWS, REST, or SupportFlo canonical APIs).
- **Implementation Implications**: If real Workday protocol parity is required, SOAP WWS (`Staffing` + `Human_Resources` + `Integrations`) is indispensable because Workday REST lacks termination, account update, and additional-job write operations.
