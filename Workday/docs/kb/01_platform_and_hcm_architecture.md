# 01 — Workday Platform Fundamentals and HCM Architecture

- **Purpose**: Establish an evidence-backed technical baseline of Workday's platform architecture, multitenant environment model, HCM organization/staffing model, business process engine, integration/API layers, and configurable security model.
- **Scope**: Workday Cloud Platform fundamentals, HCM Supervisory Organization & Staffing architecture, Business Process Framework (BPF), integration/API surfaces, and tenant-configurable vs standard platform behaviors.
- **Primary Sources**: `SRC-WD-001`, `SRC-WD-003`, `SRC-WD-004`, `SRC-WD-005`, `SRC-WD-006`, `SRC-WD-011`, `SRC-WD-013`, `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-025`, `SRC-WD-027`, `SRC-WD-030`, `SRC-WD-040`
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED` for platform/API/BP architecture; `OFFICIAL_TENANT_SPECIFIC` noted where behavior depends on tenant configuration.

---

## 1. Platform Organization & Multitenant Architecture

- **Cloud SaaS / Multitenant Model** (`SRC-WD-004`, `SRC-WD-006`): Workday is an enterprise multitenant cloud platform providing HCM, Payroll, Financial Management, Recruiting, Time Tracking, Learning, and Student capabilities over a single versioned codebase.
- **Workday Tenants** (`SRC-WD-004`, `SRC-WD-027`):
  - A **Workday tenant** is a customer's isolated, configurable instance of Workday application logic and business data (`{tenant}` in URLs and `{account}@{tenant}` in SOAP usernames).
  - Documented tenant types include **Production (PROD)**, **Implementation (IMPL)**, **Sandbox (SBOX)**, **Preview** (which hosts preview WWS versions such as preview vs production releases), and **Development Tenants** on the Workday Developer Platform (`SRC-WD-004`, `SRC-WD-027`, `SRC-WD-030`).
  - A tenant refresh copies configuration and data (including ISUs) from PROD to IMPL/SBOX (`SRC-WD-027`).
- **Two Access Planes for APIs** (`SRC-WD-011`, `SRC-WD-029`, `SRC-WD-030`):
  1. **Direct Tenanted Host**: `https://{tenantHostname}/api/{service}/{version}/{tenant}` (REST) and `https://{tenantHostname}/ccx/service/{tenant}/{Service}/{version}` (SOAP).
  2. **Workday Cloud Platform (WCP) API Gateway** (for Workday Extend & Orchestrate apps): regional tenant-agnostic base URLs (e.g., `https://api.us.wcp.workday.com`, `https://api.workday.com`, `https://api.eu.wcp.workday.com`, `https://api.sg.wcp.workday.com`, `https://api.uk.wcp.workday.com`, `https://api.odp.wcp.workday.com` for personal developer accounts).

```mermaid
flowchart TB
    subgraph Clients["External Clients & Apps"]
        EXT["External Integration / AutomationEdge"]
        ORCH["Workday Extend / Orchestrate App"]
    end
    subgraph Gateway["Routing & Auth Layer"]
        TEN["Tenanted Host\n{tenantHostname}/api|ccx/service/{tenant}"]
        WCP["WCP API Gateway\n{apiGatewayBasePath} + OAuth AuthZ"]
    end
    subgraph Tenant["Workday Tenant Instance"]
        SEC["Configurable Security\n(Domain & BP Security Policies + ISSG)"]
        BPF["Business Process Framework\n(550+ delivered BPs, inherited by Sup Org)"]
        OBJ["Object Model\n(Workers, Positions, Orgs, Events, Workday Accounts)"]
        INT["Integration & Query Engine\n(EIB, Studio, RaaS, WQL, Orchestrate)"]
    end
    EXT -->|OAuth 2.0 / WS-Security| TEN
    ORCH -->|OAuth 2.0 Bearer| WCP
    TEN --> SEC
    WCP --> SEC
    SEC --> BPF
    SEC --> OBJ
    BPF --> INT
    BPF --> OBJ
```

---

## 2. Workday HCM Functional & Organizational Architecture

- **HCM Functional Areas** (`SRC-WD-004`, `SRC-WD-007`, `SRC-WD-008`): Core HCM spans `Staffing` (workers, positions, job changes, hires, terminations, additional jobs), `Human_Resources` (worker profiles, organizations, Workday accounts, former workers), `Compensation`, `Absence_Management`, `Time_Tracking`, `Payroll`, `Benefits_Administration`, `Recruiting`, and `Talent`.
- **Supervisory Organization Foundation** (`SRC-WD-005`, `SRC-WD-011`, `SRC-WD-040`):
  - Workers are grouped into **Supervisory Organizations** forming a management hierarchy (`Manager` / `Single Assignment Manager`, `directReports`, `supervisoryOrganizationsManaged`).
  - Each Supervisory Organization uses a **Staffing Model** (`Position Management` or `Job Management`, `SRC-WD-005`), determining whether hires/transfers fill discrete `Position` objects (`Position_ID` / `Position_Restrictions`) or job pools.
  - Workers also carry **Organization Assignments** across other organization types (`Company`, `Cost Center`, `Region`, `Business Unit`, `Matrix Organization`, `Custom Organization` — verified in `staffing/v7` `organizationAssignmentChanges` and `SRC-WD-034`).
- **Business Objects & Identifiers** (`SRC-WD-011`, `SRC-WD-031`):
  - **Workday ID (`WID`)**: 32-character lowercase hexadecimal system UUID generated per tenant; differs across tenants (`SRC-WD-031`).
  - **Reference ID**: Portable, tenant-consistent typed identifier (`Type=Value`, e.g., `Employee_ID=21005`, `Position_ID=...`) (`SRC-WD-011`, `SRC-WD-031`).
  - **External ID**: Two-part `{System_ID, Value}` key used for integration mapping (`SRC-WD-031`).
  - **Descriptor**: Human-readable display label; Workday explicitly warns it can change and must not be used as a primary key (`SRC-WD-030`).

---

## 3. Business Process Framework (BPF)

- **Core Architecture** (`SRC-WD-040`): Workday delivers over 550 preconfigured business process types (`Hire`, `Change Job`, `Terminate Employee`, `End Contingent Worker Contract`, `Add Additional Job`, `End Additional Job`, `Assign Roles`, etc.).
- **Organization Inheritance** (`SRC-WD-040`): Business Process Definitions are associated with Supervisory Organizations; subordinate organizations automatically inherit superior definitions unless overridden with a custom definition.
- **Step Types & Execution** (`SRC-WD-005`, `SRC-WD-017`, `SRC-WD-040`): Steps include Initiation, Approvals, Reviews, Actions (including Guided Editor / Template-driven UIs), To-Do, Questionnaires, Notifications, Integration steps, Service steps (e.g., `Terminate User Account`, `Auto-Manage Business Processes Service`, `Orchestration Service`), and Subprocesses (e.g., `Assign Roles`, `End Additional Job`).
- **Execution Limit** (`SRC-WD-040`): Maximum of **72 consecutive non-manual steps** on a business process.

---

## 4. Integrations, APIs, and Configurable Security

- **REST vs SOAP vs Query/Reporting**:
  - **REST APIs** (`SRC-WD-003`, `SRC-WD-011`): JSON over HTTP; designed for lightweight self-service/app transactions (`staffing/v7`, `person/v4`, `common/v1`, `businessProcess/v1`, `wql/v1`, `orchestrate/v1`). Does **not** cover all HCM mutations (notably, no REST endpoint exists in `services_oas3.json` to initiate `Terminate Employee`).
  - **SOAP Web Services (WWS)** (`SRC-WD-006`, `SRC-WD-030`, `SRC-WD-037`): XML/WSDL services (production `v47.1` on Community; `Human_Resources` 322 ops, `Staffing` 147 ops, `Integrations` 34 ops) providing broad transactional & bulk `Import_*` operations including `Terminate_Employee`.
  - **RaaS & WQL** (`SRC-WD-015`, `SRC-WD-016`): Custom reports exposed as web services (CSV/JSON/XML/RSS) and SQL-like query API (`wql/v1`) over Workday data sources.
  - **Integrations & Orchestrate** (`SRC-WD-017`, `SRC-WD-018`, `SRC-WD-038`): EIB (spreadsheet/XML batch), Workday Studio, Core Connectors (e.g. CCW), and Orchestrate for Integrations (visual workflows triggerable from BP steps or BP status changes).
- **Security Model** (`SRC-WD-013`, `SRC-WD-036`, `SRC-WD-040`):
  - **Domain Security Policies**: Secure data objects, tasks, reports, REST endpoints (`Report/Task Permissions`: `View` for GET, `Modify` for POST/PUT/PATCH/DELETE), and SOAP operations (`Integration Permissions`: `Get`/`Put`).
  - **Business Process Security Policies**: Separate from domains; control who can initiate, approve, view, cancel, rescind, correct, or reassign a BP (`SRC-WD-040`).
  - **Contextual Security**: Unconstrained vs Constrained security groups restrict visibility to specific supervisory/org hierarchies (`SRC-WD-032`, `SRC-WD-033`).

---

## 5. Standard vs Tenant-Configured Functionality

| Aspect | Standard Workday Platform | Tenant-Configured (`OFFICIAL_TENANT_SPECIFIC`) |
|---|---|---|
| API contracts & schemas | REST OpenAPI (`v7`/`v4`/`v1`), SOAP WSDL (`v47.1`), base WQL/RaaS protocols | Which domains/operations are enabled for a given ISU/API client |
| Business Process lifecycle | Core BP states (`In Progress`, `Successfully Completed`, `Canceled`, `Rescinded`) | Which steps, approvals, To-Dos, `Terminate User Account`, and `Orchestration Service` steps exist in `Termination` |
| Termination reasons & notices | Reason categories & date fields (`Termination Date`, `Last Day of Work`, etc.) | Custom termination reasons, local/country rules, notice period calculations |
| Security enforcement | Domain + BP Security Policy evaluation engine | Specific Security Groups (`ISSG`), constrained org scope, field-level visibility |

---

## 6. Known Limitations, Tenant Dependencies & Unresolved Questions
- **Limitations**: Public `developer.workday.com` and `doc.workday.com` document general platform architecture, while several Admin Guide security deep-dives (`configurable_security`, `integration_security`, `edit_bp_security`) are login-gated (`OFFICIAL_GATED`).
- **Tenant Dependencies**: Exact BP steps, domain assignments, and custom fields in any enterprise tenant cannot be inferred from platform defaults alone.
- **Unresolved Questions**: `WD-OQ-001` (simulator API surface choice), `WD-OQ-007` (exact domain security policy names in target tenant), `WD-OQ-011` (AutomationEdge Phase 2).
- **Implementation Implications**: The Workday simulator must cleanly separate **Workers/Employments**, **Workday Accounts**, **Supervisory Organizations**, **Business Process Events/Steps**, and **Security Enforcement** rather than collapsing them into a flat user table. SupportFlo's canonical `/v1/workday/...` endpoints (`SupportFlo_Enterprise_Offboarding_Prototype_Design.md` §14.3) are an external prototype abstraction over this platform model.
