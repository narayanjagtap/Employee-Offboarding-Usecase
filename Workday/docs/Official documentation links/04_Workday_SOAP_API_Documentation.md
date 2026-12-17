# 04 — Workday SOAP Web Services (WWS) & v47.1 WSDLs

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/05_workday_soap_web_services.md`
- **Primary Sources in Category**: 12 | **Cross-Referenced Sources**: 5
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-006` | Primary | [SOAP API Reference](#src-wd-006) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-008` | Primary | [SOAP Service Catalog (soap_services.json)](#src-wd-008) | Accessible (HTTP 200; archived & SHA-256 verified) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-009` | Primary | [SOAP Service Versions (soap_versions.json)](#src-wd-009) | Accessible (HTTP 200; archived & SHA-256 verified) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-020` | Primary | [Reference: Send Paged Workday SOAP Call](#src-wd-020) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-030` | Primary | [Concept: Workday Web Services & Best Practices](#src-wd-030) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-037` | Primary | [Get Workers (WWS Guide)](#src-wd-037) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-038` | Primary | [Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB](#src-wd-038) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-044` | Primary | [Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)](#src-wd-044) | Accessible (HTTP 200 across index, all 5 WSDLs, and all 10 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-045` | Primary | [Workday Production WWS v47.1 Integrations WSDL & Operation Docs](#src-wd-045) | Accessible (HTTP 200 across WSDL + service HTML + all 4 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-062` | Primary | [Concept: Workday Web Services Response Filter Element](#src-wd-062) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-063` | Primary | [Concept: Import Web Service Pattern](#src-wd-063) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-072` | Primary | [SOAP Operation Directory (v47.1 / 2026R2)](#src-wd-072) | Accessible (HTTP 200; 1,676,425 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-001` | Cross-Ref | Workday Developer Site (llms.txt) ([see 01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-001)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-025` | Cross-Ref | Reference: Workday Web Services Error Messages ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-025)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-033` | Cross-Ref | Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting) ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-033)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-039` | Cross-Ref | REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-039)) | Accessible (HTTP 200 across primary + all 5 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-064` | Cross-Ref | Reference: Workday Web Service Version Reports ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-064)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-006 — SOAP API Reference
- **Source ID**: `SRC-WD-006`
- **Official Document Title**: SOAP API Reference
- **Official Publisher**: Workday, Inc. (Workday Community Content)
- **Exact Original URL**: https://community-content.workday.com/en-us/public/products/platform-and-product-extensions/soap-api-reference.html
- **Product / Service Area**: Workday Web Services (SOAP)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: Links to v47.1 production directory
- **Publication / Update Date**: Posted 2016-03-17, Updated 2026-07-21
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Latest WWS API Documentation Directory
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Discovers v47.1 production WSDL/XSD and operation directory (SRC-WD-044, SRC-WD-045, SRC-WD-072). Key Topic Scope: Directory links to Public WWS API Directory, Operation Directory, Preview Directory, All Versions Directory, REST Directory.

### SRC-WD-008 — SOAP Service Catalog (soap_services.json)
- **Source ID**: `SRC-WD-008`
- **Official Document Title**: SOAP Service Catalog (soap_services.json)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/bundles/soap-api-explorer/soap_services.json
- **Product / Service Area**: Workday Web Services (SOAP)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: v40.1 in SOAP Explorer bundle (superseded by v47.1 on Community SRC-WD-044)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (archived locally in specifications/soap/soap_services.json) — **Accessible (HTTP 200; archived & SHA-256 verified)**
- **Relevant Sections or Operations**: Full JSON service list
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Identifies SOAP service names; Community directory (SRC-WD-044) provides newer v47.1 WSDLs. Key Topic Scope: Catalog of public SOAP services (Human_Resources, Staffing, Identity_Management, Integrations, Notification, External_Integrations, etc.).

### SRC-WD-009 — SOAP Service Versions (soap_versions.json)
- **Source ID**: `SRC-WD-009`
- **Official Document Title**: SOAP Service Versions (soap_versions.json)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/bundles/soap-api-explorer/soap_versions.json
- **Product / Service Area**: Workday Web Services (SOAP)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: 68 versions up to v40.1 (2023-05-05) in Explorer JSON
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (archived locally in specifications/soap/soap_versions.json) — **Accessible (HTTP 200; archived & SHA-256 verified)**
- **Relevant Sections or Operations**: Full JSON version list
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents SOAP versioning timeline and proves Developer Explorer bundle stops at v40.1 whereas Production Community WSDLs reach v47.1 (2026R2). Key Topic Scope: Release history of SOAP WWS versions (v1-v40.1 in Explorer bundle; see SRC-WD-044 for v9-v47.1).

### SRC-WD-020 — Reference: Send Paged Workday SOAP Call
- **Source ID**: `SRC-WD-020`
- **Official Document Title**: Reference: Send Paged Workday SOAP Call
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-9b8d0ceb-07a0-4f56-b796-ae2ae48ea23d.md
- **Product / Service Area**: Orchestrate / SOAP Web Services
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full document (60 lines)
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes SOAP paging loop semantics and invalid reference handling. Key Topic Scope: Calling paginated SOAP WWS, Include Invalid Reference Responses, timeouts & retries.

### SRC-WD-030 — Concept: Workday Web Services & Best Practices
- **Source ID**: `SRC-WD-030`
- **Official Document Title**: Concept: Workday Web Services & Best Practices
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797670978.md
- **Expanded Official Companion / Specification URLs**:
  - Concept: Workday Web Services Best Practices: https://developer.workday.com/doc/jas1382993320287.md
- **Product / Service Area**: Workday Web Services (SOAP)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: WWS Architecture
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: Concept + Best Practices documents
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents SOAP versioning lifecycle, Put vs Import patterns, and why Descriptors are not unique keys. Key Topic Scope: SOAP versioning (v15 versionless fallback, 18-mo EOL notice), + multi-service WSDL, As_Of_Entry_DateTime paging, Put vs Import vs Bulk Import, non-unique Descriptor warning.

### SRC-WD-037 — Get Workers (WWS Guide)
- **Source ID**: `SRC-WD-037`
- **Official Document Title**: Get Workers (WWS Guide)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-1f289b82-801e-434e-9e5a-aef66bc35179.md
- **Product / Service Area**: Human_Resources SOAP Service
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: Human_Resources SOAP
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full Get Workers WWS guide
- **Related Knowledge Base Document**: `kb/02_worker_lifecycle_and_data_model.md, kb/05_workday_soap_web_services.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Crucial evidence for polling/reconciling worker status changes, rescinds, and corrections via SOAP. Key Topic Scope: Transaction_Log_Criteria_Data (Updated_* AND Effective_*), rescinds/corrections returned, Response_Filter, contextual security domains (Worker Data: Public Worker Reports + Worker Data: Workers).

### SRC-WD-038 — Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB
- **Source ID**: `SRC-WD-038`
- **Official Document Title**: Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-75714856-a4bb-48a2-bcde-31dc017d4197.md
- **Expanded Official Companion / Specification URLs**:
  - Concept: Integration Events and Integration Process Events: https://developer.workday.com/doc/GUID-abc27564-24fc-4d7c-a10d-5124331f4f3b.md
  - Concept: Orchestrate for Integrations: https://developer.workday.com/doc/GUID-9b47ff65-39b0-4b29-8847-5ecdeeb7e088.md
  - Configure Extend Apps to Manage Data Using EIBs: https://developer.workday.com/doc/GUID-48a53305-19de-4b70-92d8-2f28cd94a222-enHYPHENus.md
- **Product / Service Area**: Staffing SOAP / Integrations
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: Staffing SOAP / Integrations
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + all 3 companion URLs)**
- **Relevant Sections or Operations**: Hire Employee WWS Guide + Integration Events + Orchestrate + EIB docs
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/05_workday_soap_web_services.md, kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Clarifies rehire vs pre-hire rules and Workday Integration Event model. Key Topic Scope: Hire_Employee rehire rules, Create Workday Account Service vs Action step, Integration Event vs Integration Process Event, EIB security.

### SRC-WD-044 — Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)
- **Source ID**: `SRC-WD-044`
- **Official Document Title**: Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)
- **Official Publisher**: Workday, Inc. (Workday Community File Hosting)
- **Exact Original URL**: https://community.workday.com/sites/default/files/file-hosting/productionapi/index.html
- **Expanded Official Companion / Specification URLs**:
  - Staffing v47.1 WSDL (+ embedded XSD): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/Staffing.wsdl
  - Human_Resources v47.1 WSDL (+ embedded XSD): https://community.workday.com/sites/default/files/file-hosting/productionapi/Human_Resources/v47.1/Human_Resources.wsdl
  - Identity_Management v47.1 WSDL (+ embedded XSD): https://community.workday.com/sites/default/files/file-hosting/productionapi/Identity_Management/v47.1/Identity_Management.wsdl
  - External_Integrations v47.1 WSDL (+ embedded XSD): https://community.workday.com/sites/default/files/file-hosting/productionapi/External_Integrations/v47.1/External_Integrations.wsdl
  - Notification v47.1 WSDL (+ embedded XSD): https://community.workday.com/sites/default/files/file-hosting/productionapi/Notification/v47.1/Notification.wsdl
  - Terminate_Employee (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/Terminate_Employee.html
  - Import_Terminate_Employee (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/Import_Terminate_Employee.html
  - End_Contingent_Worker_Contract (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/End_Contingent_Worker_Contract.html
  - Hire_Employee (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/Hire_Employee.html
  - Add_Additional_Job (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/Add_Additional_Job.html
  - End_Additional_Job (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/End_Additional_Job.html
  - Switch_Primary_Job (Staffing v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Staffing/v47.1/Switch_Primary_Job.html
  - Get_Workers (Human_Resources v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Human_Resources/v47.1/Get_Workers.html
  - Get_Former_Workers (Human_Resources v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Human_Resources/v47.1/Get_Former_Workers.html
  - Update_Workday_Account (Human_Resources v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Human_Resources/v47.1/Update_Workday_Account.html
- **Product / Service Area**: Workday Web Services (SOAP v47.1 / 2026R2)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: v47.1
- **Publication / Update Date**: v47.1 (2026R2)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (5 WSDLs with embedded XSDs archived locally in specifications/soap/v47.1/) — **Accessible (HTTP 200 across index, all 5 WSDLs, and all 10 operation HTMLs)**
- **Relevant Sections or Operations**: Production WSDL embedded XSDs and 10+ operation HTML specifications
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/05_workday_soap_web_services.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Primary verified contract source for SOAP termination, concurrent jobs, worker reads, and account updates; proves Get_Former_Workers is only for legacy non-Workday historical hires (terminated Workday workers remain in Get_Workers). Key Topic Scope: Full v47.1 XSD schemas & docs for Terminate_Employee, Import_Terminate_Employee, End_Contingent_Worker_Contract, Hire_Employee, Change_Job, Add_Additional_Job, End_Additional_Job, Switch_Primary_Job, Assign_Roles, Get_Workers, Get_Former_Workers (non-Workday historical hires only), Update_Workday_Account.

### SRC-WD-045 — Workday Production WWS v47.1 Integrations WSDL & Operation Docs
- **Source ID**: `SRC-WD-045`
- **Official Document Title**: Workday Production WWS v47.1 Integrations WSDL & Operation Docs
- **Official Publisher**: Workday, Inc. (Workday Community File Hosting)
- **Exact Original URL**: https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Integrations.wsdl
- **Expanded Official Companion / Specification URLs**:
  - Integrations v47.1 Service HTML: https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Integrations.html
  - Rescind_Business_Process (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Rescind_Business_Process.html
  - Cancel_Business_Process (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Cancel_Business_Process.html
  - Reassign_Business_Process_Step (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Reassign_Business_Process_Step.html
  - Get_Event_Detail (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Get_Event_Detail.html
- **Product / Service Area**: Workday Web Services (Integrations v47.1)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: v47.1
- **Publication / Update Date**: v47.1 (2026R2)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (WSDL + embedded XSD archived locally in specifications/soap/v47.1/Integrations.wsdl) — **Accessible (HTTP 200 across WSDL + service HTML + all 4 operation HTMLs)**
- **Relevant Sections or Operations**: Integrations WSDL + BP lifecycle operation HTML specs
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/05_workday_soap_web_services.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes SOAP BP rescind, cancel, step reassignment, and event detail inspection contracts. Key Topic Scope: Full v47.1 schemas & validation rules for Rescind_Business_Process, Cancel_Business_Process (cannot cancel participation steps), Reassign_Business_Process_Step (cannot reassign DocuSign steps), Get_Event_Detail.

### SRC-WD-062 — Concept: Workday Web Services Response Filter Element
- **Source ID**: `SRC-WD-062`
- **Official Document Title**: Concept: Workday Web Services Response Filter Element
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/jas1383238226367.md
- **Product / Service Area**: Workday Web Services (SOAP)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: WWS Architecture
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: As_Of Filter Elements, Paging, Paging Consistency, Paging Optimization
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: CRITICAL timezone & paging evidence: explicit example confirms omitting As_Of_Effective_Date defaults paged WWS queries to the ISU's Pacific Timezone. Key Topic Scope: Response_Filter As_Of_Effective_Date (defaults to ISU Pacific Timezone if omitted), As_Of_Entry_DateTime, Page (starts at 1) & Count (def 100, max 999), optimized paging.

### SRC-WD-063 — Concept: Import Web Service Pattern
- **Source ID**: `SRC-WD-063`
- **Official Document Title**: Concept: Import Web Service Pattern
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/jas1383674390835.md
- **Product / Service Area**: Workday Web Services (SOAP Bulk / Import)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: WWS Import Pattern
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Using an Import Web Service, Bulk Import Web Services
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Directly explains how Import_Terminate_Employee behaves asynchronously in real Workday for 500-exit bulk batches. Key Topic Scope: Import pattern (Import_Process_Reference WID, Get_Import_Processes, Get_Import_Process_Messages, Process Monitor) & x-bulk-processing-mode-override header (high-concurrency, low-concurrency, serial).

### SRC-WD-072 — SOAP Operation Directory (v47.1 / 2026R2)
- **Source ID**: `SRC-WD-072`
- **Official Document Title**: SOAP Operation Directory (v47.1 / 2026R2)
- **Official Publisher**: Workday, Inc. (Workday Community File Hosting)
- **Exact Original URL**: https://community.workday.com/sites/default/files/file-hosting/productionapi/operations/index.html
- **Product / Service Area**: Workday Web Services (SOAP v47.1)
- **Relevant Research Category**: Workday SOAP Web Services (WWS) & v47.1 WSDLs
- **API or Documentation Version**: v47.1
- **Publication / Update Date**: v47.1 (2026R2)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200; 1,676,425 bytes HTML)**
- **Relevant Sections or Operations**: Full Operations Directory table (v47.1 / 2026R2)
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Cross-verifies existence and owning services of Add_Additional_Job, Terminate_Employee, Import_Terminate_Employee, and related lifecycle operations. Key Topic Scope: Complete alphabetical directory of all public v47.1 WWS operations mapped to their owning web services.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-001` (OFFICIAL_PUBLIC_VERIFIED) — Workday Developer Site (llms.txt)**: Hosted primarily in [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-001). URL: https://developer.workday.com/llms.txt | Relevance here: Master index of AI-readable Markdown documentation and machine-readable API catalogs.
- **`SRC-WD-025` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workday Web Services Error Messages**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-025). URL: https://developer.workday.com/doc/hug1399941147933.md | Relevance here: SOAP Faults (HTTP 500, Client.authenticationError, Client.validationError, Server.error, username@tenant rule).
- **`SRC-WD-033` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-033). URL: https://developer.workday.com/doc/dan1370797408285.md | Relevance here: 429 REST/RaaS & 500 SOAP throttling, 2h/30m paged cache, ISU Pacific Time, Date YYYY-MM-DD strips TZ, SOAP DateTime returns Pacific Time, EIB/Message Queue limits.
- **`SRC-WD-039` (OFFICIAL_PUBLIC_VERIFIED) — REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-039). URL: https://developer.workday.com/doc/GUID-6f06b090-c7b5-47cc-b929-d2a1f1116eef-enHYPHENus.md | Relevance here: S1-S38 REST error codes (incl. S38 Post Update Transaction Timeout), x-validate-only, wd-warning-action, wd-request-timeout (def 10m / max 30m, 499/503), SOAP X-Validate-Only.
- **`SRC-WD-064` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workday Web Service Version Reports**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-064). URL: https://developer.workday.com/doc/sco1548186255920.md | Relevance here: Web Service Change Log and API Change Log tenant reports for tracking WWS version additions and reference ID changes.
