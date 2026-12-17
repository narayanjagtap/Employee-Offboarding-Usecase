# Official Workday Documentation Reference Library

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Lifecycle Status**: Phase 0 Complete | Phase 1 Complete *(subject to `OFFICIAL_GATED` Resource Center docs `SRC-WD-046`–`051` and tenant-specific configuration limitations)* | Official Reference Library Organized | Phase 2 Pending *(AutomationEdge)* | Simulator Implementation Not Started
- **Purpose**: Permanent, categorized, evidence-verified reference collection of official Workday documentation, OpenAPI specifications, and SOAP `v47.1` WSDL/XSD schemas.
- **Last Audited & Verified**: 2026-12-14
- **Total Official Sources**: **74** Source IDs (`SRC-WD-001`–`SRC-WD-074`) + **58** explicit companion documentation/spec/WSDL URLs
- **Verification Breakdown**: `66` `OFFICIAL_PUBLIC_VERIFIED`, `2` `OFFICIAL_REFERENCE_ONLY`, `6` `OFFICIAL_GATED`
- **Local Machine-Readable Specifications Archive**: 19 files in [`specifications/`](./specifications/MANIFEST.md) (SHA-256 verified)

---

## 1. Categorized Documentation Indexes

| Category File | Scope | Primary Sources | Cross-Refs | Related KB Files |
|---|---|---:|---:|---|
| [01_Workday_Platform_and_HCM.md](./01_Workday_Platform_and_HCM.md) | Workday Platform Fundamentals & HCM Data Model | 7 | 3 | `kb/01_platform_and_hcm_architecture.md, kb/02_worker_lifecycle_and_data_model.md` |
| [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md) | Worker Lifecycle, Change Job & Termination | 4 | 8 | `kb/02_worker_lifecycle_and_data_model.md, kb/03_hire_change_termination_rescind.md` |
| [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md) | Workday REST APIs & OpenAPI Specifications | 5 | 19 | `kb/04_workday_rest_apis.md` |
| [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md) | Workday SOAP Web Services (WWS) & v47.1 WSDLs | 12 | 5 | `kb/05_workday_soap_web_services.md` |
| [05_Authentication_and_Security.md](./05_Authentication_and_Security.md) | Authentication, OAuth 2.0, ISUs & Security Domains | 15 | 6 | `kb/06_auth_security_domains_and_bp.md` |
| [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md) | Business Process Framework, Approvals & Orchestrate Triggers | 12 | 7 | `kb/03_hire_change_termination_rescind.md, kb/06_auth_security_domains_and_bp.md, kb/07_integrations_raas_and_wql.md` |
| [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md) | WQL, Reports-as-a-Service (RaaS) & Outbound Integrations | 8 | 6 | `kb/07_integrations_raas_and_wql.md` |
| [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md) | API Versioning, Headers, Pagination, Errors, Timezones & Bulk/Batch | 9 | 9 | `kb/04_workday_rest_apis.md, kb/05_workday_soap_web_services.md, kb/08_versioning_errors_and_validation.md` |
| [09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md) | Tenant-Specific Configuration, Security Groups & Diagnostic Reports | 2 | 19 | `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md` |

### Additional Library & Governance Files

| File | Purpose |
|---|---|
| [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json) | Machine-readable JSON inventory of all 74 official sources, 58 companion URLs, and 19 archived specs |
| [specifications/MANIFEST.md](./specifications/MANIFEST.md) | SHA-256 checksums, retrieval timestamps, versions, and purposes for all archived REST OAS3 JSON & SOAP `v47.1` WSDL files |
| [../WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md) | Canonical source verification register (synchronized with this library) |
| [../WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md](../WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md) | Feature-to-source-to-simulator traceability matrix covering SupportFlo offboarding requirements |
| [../WORKDAY_OPEN_QUESTIONS.md](../WORKDAY_OPEN_QUESTIONS.md) | Unresolved tenant-dependent, AutomationEdge, and product decisions (`WD-OQ-001`–`WD-OQ-017`) |
| [../kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md](../kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md) | REST vs SOAP vs WQL/RaaS/Orchestrate offboarding capability matrix |

---

## 2. Mandatory Future Verification Policy

Every simulator feature implemented or tested in subsequent stages **must** be explicitly traceable to one of the following three classifications:

1. **Verified Official Workday Behavior** — Platform-wide behavior documented and verified in public official Workday specifications (`OFFICIAL_PUBLIC_VERIFIED`, e.g., SOAP `Terminate_Employee`, REST `businessProcess/v1`, WQL `POST /data`).
2. **Official Tenant-Dependent Behavior with an Explicitly Documented Simulation Profile** — Workday behavior that varies by tenant configuration, Business Process definition, security policy, or custom report (`OFFICIAL_TENANT_SPECIFIC` / `OFFICIAL_GATED`, e.g., whether `Terminate User Account` step runs inside Termination BP, approval routing, custom RaaS reports), where the simulator explicitly documents the tenant profile it emulates.
3. **Intentional SupportFlo Prototype Requirement (Non-Native Workday Parity Explicitly Marked)** — SupportFlo use-case conveniences that have no single native one-to-one Workday endpoint (e.g., canonical REST wrapper endpoints like `/v1/workday/exits/{exit_id}`, synthetic bulk 500-exit seeding, immediate test-harness state transitions), which must never claim native Workday API parity.

### Development & Testing Verification Rules

- **Development Gate**: Before coding any Workday endpoint, payload field, status code, or BP transition, verify it against the relevant `SRC-WD-XXX` entries and archived OAS3/WSDL schemas in `specifications/`.
- **E2E Verification Gate**: During implementation and end-to-end testing, compare actual simulator behavior against the applicable `SRC-WD-XXX` source IDs and record any deliberate differences in [`WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md`](../WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md).
- **Release Currency Check**: Recheck version-sensitive official sources (`services_oas3.json`, `soap_versions.json`, Community `productionapi/index.html`, and gated Resource Center clarifications if tenant access becomes available) before final release.
- **Source Integrity**: Never copy copyrighted Workday Education manuals or HTML pages into this repository; retain links and verified summaries only. Keep third-party secondary context strictly separated from official Workday sources.

---

## 3. URL Validation & Evidence Status Summary (Audited 2026-12-14)

| Check Category | Result | Notes |
|---|---|---|
| Public Official URLs (`SRC-WD-001`–`045`, `052`–`074`) + Companion URLs | **HTTP 200 Accessible** | `SRC-WD-002` redirects `https://developer.workday.com/` → `/about` (HTTP 200); all Developer Markdown docs use `/doc/{docId}.md` cleanly. |
| Login-Gated Official URLs (`SRC-WD-046`–`051`) | **`OFFICIAL_GATED`** | Verified live as HTTP 200/302 redirecting to Workday Resource Center SSO (`signin.resourcecenter.workday.com`); original URLs preserved verbatim. |
| Technical Specifications (`specifications/`) | **19 Files Archived** | 1 REST catalog + 10 OpenAPI 3 / Swagger JSONs + 2 SOAP Explorer JSONs + 6 Production `v47.1` WSDLs with embedded XSDs; all SHA-256 verified against live HTTP 200 fetches. |
