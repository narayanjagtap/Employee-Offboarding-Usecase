# 07 — WQL, Reports-as-a-Service (RaaS) & Outbound Integrations

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/07_integrations_raas_and_wql.md`
- **Primary Sources in Category**: 8 | **Cross-Referenced Sources**: 6
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-015` | Primary | [Concept: Workday Query Language (WQL)](#src-wd-015) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-016` | Primary | [Concept: Reports-as-a-Service (RaaS)](#src-wd-016) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-021` | Primary | [Reference: Send Workday RaaS Request](#src-wd-021) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-028` | Primary | [Reference: WQL REST API (+ Pagination of WQL Query Results)](#src-wd-028) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-059` | Primary | [Reference: WQL and RaaS Comparisons](#src-wd-059) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-060` | Primary | [Reference: WQL Result Limits](#src-wd-060) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-061` | Primary | [Reference: WQL Aliases](#src-wd-061) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-069` | Primary | [Create an Outbound Integration with Orchestrate](#src-wd-069) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-007` | Cross-Ref | Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007)) | Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-017` | Cross-Ref | Trigger an Orchestration from a Business Process ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-017)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-018` | Cross-Ref | Launch Orchestrations on Business Process Status Changes ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-018)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-033` | Cross-Ref | Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting) ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-033)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-038` | Cross-Ref | Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-038)) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-070` | Cross-Ref | Reference: Workday Tenant Configuration Reports ([see 09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-070)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-015 — Concept: Workday Query Language (WQL)
- **Source ID**: `SRC-WD-015`
- **Official Document Title**: Concept: Workday Query Language (WQL)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-6546152a-bcf0-447d-8d64-230f9e2ac291-enHYPHENus.md
- **Product / Service Area**: WQL / Reporting
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: wql/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Enabling WQL, Security, WQL and RaaS Usage Metrics Report
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms WQL honors underlying object/data-level security plus System scope and Workday Query Language security domain. Key Topic Scope: SQL-like queries, API client System scope registration, Workday Query Language domain security, Usage Metrics.

### SRC-WD-016 — Concept: Reports-as-a-Service (RaaS)
- **Source ID**: `SRC-WD-016`
- **Official Document Title**: Concept: Reports-as-a-Service (RaaS)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/hto1529968349582.md
- **Product / Service Area**: RaaS / Reporting
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Introduction, RaaS Namespaces, Output Options
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Shows RaaS custom reports are tenant-authored artifacts (not guaranteed built-in across arbitrary tenants). Key Topic Scope: Custom report web service enablement, formats (CSV/GData/JSON/RSS/Simple XML/Workday XML), stable raas/{user}/{report_name} namespaces.

### SRC-WD-021 — Reference: Send Workday RaaS Request
- **Source ID**: `SRC-WD-021`
- **Official Document Title**: Reference: Send Workday RaaS Request
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-bd5c7437-7ad2-4917-8dfa-cf886aa22ff2.md
- **Product / Service Area**: Orchestrate / RaaS
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full document (63 lines)
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents RaaS request invocation and timeout tolerances (paired with SRC-WD-059 tenanted 6h / Gateway 5m limits). Key Topic Scope: Long-running RaaS calls (up to 1-hour Orchestrate component window), format query param.

### SRC-WD-028 — Reference: WQL REST API (+ Pagination of WQL Query Results)
- **Source ID**: `SRC-WD-028`
- **Official Document Title**: Reference: WQL REST API (+ Pagination of WQL Query Results)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-5c940864-7651-4e28-a9d2-79b45292e66a-enHYPHENus.md
- **Expanded Official Companion / Specification URLs**:
  - Pagination of WQL Query Results: https://developer.workday.com/doc/GUID-c4a11fa0-44b9-49ef-bb37-49f3b601b3bd-enHYPHENus.md
- **Product / Service Area**: WQL / REST API
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: wql/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: WQL REST API reference + WQL pagination guide
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes exact WQL paging, query length limits, and 30-min cache behavior. Key Topic Scope: GET/POST /data, /dataSources, 30-minute query cache (offset=0 bypass), 10,000-row paging, 2,048 GET / 16,000 POST query character limits.

### SRC-WD-059 — Reference: WQL and RaaS Comparisons
- **Source ID**: `SRC-WD-059`
- **Official Document Title**: Reference: WQL and RaaS Comparisons
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-8f1d3acf-87ba-4de7-9dc5-84e3991be6a2-enHYPHENus.md
- **Product / Service Area**: WQL & RaaS Reporting
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Feature Support Summary, Use Cases
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Demonstrates why WQL works cleanly across tenants (dynamic queries without custom report migration) while RaaS requires per-tenant custom report migration. Key Topic Scope: Side-by-side WQL vs RaaS support (Global BOs, pagination 10k vs unlimited streaming, 1M row cap vs no instance limit, 30m vs 6h tenanted / 5m Gateway timeouts, tenant portability vs migration, auditability).

### SRC-WD-060 — Reference: WQL Result Limits
- **Source ID**: `SRC-WD-060`
- **Official Document Title**: Reference: WQL Result Limits
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-98ecf957-d369-4439-b541-ae8be7844401.md
- **Product / Service Area**: WQL Reporting
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: wql/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: WQL Result Limits
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms WQL query failure when >1M rows lack LIMIT clause and 10,000-row page window. Key Topic Scope: 1 million total row cap, LIMIT SQL clause vs limit query parameter, 30-min tenanted / 5-min Gateway timeout.

### SRC-WD-061 — Reference: WQL Aliases
- **Source ID**: `SRC-WD-061`
- **Official Document Title**: Reference: WQL Aliases
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/ktw1644956621314.md
- **Product / Service Area**: WQL Reporting
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: wql/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Retrieving Aliases by REST API Calls, Retrieving Aliases in Workday
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Shows how integrations programmatically inspect available WQL data sources in a given tenant. Key Topic Scope: Retrieving tenant WQL dataSource, field, calculated field, and filter aliases via GET /wql/v1/dataSources and Workday reports.

### SRC-WD-069 — Create an Outbound Integration with Orchestrate
- **Source ID**: `SRC-WD-069`
- **Official Document Title**: Create an Outbound Integration with Orchestrate
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-0c99dd81-6964-4adf-90d7-f27402c5fc9a.md
- **Product / Service Area**: Workday Orchestrate / Outbound Integrations
- **Relevant Research Category**: WQL, Reports-as-a-Service (RaaS) & Outbound Integrations
- **API or Documentation Version**: Orchestrate
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Before You Begin, Tasks #1-#7
- **Related Knowledge Base Document**: `kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Documents official Workday Integration System + Orchestrate template binding and launch parameters. Key Topic Scope: End-to-end Orchestrate Integration Template flow: Create Integration System, launch parameters, Workday API query, file upload to Integration Event.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-007` (OFFICIAL_PUBLIC_VERIFIED) — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007). URL: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json | Relevance here: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1.
- **`SRC-WD-017` (OFFICIAL_PUBLIC_VERIFIED) — Trigger an Orchestration from a Business Process**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-017). URL: https://developer.workday.com/doc/kcz1625656998198.md | Relevance here: Adding Orchestration Service step to delivered BPs, ISU vs initiating user credentials, passing Key/Value fields, optional BP blocking flag.
- **`SRC-WD-018` (OFFICIAL_PUBLIC_VERIFIED) — Launch Orchestrations on Business Process Status Changes**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-018). URL: https://developer.workday.com/doc/GUID-9b1d837c-fd73-4768-92d7-40b9ed06ac25.md | Relevance here: Launching orchestrations on BP Cancel, Rescind, Correct, Deny; ISU setup; Condition Rules; 15-minute typical scheduler launch delay.
- **`SRC-WD-033` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Integrations, EIB, and Web Service Limits (+ API Rate Limiting)**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-033). URL: https://developer.workday.com/doc/dan1370797408285.md | Relevance here: 429 REST/RaaS & 500 SOAP throttling, 2h/30m paged cache, ISU Pacific Time, Date YYYY-MM-DD strips TZ, SOAP DateTime returns Pacific Time, EIB/Message Queue limits.
- **`SRC-WD-038` (OFFICIAL_PUBLIC_VERIFIED) — Hire Employee (WWS Guide), Integration Events, Orchestrate & EIB**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-038). URL: https://developer.workday.com/doc/GUID-75714856-a4bb-48a2-bcde-31dc017d4197.md | Relevance here: Hire_Employee rehire rules, Create Workday Account Service vs Action step, Integration Event vs Integration Process Event, EIB security.
- **`SRC-WD-070` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workday Tenant Configuration Reports**: Hosted primarily in [09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-070). URL: https://developer.workday.com/doc/GUID-5c716e10-65b3-4f1e-9711-6812cc207d89-enHYPHENus.md | Relevance here: Tenant diagnostic reports: Domain Security Policies for Functional Areas, Signons and Attempted Signons, View Domain Security Policy, View Security for Securable Item, WQL and RaaS Usage Metrics, Integration Events.
