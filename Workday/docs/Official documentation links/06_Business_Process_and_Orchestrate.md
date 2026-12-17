# 06 — Business Process Framework, Approvals & Orchestrate Triggers

- **Parent Library**: [Official Documentation Links README](./README.md)
- **Canonical Register**: [WORKDAY_RESEARCH_REGISTER.md](../WORKDAY_RESEARCH_REGISTER.md)
- **Machine-Readable Catalog**: [WORKDAY_OFFICIAL_SOURCE_CATALOG.json](./WORKDAY_OFFICIAL_SOURCE_CATALOG.json)
- **Related Knowledge Base Files**: `kb/03_hire_change_termination_rescind.md, kb/06_auth_security_domains_and_bp.md, kb/07_integrations_raas_and_wql.md`
- **Primary Sources in Category**: 12 | **Cross-Referenced Sources**: 7
- **Last Verified**: 2026-12-14

---

## 1. Quick Navigation Table

| Source ID | Role | Title | Access & URL Validation | Verification Status |
|---|---|---|---|---|
| `SRC-WD-017` | Primary | [Trigger an Orchestration from a Business Process](#src-wd-017) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-018` | Primary | [Launch Orchestrations on Business Process Status Changes](#src-wd-018) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-022` | Primary | [Reference: Trigger Business Process](#src-wd-022) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-040` | Primary | [Setup Considerations: Business Processes](#src-wd-040) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-042` | Primary | [Reference: Workers/Inbox Tasks](#src-wd-042) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-043` | Primary | [Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events](#src-wd-043) | Accessible (HTTP 200 across primary + all 3 companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-049` | Primary | [Administrator Guide: Edit Business Process Security Policies](#src-wd-049) | Login-required (HTTP 200 SSO interstitial, 1,866 bytes) | `OFFICIAL_GATED` |
| `SRC-WD-055` | Primary | [Business Process REST APIs](#src-wd-055) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-056` | Primary | [Reference: Step Type Reference IDs](#src-wd-056) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-057` | Primary | [Reference: Workday-Delivered vs. Workday Extend Business Processes](#src-wd-057) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-058` | Primary | [Reference: Design Considerations for Business Processes](#src-wd-058) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-073` | Primary | [Validations in Workday (HCM Core Supplemental for Administrators)](#src-wd-073) | Accessible (HTTP 200; 61,887 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-005` | Cross-Ref | Termination and Business Process Templates ([see 02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-005)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-007` | Cross-Ref | Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications ([see 03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007)) | Accessible (HTTP 200; catalog + all 10 OpenAPI JSONs verified and SHA-256 archived) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-032` | Cross-Ref | Concept: Extend App Security & Orchestration Runtime Limits ([see 09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-032)) | Accessible (HTTP 200 across primary + both companion URLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-045` | Cross-Ref | Workday Production WWS v47.1 Integrations WSDL & Operation Docs ([see 04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-045)) | Accessible (HTTP 200 across WSDL + service HTML + all 4 operation HTMLs) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-054` | Cross-Ref | Change Jobs REST APIs ([see 02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-054)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-069` | Cross-Ref | Create an Outbound Integration with Orchestrate ([see 07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-069)) | Accessible (HTTP 200) | `OFFICIAL_PUBLIC_VERIFIED` |
| `SRC-WD-074` | Cross-Ref | Change Job Configurations (HCM Core Supplemental for Administrators) ([see 02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-074)) | Accessible (HTTP 200; 80,958 bytes HTML) | `OFFICIAL_PUBLIC_VERIFIED` |

---

## 2. Detailed Primary Source Records

### SRC-WD-017 — Trigger an Orchestration from a Business Process
- **Source ID**: `SRC-WD-017`
- **Official Document Title**: Trigger an Orchestration from a Business Process
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/kcz1625656998198.md
- **Product / Service Area**: Workday Orchestrate / Business Processes
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Prerequisites, Context, Steps 1-9
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms native Workday push integration from Terminate BP requires Orchestration Service step on BP definition (not an automatic generic webhook). Key Topic Scope: Adding Orchestration Service step to delivered BPs, ISU vs initiating user credentials, passing Key/Value fields, optional BP blocking flag.

### SRC-WD-018 — Launch Orchestrations on Business Process Status Changes
- **Source ID**: `SRC-WD-018`
- **Official Document Title**: Launch Orchestrations on Business Process Status Changes
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-9b1d837c-fd73-4768-92d7-40b9ed06ac25.md
- **Product / Service Area**: Workday Orchestrate / Business Processes
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Context, Steps 1-16
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Explains asynchronous Cancel/Rescind/Correct/Deny status-change event detection (typically ~15-minute scheduler interval), motivating mandatory T0 revalidation. Key Topic Scope: Launching orchestrations on BP Cancel, Rescind, Correct, Deny; ISU setup; Condition Rules; 15-minute typical scheduler launch delay.

### SRC-WD-022 — Reference: Trigger Business Process
- **Source ID**: `SRC-WD-022`
- **Official Document Title**: Reference: Trigger Business Process
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-96e4826e-90f9-4c30-ab91-921f3272780a.md
- **Product / Service Area**: Orchestrate / Custom Business Processes
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full document (37 lines)
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/07_integrations_raas_and_wql.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms Orchestrate Trigger Business Process step applies to Extend/custom BPs with a 90-day callback window. Key Topic Scope: Initiating custom BP (ABP Name, Target ID) from orchestration; 90-day completion window.

### SRC-WD-040 — Setup Considerations: Business Processes
- **Source ID**: `SRC-WD-040`
- **Official Document Title**: Setup Considerations: Business Processes
- **Official Publisher**: Workday, Inc. (Workday Administrator Guide)
- **Exact Original URL**: https://doc.workday.com/admin-guide/en-us/manage-workday/business-processes/business-process-framework-concepts/khy1593557050505.html
- **Product / Service Area**: Business Process Framework
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Administrator Guide (Updated 2026-11-13)
- **Publication / Update Date**: 2026-11-13
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Setup Considerations: Business Processes
- **Related Knowledge Base Document**: `kb/01_platform_and_hcm_architecture.md, kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Explains org-level vs default BP inheritance, step limits, and tenant-level Edit Tenant Setup overrides. Key Topic Scope: 550+ delivered BPs, Supervisory Org inheritance, 72 consecutive non-manual step limit, BP Security Policy separation, Edit Tenant Setup tasks.

### SRC-WD-042 — Reference: Workers/Inbox Tasks
- **Source ID**: `SRC-WD-042`
- **Official Document Title**: Reference: Workers/Inbox Tasks
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/dan1370797988600.md
- **Product / Service Area**: Common REST API (Inbox Tasks)
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: common/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full reference doc
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: CRITICAL finding: an ISU calling GET /workers/{workerId}/inboxTasks cannot read another manager's pending approvals; use businessProcess/v1 GET /events / GET /eventSteps instead. Key Topic Scope: Confirms GET /workers/{id}/inboxTasks returns tasks for current authenticated user only (cannot read another worker's inbox).

### SRC-WD-043 — Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events
- **Source ID**: `SRC-WD-043`
- **Official Document Title**: Events REST APIs, Event Steps REST APIs, Manage BP Events & Custom BP Events
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-0df5cd55-e578-43d3-b58f-ae98825d1df0-enHYPHENus.md
- **Expanded Official Companion / Specification URLs**:
  - Event Steps REST APIs: https://developer.workday.com/doc/GUID-94cb4185-fabd-4dd5-b391-6aefe9672e32-enHYPHENus.md
  - Manage Business Process Events: https://developer.workday.com/doc/mme1550783814394.md
  - Create and Launch Custom Business Process Events: https://developer.workday.com/doc/lbz1518468274973.md
- **Product / Service Area**: Business Process REST API (businessProcess/v1)
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: businessProcess/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200 across primary + all 3 companion URLs)**
- **Relevant Sections or Operations**: Events REST APIs + Event Steps REST APIs + Manage BP Events + Custom BP Events
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms REST cancel, rescind, and step reassignment capabilities on already-initiated BP events. Key Topic Scope: businessProcess/v1 /events, /cancel, /rescind, /eventSteps, /reassign, /approve, /deny, /sendBack; no bulk support.

### SRC-WD-049 — Administrator Guide: Edit Business Process Security Policies
- **Source ID**: `SRC-WD-049`
- **Official Document Title**: Administrator Guide: Edit Business Process Security Policies
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://doc.workday.com/admin-guide/en-us/authentication-and-security/configurable-security/security-policies/dan1370796362110.html
- **Product / Service Area**: Business Process Security Administration (Gated)
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Administrator Guide (gated)
- **Publication / Update Date**: Unknown (gated)
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Login-Required (Workday Resource Center SSO) — **Login-required (HTTP 200 SSO interstitial, 1,866 bytes)**
- **Relevant Sections or Operations**: Referenced by SRC-WD-043; body gated
- **Related Knowledge Base Document**: `kb/06_auth_security_domains_and_bp.md, kb/10_tenant_dependencies_and_parity.md`
- **Evidence Verification Status**: `OFFICIAL_GATED`
- **Notes & Implementation Relevance**: Exact per-BP policy group assignments vary by tenant and full admin instructions require customer login. Key Topic Scope: BP Security Policy initiating actions, approve/cancel/rescind/view-all policy tables.

### SRC-WD-055 — Business Process REST APIs
- **Source ID**: `SRC-WD-055`
- **Official Document Title**: Business Process REST APIs
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-e31b535f-7722-4f61-9795-a27ef9d78a86-enHYPHENus.md
- **Product / Service Area**: Business Process REST API (businessProcess/v1)
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: businessProcess/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Overview, Events, Event Steps, Business Process Types, Tutorials
- **Related Knowledge Base Document**: `kb/04_workday_rest_apis.md, kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Confirms how Business Process REST APIs inspect and act on delivered BPs initiated via UI or SOAP/REST. Key Topic Scope: Architecture linking BP Types, Definitions, Policies, Events & Event Steps for Workday-delivered vs Extend BPs.

### SRC-WD-056 — Reference: Step Type Reference IDs
- **Source ID**: `SRC-WD-056`
- **Official Document Title**: Reference: Step Type Reference IDs
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/GUID-29fff5b3-a82b-4dd9-be4c-a553dbe73600-enHYPHENus.md
- **Product / Service Area**: Business Process REST API
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: businessProcess/v1
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full reference table (19 step types)
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/04_workday_rest_apis.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Provides exact filter Reference IDs needed for simulating HR approval & to-do steps cleanly. Key Topic Scope: Exact Workflow_Step_Type_ID values (ACTION, APPROVAL, INITIATION, TODO, CHECKLIST, APPROVAL%20CHAIN, INTEGRATION, CONSOLIDATED%20APPROVAL, SERVICE, etc.) for GET /eventSteps?stepType=.

### SRC-WD-057 — Reference: Workday-Delivered vs. Workday Extend Business Processes
- **Source ID**: `SRC-WD-057`
- **Official Document Title**: Reference: Workday-Delivered vs. Workday Extend Business Processes
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/pnu1614127534659.md
- **Product / Service Area**: Business Process Framework
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Full comparison matrix
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Proves delivered BPs support Correct, Delegation, Subprocesses, and org-based/rule-based definitions while Extend BPs do not. Key Topic Scope: Feature comparison table of Workday-delivered BPs (such as Terminate Employee) vs Extend custom BPs (Correct, Manual Advance, Delegation, multiple org-based definitions).

### SRC-WD-058 — Reference: Design Considerations for Business Processes
- **Source ID**: `SRC-WD-058`
- **Official Document Title**: Reference: Design Considerations for Business Processes
- **Official Publisher**: Workday, Inc.
- **Exact Original URL**: https://developer.workday.com/doc/tms1613766987100.md
- **Product / Service Area**: Business Process Framework
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Not stated
- **Publication / Update Date**: Not stated
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200)**
- **Relevant Sections or Operations**: Parallel Requests, Business Process Event History, Constrained Security Routing, Add Custom Pages, Delegate BPs
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/06_auth_security_domains_and_bp.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Directly supports why worker/employment state can still change between initial EXIT_APPROVED and T0 revalidation. Key Topic Scope: Workday does NOT lock business object data while BP is in progress or after approval; post-approval mutation options (Action step, Async Orchestration, scheduled integration).

### SRC-WD-073 — Validations in Workday (HCM Core Supplemental for Administrators)
- **Source ID**: `SRC-WD-073`
- **Official Document Title**: Validations in Workday (HCM Core Supplemental for Administrators)
- **Official Publisher**: Workday, Inc. (Workday Education)
- **Exact Original URL**: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/validations-in-workday.html
- **Product / Service Area**: Workday HCM Core / Business Process Validations
- **Relevant Research Category**: Business Process Framework, Approvals & Orchestrate Triggers
- **API or Documentation Version**: Workday Education Manual (Updated 2026-07-10)
- **Publication / Update Date**: 2026-07-10
- **Date Accessed**: 2026-12-14
- **Access Classification & URL Check**: Public — **Accessible (HTTP 200; 61,887 bytes HTML)**
- **Relevant Sections or Operations**: Overview, Objectives, Maintain Validations
- **Related Knowledge Base Document**: `kb/03_hire_change_termination_rescind.md, kb/08_versioning_errors_and_validation.md`
- **Evidence Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Notes & Implementation Relevance**: Clarifies platform Warning vs Critical BP validation distinction (pairing cleanly with REST wd-warning-action and SOAP X-Validate-Only behavior). Key Topic Scope: Custom BP initiation validation condition rules: Warning (bypassable) vs Critical (blocks task submission).

---

## 3. Cross-Referenced Official Sources

- **`SRC-WD-005` (OFFICIAL_PUBLIC_VERIFIED) — Termination and Business Process Templates**: Hosted primarily in [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-005). URL: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/termination-and-business-process-templates.html | Relevance here: Termination BP initiation, resignation, severance, reasons, notice periods, dates/timezones, Manage BP for Worker, Assign Roles, Disable Account (Terminate User Account), Job Overlap, Correct Termination, No Show, BP Templates.
- **`SRC-WD-007` (OFFICIAL_PUBLIC_VERIFIED) — Workday REST API Index (services_oas3.json) + OpenAPI 3 Specifications**: Hosted primarily in [03_Workday_REST_API_Documentation.md](./03_Workday_REST_API_Documentation.md#src-wd-007). URL: https://developer.workday.com/bundles/rest-directory-ui/public/static/services_oas3.json | Relevance here: Complete REST path/operation inventory and schemas for staffing/v7, common/v1, businessProcess/v1, person/v4, wql/v1, orchestrate/v1, oAuthClient/v1, userInfo/v1, customBusinessProcessConfig/v1, customTask/v1.
- **`SRC-WD-032` (OFFICIAL_PUBLIC_VERIFIED) — Concept: Extend App Security & Orchestration Runtime Limits**: Hosted primarily in [09_Tenant_Configuration_and_Security.md](./09_Tenant_Configuration_and_Security.md#src-wd-032). URL: https://developer.workday.com/doc/vel1628698852360.md | Relevance here: Domain vs Page security, constrained vs unconstrained security groups, orchestration timeouts (25s sync page, 5m sync, 48h async, 90d BP callback).
- **`SRC-WD-045` (OFFICIAL_PUBLIC_VERIFIED) — Workday Production WWS v47.1 Integrations WSDL & Operation Docs**: Hosted primarily in [04_Workday_SOAP_API_Documentation.md](./04_Workday_SOAP_API_Documentation.md#src-wd-045). URL: https://community.workday.com/sites/default/files/file-hosting/productionapi/Integrations/v47.1/Integrations.wsdl | Relevance here: Full v47.1 schemas & validation rules for Rescind_Business_Process, Cancel_Business_Process (cannot cancel participation steps), Reassign_Business_Process_Step (cannot reassign DocuSign steps), Get_Event_Detail.
- **`SRC-WD-054` (OFFICIAL_PUBLIC_VERIFIED) — Change Jobs REST APIs**: Hosted primarily in [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-054). URL: https://developer.workday.com/doc/uxy1596042655617.md | Relevance here: POST /workers/{ID}/jobChanges, Change Job (REST Service) BP policy initiating action, multi-position job selection rules, prompt values & validation checks.
- **`SRC-WD-069` (OFFICIAL_PUBLIC_VERIFIED) — Create an Outbound Integration with Orchestrate**: Hosted primarily in [07_WQL_RaaS_and_Integrations.md](./07_WQL_RaaS_and_Integrations.md#src-wd-069). URL: https://developer.workday.com/doc/GUID-0c99dd81-6964-4adf-90d7-f27402c5fc9a.md | Relevance here: End-to-end Orchestrate Integration Template flow: Create Integration System, launch parameters, Workday API query, file upload to Integration Event.
- **`SRC-WD-074` (OFFICIAL_PUBLIC_VERIFIED) — Change Job Configurations (HCM Core Supplemental for Administrators)**: Hosted primarily in [02_Worker_Lifecycle_and_Termination.md](./02_Worker_Lifecycle_and_Termination.md#src-wd-074). URL: https://doc.workday.com/workday-education/en-us/course-manuals/hcm-core-supplemental-for-administrators/change-job-configurations.html | Relevance here: Change Job BP template deployment, cross-org coordination (HR, Payroll, IT), promotions/transfers/position & location changes.
