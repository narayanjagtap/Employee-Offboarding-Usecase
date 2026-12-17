# Workday Simulator — Official Documentation & Source Research Register

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Phase**: Phase 0 Complete | Phase 1 Complete *(subject to `OFFICIAL_GATED` Resource Center docs `SRC-WD-046`–`051` and tenant-specific limitations)* | Official Reference Library Organized | **Phase 2 Complete with Documented Limitations — Ready for Stage 02** *(external `SRC-AE-*` / `SRC-MSFT-*` libraries kept separate; see §2A)* | Simulator Implementation Not Started
- **Last Updated**: 2026-12-14
- **Categorized Reference Library**: [`Official documentation links/README.md`](./Official%20documentation%20links/README.md) | [`WORKDAY_OFFICIAL_SOURCE_CATALOG.json`](./Official%20documentation%20links/WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Archived Machine-Readable Specs**: [`Official documentation links/specifications/MANIFEST.md`](./Official%20documentation%20links/specifications/MANIFEST.md)
- **Feature Traceability Matrix**: [`WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md`](./WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md)

---

## 1. Source Verification Rules & Evidence Classifications

Every source in this canonical register includes all 13 required metadata fields and an evidence classification from the table below. Categorized navigation lives in [`Official documentation links/`](./Official%20documentation%20links/README.md) without conflicting source IDs.

| Classification | Meaning |
|---|---|
| `OFFICIAL_PUBLIC_VERIFIED` | Official public content accessed and verified in full for the cited sections |
| `OFFICIAL_GATED` | Official documentation exists, but access requires Workday login, customer/partner credentials, or tenant access |
| `OFFICIAL_TENANT_SPECIFIC` | Behavior depends on a configured Workday tenant (domains, BPs, custom objects, security policies) |
| `OFFICIAL_REFERENCE_ONLY` | Official reference identified (e.g., index entry, URL verified reachable), detailed content not yet verified |
| `SECONDARY_CONTEXT_ONLY` | Third-party information (e.g., community blogs, vendor guides); context only, never sole proof of Workday behavior |
| `UNVERIFIED` | Claim or assumption not yet supported by reliable evidence |
| `NOT_FOUND` | Required official evidence was searched for and not located |

### Technical Retrieval Note (Verified in Phase 0 & Phase 1)
- `https://developer.workday.com/` is a React Single-Page Application (SPA); scraping `/documentation/{docId}/...` HTML returns only a ~5–8 KB SPA shell.
- Per `https://developer.workday.com/llms.txt` (`SRC-WD-001`):
  - Fetch Markdown directly via `https://developer.workday.com/doc/{docId}.md`.
  - Full OpenAPI 3 / Swagger JSON specifications for REST services are hosted at `https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/{specFilePath}` (`SRC-WD-007`).
  - Production SOAP `v47.1` (`2026R2`) HTML docs and full WSDL/XSD files are hosted publicly at `https://community.workday.com/sites/default/files/file-hosting/productionapi/{Service}/v47.1/{Service}.wsdl` and `{Operation}.html` (`SRC-WD-044`, `SRC-WD-045`, `SRC-WD-072`).

---

## 2. Categorized Library Navigation (`Official documentation links/`)

| Category Document | Topic Coverage | Source Count (Primary / Cross-Ref) |
|---|---|---:|
| [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md) | Workday Platform Fundamentals & HCM Data Model | 7 / 3 |
| [`Official documentation links/02_Worker_Lifecycle_and_Termination.md`](./Official%20documentation%20links/02_Worker_Lifecycle_and_Termination.md) | Worker Lifecycle, Change Job & Termination | 4 / 8 |
| [`Official documentation links/03_Workday_REST_API_Documentation.md`](./Official%20documentation%20links/03_Workday_REST_API_Documentation.md) | Workday REST APIs & OpenAPI Specifications | 5 / 19 |
| [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md) | Workday SOAP Web Services (WWS) & v47.1 WSDLs | 12 / 5 |
| [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md) | Authentication, OAuth 2.0, ISUs & Security Domains | 15 / 6 |
| [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md) | Business Process Framework, Approvals & Orchestrate Triggers | 12 / 7 |
| [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md) | WQL, Reports-as-a-Service (RaaS) & Outbound Integrations | 8 / 6 |
| [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md) | API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch | 9 / 9 |
| [`Official documentation links/09_Tenant_Configuration_and_Security.md`](./Official%20documentation%20links/09_Tenant_Configuration_and_Security.md) | Tenant-Specific Configuration, Security Groups & Diagnostic Reports | 2 / 19 |


### 2A. Phase 2 External Reference Libraries (Cross-Reference Only — Not Part of the `SRC-WD-*` Inventory)

Phase 2 evidence about AutomationEdge and Microsoft Entra is held in a **separate** library with its own source ID namespaces. These IDs are **never** renumbered into, or counted with, the 74 canonical `SRC-WD-*` sources below.

| Library | Namespace | Sources | Catalog | Primary Consumers |
|---|---|---:|---|---|
| [`External documentation links/AutomationEdge/`](./External%20documentation%20links/AutomationEdge/README.md) | `SRC-AE-001`–`SRC-AE-028` | 28 | [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./External%20documentation%20links/AutomationEdge/AUTOMATIONEDGE_SOURCE_CATALOG.json) | `kb/09`, [`WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md`](./WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md), `WD-OQ-001`, `WD-OQ-010`, `WD-OQ-011` |
| [`External documentation links/Microsoft_Entra/`](./External%20documentation%20links/Microsoft_Entra/README.md) | `SRC-MSFT-001`–`SRC-MSFT-008` | 8 | [`MICROSOFT_ENTRA_SOURCE_CATALOG.json`](./External%20documentation%20links/Microsoft_Entra/MICROSOFT_ENTRA_SOURCE_CATALOG.json) | `kb/09`, [`WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md`](./WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md), `WD-OQ-003`, `WD-OQ-005`, `WD-OQ-008` |

**Workday sources re-used by Phase 2 (no metadata change):** `SRC-WD-005` (termination effective-time rule), `SRC-WD-007` (REST OAS3 specs), `SRC-WD-017`/`SRC-WD-018` (Orchestrate push; ~15-min status-change delay), `SRC-WD-025`/`SRC-WD-026` (OAuth `Authorization: ID <base64>` token header — basis of the AutomationEdge ARC OAuth caveat), `SRC-WD-037` (`Get_Workers` `Transaction_Log_Criteria_Data`, also used by the Entra connector), `SRC-WD-043` (`businessProcess/v1` events / event steps), `SRC-WD-044`/`SRC-WD-045` (SOAP v47.1 `Terminate_Employee`, `Import_Terminate_Employee`, `Rescind_Business_Process`, `Reassign_Business_Process_Step`). Phase 2 decisions citing these are in [`WORKDAY_PHASE2_DECISION_REGISTER.md`](./WORKDAY_PHASE2_DECISION_REGISTER.md).

---

## 3. Master Official Source Inventory (`SRC-WD-001` – `SRC-WD-074`)

- **Total Canonical Source IDs**: 74 (`SRC-WD-001`–`024` Phase 0 baseline verified in Phase 1; `SRC-WD-025`–`051` Phase 1 deep research; `SRC-WD-052`–`074` Reference Library completeness audit additions)
- **Total Explicit Companion / Specification URLs Expanded**: 58
- **Summary Counts**: `66` `OFFICIAL_PUBLIC_VERIFIED` | `2` `OFFICIAL_REFERENCE_ONLY` | `6` `OFFICIAL_GATED`

### SRC-WD-001 — Workday Developer Site (llms.txt)
- **Source ID**: `SRC-WD-001`
- **Document Title**: Workday Developer Site (llms.txt)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/llms.txt
- **Product or Service Area**: Workday Developer Platform / All Public Developer Docs & API Specs
- **Relevant Topic**: Master index of AI-readable Markdown documentation and machine-readable API catalogs
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: 1,435 lines (149,436 bytes)
- **Access Classification**: Public (interactive Console/App Builder require developer account) (Accessible (HTTP 200))
- **Exact Relevant Sections**: Header retrieval rules, ## Documentation, ## APIs
- **Implementation Decisions Supported**: Establishes /doc/{docId}.md Markdown retrieval pattern and links to services_oas3.json, soap_services.json, soap_versions.json, and all public WCP docs.
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-001) (KB: `kb/01_platform_and_hcm_architecture.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-002 — Workday Developer Platform (/about)
- **Source ID**: `SRC-WD-002`
- **Document Title**: Workday Developer Platform (/about)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/
- **Product or Service Area**: Workday Developer Platform
- **Relevant Topic**: Developer portal entry point (SPA shell; redirects to /about)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Site bundle v4.46.698
- **Access Classification**: Public (SPA shell) (Redirected to https://developer.workday.com/about (HTTP 200))
- **Exact Relevant Sections**: Root SPA HTML shell (5,378 bytes)
- **Implementation Decisions Supported**: Portal shell only; Markdown documentation content must be retrieved via SRC-WD-001 (/doc/{docId}.md).
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-002) (KB: `kb/01_platform_and_hcm_architecture.md`)
- **Verification Status**: `OFFICIAL_REFERENCE_ONLY`

### SRC-WD-003 — Workday REST APIs
- **Source ID**: `SRC-WD-003`
- **Document Title**: Workday REST APIs
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-86d66a6b-5d1a-40e4-af1b-ba4859f5df5a-enHYPHENus.md
- **Product or Service Area**: Workday REST APIs
- **Relevant Topic**: REST fundamentals, batch, headers, authentication, security, WQL, RaaS hub
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: section_1 through section_4
- **Implementation Decisions Supported**: Hub document mapping Workday REST fundamentals, headers, batch protocol, OAuth, and domain security child topics.
- **Categorized Library Link**: [`Official documentation links/03_Workday_REST_API_Documentation.md`](./Official%20documentation%20links/03_Workday_REST_API_Documentation.md#src-wd-003) (KB: `kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-004 — Get Started on the Workday Developer Platform
- **Source ID**: `SRC-WD-004`
- **Document Title**: Get Started on the Workday Developer Platform
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-6c547385-848b-4005-ab2c-632f1d6b5688.md
- **Product or Service Area**: Workday Developer Platform
- **Relevant Topic**: Tenants, development tenants, API Explorers (REST, Graph, SOAP, MCP), service tiers
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Staffing v7 referenced (264 lines)
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Before You Begin, Create and Launch Your Workday Tenant, Find and Test API Endpoints, Navigate REST API Explorer
- **Implementation Decisions Supported**: Establishes Workday tenant taxonomy and REST confidence levels (Production, Preview, Experimental, Deprecated).
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-004) (KB: `kb/01_platform_and_hcm_architecture.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-005 — Termination and Business Process Templates
- **Source ID**: `SRC-WD-005`
- **Document Title**: Termination and Business Process Templates
- **Official Publisher**: Workday, Inc. (Workday Education — HCM Core Supplemental for Administrators)
- **Exact URL**: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/termination-and-business-process-templates.html
- **Product or Service Area**: Workday HCM Core / Business Processes
- **Relevant Topic**: Termination BP initiation, resignation, severance, reasons, notice periods, dates/timezones, Manage BP for Worker, Assign Roles, Disable Account (Terminate User Account), Job Overlap, Correct Termination, No Show, BP Templates
- **Publication / Update Date**: 2026-07-10
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Current Workday Education manual (393 extracted lines)
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Termination, Initiating a Termination, Termination Dates, Manage Items for Terminated Workers, Disable Account for Terminated Workers, Job Overlap, Correct Termination, Business Process Templates
- **Implementation Decisions Supported**: Crucial evidence: Termination does NOT automatically disable Workday login unless Terminate User Account step is configured; worker terminates at 00:00:01 the day after Termination_Date in worker's timezone; Correct vs Rescind behaviors documented.
- **Categorized Library Link**: [`Official documentation links/02_Worker_Lifecycle_and_Termination.md`](./Official%20documentation%20links/02_Worker_Lifecycle_and_Termination.md#src-wd-005) (KB: `kb/02_worker_lifecycle_and_data_model.md, kb/03_hire_change_termination_rescind.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-006 — SOAP API Reference
- **Source ID**: `SRC-WD-006`
- **Document Title**: SOAP API Reference
- **Official Publisher**: Workday, Inc. (Workday Community Content)
- **Exact URL**: https://community-content.workday.com/en-us/public/products/platform-and-product-extensions/soap-api-reference.html
- **Product or Service Area**: Workday Web Services (SOAP)
- **Relevant Topic**: Directory links to Public WWS API Directory, Operation Directory, Preview Directory, All Versions Directory, REST Directory
- **Publication / Update Date**: Posted 2016-03-17, Updated 2026-07-21
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Links to v47.1 production directory
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Latest WWS API Documentation Directory
- **Implementation Decisions Supported**: Discovers v47.1 production WSDL/XSD and operation directory (SRC-WD-044, SRC-WD-045, SRC-WD-072).
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-006) (KB: `kb/05_workday_soap_web_services.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-007 — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications
- **Source ID**: `SRC-WD-007`
- **Document Title**: Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json
- **Expanded Companion / Specification URLs**:
  - Staffing v7 OpenAPI 3 Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/staffing_v7_20261128_oas3.json
  - Common v1 Swagger/OAS Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/common_v1_swagger.json
  - Person v4 OpenAPI 3 Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/person_v4_20261128_oas3.json
  - Business Process v1 OpenAPI 3 Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/businessProcess_v1_20261128_oas3.json
  - WQL v1 OpenAPI 3 Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/wql_v1_20261128_oas3.json
  - Orchestrate v1 OpenAPI 3 Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/orchestrate_v1_oas3.json
  - OAuthClient v1 OpenAPI 3 Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/oAuthClient_v1_20261128_oas3.json
  - UserInfo v1 Swagger/OAS Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/userInfo_v1_swagger.json
  - CustomBusinessProcessConfig v1 Swagger/OAS Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/customBusinessProcessConfig_v1_swagger.json
  - CustomTask v1 Swagger/OAS Spec: https://developer.workday.com/bundles/rest-directory-ui/public/static/openApiFiles/customTask_v1_swagger.json
- **Product or Service Area**: Workday REST APIs (67 production, 12 experimental, 1 preview, 45 archived services)
- **Relevant Topic**: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1
- **Publication / Update Date**: Spec timestamps 20261128
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: staffing/v7, person/v4, businessProcess/v1, common/v1, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1
- **Access Classification**: Public (archived locally in specifications/rest/) (Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived))
- **Exact Relevant Sections**: All 4 service tiers audited for lifecycle operations; full paths & component schemas inspected for all 10 archived specs
- **Implementation Decisions Supported**: Confirms zero REST endpoints exist for Terminate Employee, Hire Employee, Add/End Additional Job, or Update Workday Account; documents exact schemas and security domains for Staffing, Common, Person, BP, WQL, Orchestrate.
- **Categorized Library Link**: [`Official documentation links/03_Workday_REST_API_Documentation.md`](./Official%20documentation%20links/03_Workday_REST_API_Documentation.md#src-wd-007) (KB: `kb/04_workday_rest_apis.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-008 — SOAP Service Catalog (soap_services.json)
- **Source ID**: `SRC-WD-008`
- **Document Title**: SOAP Service Catalog (soap_services.json)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/bundles/soap-api-explorer/soap_services.json
- **Product or Service Area**: Workday Web Services (SOAP)
- **Relevant Topic**: Catalog of public SOAP services (Human_Resources, Staffing, Identity_Management, Integrations, Notification, External_Integrations, etc.)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: v40.1 in SOAP Explorer bundle (superseded by v47.1 on Community SRC-WD-044)
- **Access Classification**: Public (archived locally in specifications/soap/soap_services.json) (Accessible (HTTP 200; archived & SHA-256 verified))
- **Exact Relevant Sections**: Full JSON service list
- **Implementation Decisions Supported**: Identifies SOAP service names; Community directory (SRC-WD-044) provides newer v47.1 WSDLs.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-008) (KB: `kb/05_workday_soap_web_services.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-009 — SOAP Service Versions (soap_versions.json)
- **Source ID**: `SRC-WD-009`
- **Document Title**: SOAP Service Versions (soap_versions.json)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/bundles/soap-api-explorer/soap_versions.json
- **Product or Service Area**: Workday Web Services (SOAP)
- **Relevant Topic**: Release history of SOAP WWS versions (v1-v40.1 in Explorer bundle; see SRC-WD-044 for v9-v47.1)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: 68 versions up to v40.1 (2023-05-05) in Explorer JSON
- **Access Classification**: Public (archived locally in specifications/soap/soap_versions.json) (Accessible (HTTP 200; archived & SHA-256 verified))
- **Exact Relevant Sections**: Full JSON version list
- **Implementation Decisions Supported**: Documents SOAP versioning timeline and proves Developer Explorer bundle stops at v40.1 whereas Production Community WSDLs reach v47.1 (2026R2).
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-009) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-010 — GraphQL Schema (schema.txt)
- **Source ID**: `SRC-WD-010`
- **Document Title**: GraphQL Schema (schema.txt)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/bundles/graphql-changelog/public/static/schema/schema.txt
- **Product or Service Area**: Workday Graph API
- **Relevant Topic**: GraphQL API schema text index
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated (3,738,899 bytes)
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Cataloged in llms.txt (GraphQL schema not inspected in detail for Phase 1 REST/SOAP offboarding research)
- **Implementation Decisions Supported**: Preserved as official Graph API schema reference; excluded from REST/SOAP local specification archive.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-010) (KB: `kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_REFERENCE_ONLY`

### SRC-WD-011 — Workday REST API Fundamentals
- **Source ID**: `SRC-WD-011`
- **Document Title**: Workday REST API Fundamentals
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-85810465-bcfb-4fdf-a26d-55eaff3968a8-enHYPHENus.md
- **Product or Service Area**: Workday REST APIs
- **Relevant Topic**: Base paths (Gateway vs Tenanted), versioning tiers, pagination (limit def 20/max 100, offset), IDs (WID, Reference_ID=id, me), sub-resources, response body shape
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: staffing/v7 examples
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Overview, Base Path, Versioning, Resource Collections, Object Identifiers, Sub-resources, Response Body
- **Implementation Decisions Supported**: Core REST contract: sparse empty-field omission, WID / type=id / me identifiers, collection total & data envelope.
- **Categorized Library Link**: [`Official documentation links/03_Workday_REST_API_Documentation.md`](./Official%20documentation%20links/03_Workday_REST_API_Documentation.md#src-wd-011) (KB: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-012 — REST API Authentication
- **Source ID**: `SRC-WD-012`
- **Document Title**: REST API Authentication
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-6c598444-ce67-40d5-bd95-267ecfe439b8-enHYPHENus.md
- **Product or Service Area**: Workday REST APIs / Security
- **Relevant Topic**: OAuth 2.0 requirement across Extend, Integration Apps, Orchestrate & traditional REST Integrations, plus API Gateway routing
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: REST API Authentication in Extend / Integration Apps / Integrations
- **Implementation Decisions Supported**: Confirms OAuth 2.0 Bearer authentication requirement across all Workday REST surfaces.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-012) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-013 — Concept: Workday REST API Security
- **Source ID**: `SRC-WD-013`
- **Document Title**: Concept: Workday REST API Security
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797986071.md
- **Product or Service Area**: Workday REST APIs / Configurable Security
- **Relevant Topic**: Domain vs BP security policies, Report/Task Permissions (View/Modify) for REST even for ISUs vs Integration Permissions for SOAP, sub-resource parent permission requirement
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Security Policies
- **Implementation Decisions Supported**: Establishes critical RBAC asymmetry: REST requires Report/Task Permissions (View/Modify) even for ISSGs, whereas SOAP uses Integration Permissions (Get/Put).
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-013) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-014 — API Guides for Workday REST Services
- **Source ID**: `SRC-WD-014`
- **Document Title**: API Guides for Workday REST Services
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-01bdd633-597c-4124-9adf-545f2e49fe7f-enHYPHENus.md
- **Product or Service Area**: Workday REST APIs
- **Relevant Topic**: Landing note linking REST API Explorer and Community REST Services Directory
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full document (10 lines)
- **Implementation Decisions Supported**: Cross-reference guide pointing to REST API Explorer and Workday REST Services Directory.
- **Categorized Library Link**: [`Official documentation links/03_Workday_REST_API_Documentation.md`](./Official%20documentation%20links/03_Workday_REST_API_Documentation.md#src-wd-014) (KB: `kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-015 — Concept: Workday Query Language (WQL)
- **Source ID**: `SRC-WD-015`
- **Document Title**: Concept: Workday Query Language (WQL)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-6546152a-bcf0-447d-8d64-230f9e2ac291-enHYPHENus.md
- **Product or Service Area**: WQL / Reporting
- **Relevant Topic**: SQL-like queries, API client System scope registration, Workday Query Language domain security, Usage Metrics
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: wql/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Enabling WQL, Security, WQL and RaaS Usage Metrics Report
- **Implementation Decisions Supported**: Confirms WQL honors underlying object/data-level security plus System scope and Workday Query Language security domain.
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-015) (KB: `kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-016 — Concept: Reports-as-a-Service (RaaS)
- **Source ID**: `SRC-WD-016`
- **Document Title**: Concept: Reports-as-a-Service (RaaS)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/hto1529968349582.md
- **Product or Service Area**: RaaS / Reporting
- **Relevant Topic**: Custom report web service enablement, formats (CSV/GData/JSON/RSS/Simple XML/Workday XML), stable raas/{user}/{report_name} namespaces
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Introduction, RaaS Namespaces, Output Options
- **Implementation Decisions Supported**: Shows RaaS custom reports are tenant-authored artifacts (not guaranteed built-in across arbitrary tenants).
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-016) (KB: `kb/07_integrations_raas_and_wql.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-017 — Trigger an Orchestration from a Business Process
- **Source ID**: `SRC-WD-017`
- **Document Title**: Trigger an Orchestration from a Business Process
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/kcz1625656998198.md
- **Product or Service Area**: Workday Orchestrate / Business Processes
- **Relevant Topic**: Adding Orchestration Service step to delivered BPs, ISU vs initiating user credentials, passing Key/Value fields, optional BP blocking flag
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Prerequisites, Context, Steps 1-9
- **Implementation Decisions Supported**: Confirms native Workday push integration from Terminate BP requires Orchestration Service step on BP definition (not an automatic generic webhook).
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-017) (KB: `kb/06_auth_security_domains_and_bp.md, kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-018 — Launch Orchestrations on Business Process Status Changes
- **Source ID**: `SRC-WD-018`
- **Document Title**: Launch Orchestrations on Business Process Status Changes
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-9b1d837c-fd73-4768-92d7-40b9ed06ac25.md
- **Product or Service Area**: Workday Orchestrate / Business Processes
- **Relevant Topic**: Launching orchestrations on BP Cancel, Rescind, Correct, Deny; ISU setup; Condition Rules; 15-minute typical scheduler launch delay
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Context, Steps 1-16
- **Implementation Decisions Supported**: Explains asynchronous Cancel/Rescind/Correct/Deny status-change event detection (typically ~15-minute scheduler interval), motivating mandatory T0 revalidation.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-018) (KB: `kb/03_hire_change_termination_rescind.md, kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-019 — Steps: Set Up Integration System User Authentication for Apps
- **Source ID**: `SRC-WD-019`
- **Document Title**: Steps: Set Up Integration System User Authentication for Apps
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-df4dc996-523f-46af-a98c-ec8380550a3f.md
- **Product or Service Area**: Authentication / Extend & Integration Apps
- **Relevant Topic**: Assigning ISU in App Manager and creating API client/credentials
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full document (31 lines)
- **Implementation Decisions Supported**: Pairs with SRC-WD-027 for simplified ISU app credential setup.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-019) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-020 — Reference: Send Paged Workday SOAP Call
- **Source ID**: `SRC-WD-020`
- **Document Title**: Reference: Send Paged Workday SOAP Call
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-9b8d0ceb-07a0-4f56-b796-ae2ae48ea23d.md
- **Product or Service Area**: Orchestrate / SOAP Web Services
- **Relevant Topic**: Calling paginated SOAP WWS, Include Invalid Reference Responses, timeouts & retries
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full document (60 lines)
- **Implementation Decisions Supported**: Establishes SOAP paging loop semantics and invalid reference handling.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-020) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-021 — Reference: Send Workday RaaS Request
- **Source ID**: `SRC-WD-021`
- **Document Title**: Reference: Send Workday RaaS Request
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-bd5c7437-7ad2-4917-8dfa-cf886aa22ff2.md
- **Product or Service Area**: Orchestrate / RaaS
- **Relevant Topic**: Long-running RaaS calls (up to 1-hour Orchestrate component window), format query param
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full document (63 lines)
- **Implementation Decisions Supported**: Documents RaaS request invocation and timeout tolerances (paired with SRC-WD-059 tenanted 6h / Gateway 5m limits).
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-021) (KB: `kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-022 — Reference: Trigger Business Process
- **Source ID**: `SRC-WD-022`
- **Document Title**: Reference: Trigger Business Process
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-96e4826e-90f9-4c30-ab91-921f3272780a.md
- **Product or Service Area**: Orchestrate / Custom Business Processes
- **Relevant Topic**: Initiating custom BP (ABP Name, Target ID) from orchestration; 90-day completion window
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full document (37 lines)
- **Implementation Decisions Supported**: Confirms Orchestrate Trigger Business Process step applies to Extend/custom BPs with a 90-day callback window.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-022) (KB: `kb/06_auth_security_domains_and_bp.md, kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-023 — REST API Headers
- **Source ID**: `SRC-WD-023`
- **Document Title**: REST API Headers
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-0159fe14-1c59-4976-a83e-c04133cc4851-enHYPHENus.md
- **Product or Service Area**: Workday REST APIs
- **Relevant Topic**: Index of specialized REST headers (wd-external-*, wd-metadata-api-version, wd-request-timeout, x-validate-only, wd-warning-action)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full document (10 lines)
- **Implementation Decisions Supported**: Index linking specific header behavior docs consolidated in SRC-WD-039.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-023) (KB: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-024 — Batch Protocol for Workday REST APIs (and Reference)
- **Source ID**: `SRC-WD-024`
- **Document Title**: Batch Protocol for Workday REST APIs (and Reference)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-52feabc4-6c3e-4cd4-a4bc-cf58a5bdfab7-enHYPHENus.md
- **Expanded Companion / Specification URLs**:
  - Reference: Batch Protocol for Workday REST APIs: https://developer.workday.com/doc/GUID-dfa9b242-e0e6-4235-a0a8-f3cb64736586-enHYPHENus.md
- **Product or Service Area**: Workday REST APIs (batch/v1)
- **Relevant Topic**: POST /batch/v1/{tenantName}, max 375 subrequests, 25s timeout, transactional rollback vs continueOnFailure, JsonPath dependencies, 200/400/404/408/429/500
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: batch/v1
- **Access Classification**: Public (Accessible (HTTP 200 for primary + companion URL))
- **Exact Relevant Sections**: Full guide + Reference doc
- **Implementation Decisions Supported**: Proves Batch Protocol wraps REST subrequests only (max 375, 25s timeout) and cannot execute terminations since no REST Terminate endpoint exists.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-024) (KB: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-025 — Reference: Workday Web Services Error Messages
- **Source ID**: `SRC-WD-025`
- **Document Title**: Reference: Workday Web Services Error Messages
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/hug1399941147933.md
- **Product or Service Area**: Workday Web Services (SOAP) / Errors
- **Relevant Topic**: SOAP Faults (HTTP 500, Client.authenticationError, Client.validationError, Server.error, username@tenant rule)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Authentication Faults, Validation Faults, Processing Faults
- **Implementation Decisions Supported**: Documents SOAP Fault XML structure, HTTP 500 mapping, and @tenant suffix requirement on WS-Security usernames.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-025) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-026 — Authorization Flows + Auth Code / Client Credentials / Refresh Token Guides
- **Source ID**: `SRC-WD-026`
- **Document Title**: Authorization Flows + Auth Code / Client Credentials / Refresh Token Guides
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/axg1518029552225.md
- **Expanded Companion / Specification URLs**:
  - Authenticate Using the Authorization Code Grant Type: https://developer.workday.com/doc/yai1528997518068.md
  - Authenticate Using the Client Credentials Grant Type: https://developer.workday.com/doc/vle1524593542839.md
  - Request a New Access Token with a Refresh Token: https://developer.workday.com/doc/cqa1553122177664.md
- **Product or Service Area**: Authentication / OAuth 2.0
- **Relevant Topic**: OAuth 2.0 flows (client_credentials, authorization_code, refresh_token, PKCE), Authorization: ID <base64>, 60-minute access token expiry, refresh token invalidation when user disabled
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: OAuth 2.0
- **Access Classification**: Public (Accessible (HTTP 200 across primary + all 3 companion URLs))
- **Exact Relevant Sections**: Authorization Flows overview + all 3 grant-type guides
- **Implementation Decisions Supported**: Establishes 60-minute access token TTL, refresh token revocation when Workday account is disabled, and client_credentials server-to-server flow.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-026) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-027 — Concept: Integration System User (ISU) Authentication (+ Reference: ISU)
- **Source ID**: `SRC-WD-027`
- **Document Title**: Concept: Integration System User (ISU) Authentication (+ Reference: ISU)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-cb3e0fcd-bb97-4005-8d10-3a02e88dab71-enHYPHENus.md
- **Expanded Companion / Specification URLs**:
  - Reference: Integration System User (ISU): https://developer.workday.com/doc/GUID-daf749bf-796c-4087-b7f0-60d00f02c3c9-enHYPHENus.md
- **Product or Service Area**: Authentication / Integration System Users
- **Relevant Topic**: Simplified ISU vs legacy WCPISU, App Manager, tenant refresh behavior, Studio Client Credentials recommendation
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: Concept + Reference documents
- **Implementation Decisions Supported**: Clarifies ISU authentication for APIs and Studio integrations.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-027) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-028 — Reference: WQL REST API (+ Pagination of WQL Query Results)
- **Source ID**: `SRC-WD-028`
- **Document Title**: Reference: WQL REST API (+ Pagination of WQL Query Results)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-5c940864-7651-4e28-a9d2-79b45292e66a-enHYPHENus.md
- **Expanded Companion / Specification URLs**:
  - Pagination of WQL Query Results: https://developer.workday.com/doc/GUID-c4a11fa0-44b9-49ef-bb37-49f3b601b3bd-enHYPHENus.md
- **Product or Service Area**: WQL / REST API
- **Relevant Topic**: GET/POST /data, /dataSources, 30-minute query cache (offset=0 bypass), 10,000-row paging, 2,048 GET / 16,000 POST query character limits
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: wql/v1
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: WQL REST API reference + WQL pagination guide
- **Implementation Decisions Supported**: Establishes exact WQL paging, query length limits, and 30-min cache behavior.
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-028) (KB: `kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-029 — Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway)
- **Source ID**: `SRC-WD-029`
- **Document Title**: Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dlh1653340161856.md
- **Expanded Companion / Specification URLs**:
  - Concept: Workday Cloud Platform API Gateway: https://developer.workday.com/doc/GUID-6141e955-7cfe-4bee-b736-73a108d19d9f-enHYPHENus.md
- **Product or Service Area**: API Gateways & Routing
- **Relevant Topic**: Regional Gateway & Auth URLs (US/EU/SG/UK/ODP), 5-min sync API client timeout (3-min Graph)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: Gateway Base URLs, Auth Base URLs, Timeout limits
- **Implementation Decisions Supported**: Distinguishes regional WCP API Gateway URLs from tenanted REST URLs (/api/{service}/{version}/{tenant}).
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-029) (KB: `kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-030 — Concept: Workday Web Services & Best Practices
- **Source ID**: `SRC-WD-030`
- **Document Title**: Concept: Workday Web Services & Best Practices
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797670978.md
- **Expanded Companion / Specification URLs**:
  - Concept: Workday Web Services Best Practices: https://developer.workday.com/doc/jas1382993320287.md
- **Product or Service Area**: Workday Web Services (SOAP)
- **Relevant Topic**: SOAP versioning (v15 versionless fallback, 18-mo EOL notice), + multi-service WSDL, As_Of_Entry_DateTime paging, Put vs Import vs Bulk Import, non-unique Descriptor warning
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: WWS Architecture
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: Concept + Best Practices documents
- **Implementation Decisions Supported**: Documents SOAP versioning lifecycle, Put vs Import patterns, and why Descriptors are not unique keys.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-030) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-031 — Concept: Integration IDs (+ Reference ID Maintenance)
- **Source ID**: `SRC-WD-031`
- **Document Title**: Concept: Integration IDs (+ Reference ID Maintenance)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/lcg1545166913765.md
- **Expanded Companion / Specification URLs**:
  - Reference ID Maintenance: https://developer.workday.com/doc/dan1370796368615.md
- **Product or Service Area**: Workday Object Identifiers / Data Model
- **Relevant Topic**: WID (32-char hex), Reference ID (Type=Value), External ID (System_ID, WD-WID, WD-EMPLID)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: Integration IDs overview + Reference ID Maintenance
- **Implementation Decisions Supported**: Defines the three-tier Workday identifier system (WID vs Reference ID vs External ID).
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-031) (KB: `kb/02_worker_lifecycle_and_data_model.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-032 — Concept: Extend App Security & Orchestration Runtime Limits
- **Source ID**: `SRC-WD-032`
- **Document Title**: Concept: Extend App Security & Orchestration Runtime Limits
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/vel1628698852360.md
- **Expanded Companion / Specification URLs**:
  - Reference: Orchestration Runtime Limits: https://developer.workday.com/doc/GUID-412c9e62-1ba2-4975-a36b-b794d2b559be.md
  - Allowed Security Group Types for Extend Apps: https://developer.workday.com/doc/nnr1674235989423.md
- **Product or Service Area**: Security Model / Orchestrate Runtime
- **Relevant Topic**: Domain vs Page security, constrained vs unconstrained security groups, orchestration timeouts (25s sync page, 5m sync, 48h async, 90d BP callback)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200 across primary + both companion URLs))
- **Exact Relevant Sections**: App Security + Runtime Limits + Allowed Security Groups
- **Implementation Decisions Supported**: Establishes exact Orchestrate runtime ceilings and constrained vs unconstrained security group distinctions.
- **Categorized Library Link**: [`Official documentation links/09_Tenant_Configuration_and_Security.md`](./Official%20documentation%20links/09_Tenant_Configuration_and_Security.md#src-wd-032) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-033 — Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)
- **Source ID**: `SRC-WD-033`
- **Document Title**: Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797408285.md
- **Expanded Companion / Specification URLs**:
  - Configure API Rate Limiting and Quota Management: https://developer.workday.com/doc/GUID-519ab98b-dd11-4970-82ab-256944dbd430-enHYPHENus.md
- **Product or Service Area**: Operational Limits / Rate Limiting / Timezones
- **Relevant Topic**: 429 REST/RaaS & 500 SOAP throttling, 2h/30m paged cache, ISU Pacific Time, Date YYYY-MM-DD strips TZ, SOAP DateTime returns Pacific Time, EIB/Message Queue limits
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: Integrations/EIB/WWS Limits + Rate Limiting & Quotas
- **Implementation Decisions Supported**: Crucial evidence for timezones (ISU Pacific Time default; Date strips TZ; SOAP dateTime returns Pacific Time) and rate-limit error status mapping.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-033) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-034 — Reference: Workers/Job Changes
- **Source ID**: `SRC-WD-034`
- **Document Title**: Reference: Workers/Job Changes
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797990026.md
- **Product or Service Area**: Staffing REST API
- **Relevant Topic**: POST /workers/{ID}/jobChanges restrictions (fails for workers with multiple jobs) & 400 validation errors
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: staffing/v1+ / v7
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full reference doc
- **Implementation Decisions Supported**: Documents concurrent-employment edge case in REST Change Job endpoint (paired with SRC-WD-054).
- **Categorized Library Link**: [`Official documentation links/02_Worker_Lifecycle_and_Termination.md`](./Official%20documentation%20links/02_Worker_Lifecycle_and_Termination.md#src-wd-034) (KB: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-035 — Reference: Workers (Common REST)
- **Source ID**: `SRC-WD-035`
- **Document Title**: Reference: Workers (Common REST)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797991225.md
- **Product or Service Area**: Common REST API
- **Relevant Topic**: common/v1 GET /workers, workerSummary/workerProfile/timeOffSummary views, Worker Data: Public Worker Reports
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: common/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full reference doc
- **Implementation Decisions Supported**: Documents view query parameter and Worker Data: Public Worker Reports domain requirement.
- **Categorized Library Link**: [`Official documentation links/03_Workday_REST_API_Documentation.md`](./Official%20documentation%20links/03_Workday_REST_API_Documentation.md#src-wd-035) (KB: `kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-036 — Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies)
- **Source ID**: `SRC-WD-036`
- **Document Title**: Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/yms1650325033219.md
- **Expanded Companion / Specification URLs**:
  - Configure Domain Security Policies: https://developer.workday.com/doc/obj1536188707340.md
- **Product or Service Area**: Security Domains & Policies
- **Relevant Topic**: Set Up:, Self-Service:, Manage:, Audit:, Reports:, View: domain prefixes and domain policy configuration
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200 across primary + companion URL))
- **Exact Relevant Sections**: Naming Conventions + Domain Security Policy configuration
- **Implementation Decisions Supported**: Explains exact semantic meaning of Workday security domain name prefixes.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-036) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-037 — Get Workers (WWS Guide)
- **Source ID**: `SRC-WD-037`
- **Document Title**: Get Workers (WWS Guide)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-1f289b82-801e-434e-9e5a-aef66bc35179.md
- **Product or Service Area**: Human_Resources SOAP Service
- **Relevant Topic**: Transaction_Log_Criteria_Data (Updated_* AND Effective_*), rescinds/corrections returned, Response_Filter, contextual security domains (Worker Data: Public Worker Reports + Worker Data: Workers)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Human_Resources SOAP
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full Get Workers WWS guide
- **Implementation Decisions Supported**: Crucial evidence for polling/reconciling worker status changes, rescinds, and corrections via SOAP.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-037) (KB: `kb/02_worker_lifecycle_and_data_model.md, kb/05_workday_soap_web_services.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-038 — Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB
- **Source ID**: `SRC-WD-038`
- **Document Title**: Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-75714856-a4bb-48a2-bcde-31dc017d4197.md
- **Expanded Companion / Specification URLs**:
  - Concept: Integration Events and Integration Process Events: https://developer.workday.com/doc/GUID-abc27564-24fc-4d7c-a10d-5124331f4f3b.md
  - Concept: Orchestrate for Integrations: https://developer.workday.com/doc/GUID-9b47ff65-39b0-4b29-8847-5ecdeeb7e088.md
  - Configure Extend Apps to Manage Data Using EIBs: https://developer.workday.com/doc/GUID-48a53305-19de-4b70-92d8-2f28cd94a222-enHYPHENus.md
- **Product or Service Area**: Staffing SOAP / Integrations
- **Relevant Topic**: Hire_Employee rehire rules, Create Workday Account Service vs Action step, Integration Event vs Integration Process Event, EIB security
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Staffing SOAP / Integrations
- **Access Classification**: Public (Accessible (HTTP 200 across primary + all 3 companion URLs))
- **Exact Relevant Sections**: Hire Employee WWS Guide + Integration Events + Orchestrate + EIB docs
- **Implementation Decisions Supported**: Clarifies rehire vs pre-hire rules and Workday Integration Event model.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-038) (KB: `kb/03_hire_change_termination_rescind.md, kb/05_workday_soap_web_services.md, kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-039 — REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout
- **Source ID**: `SRC-WD-039`
- **Document Title**: REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-6f06b090-c7b5-47cc-b929-d2a1f1116eef-enHYPHENus.md
- **Expanded Companion / Specification URLs**:
  - Concept: REST API External Integration Headers: https://developer.workday.com/doc/GUID-4037a047-c6e5-4e83-bfce-54e07d30b76b-enHYPHENus.md
  - Concept: Validate Only Mode for REST APIs: https://developer.workday.com/doc/rni1611281077170.md
  - Concept: Warning Action REST API Header: https://developer.workday.com/doc/GUID-83e641fd-e05f-47a7-b585-128bc7c96fe4-enHYPHENus.md
  - Concept: Request Timeout REST API Header: https://developer.workday.com/doc/GUID-9b09a436-5426-40da-983d-095db833566f-enHYPHENus.md
  - Concept: Workday SOAP API Headers: https://developer.workday.com/doc/asb1610677732453.md
- **Product or Service Area**: REST & SOAP Errors and Headers
- **Relevant Topic**: S1-S38 REST error codes (incl. S38 Post Update Transaction Timeout), x-validate-only, wd-warning-action, wd-request-timeout (def 10m / max 30m, 499/503), SOAP X-Validate-Only
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: REST & SOAP
- **Access Classification**: Public (Accessible (HTTP 200 across primary + all 5 companion URLs))
- **Exact Relevant Sections**: REST Error Messages + 5 header specification docs
- **Implementation Decisions Supported**: Complete official REST error code catalog (S1-S38) and special request/validation headers.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-039) (KB: `kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-040 — Setup Considerations: Business Processes
- **Source ID**: `SRC-WD-040`
- **Document Title**: Setup Considerations: Business Processes
- **Official Publisher**: Workday, Inc. (Workday Administrator Guide)
- **Exact URL**: https://doc.workday.com/admin-guide/en-us/manage-workday/business-processes/business-process-framework-concepts/khy1593557050505.html
- **Product or Service Area**: Business Process Framework
- **Relevant Topic**: 550+ delivered BPs, Supervisory Org inheritance, 72 consecutive non-manual step limit, BP Security Policy separation, Edit Tenant Setup tasks
- **Publication / Update Date**: 2026-11-13
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Administrator Guide (Updated 2026-11-13)
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Setup Considerations: Business Processes
- **Implementation Decisions Supported**: Explains org-level vs default BP inheritance, step limits, and tenant-level Edit Tenant Setup overrides.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-040) (KB: `kb/01_platform_and_hcm_architecture.md, kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-041 — Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers
- **Source ID**: `SRC-WD-041`
- **Document Title**: Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797992079.md
- **Expanded Companion / Specification URLs**:
  - Reference: Workers/History: https://developer.workday.com/doc/dan1370797992673.md
  - Reference: Workers/Organizations: https://developer.workday.com/doc/jas1401209342562.md
  - Reference: Workers/Supervisory Organizations Managed: https://developer.workday.com/doc/hug1380053454602.md
  - Reference: Supervisory Organizations/Workers: https://developer.workday.com/doc/dan1370797990836.md
- **Product or Service Area**: Common REST API (Workers & Organizations)
- **Relevant Topic**: Reporting hierarchy, manager organizations, worker history endpoints, and exact security domain requirements
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: common/v1
- **Access Classification**: Public (Accessible (HTTP 200 across primary + all 4 companion URLs))
- **Exact Relevant Sections**: 5 Common REST worker/org reference documents
- **Implementation Decisions Supported**: Establishes manager direct-reports and worker organization/history REST sub-resources.
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-041) (KB: `kb/02_worker_lifecycle_and_data_model.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-042 — Reference: Workers/Inbox Tasks
- **Source ID**: `SRC-WD-042`
- **Document Title**: Reference: Workers/Inbox Tasks
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797988600.md
- **Product or Service Area**: Common REST API (Inbox Tasks)
- **Relevant Topic**: Confirms GET /workers/{id}/inboxTasks returns tasks for current authenticated user only (cannot read another worker's inbox)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: common/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full reference doc
- **Implementation Decisions Supported**: CRITICAL finding: an ISU calling GET /workers/{workerId}/inboxTasks cannot read another manager's pending approvals; use businessProcess/v1 GET /events / GET /eventSteps instead.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-042) (KB: `kb/04_workday_rest_apis.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-043 — Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events
- **Source ID**: `SRC-WD-043`
- **Document Title**: Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-0df5cd55-e578-43d3-b58f-ae98825d1df0-enHYPHENus.md
- **Expanded Companion / Specification URLs**:
  - Event Steps REST APIs: https://developer.workday.com/doc/GUID-94cb4185-fabd-4dd5-b391-6aefe9672e32-enHYPHENus.md
  - Manage Business Process Events: https://developer.workday.com/doc/mme1550783814394.md
  - Create and Launch Custom Business Process Events: https://developer.workday.com/doc/lbz1518468274973.md
- **Product or Service Area**: Business Process REST API (businessProcess/v1)
- **Relevant Topic**: businessProcess/v1 /events, /cancel, /rescind, /eventSteps, /reassign, /approve, /deny, /sendBack; no bulk support
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: businessProcess/v1
- **Access Classification**: Public (Accessible (HTTP 200 across primary + all 3 companion URLs))
- **Exact Relevant Sections**: Events REST APIs + Event Steps REST APIs + Manage BP Events + Custom BP Events
- **Implementation Decisions Supported**: Confirms REST cancel, rescind, and step reassignment capabilities on already-initiated BP events.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-043) (KB: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-044 — Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)
- **Source ID**: `SRC-WD-044`
- **Document Title**: Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)
- **Official Publisher**: Workday, Inc. (Workday Community File Hosting)
- **Exact URL**: https://community.workday.com/sites/default/files/file-hosting/productionapi/index.html
- **Expanded Companion / Specification URLs**:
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
- **Product or Service Area**: Workday Web Services (SOAP v47.1 / 2026R2)
- **Relevant Topic**: Full v47.1 XSD schemas & docs for Terminate_Employee, Import_Terminate_Employee, End_Contingent_Worker_Contract, Hire_Employee, Change_Job, Add_Additional_Job, End_Additional_Job, Switch_Primary_Job, Assign_Roles, Get_Workers, Get_Former_Workers (non-Workday historical hires only), Update_Workday_Account
- **Publication / Update Date**: v47.1 (2026R2)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: v47.1
- **Access Classification**: Public (5 WSDLs with embedded XSDs archived locally in specifications/soap/v47.1/) (Accessible (HTTP 200 across index, all 5 WSDLs, and all 10 operation HTMLs))
- **Exact Relevant Sections**: Production WSDL embedded XSDs and 10+ operation HTML specifications
- **Implementation Decisions Supported**: Primary verified contract source for SOAP termination, concurrent jobs, worker reads, and account updates; proves Get_Former_Workers is only for legacy non-Workday historical hires (terminated Workday workers remain in Get_Workers).
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-044) (KB: `kb/03_hire_change_termination_rescind.md, kb/05_workday_soap_web_services.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-045 — Workday Production WWS v47.1 Integrations WSDL & Operation Docs
- **Source ID**: `SRC-WD-045`
- **Document Title**: Workday Production WWS v47.1 Integrations WSDL & Operation Docs
- **Official Publisher**: Workday, Inc. (Workday Community File Hosting)
- **Exact URL**: https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Integrations.wsdl
- **Expanded Companion / Specification URLs**:
  - Integrations v47.1 Service HTML: https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Integrations.html
  - Rescind_Business_Process (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Rescind_Business_Process.html
  - Cancel_Business_Process (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Cancel_Business_Process.html
  - Reassign_Business_Process_Step (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Reassign_Business_Process_Step.html
  - Get_Event_Detail (Integrations v47.1): https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Get_Event_Detail.html
- **Product or Service Area**: Workday Web Services (Integrations v47.1)
- **Relevant Topic**: Full v47.1 schemas & validation rules for Rescind_Business_Process, Cancel_Business_Process (cannot cancel participation steps), Reassign_Business_Process_Step (cannot reassign DocuSign steps), Get_Event_Detail
- **Publication / Update Date**: v47.1 (2026R2)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: v47.1
- **Access Classification**: Public (WSDL + embedded XSD archived locally in specifications/soap/v47.1/Integrations.wsdl) (Accessible (HTTP 200 across WSDL + service HTML + all 4 operation HTMLs))
- **Exact Relevant Sections**: Integrations WSDL + BP lifecycle operation HTML specs
- **Implementation Decisions Supported**: Establishes SOAP BP rescind, cancel, step reassignment, and event detail inspection contracts.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-045) (KB: `kb/03_hire_change_termination_rescind.md, kb/05_workday_soap_web_services.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-046 — Administrator Guide: Setup Considerations: Configurable Security
- **Source ID**: `SRC-WD-046`
- **Document Title**: Administrator Guide: Setup Considerations: Configurable Security
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/configurable-security-basics/hvd1584721688659.html
- **Product or Service Area**: Security Administration (Gated)
- **Relevant Topic**: Configurable Security domain & group design considerations
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Administrator Guide (gated)
- **Access Classification**: Login-Required (Workday Resource Center SSO) (Login-required (HTTP 200 redirects to Resource Center SSO interstitial, 1,866 bytes))
- **Exact Relevant Sections**: Referenced by SRC-WD-013; full body inaccessible without Workday customer/partner login
- **Implementation Decisions Supported**: Requires authenticated Workday Resource Center access to verify internal Configurable Security rules.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-046) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_GATED`

### SRC-WD-047 — Administrator Guide: Register API Client for Integrations
- **Source ID**: `SRC-WD-047`
- **Document Title**: Administrator Guide: Register API Client for Integrations
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/authentication/oauth/dan1370797831458.html
- **Product or Service Area**: Authentication / OAuth Administration (Gated)
- **Relevant Topic**: Workday UI task Register API Client for Integrations and Non-Expiring Refresh Tokens
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Administrator Guide (gated)
- **Access Classification**: Login-Required (Workday Resource Center SSO) (Login-required (redirects to signin.resourcecenter.workday.com SSO))
- **Exact Relevant Sections**: Referenced by SRC-WD-015 & SOAP API Auth docs; body gated
- **Implementation Decisions Supported**: Inaccessible without Workday login; exact tenant UI checkboxes for Register API Client for Integrations require customer/partner portal or sandbox verification.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-047) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_GATED`

### SRC-WD-048 — Administrator Guide: Integration Security in Workday
- **Source ID**: `SRC-WD-048`
- **Document Title**: Administrator Guide: Integration Security in Workday
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/security-for-integrations/dan1370797415412.html
- **Product or Service Area**: Integration Security Administration (Gated)
- **Relevant Topic**: ISSG configuration, ISU permissions, and integration security administration
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Administrator Guide (gated)
- **Access Classification**: Login-Required (Workday Resource Center SSO) (Login-required (HTTP 200 SSO interstitial, 1,866 bytes))
- **Exact Relevant Sections**: Referenced by SOAP API Auth docs; body gated
- **Implementation Decisions Supported**: Gated Admin Guide topic; ISSG general concepts corroborated publicly via SRC-WD-013, SRC-WD-027, SRC-WD-032.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-048) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_GATED`

### SRC-WD-049 — Administrator Guide: Edit Business Process Security Policies
- **Source ID**: `SRC-WD-049`
- **Document Title**: Administrator Guide: Edit Business Process Security Policies
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/security-policies/dan1370796362110.html
- **Product or Service Area**: Business Process Security Administration (Gated)
- **Relevant Topic**: BP Security Policy initiating actions, approve/cancel/rescind/view-all policy tables
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Administrator Guide (gated)
- **Access Classification**: Login-Required (Workday Resource Center SSO) (Login-required (HTTP 200 SSO interstitial, 1,866 bytes))
- **Exact Relevant Sections**: Referenced by SRC-WD-043; body gated
- **Implementation Decisions Supported**: Exact per-BP policy group assignments vary by tenant and full admin instructions require customer login.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-049) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_GATED`

### SRC-WD-050 — Community: API Authentication Methods
- **Source ID**: `SRC-WD-050`
- **Document Title**: Community: API Authentication Methods
- **Official Publisher**: Workday, Inc. (Workday Community)
- **Exact URL**: https://community-content.workday.com/content/workday-community/en-us/kits-and-tools/products/platform-and-product-extensions/integrations/api-authentication-methods.html
- **Product or Service Area**: Integration Authentication Matrix (Gated)
- **Relevant Topic**: Supported authentication mechanisms matrix across Workday REST, SOAP, and RaaS
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Community Content (gated)
- **Access Classification**: Login-Required (Workday Resource Center SSO) (Login-required (HTTP 200 Resource Center SSO page))
- **Exact Relevant Sections**: Referenced by SOAP API Auth docs; body gated
- **Implementation Decisions Supported**: Requires Workday Community credentials to verify full comparison matrix (e.g., X.509 / SAML / OAuth across WWS vs RaaS).
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-050) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_GATED`

### SRC-WD-051 — Community: Constrained Security Support by Selected Operations
- **Source ID**: `SRC-WD-051`
- **Document Title**: Community: Constrained Security Support by Selected Operations
- **Official Publisher**: Workday, Inc. (Workday Community)
- **Exact URL**: https://community-content.workday.com/en-us/reference/products/platform-and-product-extensions/integrations/constrained-security-support-by-selected-operations.html
- **Product or Service Area**: WWS Constrained Security Matrix (Gated)
- **Relevant Topic**: Exact list of WWS SOAP operations supporting Constrained ISSG vs Unconstrained ISSG
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Community Reference (gated)
- **Access Classification**: Login-Required (Workday Resource Center SSO) (Login-required (HTTP 200 SSO interstitial, 1,913 bytes))
- **Exact Relevant Sections**: Referenced by SRC-WD-030 & SOAP Auth docs; body gated
- **Implementation Decisions Supported**: Requires Community login to verify exact constrained-security support table per WWS operation.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-051) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_GATED`

### SRC-WD-052 — Concept: Workday REST API Date, Time, and Time Zone Handling
- **Source ID**: `SRC-WD-052`
- **Document Title**: Concept: Workday REST API Date, Time, and Time Zone Handling
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/jas1392746623599.md
- **Product or Service Area**: Workday REST APIs / Dates & Timezones
- **Relevant Topic**: REST date (yyyy-mm-dd), request dateTime (ISO 8601 + offset, 24:00 invalid), response dateTime (UTC Z), and dateTimeZone (IANA timeZone + Workday 32 opt-in rule)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Current REST Concepts (239 lines)
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Dates, Datetimes, Datetimes and Time Zones, Examples: date and dateTime, Examples: dateTimeZone
- **Implementation Decisions Supported**: Resolves REST datetime format exact behavior: response dateTime always returns UTC with Z, while date omits time/offset and dateTimeZone carries explicit IANA timeZone.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-052) (KB: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-053 — Concept: Workday REST API Pagination
- **Source ID**: `SRC-WD-053`
- **Document Title**: Concept: Workday REST API Pagination
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/lvb1611857200890.md
- **Product or Service Area**: Workday REST APIs / Pagination
- **Relevant Topic**: limit (default 20, max 100 or 1000, nested prompt 1000) & offset (default 0), deterministic ascending instance ID sort order, total count header/envelope
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Current REST Concepts (45 lines)
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Pagination, Pagination Example
- **Implementation Decisions Supported**: Confirms deterministic ascending instance ID sort order across paginated REST calls.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-053) (KB: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-054 — Change Jobs REST APIs
- **Source ID**: `SRC-WD-054`
- **Document Title**: Change Jobs REST APIs
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/uxy1596042655617.md
- **Product or Service Area**: Staffing REST API / Change Job
- **Relevant Topic**: POST /workers/{ID}/jobChanges, Change Job (REST Service) BP policy initiating action, multi-position job selection rules, prompt values & validation checks
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: staffing REST
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: URL Base Path, Security Considerations, Initiating a Change Job Event, Editing, Submitting, Saving for Later, Prompt Values, Checking Validations
- **Implementation Decisions Supported**: Shows how Workday exposes REST BP initiation specifically when backed by a dedicated REST initiating action (present on Change Job, absent on Terminate Employee).
- **Categorized Library Link**: [`Official documentation links/02_Worker_Lifecycle_and_Termination.md`](./Official%20documentation%20links/02_Worker_Lifecycle_and_Termination.md#src-wd-054) (KB: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-055 — Business Process REST APIs
- **Source ID**: `SRC-WD-055`
- **Document Title**: Business Process REST APIs
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-e31b535f-7722-4f61-9795-a27ef9d78a86-enHYPHENus.md
- **Product or Service Area**: Business Process REST API (businessProcess/v1)
- **Relevant Topic**: Architecture linking BP Types, Definitions, Policies, Events & Event Steps for Workday-delivered vs Extend BPs
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: businessProcess/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Overview, Events, Event Steps, Business Process Types, Tutorials
- **Implementation Decisions Supported**: Confirms how Business Process REST APIs inspect and act on delivered BPs initiated via UI or SOAP/REST.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-055) (KB: `kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-056 — Reference: Step Type Reference IDs
- **Source ID**: `SRC-WD-056`
- **Document Title**: Reference: Step Type Reference IDs
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-29fff5b3-a82b-4dd9-be4c-a553dbe73600-enHYPHENus.md
- **Product or Service Area**: Business Process REST API
- **Relevant Topic**: Exact Workflow_Step_Type_ID values (ACTION, APPROVAL, INITIATION, TODO, CHECKLIST, APPROVAL%20CHAIN, INTEGRATION, CONSOLIDATED%20APPROVAL, SERVICE, etc.) for GET /eventSteps?stepType=
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: businessProcess/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full reference table (19 step types)
- **Implementation Decisions Supported**: Provides exact filter Reference IDs needed for simulating HR approval & to-do steps cleanly.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-056) (KB: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-057 — Reference: Workday-Delivered vs. Workday Extend Business Processes
- **Source ID**: `SRC-WD-057`
- **Document Title**: Reference: Workday-Delivered vs. Workday Extend Business Processes
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/pnu1614127534659.md
- **Product or Service Area**: Business Process Framework
- **Relevant Topic**: Feature comparison table of Workday-delivered BPs (such as Terminate Employee) vs Extend custom BPs (Correct, Manual Advance, Delegation, multiple org-based definitions)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full comparison matrix
- **Implementation Decisions Supported**: Proves delivered BPs support Correct, Delegation, Subprocesses, and org-based/rule-based definitions while Extend BPs do not.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-057) (KB: `kb/03_hire_change_termination_rescind.md, kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-058 — Reference: Design Considerations for Business Processes
- **Source ID**: `SRC-WD-058`
- **Document Title**: Reference: Design Considerations for Business Processes
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/tms1613766987100.md
- **Product or Service Area**: Business Process Framework
- **Relevant Topic**: Workday does NOT lock business object data while BP is in progress or after approval; post-approval mutation options (Action step, Async Orchestration, scheduled integration)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Parallel Requests, Business Process Event History, Constrained Security Routing, Add Custom Pages, Delegate BPs
- **Implementation Decisions Supported**: Directly supports why worker/employment state can still change between initial EXIT_APPROVED and T0 revalidation.
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-058) (KB: `kb/03_hire_change_termination_rescind.md, kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-059 — Reference: WQL and RaaS Comparisons
- **Source ID**: `SRC-WD-059`
- **Document Title**: Reference: WQL and RaaS Comparisons
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-8f1d3acf-87ba-4de7-9dc5-84e3991be6a2-enHYPHENus.md
- **Product or Service Area**: WQL & RaaS Reporting
- **Relevant Topic**: Side-by-side WQL vs RaaS support (Global BOs, pagination 10k vs unlimited streaming, 1M row cap vs no instance limit, 30m vs 6h tenanted / 5m Gateway timeouts, tenant portability vs migration, auditability)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Feature Support Summary, Use Cases
- **Implementation Decisions Supported**: Demonstrates why WQL works cleanly across tenants (dynamic queries without custom report migration) while RaaS requires per-tenant custom report migration.
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-059) (KB: `kb/07_integrations_raas_and_wql.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-060 — Reference: WQL Result Limits
- **Source ID**: `SRC-WD-060`
- **Document Title**: Reference: WQL Result Limits
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-98ecf957-d369-4439-b541-ae8be7844401.md
- **Product or Service Area**: WQL Reporting
- **Relevant Topic**: 1 million total row cap, LIMIT SQL clause vs limit query parameter, 30-min tenanted / 5-min Gateway timeout
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: wql/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: WQL Result Limits
- **Implementation Decisions Supported**: Confirms WQL query failure when >1M rows lack LIMIT clause and 10,000-row page window.
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-060) (KB: `kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-061 — Reference: WQL Aliases
- **Source ID**: `SRC-WD-061`
- **Document Title**: Reference: WQL Aliases
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/ktw1644956621314.md
- **Product or Service Area**: WQL Reporting
- **Relevant Topic**: Retrieving tenant WQL dataSource, field, calculated field, and filter aliases via GET /wql/v1/dataSources and Workday reports
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: wql/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Retrieving Aliases by REST API Calls, Retrieving Aliases in Workday
- **Implementation Decisions Supported**: Shows how integrations programmatically inspect available WQL data sources in a given tenant.
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-061) (KB: `kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-062 — Concept: Workday Web Services Response Filter Element
- **Source ID**: `SRC-WD-062`
- **Document Title**: Concept: Workday Web Services Response Filter Element
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/jas1383238226367.md
- **Product or Service Area**: Workday Web Services (SOAP)
- **Relevant Topic**: Response_Filter As_Of_Effective_Date (defaults to ISU Pacific Timezone if omitted), As_Of_Entry_DateTime, Page (starts at 1) & Count (def 100, max 999), optimized paging
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: WWS Architecture
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: As_Of Filter Elements, Paging, Paging Consistency, Paging Optimization
- **Implementation Decisions Supported**: CRITICAL timezone & paging evidence: explicit example confirms omitting As_Of_Effective_Date defaults paged WWS queries to the ISU's Pacific Timezone.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-062) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-063 — Concept: Import Web Service Pattern
- **Source ID**: `SRC-WD-063`
- **Document Title**: Concept: Import Web Service Pattern
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/jas1383674390835.md
- **Product or Service Area**: Workday Web Services (SOAP Bulk / Import)
- **Relevant Topic**: Import pattern (Import_Process_Reference WID, Get_Import_Processes, Get_Import_Process_Messages, Process Monitor) & x-bulk-processing-mode-override header (high-concurrency, low-concurrency, serial)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: WWS Import Pattern
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Using an Import Web Service, Bulk Import Web Services
- **Implementation Decisions Supported**: Directly explains how Import_Terminate_Employee behaves asynchronously in real Workday for 500-exit bulk batches.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-063) (KB: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-064 — Reference: Workday Web Service Version Reports
- **Source ID**: `SRC-WD-064`
- **Document Title**: Reference: Workday Web Service Version Reports
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/sco1548186255920.md
- **Product or Service Area**: Workday Web Services / Versioning
- **Relevant Topic**: Web Service Change Log and API Change Log tenant reports for tracking WWS version additions and reference ID changes
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Full reference doc
- **Implementation Decisions Supported**: Documents official tenant change-log reports for auditing SOAP version deltas.
- **Categorized Library Link**: [`Official documentation links/08_API_Versioning_Errors_and_Bulk.md`](./Official%20documentation%20links/08_API_Versioning_Errors_and_Bulk.md#src-wd-064) (KB: `kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-065 — Concept: Integration IDs Best Practices
- **Source ID**: `SRC-WD-065`
- **Document Title**: Concept: Integration IDs Best Practices
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/hwh1545166437193.md
- **Product or Service Area**: Integrations / Object Identifiers
- **Relevant Topic**: Non-sensitive Reference ID naming (visible in Integration IDs report & RaaS URLs); using integration attributes/maps with environment restrictions
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: General Recommendations, Connectors and Studio Integrations, EIB Integrations
- **Implementation Decisions Supported**: Best practices for Employee_ID / WID / Reference_ID usage in integrations and EIBs.
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-065) (KB: `kb/02_worker_lifecycle_and_data_model.md, kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-066 — Create Your API Client
- **Source ID**: `SRC-WD-066`
- **Document Title**: Create Your API Client
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/zwx1518028675482.md
- **Product or Service Area**: Authentication / API Clients
- **Relevant Topic**: Developer Console API Client creation, Functional Area scopes, Redirect URI, CORS domains, and Company Administrator Modify Authorized Tenants allowlist
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: OAuth 2.0
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Context, Steps, Next Steps
- **Implementation Decisions Supported**: Establishes tenant allowlist governance by Company Administrators when promoting API clients beyond dev tenants.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-066) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-067 — Reference: OAuth2 Authorization Code (Extend Presentation Components Outbound)
- **Source ID**: `SRC-WD-067`
- **Document Title**: Reference: OAuth2 Authorization Code (Extend Presentation Components Outbound)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/jzx1537909761291.md
- **Product or Service Area**: Workday Extend / Outbound Endpoint Authentication
- **Relevant Topic**: Extend SMD OAUTH2 scheme using Workday CredStore for Extend apps calling third-party APIs (outbound, distinct from inbound Workday REST OAuth)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Workday Extend
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: SMD authType Attributes, Example
- **Implementation Decisions Supported**: Applies to Workday Extend Presentation Components outbound calls via CredStore; do not confuse with inbound Workday API OAuth (SRC-WD-026).
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-067) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-068 — Reference: OAuth2 Client Credentials (Extend Presentation Components Outbound)
- **Source ID**: `SRC-WD-068`
- **Document Title**: Reference: OAuth2 Client Credentials (Extend Presentation Components Outbound)
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/axp1537909839739.md
- **Product or Service Area**: Workday Extend / Outbound Endpoint Authentication
- **Relevant Topic**: Extend SMD OAUTH_CLIENT_CREDENTIAL scheme using CredStore (STANDARD_POST or BASIC_AUTH) for Extend apps calling third-party REST APIs
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Workday Extend
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: SMD authType Attributes, Example
- **Implementation Decisions Supported**: Applies to Workday Extend outbound endpoint auth via CredStore; clarifies outbound vs inbound OAuth flows.
- **Categorized Library Link**: [`Official documentation links/05_Authentication_and_Security.md`](./Official%20documentation%20links/05_Authentication_and_Security.md#src-wd-068) (KB: `kb/06_auth_security_domains_and_bp.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-069 — Create an Outbound Integration with Orchestrate
- **Source ID**: `SRC-WD-069`
- **Document Title**: Create an Outbound Integration with Orchestrate
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-0c99dd81-6964-4adf-90d7-f27402c5fc9a.md
- **Product or Service Area**: Workday Orchestrate / Outbound Integrations
- **Relevant Topic**: End-to-end Orchestrate Integration Template flow: Create Integration System, launch parameters, Workday API query, file upload to Integration Event
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Orchestrate
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: Before You Begin, Tasks #1-#7
- **Implementation Decisions Supported**: Documents official Workday Integration System + Orchestrate template binding and launch parameters.
- **Categorized Library Link**: [`Official documentation links/07_WQL_RaaS_and_Integrations.md`](./Official%20documentation%20links/07_WQL_RaaS_and_Integrations.md#src-wd-069) (KB: `kb/07_integrations_raas_and_wql.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-070 — Reference: Workday Tenant Configuration Reports
- **Source ID**: `SRC-WD-070`
- **Document Title**: Reference: Workday Tenant Configuration Reports
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/GUID-5c716e10-65b3-4f1e-9711-6812cc207d89-enHYPHENus.md
- **Product or Service Area**: Tenant Administration & Diagnostics
- **Relevant Topic**: Tenant diagnostic reports: Domain Security Policies for Functional Areas, Signons and Attempted Signons, View Domain Security Policy, View Security for Securable Item, WQL and RaaS Usage Metrics, Integration Events
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Not stated
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: App Configuration, Model Components, RaaS, Security, WQL, App Data Management
- **Implementation Decisions Supported**: Catalog of delivered tenant inspection reports needed to verify security policies and integration events in a real Workday tenant.
- **Categorized Library Link**: [`Official documentation links/09_Tenant_Configuration_and_Security.md`](./Official%20documentation%20links/09_Tenant_Configuration_and_Security.md#src-wd-070) (KB: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-071 — Reference: Supervisory Organizations
- **Source ID**: `SRC-WD-071`
- **Document Title**: Reference: Supervisory Organizations
- **Official Publisher**: Workday, Inc.
- **Exact URL**: https://developer.workday.com/doc/dan1370797989680.md
- **Product or Service Area**: Common REST API (Organizations)
- **Relevant Topic**: common/v1 GET /supervisoryOrganizations and /{id}; Reports: Organization security domain; returns manager descriptor/id and workers sub-resource link
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: common/v1
- **Access Classification**: Public (Accessible (HTTP 200))
- **Exact Relevant Sections**: URL Base Path, URI, Description, GET Supervisory Organizations, Examples
- **Implementation Decisions Supported**: Documents exact Supervisory Organization REST schema and Reports: Organization permission.
- **Categorized Library Link**: [`Official documentation links/01_Workday_Platform_and_HCM.md`](./Official%20documentation%20links/01_Workday_Platform_and_HCM.md#src-wd-071) (KB: `kb/02_worker_lifecycle_and_data_model.md, kb/04_workday_rest_apis.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-072 — SOAP Operation Directory (v47.1 / 2026R2)
- **Source ID**: `SRC-WD-072`
- **Document Title**: SOAP Operation Directory (v47.1 / 2026R2)
- **Official Publisher**: Workday, Inc. (Workday Community File Hosting)
- **Exact URL**: https://community.workday.com/sites/default/files/file-hosting/productionapi/operations/index.html
- **Product or Service Area**: Workday Web Services (SOAP v47.1)
- **Relevant Topic**: Complete alphabetical directory of all public v47.1 WWS operations mapped to their owning web services
- **Publication / Update Date**: v47.1 (2026R2)
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: v47.1
- **Access Classification**: Public (Accessible (HTTP 200; 1,676,425 bytes HTML))
- **Exact Relevant Sections**: Full Operations Directory table (v47.1 / 2026R2)
- **Implementation Decisions Supported**: Cross-verifies existence and owning services of Add_Additional_Job, Terminate_Employee, Import_Terminate_Employee, and related lifecycle operations.
- **Categorized Library Link**: [`Official documentation links/04_Workday_SOAP_API_Documentation.md`](./Official%20documentation%20links/04_Workday_SOAP_API_Documentation.md#src-wd-072) (KB: `kb/05_workday_soap_web_services.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-073 — Validations in Workday (HCM Core Supplemental for Administrators)
- **Source ID**: `SRC-WD-073`
- **Document Title**: Validations in Workday (HCM Core Supplemental for Administrators)
- **Official Publisher**: Workday, Inc. (Workday Education)
- **Exact URL**: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/validations-in-workday.html
- **Product or Service Area**: Workday HCM Core / Business Process Validations
- **Relevant Topic**: Custom BP initiation validation condition rules: Warning (bypassable) vs Critical (blocks task submission)
- **Publication / Update Date**: 2026-07-10
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Workday Education Manual (Updated 2026-07-10)
- **Access Classification**: Public (Accessible (HTTP 200; 61,887 bytes HTML))
- **Exact Relevant Sections**: Overview, Objectives, Maintain Validations
- **Implementation Decisions Supported**: Clarifies platform Warning vs Critical BP validation distinction (pairing cleanly with REST wd-warning-action and SOAP X-Validate-Only behavior).
- **Categorized Library Link**: [`Official documentation links/06_Business_Process_and_Orchestrate.md`](./Official%20documentation%20links/06_Business_Process_and_Orchestrate.md#src-wd-073) (KB: `kb/03_hire_change_termination_rescind.md, kb/08_versioning_errors_and_validation.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`

### SRC-WD-074 — Change Job Configurations (HCM Core Supplemental for Administrators)
- **Source ID**: `SRC-WD-074`
- **Document Title**: Change Job Configurations (HCM Core Supplemental for Administrators)
- **Official Publisher**: Workday, Inc. (Workday Education)
- **Exact URL**: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/change-job-configurations.html
- **Product or Service Area**: Workday HCM Core / Change Job
- **Relevant Topic**: Change Job BP template deployment, cross-org coordination (HR, Payroll, IT), promotions/transfers/position & location changes
- **Publication / Update Date**: 2026-07-10
- **Date Accessed**: 2026-12-14
- **Documentation / API Version**: Workday Education Manual (Updated 2026-07-10)
- **Access Classification**: Public (Accessible (HTTP 200; 80,958 bytes HTML))
- **Exact Relevant Sections**: Overview, Objectives, Change Job
- **Implementation Decisions Supported**: Documents functional Change Job workflow mechanics alongside REST (SRC-WD-054) and SOAP Change_Job contracts.
- **Categorized Library Link**: [`Official documentation links/02_Worker_Lifecycle_and_Termination.md`](./Official%20documentation%20links/02_Worker_Lifecycle_and_Termination.md#src-wd-074) (KB: `kb/03_hire_change_termination_rescind.md`)
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
