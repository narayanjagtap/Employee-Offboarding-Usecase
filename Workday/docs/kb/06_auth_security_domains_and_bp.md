# 06 — Workday Authentication, Security Domains, and Business Process Security

- **Purpose**: Document Workday's authentication flows, Integration System Users (ISU), Security Groups, Domain Security Policies, Business Process Security Policies, and exact verified security dependencies for offboarding APIs.
- **Scope**: Research Area 7 across REST, SOAP, RaaS, WQL, and Business Processes.
- **Primary Sources**: `SRC-WD-012`, `SRC-WD-013`, `SRC-WD-015`, `SRC-WD-019`, `SRC-WD-025`, `SRC-WD-026`, `SRC-WD-027`, `SRC-WD-032`, `SRC-WD-033`, `SRC-WD-034`, `SRC-WD-035`, `SRC-WD-037`, `SRC-WD-040`, `SRC-WD-043`, `SRC-WD-046`, `SRC-WD-047`, `SRC-WD-048`, `SRC-WD-049`
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED` for developer/API docs and OpenAPI/WSDL security annotations; `OFFICIAL_GATED` noted for login-restricted Community/Admin Guide deep-dives.

---

## 1. Authentication Mechanisms

### 1.1 OAuth 2.0 Flows (REST, WQL, Graph, API Gateway SOAP)
Documented in `SRC-WD-012`, `SRC-WD-026`, `SRC-WD-029`:
- **Endpoints** (US region example; region-specific per `SRC-WD-029`):
  - Authorization: `https://auth.api.workday.com/v1/authorize` (or `https://api.{region}.wcp.workday.com/auth/v1/authorize`)
  - Token: `https://auth.api.workday.com/v1/token` (or `https://api.{region}.wcp.workday.com/auth/v1/token`)
- **Supported OAuth 2.0 Flows**:
  1. **Client Credentials Grant (`client_credentials`)** (`SRC-WD-026`):
     - Intended for service-to-service integrations (e.g., Studio, external orchestrators) using an **Integration System User (ISU)** mapped via **Create Client Credentials Mapping** (`Client_ID` -> `ISU`).
     - Token request: `POST /v1/token`, header `Authorization: ID <Base64(Client_ID:Client_Secret)>` (note `ID` scheme prefix!), `application/x-www-form-urlencoded` body `grant_type=client_credentials&tenant_alias=<tenant>`.
     - Subject of the issued Bearer token is the mapped ISU.
  2. **Authorization Code Grant (`authorization_code`) & PKCE** (`SRC-WD-026`):
     - User signs into Workday tenant (supporting `tenantAlias` and `redirect=n` parameters) and receives authorization code, exchanged at `/v1/token` for `access_token` + `refresh_token`.
  3. **Refresh Token Grant (`refresh_token`)** (`SRC-WD-026`):
     - Used by `Register API Client for Integrations` (e.g., WQL external clients, `SRC-WD-015`) where refresh token is tied to a specific Workday account (`Bearer` token on API calls; note `Basic ID ...` shown in one doc example).
     - **Important**: If the associated Workday user is **deactivated** or their username changes, the refresh token immediately becomes invalid (`SRC-WD-026`).
  4. **Implicit Grant** (legacy browser apps, `SRC-WD-026`).
- **Token Lifecycle**:
  - Extend access tokens expire after **60 minutes** (or user session timeout for interactive grants) (`SRC-WD-026`).
  - Refresh token lifetime does **not** extend on refresh; once the configured refresh timeout expires, re-authorization is required (`SRC-WD-026`).

### 1.2 Integration System User (ISU) & SOAP Authentication
- **Simplified `ISU` vs Legacy `WCPISU`** (`SRC-WD-027`): Apps created after 2024-10-04 must use simplified `ISU` via App Manager; Studio/external integrations should use Client Credentials Grant with a separate API Client (`SRC-WD-027`).
- **ISU Account Mechanics** (`SRC-WD-033`, `SRC-WD-037`, `SRC-WD-044`):
  - ISUs always retrieve data using **Pacific Time** (`SRC-WD-033`).
  - When an ISU initiates a SOAP BP (e.g. `Terminate_Employee`), **validations configured on the Initiation step are ignored** (`SRC-WD-044`).
  - In SOAP WS-Security / basic username formats, the tenant must be appended: `{ISU_username}@{tenant}` (omitting `@tenant` triggers `SOAP-ENV:Server.error: Customer id was not specified` or `authenticationError`) (`SRC-WD-025`).

### 1.3 RaaS & WQL Authentication
- **WQL**: External callers must register an API client (`Register API Client for Integrations`) with **`System`** in `Scope (Functional Areas)` and bind a refresh token / user account with report execution rights (`SRC-WD-015`).
- **RaaS**: Authenticates via OAuth / ISU / basic HTTP auth depending on tenant/API client setup (`SRC-WD-016`, `SRC-WD-021`).

---

## 2. Workday Authorization Model

Workday enforces authorization at **two independent layers** (`SRC-WD-005`, `SRC-WD-013`, `SRC-WD-040`):

### 2.1 Domain Security Policies
- Secure data objects, tasks, reports, WQL data sources, REST endpoints, and SOAP operations.
- **REST vs SOAP Permission Split** (`SRC-WD-013` — verified critical rule):
  - **Workday REST APIs** require **`Report/Task Permissions`** (`View` for `GET`, `Modify` for `POST`/`PUT`/`PATCH`/`DELETE`), **even when called by an ISU**.
  - **Workday SOAP Web Services** require **`Integration Permissions`** (`Get` / `Put`).
- **Sub-resource & Contextual Enforcement** (`SRC-WD-013`, `SRC-WD-037`):
  - Calling a REST sub-resource requires access to **both** the parent resource and sub-resource.
  - Contextual security (constrained vs unconstrained Security Groups such as **Integration System Security Group (Unconstrained)** vs **Constrained**) filters which Supervisory Organizations / Workers are visible (`SRC-WD-032`, `SRC-WD-037`).
  - Example from `SRC-WD-037`: `Get_Workers` requires: (1) unconstrained access to `Worker Data: Public Worker Reports` to invoke the service, (2) `Worker Data: Workers` (`Integration GET`) for contextual worker visibility, and (3) field-level security for requested sections.

### 2.2 Business Process Security Policies
- **Separate from Domains** (`SRC-WD-040`): Workday does *not* secure business processes solely via domains. Every BP definition has a **Business Process Security Policy** controlling which security groups can:
  - Initiate (`Start`), Approve, Review, Cancel, Rescind, Correct, View, or Reassign steps (`SRC-WD-040`).
- **Template-Driven BPs (`Termination`, `Change Job`)** (`SRC-WD-005`): Require configuring **both** the BP Security Policy (who can initiate/approve/rescind) **and** Domain Security Policies on each template Section Group (e.g., hiding `Eligibility` from Managers while allowing HR Partners).

---

## 3. Verified Security Domains from Official Specs

*(Only security domain names explicitly observed in verified Workday specs/docs are listed below; none are invented.)*

| Endpoint / Operation | Verified Required Security Domains / Policies (`SRC-WD-007`, `SRC-WD-015`, `SRC-WD-035`, `SRC-WD-037`, `SRC-WD-041`, `SRC-WD-043`) |
|---|---|
| `staffing/v7` `GET /workers`, `GET /workers/{ID}` | `FLW Service`, `Self-Service: Current Staffing Information`, `Worker Data: Public Worker Reports` (Scope: `Staffing`) |
| `staffing/v7` `GET /jobs`, `GET /jobs/{ID}` | `Worker Position: View` (Scope: `Staffing`) |
| `staffing/v7` `GET /workers/{ID}/serviceDates` | `Self-Service: Service Dates`, `Worker Data: Service Dates` (Scope: `Staffing`) |
| `common/v1` `GET /workers/{ID}/directReports` | `Reports: Manager`, `Reports: Matrix Manager`, `Self-Service: My Team` |
| `common/v1` `GET /workers/{ID}/history` | `Worker Data: Historical Staffing Information` |
| `common/v1` `GET /workers/{ID}/organizations`, `/supervisoryOrganizationsManaged` | `Reports: Organization` |
| `common/v1` `GET /workers/{ID}/inboxTasks` | `Core Navigation` (current authenticated user only) |
| `businessProcess/v1` `/events`, `/eventSteps`, `/cancel`, `/rescind`, `/reassign` | `Core Navigation`, `Public Business Processes` + BP Security Policy for target BP (`A2443` if missing rescind permission) |
| `wql/v1` `GET/POST /data` | `Workday Query Language`, `WQL for Workday Extend`, `Development`, `Set Up: Plan Publishing` (Scope: `System`) |
| `Human_Resources` SOAP `Get_Workers` | `Worker Data: Public Worker Reports` + `Worker Data: Workers` (`Integration GET`) + field-level domains (`SRC-WD-037`) |
| `Staffing` SOAP `Terminate_Employee`, `End_Additional_Job`, `Update_Workday_Account` | Contextual Security (`Yes` on `End_Additional_Job` & `Update_Workday_Account`); exact domain names inside gated Community/Admin docs (`OFFICIAL_GATED`) |

---

## 4. Known Limitations, Tenant Dependencies & Unresolved Questions
- **Gated Documentation**: Four referenced Admin Guide/Community security articles (`SRC-WD-046`–`SRC-WD-049`: `Configurable Security`, `Integration Security`, `Edit Business Process Security Policies`, `Constrained Security Support by Selected Operations`) require Workday Customer/Partner login (`OFFICIAL_GATED`).
- **Tenant Dependencies**: Exact ISSG memberships, constrained supervisory org scopes, and whether an ISU is permitted to initiate/rescind Termination or reassign BP steps are tenant-specific (`WD-OQ-007` = `PARTIALLY_RESOLVED` / `TENANT_VERIFICATION_REQUIRED`).
- **Implementation Implications**: The simulator's auth layer should enforce OAuth 2.0 Bearer tokens (and WS-Security `{user}@{tenant}` if SOAP is simulated), distinguish `View`/`Modify` vs `Get`/`Put`, and return authentic `401`/`403`/SOAP `Authentication_Fault` errors for `T26` (Permission Denied) scenarios.
