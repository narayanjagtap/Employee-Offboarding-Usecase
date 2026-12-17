# 08 — API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/04_workday_rest_apis.md, kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Primary Sources in Category**: 9 | **Cross-Referenced Sources**: 9
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-010` | Primary | [GraphQL Schema (schema.txt)](#src-wd-010) | Accessible (HTTP 200) | `OFFICIAL_REFERENCE_ONLY` |
| `SRC-WD-023` | Primary | [REST API Headers](#src-wd-023) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-024` | Primary | [Batch Protocol for Workday REST APIs (and Reference)](#src-wd-024) | Accessible (HTTP 200 for primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-025` | Primary | [Reference: Workday Web Services Error Messages](#src-wd-025) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-033` | Primary | [Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)](#src-wd-033) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-039` | Primary | [REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout](#src-wd-039) | Accessible (HTTP 200 across primary + all 5 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-052` | Primary | [Concept: Workday REST API Date, Time, and Time Zone Handling](#src-wd-052) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-053` | Primary | [Concept: Workday REST API Pagination](#src-wd-053) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-064` | Primary | [Reference: Workday Web Service Version Reports](#src-wd-064) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-009` | Cross-Ref | SOAP Service Versions (soap_versions.json) ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-009)) | Accessible (HTTP 200; archived & SHA-256 verified) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-011` | Cross-Ref | Workday REST API Fundamentals ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-011)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-020` | Cross-Ref | Reference: Send Paged Workday SOAP Call ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-020)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-028` | Cross-Ref | Reference: WQL REST API (+ Pagination of WQL Query Results) ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-028)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-030` | Cross-Ref | Concept: Workday Web Services & Best Practices ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-030)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-060` | Cross-Ref | Reference: WQL Result Limits ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-060)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-062` | Cross-Ref | Concept: Workday Web Services Response Filter Element ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-062)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-063` | Cross-Ref | Concept: Import Web Service Pattern ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-063)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-073` | Cross-Ref | Validations in Workday (HCM Core Supplemental for Administrators) ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-073)) | Accessible (HTTP 200; 61,887 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-010 — GraphQL Schema (schema.txt)
- **Source ID**: `SRC-WD-010`
- **Official Document Title**: GraphQL Schema (schema.txt)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/bundles/graphql-changelog/public/static/schema/schema.txt
- **Product / Service Area**: Workday Graph API
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Not stated (3,738,899 bytes)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Cataloged in llms.txt (GraphQL schema not inspected in detail for Phase 1 REST/SOAP offboarding research)
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_REFERENCE_ONLY`
- **Notes & Implementation Relevance**: Preserved as official Graph API schema reference; excluded from REST/SOAP local specification archive. Key Topic Scope: GraphQL API schema text index.

### SRC-WD-023 — REST API Headers
- **Source ID**: `SRC-WD-023`
- **Official Document Title**: REST API Headers
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-0159fe14-1c59-4976-a83e-c04133cc4851-enHYPHENus.md
- **Product / Service Area**: Workday REST APIs
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full document (10 lines)
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Index linking specific header behavior docs consolidated in SRC-WD-039. Key Topic Scope: Index of specialized REST headers (wd-external-*, wd-metadata-api-version, wd-request-timeout, x-validate-only, wd-warning-action).

### SRC-WD-024 — Batch Protocol for Workday REST APIs (and Reference)
- **Source ID**: `SRC-WD-024`
- **Official Document Title**: Batch Protocol for Workday REST APIs (and Reference)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-52feabc4-6c3e-4cd4-a4bc-cf58a5bdfab7-enHYPHENus.md
- **Expanded Official Companion / Specification URLs**:
  - Reference: Batch Protocol for Workday REST APIs: https://developer.workday.com/doc/GUID-dfa9b242-e0e6-4235-a0a8-f3cb64736586-enHYPHENus.md
- **Product / Service Area**: Workday REST APIs (batch/v1)
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: batch/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 for primary + companion URL)**
- **Relevant Sections or Operations**: Full guide + Reference doc
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Proves Batch Protocol wraps REST subrequests only (max 375, 25s timeout) and cannot execute terminations since no REST Terminate endpoint exists. Key Topic Scope: POST /batch/v1/{tenantName}, max 375 subrequests, 25s timeout, transactional rollback vs continueOnFailure, JsonPath dependencies, 200/400/404/408/429/500.

### SRC-WD-025 — Reference: Workday Web Services Error Messages
- **Source ID**: `SRC-WD-025`
- **Official Document Title**: Reference: Workday Web Services Error Messages
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/hug1399941147933.md
- **Product / Service Area**: Workday Web Services (SOAP) / Errors
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Authentication Faults, Validation Faults, Processing Faults
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents SOAP Fault XML structure, HTTP 500 mapping, and @tenant suffix requirement on WS-Security usernames. Key Topic Scope: SOAP Faults (HTTP 500, Client.authenticationError, Client.validationError, Server.error, username@tenant rule).

### SRC-WD-033 — Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)
- **Source ID**: `SRC-WD-033`
- **Official Document Title**: Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797408285.md
- **Expanded Official Companion / Specification URLs**:
  - Configure API Rate Limiting and Quota Management: https://developer.workday.com/doc/GUID-519ab98b-dd11-4970-82ab-256944dbd430-enHYPHENus.md
- **Product / Service Area**: Operational Limits / Rate Limiting / Timezones
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: Integrations/EIB/WWS Limits + Rate Limiting & Quotas
- **Related Knowledge Base Document**: `kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Crucial evidence for timezones (ISU Pacific Time default; Date strips TZ; SOAP dateTime returns Pacific Time) and rate-limit error status mapping. Key Topic Scope: 429 REST/RaaS & 500 SOAP throttling, 2h/30m paged cache, ISU Pacific Time, Date YYYY-MM-DD strips TZ, SOAP DateTime returns Pacific Time, EIB/Message Queue limits.

### SRC-WD-039 — REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout
- **Source ID**: `SRC-WD-039`
- **Official Document Title**: REST & SOAP Error Messages, Headers, Validate-Only, Warning Action & Timeout
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-6f06b090-c7b5-47cc-b929-d2a1f1116eef-enHYPHENus.md
- **Expanded Official Companion / Specification URLs**:
  - Concept: REST API External Integration Headers: https://developer.workday.com/doc/GUID-4037a047-c6e5-4e83-bfce-54e07d30b76b-enHYPHENus.md
  - Concept: Validate Only Mode for REST APIs: https://developer.workday.com/doc/rni1611281077170.md
  - Concept: Warning Action REST API Header: https://developer.workday.com/doc/GUID-83e641fd-e05f-47a7-b585-128bc7c96fe4-enHYPHENus.md
  - Concept: Request Timeout REST API Header: https://developer.workday.com/doc/GUID-9b09a436-5426-40da-983d-095db833566f-enHYPHENus.md
  - Concept: Workday SOAP API Headers: https://developer.workday.com/doc/asb1610677732453.md
- **Product / Service Area**: REST & SOAP Errors and Headers
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: REST & SOAP
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + all 5 companion URLs)**
- **Relevant Sections or Operations**: REST Error Messages + 5 header specification docs
- **Related Knowledge Base Document**: `kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Complete official REST error code catalog (S1-S38) and special request/validation headers. Key Topic Scope: S1-S38 REST error codes (incl. S38 Post Update Transaction Timeout), x-validate-only, wd-warning-action, wd-request-timeout (def 10m / max 30m, 499/503), SOAP X-Validate-Only.

### SRC-WD-052 — Concept: Workday REST API Date, Time, and Time Zone Handling
- **Source ID**: `SRC-WD-052`
- **Official Document Title**: Concept: Workday REST API Date, Time, and Time Zone Handling
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/jas1392746623599.md
- **Product / Service Area**: Workday REST APIs / Dates & Timezones
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Current REST Concepts (239 lines)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Dates, Datetimes, Datetimes and Time Zones, Examples: date and dateTime, Examples: dateTimeZone
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Resolves REST datetime format exact behavior: response dateTime always returns UTC with Z, while date omits time/offset and dateTimeZone carries explicit IANA timeZone. Key Topic Scope: REST date (yyyy-mm-dd), request dateTime (ISO 8601 + offset, 24:00 invalid), response dateTime (UTC Z), and dateTimeZone (IANA timeZone + Workday 32 opt-in rule).

### SRC-WD-053 — Concept: Workday REST API Pagination
- **Source ID**: `SRC-WD-053`
- **Official Document Title**: Concept: Workday REST API Pagination
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/lvb1611857200890.md
- **Product / Service Area**: Workday REST APIs / Pagination
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Current REST Concepts (45 lines)
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Pagination, Pagination Example
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms deterministic ascending instance ID sort order across paginated REST calls. Key Topic Scope: limit (default 20, max 100 or 1000, nested prompt 1000) & offset (default 0), deterministic ascending instance ID sort order, total count header/envelope.

### SRC-WD-064 — Reference: Workday Web Service Version Reports
- **Source ID**: `SRC-WD-064`
- **Official Document Title**: Reference: Workday Web Service Version Reports
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/sco1548186255920.md
- **Product / Service Area**: Workday Web Services / Versioning
- **Relevant Research Category**: API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full reference doc
- **Related Knowledge Base Document**: `kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents official tenant change-log reports for auditing SOAP version deltas. Key Topic Scope: Web Service Change Log and API Change Log tenant reports for tracking WWS version additions and reference ID changes.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-009` (OFFICIAL_PUBLIC_VERIFIED) — SOAP Service Versions (soap_versions.json)**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-009). URL: https://developer.workday.com/bundles/soap-api-explorer/soap_versions.json | Relevance here: Release history of SOAP WWS versions (v1-v40.1 in Explorer bundle; see SRC-WD-044 for v9-v47.1).
- **`SRC-WD-011` (OFFICIAL_PUBLIC_VERIFIED) — Workday REST API Fundamentals**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-011). URL: https://developer.workday.com/doc/GUID-85810465-bcfb-4fdf-a26d-55eaff3968a8-enHYPHENus.md | Relevance here: Base paths (Gateway vs Tenanted), versioning tiers, pagination (limit def 20/max 100, offset), IDs (WID, Reference_ID=id, me), sub-resources, response body shape.
- **`SRC-WD-020` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Send Paged Workday SOAP Call**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-020). URL: https://developer.workday.com/doc/GUID-9b8d0ceb-07a0-4f56-b796-ae2ae48ea23d.md | Relevance here: Calling paginated SOAP WWS, Include Invalid Reference Responses, timeouts & retries.
- **`SRC-WD-028` (OFFICIAL_PUBLIC_VERIFIED) — Reference: WQL REST API (+ Pagination of WQL Query Results)**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-028). URL: https://developer.workday.com/doc/GUID-5c940864-7651-4e28-a9d2-79b45292e66a-enHYPHENus.md | Relevance here: GET/POST /data, /dataSources, 30-minute query cache (offset=0 bypass), 10,000-row paging, 2,048 GET / 16,000 POST query character limits.
- **`SRC-WD-030` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday Web Services & Best Practices**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-030). URL: https://developer.workday.com/doc/dan1370797670978.md | Relevance here: SOAP versioning (v15 versionless fallback, 18-mo EOL notice), + multi-service WSDL, As_Of_Entry_DateTime paging, Put vs Import vs Bulk Import, non-unique Descriptor warning.
- **`SRC-WD-060` (OFFICIAL_PUBLIC_VERIFIED) — Reference: WQL Result Limits**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-060). URL: https://developer.workday.com/doc/GUID-98ecf957-d369-4439-b541-ae8be7844401.md | Relevance here: 1 million total row cap, LIMIT SQL clause vs limit query parameter, 30-min tenanted / 5-min Gateway timeout.
- **`SRC-WD-062` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday Web Services Response Filter Element**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-062). URL: https://developer.workday.com/doc/jas1383238226367.md | Relevance here: Response_Filter As_Of_Effective_Date (defaults to ISU Pacific Timezone if omitted), As_Of_Entry_DateTime, Page (starts at 1) & Count (def 100, max 999), optimized paging.
- **`SRC-WD-063` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Import Web Service Pattern**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-063). URL: https://developer.workday.com/doc/jas1383674390835.md | Relevance here: Import pattern (Import_Process_Reference WID, Get_Import_Processes, Get_Import_Process_Messages, Process Monitor) & x-bulk-processing-mode-override header (high-concurrency, low-concurrency, serial).
- **`SRC-WD-073` (OFFICIAL_PUBLIC_VERIFIED) — Validations in Workday (HCM Core Supplemental for Administrators)**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-073). URL: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/validations-in-workday.html | Relevance here: Custom BP initiation validation condition rules: Warning (bypassable) vs Critical (blocks task submission).
