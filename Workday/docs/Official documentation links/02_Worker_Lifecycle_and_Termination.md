# 02 — Worker Lifecycle, Change Job & Termination

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/02_worker_lifecycle_and_data_model.md, kb/03_hire_change_termination_rescind.md`
- **Primary Sources in Category**: 4 | **Cross-Referenced Sources**: 8
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-005` | Primary | [Termination and Business Process Templates](#src-wd-005) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-034` | Primary | [Reference: Workers/Job Changes](#src-wd-034) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-054` | Primary | [Change Jobs REST APIs](#src-wd-054) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-074` | Primary | [Change Job Configurations (HCM Core Supplemental for Administrators)](#src-wd-074) | Accessible (HTTP 200; 80,958 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-007` | Cross-Ref | Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007)) | Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-031` | Cross-Ref | Concept: Integration IDs (+ Reference ID Maintenance) ([see 01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-031)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-037` | Cross-Ref | Get Workers (WWS Guide) ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-037)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-038` | Cross-Ref | Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-038)) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-043` | Cross-Ref | Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-043)) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-044` | Cross-Ref | Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification) ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-044)) | Accessible (HTTP 200 across index, all 5 WSDLs, and all 10 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-045` | Cross-Ref | Workday Production WWS v47.1 Integrations WSDL & Operation Docs ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-045)) | Accessible (HTTP 200 across WSDL + service HTML + all 4 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-072` | Cross-Ref | SOAP Operation Directory (v47.1 / 2026R2) ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-072)) | Accessible (HTTP 200; 1,676,425 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-005 — Termination and Business Process Templates
- **Source ID**: `SRC-WD-005`
- **Official Document Title**: Termination and Business Process Templates
- **Official Publisher**: Workday, Inc. (Workday Education — HCM Core Supplemental for Administrators)
- **Exact Original URL**: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/termination-and-business-process-templates.html
- **Product / Service Area**: Workday HCM Core / Business Processes
- **Relevant Research Category**: Worker Lifecycle, Change Job & Termination
- **API or Documentation Version**: Current Workday Education manual (393 extracted lines)
- **Publication / Update Date**: 2026-07-10
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Termination, Initiating a Termination, Termination Dates, Manage Items for Terminated Workers, Disable Account for Terminated Workers, Job Overlap, Correct Termination, Business Process Templates
- **Related Knowledge Base Document**: `kb/02_worker_lifecycle_and_data_model.md, kb/03_hire_change_termination_rescind.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Crucial evidence: Termination does NOT automatically disable Workday login unless Terminate User Account step is configured; worker terminates at 00:00:01 the day after Termination_Date in worker's timezone; Correct vs Rescind behaviors documented. Key Topic Scope: Termination BP initiation, resignation, severance, reasons, notice periods, dates/timezones, Manage BP for Worker, Assign Roles, Disable Account (Terminate User Account), Job Overlap, Correct Termination, No Show, BP Templates.

### SRC-WD-034 — Reference: Workers/Job Changes
- **Source ID**: `SRC-WD-034`
- **Official Document Title**: Reference: Workers/Job Changes
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797990026.md
- **Product / Service Area**: Staffing REST API
- **Relevant Research Category**: Worker Lifecycle, Change Job & Termination
- **API or Documentation Version**: staffing/v1+ / v7
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full reference doc
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents concurrent-employment edge case in REST Change Job endpoint (paired with SRC-WD-054). Key Topic Scope: POST /workers/{ID}/jobChanges restrictions (fails for workers with multiple jobs) & 400 validation errors.

### SRC-WD-054 — Change Jobs REST APIs
- **Source ID**: `SRC-WD-054`
- **Official Document Title**: Change Jobs REST APIs
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/uxy1596042655617.md
- **Product / Service Area**: Staffing REST API / Change Job
- **Relevant Research Category**: Worker Lifecycle, Change Job & Termination
- **API or Documentation Version**: staffing REST
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: URL Base Path, Security Considerations, Initiating a Change Job Event, Editing, Submitting, Saving for Later, Prompt Values, Checking Validations
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Shows how Workday exposes REST BP initiation specifically when backed by a dedicated REST initiating action (present on Change Job, absent on Terminate Employee). Key Topic Scope: POST /workers/{ID}/jobChanges, Change Job (REST Service) BP policy initiating action, multi-position job selection rules, prompt values & validation checks.

### SRC-WD-074 — Change Job Configurations (HCM Core Supplemental for Administrators)
- **Source ID**: `SRC-WD-074`
- **Official Document Title**: Change Job Configurations (HCM Core Supplemental for Administrators)
- **Official Publisher**: Workday, Inc. (Workday Education)
- **Exact Original URL**: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/change-job-configurations.html
- **Product / Service Area**: Workday HCM Core / Change Job
- **Relevant Research Category**: Worker Lifecycle, Change Job & Termination
- **API or Documentation Version**: Workday Education Manual (Updated 2026-07-10)
- **Publication / Update Date**: 2026-07-10
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200; 80,958 bytes HTML)**
- **Relevant Sections or Operations**: Overview, Objectives, Change Job
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents functional Change Job workflow mechanics alongside REST (SRC-WD-054) and SOAP Change_Job contracts. Key Topic Scope: Change Job BP template deployment, cross-org coordination (HR, Payroll, IT), promotions/transfers/position & location changes.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-007` (OFFICIAL_PUBLIC_VERIFIED) — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007). URL: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json | Relevance here: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1.
- **`SRC-WD-031` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Integration IDs (+ Reference ID Maintenance)**: Hosted primarily in [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-031). URL: https://developer.workday.com/doc/lcg1545166913765.md | Relevance here: WID (32-char hex), Reference ID (Type=Value), External ID (System_ID, WD-WID, WD-EMPLID).
- **`SRC-WD-037` (OFFICIAL_PUBLIC_VERIFIED) — Get Workers (WWS Guide)**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-037). URL: https://developer.workday.com/doc/GUID-1f289b82-801e-434e-9e5a-aef66bc35179.md | Relevance here: Transaction_Log_Criteria_Data (Updated_* AND Effective_*), rescinds/corrections returned, Response_Filter, contextual security domains (Worker Data: Public Worker Reports + Worker Data: Workers).
- **`SRC-WD-038` (OFFICIAL_PUBLIC_VERIFIED) — Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-038). URL: https://developer.workday.com/doc/GUID-75714856-a4bb-48a2-bcde-31dc017d4197.md | Relevance here: Hire_Employee rehire rules, Create Workday Account Service vs Action step, Integration Event vs Integration Process Event, EIB security.
- **`SRC-WD-043` (OFFICIAL_PUBLIC_VERIFIED) — Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-043). URL: https://developer.workday.com/doc/GUID-0df5cd55-e578-43d3-b58f-ae98825d1df0-enHYPHENus.md | Relevance here: businessProcess/v1 /events, /cancel, /rescind, /eventSteps, /reassign, /approve, /deny, /sendBack; no bulk support.
- **`SRC-WD-044` (OFFICIAL_PUBLIC_VERIFIED) — Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-044). URL: https://community.workday.com/sites/default/files/file-hosting/productionapi/index.html | Relevance here: Full v47.1 XSD schemas & docs for Terminate_Employee, Import_Terminate_Employee, End_Contingent_Worker_Contract, Hire_Employee, Change_Job, Add_Additional_Job, End_Additional_Job, Switch_Primary_Job, Assign_Roles, Get_Workers, Get_Former_Workers (non-Workday historical hires only), Update_Workday_Account.
- **`SRC-WD-045` (OFFICIAL_PUBLIC_VERIFIED) — Workday Production WWS v47.1 Integrations WSDL & Operation Docs**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-045). URL: https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Integrations.wsdl | Relevance here: Full v47.1 schemas & validation rules for Rescind_Business_Process, Cancel_Business_Process (cannot cancel participation steps), Reassign_Business_Process_Step (cannot reassign DocuSign steps), Get_Event_Detail.
- **`SRC-WD-072` (OFFICIAL_PUBLIC_VERIFIED) — SOAP Operation Directory (v47.1 / 2026R2)**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-072). URL: https://community.workday.com/sites/default/files/file-hosting/productionapi/operations/index.html | Relevance here: Complete alphabetical directory of all public v47.1 WWS operations mapped to their owning web services.
