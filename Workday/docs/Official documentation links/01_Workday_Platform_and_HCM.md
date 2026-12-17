# 01 — Workday Platform Fundamentals & HCM Data Model

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/01_platform_and_hcm_architecture.md, kb/02_worker_lifecycle_and_data_model.md`
- **Primary Sources in Category**: 7 | **Cross-Referenced Sources**: 3
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-001` | Primary | [Workday Developer Site (llms.txt)](#src-wd-001) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-002` | Primary | [Workday Developer Platform (/about)](#src-wd-002) | Redirected to https://developer.workday.com/about (HTTP 200) | `OFFICIAL_REFERENCE_ONLY` |
| `SRC-WD-004` | Primary | [Get Started on the Workday Developer Platform](#src-wd-004) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-031` | Primary | [Concept: Integration IDs (+ Reference ID Maintenance)](#src-wd-031) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-041` | Primary | [Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers](#src-wd-041) | Accessible (HTTP 200 across primary + all 4 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-065` | Primary | [Concept: Integration IDs Best Practices](#src-wd-065) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-071` | Primary | [Reference: Supervisory Organizations](#src-wd-071) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-007` | Cross-Ref | Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007)) | Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-035` | Cross-Ref | Reference: Workers (Common REST) ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-035)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-044` | Cross-Ref | Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification) ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-044)) | Accessible (HTTP 200 across index, all 5 WSDLs, and all 10 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-001 — Workday Developer Site (llms.txt)
- **Source ID**: `SRC-WD-001`
- **Official Document Title**: Workday Developer Site (llms.txt)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/llms.txt
- **Product / Service Area**: Workday Developer Platform / All Public Developer Docs & API Specs
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: 1,435 lines (149,436 bytes)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (interactive Console/App Builder require developer account) — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Header retrieval rules, ## Documentation, ## APIs
- **Related Knowledge Base Document**: `kb/01_platform_and_hcm_architecture.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes /doc/{docId}.md Markdown retrieval pattern and links to services_oas3.json, soap_services.json, soap_versions.json, and all public WCP docs. Key Topic Scope: Master index of AI-readable Markdown documentation and machine-readable API catalogs.

### SRC-WD-002 — Workday Developer Platform (/about)
- **Source ID**: `SRC-WD-002`
- **Official Document Title**: Workday Developer Platform (/about)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/
- **Product / Service Area**: Workday Developer Platform
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: Site bundle v4.46.698
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (SPA shell) — **Redirected to https://developer.workday.com/about (HTTP 200)**
- **Relevant Sections or Operations**: Root SPA HTML shell (5,378 bytes)
- **Related Knowledge Base Document**: `kb/01_platform_and_hcm_architecture.md`
- **Evidence Verification Status**: `OFFICIAL_REFERENCE_ONLY`
- **Notes & Implementation Relevance**: Portal shell only; Markdown documentation content must be retrieved via SRC-WD-001 (/doc/{docId}.md). Key Topic Scope: Developer portal entry point (SPA shell; redirects to /about).

### SRC-WD-004 — Get Started on the Workday Developer Platform
- **Source ID**: `SRC-WD-004`
- **Official Document Title**: Get Started on the Workday Developer Platform
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-6c547385-848b-4005-ab2c-632f1d6b5688.md
- **Product / Service Area**: Workday Developer Platform
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: Staffing v7 referenced (264 lines)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Before You Begin, Create and Launch Your Workday Tenant, Find and Test API Endpoints, Navigate REST API Explorer
- **Related Knowledge Base Document**: `kb/01_platform_and_hcm_architecture.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes Workday tenant taxonomy and REST confidence levels (Production, Preview, Experimental, Deprecated). Key Topic Scope: Tenants, development tenants, API Explorers (REST, Graph, SOAP, MCP), service tiers.

### SRC-WD-031 — Concept: Integration IDs (+ Reference ID Maintenance)
- **Source ID**: `SRC-WD-031`
- **Official Document Title**: Concept: Integration IDs (+ Reference ID Maintenance)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/lcg1545166913765.md
- **Expanded Official Companion / Specification URLs**:
  - Reference ID Maintenance: https://developer.workday.com/doc/dan1370796368615.md
- **Product / Service Area**: Workday Object Identifiers / Data Model
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: Integration IDs overview + Reference ID Maintenance
- **Related Knowledge Base Document**: `kb/02_worker_lifecycle_and_data_model.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Defines the three-tier Workday identifier system (WID vs Reference ID vs External ID). Key Topic Scope: WID (32-char hex), Reference ID (Type=Value), External ID (System_ID, WD-WID, WD-EMPLID).

### SRC-WD-041 — Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers
- **Source ID**: `SRC-WD-041`
- **Official Document Title**: Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797992079.md
- **Expanded Official Companion / Specification URLs**:
  - Reference: Workers/History: https://developer.workday.com/doc/dan1370797992673.md
  - Reference: Workers/Organizations: https://developer.workday.com/doc/jas1401209342562.md
  - Reference: Workers/Supervisory Organizations Managed: https://developer.workday.com/doc/hug1380053454602.md
  - Reference: Supervisory Organizations/Workers: https://developer.workday.com/doc/dan1370797990836.md
- **Product / Service Area**: Common REST API (Workers & Organizations)
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: common/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + all 4 companion URLs)**
- **Relevant Sections or Operations**: 5 Common REST worker/org reference documents
- **Related Knowledge Base Document**: `kb/02_worker_lifecycle_and_data_model.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes manager direct-reports and worker organization/history REST sub-resources. Key Topic Scope: Reporting hierarchy, manager organizations, worker history endpoints, and exact security domain requirements.

### SRC-WD-065 — Concept: Integration IDs Best Practices
- **Source ID**: `SRC-WD-065`
- **Official Document Title**: Concept: Integration IDs Best Practices
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/hwh1545166437193.md
- **Product / Service Area**: Integrations / Object Identifiers
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: General Recommendations, Connectors and Studio Integrations, EIB Integrations
- **Related Knowledge Base Document**: `kb/02_worker_lifecycle_and_data_model.md, kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Best practices for Employee_ID / WID / Reference_ID usage in integrations and EIBs. Key Topic Scope: Non-sensitive Reference ID naming (visible in Integration IDs report & RaaS URLs); using integration attributes/maps with environment restrictions.

### SRC-WD-071 — Reference: Supervisory Organizations
- **Source ID**: `SRC-WD-071`
- **Official Document Title**: Reference: Supervisory Organizations
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797989680.md
- **Product / Service Area**: Common REST API (Organizations)
- **Relevant Research Category**: Workday Platform Fundamentals & HCM Data Model
- **API or Documentation Version**: common/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: URL Base Path, URI, Description, GET Supervisory Organizations, Examples
- **Related Knowledge Base Document**: `kb/02_worker_lifecycle_and_data_model.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents exact Supervisory Organization REST schema and Reports: Organization permission. Key Topic Scope: common/v1 GET /supervisoryOrganizations and /{id}; Reports: Organization security domain; returns manager descriptor/id and workers sub-resource link.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-007` (OFFICIAL_PUBLIC_VERIFIED) — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007). URL: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json | Relevance here: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1.
- **`SRC-WD-035` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workers (Common REST)**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-035). URL: https://developer.workday.com/doc/dan1370797991225.md | Relevance here: common/v1 GET /workers, workerSummary/workerProfile/timeOffSummary views, Worker Data: Public Worker Reports.
- **`SRC-WD-044` (OFFICIAL_PUBLIC_VERIFIED) — Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-044). URL: https://community.workday.com/sites/default/files/file-hosting/productionapi/index.html | Relevance here: Full v47.1 XSD schemas & docs for Terminate_Employee, Import_Terminate_Employee, End_Contingent_Worker_Contract, Hire_Employee, Change_Job, Add_Additional_Job, End_Additional_Job, Switch_Primary_Job, Assign_Roles, Get_Workers, Get_Former_Workers (non-Workday historical hires only), Update_Workday_Account.
