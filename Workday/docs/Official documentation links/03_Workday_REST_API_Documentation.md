# 03 — Workday REST APIs & OpenAPI Specifications

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/04_workday_rest_apis.md`
- **Primary Sources in Category**: 5 | **Cross-Referenced Sources**: 19
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-003` | Primary | [Workday REST APIs](#src-wd-003) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-007` | Primary | [Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications](#src-wd-007) | Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-011` | Primary | [Workday REST API Fundamentals](#src-wd-011) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-014` | Primary | [API Guides for Workday REST Services](#src-wd-014) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-035` | Primary | [Reference: Workers (Common REST)](#src-wd-035) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-001` | Cross-Ref | Workday Developer Site (llms.txt) ([see 01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-001)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-004` | Cross-Ref | Get Started on the Workday Developer Platform ([see 01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-004)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-010` | Cross-Ref | GraphQL Schema (schema.txt) ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-010)) | Accessible (HTTP 200) | `OFFICIAL_REFERENCE_ONLY` |
| `SRC-WD-012` | Cross-Ref | REST API Authentication ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-012)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-013` | Cross-Ref | Concept: Workday REST API Security ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-013)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-023` | Cross-Ref | REST API Headers ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-023)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-024` | Cross-Ref | Batch Protocol for Workday REST APIs (and Reference) ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-024)) | Accessible (HTTP 200 for primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-028` | Cross-Ref | Reference: WQL REST API (+ Pagination of WQL Query Results) ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-028)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-029` | Cross-Ref | Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway) ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-029)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-034` | Cross-Ref | Reference: Workers/Job Changes ([see 02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-034)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-039` | Cross-Ref | REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-039)) | Accessible (HTTP 200 across primary + all 5 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-041` | Cross-Ref | Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers ([see 01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-041)) | Accessible (HTTP 200 across primary + all 4 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-042` | Cross-Ref | Reference: Workers/Inbox Tasks ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-042)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-043` | Cross-Ref | Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-043)) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-052` | Cross-Ref | Concept: Workday REST API Date, Time, and Time Zone Handling ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-052)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-053` | Cross-Ref | Concept: Workday REST API Pagination ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-053)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-054` | Cross-Ref | Change Jobs REST APIs ([see 02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-054)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-055` | Cross-Ref | Business Process REST APIs ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-055)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-071` | Cross-Ref | Reference: Supervisory Organizations ([see 01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-071)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-003 — Workday REST APIs
- **Source ID**: `SRC-WD-003`
- **Official Document Title**: Workday REST APIs
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-86d66a6b-5d1a-40e4-af1b-ba4859f5df5a-enHYPHENus.md
- **Product / Service Area**: Workday REST APIs
- **Relevant Research Category**: Workday REST APIs & OpenAPI Specifications
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: section_1 through section_4
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Hub document mapping Workday REST fundamentals, headers, batch protocol, OAuth, and domain security child topics. Key Topic Scope: REST fundamentals, batch, headers, authentication, security, WQL, RaaS hub.

### SRC-WD-007 — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications
- **Source ID**: `SRC-WD-007`
- **Official Document Title**: Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json
- **Expanded Official Companion / Specification URLs**:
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
- **Product / Service Area**: Workday REST APIs (67 production, 12 experimental, 1 preview, 45 archived services)
- **Relevant Research Category**: Workday REST APIs & OpenAPI Specifications
- **API or Documentation Version**: staffing/v7, person/v4, businessProcess/v1, common/v1, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1
- **Publication / Update Date**: Spec timestamps 20261128
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public (archived locally in specifications/rest/) — **Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived)**
- **Relevant Sections or Operations**: All 4 service tiers audited for lifecycle operations; full paths & component schemas inspected for all 10 archived specs
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms zero REST endpoints exist for Terminate Employee, Hire Employee, Add/End Additional Job, or Update Workday Account; documents exact schemas and security domains for Staffing, Common, Person, BP, WQL, Orchestrate. Key Topic Scope: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1.

### SRC-WD-011 — Workday REST API Fundamentals
- **Source ID**: `SRC-WD-011`
- **Official Document Title**: Workday REST API Fundamentals
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-85810465-bcfb-4fdf-a26d-55eaff3968a8-enHYPHENus.md
- **Product / Service Area**: Workday REST APIs
- **Relevant Research Category**: Workday REST APIs & OpenAPI Specifications
- **API or Documentation Version**: staffing/v7 examples
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Overview, Base Path, Versioning, Resource Collections, Object Identifiers, Sub-resources, Response Body
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Core REST contract: sparse empty-field omission, WID / type=id / me identifiers, collection total & data envelope. Key Topic Scope: Base paths (Gateway vs Tenanted), versioning tiers, pagination (limit def 20/max 100, offset), IDs (WID, Reference_ID=id, me), sub-resources, response body shape.

### SRC-WD-014 — API Guides for Workday REST Services
- **Source ID**: `SRC-WD-014`
- **Official Document Title**: API Guides for Workday REST Services
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-01bdd633-597c-4124-9adf-545f2e49fe7f-enHYPHENus.md
- **Product / Service Area**: Workday REST APIs
- **Relevant Research Category**: Workday REST APIs & OpenAPI Specifications
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full document (10 lines)
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Cross-reference guide pointing to REST API Explorer and Workday REST Services Directory. Key Topic Scope: Landing note linking REST API Explorer and Community REST Services Directory.

### SRC-WD-035 — Reference: Workers (Common REST)
- **Source ID**: `SRC-WD-035`
- **Official Document Title**: Reference: Workers (Common REST)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797991225.md
- **Product / Service Area**: Common REST API
- **Relevant Research Category**: Workday REST APIs & OpenAPI Specifications
- **API or Documentation Version**: common/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full reference doc
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents view query parameter and Worker Data: Public Worker Reports domain requirement. Key Topic Scope: common/v1 GET /workers, workerSummary/workerProfile/timeOffSummary views, Worker Data: Public Worker Reports.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-001` (OFFICIAL_PUBLIC_VERIFIED) — Workday Developer Site (llms.txt)**: Hosted primarily in [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-001). URL: https://developer.workday.com/llms.txt | Relevance here: Master index of AI-readable Markdown documentation and machine-readable API catalogs.
- **`SRC-WD-004` (OFFICIAL_PUBLIC_VERIFIED) — Get Started on the Workday Developer Platform**: Hosted primarily in [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-004). URL: https://developer.workday.com/doc/GUID-6c547385-848b-4005-ab2c-632f1d6b5688.md | Relevance here: Tenants, development tenants, API Explorers (REST, Graph, SOAP, MCP), service tiers.
- **`SRC-WD-010` (OFFICIAL_REFERENCE_ONLY) — GraphQL Schema (schema.txt)**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-010). URL: https://developer.workday.com/bundles/graphql-changelog/public/static/schema/schema.txt | Relevance here: GraphQL API schema text index.
- **`SRC-WD-012` (OFFICIAL_PUBLIC_VERIFIED) — REST API Authentication**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-012). URL: https://developer.workday.com/doc/GUID-6c598444-ce67-40d5-bd95-267ecfe439b8-enHYPHENus.md | Relevance here: OAuth 2.0 requirement across Extend, Integration Apps, Orchestrate & traditional REST Integrations, plus API Gateway routing.
- **`SRC-WD-013` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday REST API Security**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-013). URL: https://developer.workday.com/doc/dan1370797986071.md | Relevance here: Domain vs BP security policies, Report/Task Permissions (View/Modify) for REST even for ISUs vs Integration Permissions for SOAP, sub-resource parent permission requirement.
- **`SRC-WD-023` (OFFICIAL_PUBLIC_VERIFIED) — REST API Headers**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-023). URL: https://developer.workday.com/doc/GUID-0159fe14-1c59-4976-a83e-c04133cc4851-enHYPHENus.md | Relevance here: Index of specialized REST headers (wd-external-*, wd-metadata-api-version, wd-request-timeout, x-validate-only, wd-warning-action).
- **`SRC-WD-024` (OFFICIAL_PUBLIC_VERIFIED) — Batch Protocol for Workday REST APIs (and Reference)**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-024). URL: https://developer.workday.com/doc/GUID-52feabc4-6c3e-4cd4-a4bc-cf58a5bdfab7-enHYPHENus.md | Relevance here: POST /batch/v1/{tenantName}, max 375 subrequests, 25s timeout, transactional rollback vs continueOnFailure, JsonPath dependencies, 200/400/404/408/429/500.
- **`SRC-WD-028` (OFFICIAL_PUBLIC_VERIFIED) — Reference: WQL REST API (+ Pagination of WQL Query Results)**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-028). URL: https://developer.workday.com/doc/GUID-5c940864-7651-4e28-a9d2-79b45292e66a-enHYPHENus.md | Relevance here: GET/POST /data, /dataSources, 30-minute query cache (offset=0 bypass), 10,000-row paging, 2,048 GET / 16,000 POST query character limits.
- **`SRC-WD-029` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway)**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-029). URL: https://developer.workday.com/doc/dlh1653340161856.md | Relevance here: Regional Gateway & Auth URLs (US/EU/SG/UK/ODP), 5-min sync API client timeout (3-min Graph).
- **`SRC-WD-034` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workers/Job Changes**: Hosted primarily in [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-034). URL: https://developer.workday.com/doc/dan1370797990026.md | Relevance here: POST /workers/{ID}/jobChanges restrictions (fails for workers with multiple jobs) & 400 validation errors.
- **`SRC-WD-039` (OFFICIAL_PUBLIC_VERIFIED) — REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-039). URL: https://developer.workday.com/doc/GUID-6f06b090-c7b5-47cc-b929-d2a1f1116eef-enHYPHENus.md | Relevance here: S1-S38 REST error codes (incl. S38 Post Update Transaction Timeout), x-validate-only, wd-warning-action, wd-request-timeout (def 10m / max 30m, 499/503), SOAP X-Validate-Only.
- **`SRC-WD-041` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workers/Direct Reports, History, Organizations, Sup Orgs Managed & Sup Org/Workers**: Hosted primarily in [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-041). URL: https://developer.workday.com/doc/dan1370797992079.md | Relevance here: Reporting hierarchy, manager organizations, worker history endpoints, and exact security domain requirements.
- **`SRC-WD-042` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workers/Inbox Tasks**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-042). URL: https://developer.workday.com/doc/dan1370797988600.md | Relevance here: Confirms GET /workers/{id}/inboxTasks returns tasks for current authenticated user only (cannot read another worker's inbox).
- **`SRC-WD-043` (OFFICIAL_PUBLIC_VERIFIED) — Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-043). URL: https://developer.workday.com/doc/GUID-0df5cd55-e578-43d3-b58f-ae98825d1df0-enHYPHENus.md | Relevance here: businessProcess/v1 /events, /cancel, /rescind, /eventSteps, /reassign, /approve, /deny, /sendBack; no bulk support.
- **`SRC-WD-052` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday REST API Date, Time, and Time Zone Handling**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-052). URL: https://developer.workday.com/doc/jas1392746623599.md | Relevance here: REST date (yyyy-mm-dd), request dateTime (ISO 8601 + offset, 24:00 invalid), response dateTime (UTC Z), and dateTimeZone (IANA timeZone + Workday 32 opt-in rule).
- **`SRC-WD-053` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday REST API Pagination**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-053). URL: https://developer.workday.com/doc/lvb1611857200890.md | Relevance here: limit (default 20, max 100 or 1000, nested prompt 1000) & offset (default 0), deterministic ascending instance ID sort order, total count header/envelope.
- **`SRC-WD-054` (OFFICIAL_PUBLIC_VERIFIED) — Change Jobs REST APIs**: Hosted primarily in [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-054). URL: https://developer.workday.com/doc/uxy1596042655617.md | Relevance here: POST /workers/{ID}/jobChanges, Change Job (REST Service) BP policy initiating action, multi-position job selection rules, prompt values & validation checks.
- **`SRC-WD-055` (OFFICIAL_PUBLIC_VERIFIED) — Business Process REST APIs**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-055). URL: https://developer.workday.com/doc/GUID-e31b535f-7722-4f61-9795-a27ef9d78a86-enHYPHENus.md | Relevance here: Architecture linking BP Types, Definitions, Policies, Events & Event Steps for Workday-delivered vs Extend BPs.
- **`SRC-WD-071` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Supervisory Organizations**: Hosted primarily in [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md#src-wd-071). URL: https://developer.workday.com/doc/dan1370797989680.md | Relevance here: common/v1 GET /supervisoryOrganizations and /{id}; Reports: Organization security domain; returns manager descriptor/id and workers sub-resource link.
