# 05 — Authentication, OAuth 2.0, ISUs & Security Domains

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/06_auth_security_domains_and_bp.md`
- **Primary Sources in Category**: 15 | **Cross-Referenced Sources**: 6
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-012` | Primary | [REST API Authentication](#src-wd-012) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-013` | Primary | [Concept: Workday REST API Security](#src-wd-013) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-019` | Primary | [Steps: Set Up Integration System User Authentication for Apps](#src-wd-019) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-026` | Primary | [Authorization Flows + Auth Code / Client Credentials / Refresh Token Guides](#src-wd-026) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-027` | Primary | [Concept: Integration System User (ISU) Authentication (+ Reference: ISU)](#src-wd-027) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-029` | Primary | [Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway)](#src-wd-029) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-036` | Primary | [Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies)](#src-wd-036) | Accessible (HTTP 200 across primary + companion URL) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-046` | Primary | [Administrator Guide: Setup Considerations: Configurable Security](#src-wd-046) | Login-required (HTTP 200 redirects to Resource Center SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-047` | Primary | [Administrator Guide: Register API Client for Integrations](#src-wd-047) | Login-required (redirects to signin.resourcecenter.workday.com SSO) | `OFFICIAL_GATED` |
| `SRC-WD-048` | Primary | [Administrator Guide: Integration Security in Workday](#src-wd-048) | Login-required (HTTP 200 SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-050` | Primary | [Community: API Authentication Methods](#src-wd-050) | Login-required (HTTP 200 Resource Center SSO page) | `OFFICIAL_GATED` |
| `SRC-WD-051` | Primary | [Community: Constrained Security Support by Selected Operations](#src-wd-051) | Login-required (HTTP 200 SSO interstitial, 1,913 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-066` | Primary | [Create Your API Client](#src-wd-066) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-067` | Primary | [Reference: OAuth2 Authorization Code (Extend Presentation Components Outbound)](#src-wd-067) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-068` | Primary | [Reference: OAuth2 Client Credentials (Extend Presentation Components Outbound)](#src-wd-068) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-007` | Cross-Ref | Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007)) | Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-015` | Cross-Ref | Concept: Workday Query Language (WQL) ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-015)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-032` | Cross-Ref | Concept: Extend App Security & Orchestration Runtime Limits ([see 09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-032)) | Accessible (HTTP 200 across primary + both companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-044` | Cross-Ref | Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification) ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-044)) | Accessible (HTTP 200 across index, all 5 WSDLs, and all 10 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-049` | Cross-Ref | Administrator Guide: Edit Business Process Security Policies ([see 06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-049)) | Login-required (HTTP 200 SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-070` | Cross-Ref | Reference: Workday Tenant Configuration Reports ([see 09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-070)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-012 — REST API Authentication
- **Source ID**: `SRC-WD-012`
- **Official Document Title**: REST API Authentication
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-6c598444-ce67-40d5-bd95-267ecfe439b8-enHYPHENus.md
- **Product / Service Area**: Workday REST APIs / Security
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: REST API Authentication in Extend / Integration Apps / Integrations
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms OAuth 2.0 Bearer authentication requirement across all Workday REST surfaces. Key Topic Scope: OAuth 2.0 requirement across Extend, Integration Apps, Orchestrate & traditional REST Integrations, plus API Gateway routing.

### SRC-WD-013 — Concept: Workday REST API Security
- **Source ID**: `SRC-WD-013`
- **Official Document Title**: Concept: Workday REST API Security
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797986071.md
- **Product / Service Area**: Workday REST APIs / Configurable Security
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Security Policies
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes critical RBAC asymmetry: REST requires Report/Task Permissions (View/Modify) even for ISSGs, whereas SOAP uses Integration Permissions (Get/Put). Key Topic Scope: Domain vs BP security policies, Report/Task Permissions (View/Modify) for REST even for ISUs vs Integration Permissions for SOAP, sub-resource parent permission requirement.

### SRC-WD-019 — Steps: Set Up Integration System User Authentication for Apps
- **Source ID**: `SRC-WD-019`
- **Official Document Title**: Steps: Set Up Integration System User Authentication for Apps
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-df4dc996-523f-46af-a98c-ec8380550a3f.md
- **Product / Service Area**: Authentication / Extend & Integration Apps
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full document (31 lines)
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Pairs with SRC-WD-027 for simplified ISU app credential setup. Key Topic Scope: Assigning ISU in App Manager and creating API client/credentials.

### SRC-WD-026 — Authorization Flows + Auth Code / Client Credentials / Refresh Token Guides
- **Source ID**: `SRC-WD-026`
- **Official Document Title**: Authorization Flows + Auth Code / Client Credentials / Refresh Token Guides
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/axg1518029552225.md
- **Expanded Official Companion / Specification URLs**:
  - Authenticate Using the Authorization Code Grant Type: https://developer.workday.com/doc/yai1528997518068.md
  - Authenticate Using the Client Credentials Grant Type: https://developer.workday.com/doc/vle1524593542839.md
  - Request a New Access Token with a Refresh Token: https://developer.workday.com/doc/cqa1553122177664.md
- **Product / Service Area**: Authentication / OAuth 2.0
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: OAuth 2.0
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + all 3 companion URLs)**
- **Relevant Sections or Operations**: Authorization Flows overview + all 3 grant-type guides
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes 60-minute access token TTL, refresh token revocation when Workday account is disabled, and client_credentials server-to-server flow. Key Topic Scope: OAuth 2.0 flows (client_credentials, authorization_code, refresh_token, PKCE), Authorization: ID <base64>, 60-minute access token expiry, refresh token invalidation when user disabled.

### SRC-WD-027 — Concept: Integration System User (ISU) Authentication (+ Reference: ISU)
- **Source ID**: `SRC-WD-027`
- **Official Document Title**: Concept: Integration System User (ISU) Authentication (+ Reference: ISU)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-cb3e0fcd-bb97-4005-8d10-3a02e88dab71-enHYPHENus.md
- **Expanded Official Companion / Specification URLs**:
  - Reference: Integration System User (ISU): https://developer.workday.com/doc/GUID-daf749bf-796c-4087-b7f0-60d00f02c3c9-enHYPHENus.md
- **Product / Service Area**: Authentication / Integration System Users
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: Concept + Reference documents
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Clarifies ISU authentication for APIs and Studio integrations. Key Topic Scope: Simplified ISU vs legacy WCPISU, App Manager, tenant refresh behavior, Studio Client Credentials recommendation.

### SRC-WD-029 — Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway)
- **Source ID**: `SRC-WD-029`
- **Official Document Title**: Reference: Workday Extend API Gateways and Authorization Base URLs (+ WCP API Gateway)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dlh1653340161856.md
- **Expanded Official Companion / Specification URLs**:
  - Concept: Workday Cloud Platform API Gateway: https://developer.workday.com/doc/GUID-6141e955-7cfe-4bee-b736-73a108d19d9f-enHYPHENus.md
- **Product / Service Area**: API Gateways & Routing
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: Gateway Base URLs, Auth Base URLs, Timeout limits
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Distinguishes regional WCP API Gateway URLs from tenanted REST URLs (/api/{service}/{version}/{tenant}). Key Topic Scope: Regional Gateway & Auth URLs (US/EU/SG/UK/ODP), 5-min sync API client timeout (3-min Graph).

### SRC-WD-036 — Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies)
- **Source ID**: `SRC-WD-036`
- **Official Document Title**: Reference: Security Domain Naming Conventions (+ Configure Domain Security Policies)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/yms1650325033219.md
- **Expanded Official Companion / Specification URLs**:
  - Configure Domain Security Policies: https://developer.workday.com/doc/obj1536188707340.md
- **Product / Service Area**: Security Domains & Policies
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + companion URL)**
- **Relevant Sections or Operations**: Naming Conventions + Domain Security Policy configuration
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Explains exact semantic meaning of Workday security domain name prefixes. Key Topic Scope: Set Up:, Self-Service:, Manage:, Audit:, Reports:, View: domain prefixes and domain policy configuration.

### SRC-WD-046 — Administrator Guide: Setup Considerations: Configurable Security
- **Source ID**: `SRC-WD-046`
- **Official Document Title**: Administrator Guide: Setup Considerations: Configurable Security
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/configurable-security-basics/hvd1584721688659.html
- **Product / Service Area**: Security Administration (Gated)
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Administrator Guide (gated)
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Login-Required (Workday Resource Center SSO) — **Login-required (HTTP 200 redirects to Resource Center SSO interstitial, 1,866 bytes)**
- **Relevant Sections or Operations**: Referenced by SRC-WD-013; full body inaccessible without Workday customer/partner login
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_GATED`
- **Notes & Implementation Relevance**: Requires authenticated Workday Resource Center access to verify internal Configurable Security rules. Key Topic Scope: Configurable Security domain & group design considerations.

### SRC-WD-047 — Administrator Guide: Register API Client for Integrations
- **Source ID**: `SRC-WD-047`
- **Official Document Title**: Administrator Guide: Register API Client for Integrations
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/authentication/oauth/dan1370797831458.html
- **Product / Service Area**: Authentication / OAuth Administration (Gated)
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Administrator Guide (gated)
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Login-Required (Workday Resource Center SSO) — **Login-required (redirects to signin.resourcecenter.workday.com SSO)**
- **Relevant Sections or Operations**: Referenced by SRC-WD-015 & SOAP API Auth docs; body gated
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_GATED`
- **Notes & Implementation Relevance**: Inaccessible without Workday login; exact tenant UI checkboxes for Register API Client for Integrations require customer/partner portal or sandbox verification. Key Topic Scope: Workday UI task Register API Client for Integrations and Non-Expiring Refresh Tokens.

### SRC-WD-048 — Administrator Guide: Integration Security in Workday
- **Source ID**: `SRC-WD-048`
- **Official Document Title**: Administrator Guide: Integration Security in Workday
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/security-for-integrations/dan1370797415412.html
- **Product / Service Area**: Integration Security Administration (Gated)
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Administrator Guide (gated)
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Login-Required (Workday Resource Center SSO) — **Login-required (HTTP 200 SSO interstitial, 1,866 bytes)**
- **Relevant Sections or Operations**: Referenced by SOAP API Auth docs; body gated
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_GATED`
- **Notes & Implementation Relevance**: Gated Admin Guide topic; ISSG general concepts corroborated publicly via SRC-WD-013, SRC-WD-027, SRC-WD-032. Key Topic Scope: ISSG configuration, ISU permissions, and integration security administration.

### SRC-WD-050 — Community: API Authentication Methods
- **Source ID**: `SRC-WD-050`
- **Official Document Title**: Community: API Authentication Methods
- **Official Publisher**: Workday, Inc. (Workday Community)
- **Exact Original URL**: https://community-content.workday.com/content/workday-community/en-us/kits-and-tools/products/platform-and-product-extensions/integrations/api-authentication-methods.html
- **Product / Service Area**: Integration Authentication Matrix (Gated)
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Community Content (gated)
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Login-Required (Workday Resource Center SSO) — **Login-required (HTTP 200 Resource Center SSO page)**
- **Relevant Sections or Operations**: Referenced by SOAP API Auth docs; body gated
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_GATED`
- **Notes & Implementation Relevance**: Requires Workday Community credentials to verify full comparison matrix (e.g., X.509 / SAML / OAuth across WWS vs RaaS). Key Topic Scope: Supported authentication mechanisms matrix across Workday REST, SOAP, and RaaS.

### SRC-WD-051 — Community: Constrained Security Support by Selected Operations
- **Source ID**: `SRC-WD-051`
- **Official Document Title**: Community: Constrained Security Support by Selected Operations
- **Official Publisher**: Workday, Inc. (Workday Community)
- **Exact Original URL**: https://community-content.workday.com/en-us/reference/products/platform-and-product-extensions/integrations/constrained-security-support-by-selected-operations.html
- **Product / Service Area**: WWS Constrained Security Matrix (Gated)
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Community Reference (gated)
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Login-Required (Workday Resource Center SSO) — **Login-required (HTTP 200 SSO interstitial, 1,913 bytes)**
- **Relevant Sections or Operations**: Referenced by SRC-WD-030 & SOAP Auth docs; body gated
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_GATED`
- **Notes & Implementation Relevance**: Requires Community login to verify exact constrained-security support table per WWS operation. Key Topic Scope: Exact list of WWS SOAP operations supporting Constrained ISSG vs Unconstrained ISSG.

### SRC-WD-066 — Create Your API Client
- **Source ID**: `SRC-WD-066`
- **Official Document Title**: Create Your API Client
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/zwx1518028675482.md
- **Product / Service Area**: Authentication / API Clients
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: OAuth 2.0
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Context, Steps, Next Steps
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Establishes tenant allowlist governance by Company Administrators when promoting API clients beyond dev tenants. Key Topic Scope: Developer Console API Client creation, Functional Area scopes, Redirect URI, CORS domains, and Company Administrator Modify Authorized Tenants allowlist.

### SRC-WD-067 — Reference: OAuth2 Authorization Code (Extend Presentation Components Outbound)
- **Source ID**: `SRC-WD-067`
- **Official Document Title**: Reference: OAuth2 Authorization Code (Extend Presentation Components Outbound)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/jzx1537909761291.md
- **Product / Service Area**: Workday Extend / Outbound Endpoint Authentication
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Workday Extend
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: SMD authType Attributes, Example
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Applies to Workday Extend Presentation Components outbound calls via CredStore; do not confuse with inbound Workday API OAuth (SRC-WD-026). Key Topic Scope: Extend SMD OAUTH2 scheme using Workday CredStore for Extend apps calling third-party APIs (outbound, distinct from inbound Workday REST OAuth).

### SRC-WD-068 — Reference: OAuth2 Client Credentials (Extend Presentation Components Outbound)
- **Source ID**: `SRC-WD-068`
- **Official Document Title**: Reference: OAuth2 Client Credentials (Extend Presentation Components Outbound)
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/axp1537909839739.md
- **Product / Service Area**: Workday Extend / Outbound Endpoint Authentication
- **Relevant Research Category**: Authentication, OAuth 2.0, ISUs & Security Domains
- **API or Documentation Version**: Workday Extend
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: SMD authType Attributes, Example
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Applies to Workday Extend outbound endpoint auth via CredStore; clarifies outbound vs inbound OAuth flows. Key Topic Scope: Extend SMD OAUTH_CLIENT_CREDENTIAL scheme using CredStore (STANDARD_POST or BASIC_AUTH) for Extend apps calling third-party REST APIs.

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-007` (OFFICIAL_PUBLIC_VERIFIED) — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007). URL: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json | Relevance here: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1.
- **`SRC-WD-015` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Workday Query Language (WQL)**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-015). URL: https://developer.workday.com/doc/GUID-6546152a-bcf0-447d-8d64-230f9e2ac291-enHYPHENus.md | Relevance here: SQL-like queries, API client System scope registration, Workday Query Language domain security, Usage Metrics.
- **`SRC-WD-032` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Extend App Security & Orchestration Runtime Limits**: Hosted primarily in [09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-032). URL: https://developer.workday.com/doc/vel1628698852360.md | Relevance here: Domain vs Page security, constrained vs unconstrained security groups, orchestration timeouts (25s sync page, 5m sync, 48h async, 90d BP callback).
- **`SRC-WD-044` (OFFICIAL_PUBLIC_VERIFIED) — Workday Production WWS v47.1 WSDLs & Docs (Staffing, Human_Resources, Identity_Management, External_Integrations, Notification)**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-044). URL: https://community.workday.com/sites/default/files/file-hosting/productionapi/index.html | Relevance here: Full v47.1 XSD schemas & docs for Terminate_Employee, Import_Terminate_Employee, End_Contingent_Worker_Contract, Hire_Employee, Change_Job, Add_Additional_Job, End_Additional_Job, Switch_Primary_Job, Assign_Roles, Get_Workers, Get_Former_Workers (non-Workday historical hires only), Update_Workday_Account.
- **`SRC-WD-049` (OFFICIAL_GATED) — Administrator Guide: Edit Business Process Security Policies**: Hosted primarily in [06_Business_Process_and_Orchestrate.md](./06_Business_Process_and_Orchestrate.md#src-wd-049). URL: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/security-policies/dan1370796362110.html | Relevance here: BP Security Policy initiating actions, approve/cancel/rescind/view-all policy tables.
- **`SRC-WD-070` (OFFICIAL_PUBLIC_VERIFIED) — Reference: Workday Tenant Configuration Reports**: Hosted primarily in [09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-070). URL: https://developer.workday.com/doc/GUID-5c716e10-65b3-4f1e-9711-6812cc207d89-enHYPHENus.md | Relevance here: Tenant diagnostic reports: Domain Security Policies for Functional Areas, Signons and Attempted Signons, View Domain Security Policy, View Security for Securable Item, WQL and RaaS Usage Metrics, Integration Events.
