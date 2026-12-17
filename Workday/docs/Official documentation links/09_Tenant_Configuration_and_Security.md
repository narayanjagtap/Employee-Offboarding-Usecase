# 09 — Tenant-Specific Configuration, Security Groups & Diagnostic Reports

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Primary Sources in Category**: 2 | **Cross-Referenced Sources**: 19
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-032` | Primary | [Concept: Extend App Security & Orchestration Runtime Limits](#src-wd-032) | Accessible (HTTP 200 across primary + both companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-070` | Primary | [Reference: Workday Tenant Configuration Reports](#src-wd-070) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-005` | Cross-Ref | Termination and Business Process Templates ([see 02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-005)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-013` | Cross-Ref | Concept: Workday REST API Security ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-013)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-015` | Cross-Ref | Concept: Workday Query Language (WQL) ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-015)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-016` | Cross-Ref | Concept: Reports-as-a-Service (RaaS) ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-016)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-017` | Cross-Ref | Trigger an Orchestration from a Business Process ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-017)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-018` | Cross-Ref | Launch Orchestrations on Business Process Status Changes ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-018)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-027` | Cross-Ref | Concept: Integration System User (ISU) Authentication (+ Reference: ISU) ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-027)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-036` | Cross-Ref | Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies) ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-036)) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-040` | Cross-Ref | Setup Considerations: Business Processes ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-040)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-046` | Cross-Ref | Administrator Guide: Setup Considerations: Configurable Security ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-046)) | Login-required (HTTP 200 redirects to Resource Center SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-047` | Cross-Ref | Administrator Guide: Register API Client for Integrations ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-047)) | Login-required (redirects to signin.resourcecenter.workday.com SSO) | `OFFICIAL_GATED` |
| `SRC-WD-048` | Cross-Ref | Administrator Guide: Integration Security in Workday ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-048)) | Login-required (HTTP 200 SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-049` | Cross-Ref | Administrator Guide: Edit Business Process Security Policies ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-049)) | Login-required (HTTP 200 SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-050` | Cross-Ref | Community: API Authentication Methods ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-050)) | Login-required (HTTP 200 Resource Center SSO page) | `OFFICIAL_GATED` |
| `SRC-WD-051` | Cross-Ref | Community: Constrained Security Support by Selected Operations ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-051)) | Login-required (HTTP 200 SSO interstitial, 1,913 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-052` | Cross-Ref | Concept: Workday REST API Date, Time, and Time Zone Handling ([see 08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-052)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-058` | Cross-Ref | Reference: Design Considerations for Business Processes ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-058)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-066` | Cross-Ref | Create Your API Client ([see 05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-066)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-073` | Cross-Ref | Validations in Workday (HCM Core Supplemental for Administrators) ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-073)) | Accessible (HTTP 200; 61,887 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-032 — Concept: Extend App Security & Orchestration Runtime Limits
- **Source ID**: `SRC-WD-032`
- **Official Document Title**: Concept: Extend App Security & Orchestration Runtime Limits
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/vel1628698852360.md
- **Expanded Official Companion / Specification URLs**:
  - Reference: Orchestration Runtime Limits: https://developer.workday.com/doc/GUID-412c9e62-1ba2-4975-a36b-b794d2b559be.md
  - Allowed Security Group Types for Extend Apps: https://developer.workday.com/doc/nnr1674235989423.md
- **Product / Service Area**: Security Model / Orchestrate Runtime
- **Relevant Research Category**: Tenant-Specific Configuration, Security Groups & Diagnostic Reports
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + both companion URLs)**
- **Relevant Sections or Operations**: App Security + Runtime Limits + Allowed Security Groups
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes exact Orchestrate runtime ceilings and constrained vs unconstrained security group distinctions. Key Topic Scope: Domain vs Page security, constrained vs unconstrained security groups, orchestration timeouts (25s sync page, 5m sync, 48h async, 90d BP callback).

### SRC-WD-070 — Reference: Workday Tenant Configuration Reports
- **Source ID**: `SRC-WD-070`
- **Official Document Title**: Reference: Workday Tenant Configuration Reports
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-5c716e10-65b3-4f1e-9711-6812cc207d89-enHYPHENus.md
- **Product / Service Area**: Tenant Administration & Diagnostics
- **Relevant Research Category**: Tenant-Specific Configuration, Security Groups & Diagnostic Reports
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: App Configuration, Model Components, RaaS, Security, WQL, App Data Management
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Catalog of delivered tenant inspection reports needed to verify security policies and integration events in a real Workday tenant. Key Topic Scope: Tenant diagnostic reports: Domain Security Policies for Functional Areas, Signons and Attempted Signons, View Domain Security Policy, View Security for Securable Item, WQL and RaaS Usage Metrics, Integration Events.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-005` (OFFICIAL_PUBLIC_VERIFIED) — Termination and Business Process Templates**: Hosted primarily in [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-005). URL: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/termination-and-business-process-templates.html | Relevance here: Termination BP initiation, resignation, severance, reasons, notice periods, dates/timezones, Manage BP for Worker, Assign Roles, Disable Account (Terminate User Account), Job Overlap, Correct Termination, No Show, BP Templates.
- **`SRC-WD-013` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday REST API Security**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-013). URL: https://developer.workday.com/doc/dan1370797986071.md | Relevance here: Domain vs BP security policies, Report/Task Permissions (View/Modify) for REST even for ISUs vs Integration Permissions for SOAP, sub-resource parent permission requirement.
- **`SRC-WD-015` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday Query Language (WQL)**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-015). URL: https://developer.workday.com/doc/GUID-6546152a-bcf0-447d-8d64-230f9e2ac291-enHYPHENus.md | Relevance here: SQL-like queries, API client System scope registration, Workday Query Language domain security, Usage Metrics.
- **`SRC-WD-016` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Reports-as-a-Service (RaaS)**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-016). URL: https://developer.workday.com/doc/hto1529968349582.md | Relevance here: Custom report web service enablement, formats (CSV/GData/JSON/RSS/Simple XML/Workday XML), stable raas/{user}/{report_name} namespaces.
- **`SRC-WD-017` (OFFICIAL_PUBLIC_VERIFIED) — Trigger an Orchestration from a Business Process**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-017). URL: https://developer.workday.com/doc/kcz1625656998198.md | Relevance here: Adding Orchestration Service step to delivered BPs, ISU vs initiating user credentials, passing Key/Value fields, optional BP blocking flag.
- **`SRC-WD-018` (OFFICIAL_PUBLIC_VERIFIED) — Launch Orchestrations on Business Process Status Changes**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-018). URL: https://developer.workday.com/doc/GUID-9b1d837c-fd73-4768-92d7-40b9ed06ac25.md | Relevance here: Launching orchestrations on BP Cancel, Rescind, Correct, Deny; ISU setup; Condition Rules; 15-minute typical scheduler launch delay.
- **`SRC-WD-027` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Integration System User (ISU) Authentication (+ Reference: ISU)**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-027). URL: https://developer.workday.com/doc/GUID-cb3e0fcd-bb97-4005-8d10-3a02e88dab71-enHYPHENus.md | Relevance here: Simplified ISU vs legacy WCPISU, App Manager, tenant refresh behavior, Studio Client Credentials recommendation.
- **`SRC-WD-036` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies)**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-036). URL: https://developer.workday.com/doc/yms1650325033219.md | Relevance here: Set Up:, Self-Service:, Manage:, Audit:, Reports:, View: domain prefixes and domain policy configuration.
- **`SRC-WD-040` (OFFICIAL_PUBLIC_VERIFIED) — Setup Considerations: Business Processes**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-040). URL: https://doc.workday.com/admin-guide/en-us/manage-workday/business-processes/business-process-framework-concepts/khy1593557050505.html | Relevance here: 550+ delivered BPs, Supervisory Org inheritance, 72 consecutive non-manual step limit, BP Security Policy separation, Edit Tenant Setup tasks.
- **`SRC-WD-046` (OFFICIAL_GATED) — Administrator Guide: Setup Considerations: Configurable Security**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-046). URL: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/configurable-security-basics/hvd1584721688659.html | Relevance here: Configurable Security domain & group design considerations.
- **`SRC-WD-047` (OFFICIAL_GATED) — Administrator Guide: Register API Client for Integrations**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-047). URL: https://doc.workday.com/admin-guide/en-us/authentication-and-security/authentication/oauth/dan1370797831458.html | Relevance here: Workday UI task Register API Client for Integrations and Non-Expiring Refresh Tokens.
- **`SRC-WD-048` (OFFICIAL_GATED) — Administrator Guide: Integration Security in Workday**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-048). URL: https://doc.workday.com/admin-guide/en-us/authentication-and-security/security-for-integrations/dan1370797415412.html | Relevance here: ISSG configuration, ISU permissions, and integration security administration.
- **`SRC-WD-049` (OFFICIAL_GATED) — Administrator Guide: Edit Business Process Security Policies**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-049). URL: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/security-policies/dan1370796362110.html | Relevance here: BP Security Policy initiating actions, approve/cancel/rescind/view-all policy tables.
- **`SRC-WD-050` (OFFICIAL_GATED) — Community: API Authentication Methods**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-050). URL: https://community-content.workday.com/content/workday-community/en-us/kits-and-tools/products/platform-and-product-extensions/integrations/api-authentication-methods.html | Relevance here: Supported authentication mechanisms matrix across Workday REST, SOAP, and RaaS.
- **`SRC-WD-051` (OFFICIAL_GATED) — Community: Constrained Security Support by Selected Operations**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-051). URL: https://community-content.workday.com/en-us/reference/products/platform-and-product-extensions/integrations/constrained-security-support-by-selected-operations.html | Relevance here: Exact list of WWS SOAP operations supporting Constrained ISSG vs Unconstrained ISSG.
- **`SRC-WD-052` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday REST API Date, Time, and Time Zone Handling**: Hosted primarily in [08_API_Versioning_Errors_and_Bulk.md](./08_API_Versioning_Errors_and_Bulk.md#src-wd-052). URL: https://developer.workday.com/doc/jas1392746623599.md | Relevance here: REST date (yyyy-mm-dd), request dateTime (ISO 8601 + offset, 24:00 invalid), response dateTime (UTC Z), and dateTimeZone (IANA timeZone + Workday 32 opt-in rule).
- **`SRC-WD-058` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Design Considerations for Business Processes**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-058). URL: https://developer.workday.com/doc/tms1613766987100.md | Relevance here: Workday does NOT lock business object data while BP is in progress or after approval; post-approval mutation options (Action step, Async Orchestration, scheduled integration).
- **`SRC-WD-066` (OFFICIAL_PUBLIC_VERIFIED) — Create Your API Client**: Hosted primarily in [05_Authentication_and_Security.md](./05_Authentication_and_Security.md#src-wd-066). URL: https://developer.workday.com/doc/zwx1518028675482.md | Relevance here: Developer Console API Client creation, Functional Area scopes, Redirect URI, CORS domains, and Company Administrator Modify Authorized Tenants allowlist.
- **`SRC-WD-073` (OFFICIAL_PUBLIC_VERIFIED) — Validations in Workday (HCM Core Supplemental for Administrators)**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-073). URL: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/validations-in-workday.html | Relevance here: Custom BP initiation validation condition rules: Warning (bypassable) vs Critical (blocks task submission).
