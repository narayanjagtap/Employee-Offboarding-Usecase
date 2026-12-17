# Workday Simulator — Project Baseline (Historical Phase 0 Record)

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Baseline Recorded In**: Stage 01 | Phase 0 — Project Baseline, Environment and Research Preparation (2026-12-14)
- **Current Project Lifecycle Status**: Phase 0 Complete | Phase 1 Complete *(subject to `OFFICIAL_GATED` Resource Center docs `SRC-WD-046`–`051` and tenant-specific configuration limitations documented in [`WORKDAY_OPEN_QUESTIONS.md`](./WORKDAY_OPEN_QUESTIONS.md))* | Official Reference Library Organized ([`Official documentation links/`](./Official%20documentation%20links/README.md)) | Phase 2 Pending *(AutomationEdge)* | Simulator Implementation Not Started.
- **Primary Requirements Source**: [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) (Version 1.0 — proposed design, dated 9 December 2026)

> **Historical Record Note**: The sections below preserve the initial Phase 0 baseline snapshot (prior to Phase 1 research). For verified Workday platform findings, API capabilities, and updated question statuses, consult [`kb/`](./kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md), [`WORKDAY_RESEARCH_REGISTER.md`](./WORKDAY_RESEARCH_REGISTER.md), and [`WORKDAY_OPEN_QUESTIONS.md`](./WORKDAY_OPEN_QUESTIONS.md).

---

## 1. Project Objective and Methodology

The objective of this project is to design and build an independent, stateful **Workday Simulator** for the **SupportFlo Enterprise Employee Offboarding** prototype.

Per the project governance rules:
1. Workday is evaluated independently; another simulator's architecture, data model, or endpoints must not be reused without independent justification.
2. Evidence precedes implementation: official Workday documentation, API specifications, and verified behavior must be collected in Phases 1–2 before freezing API contracts or writing application code.
3. Requirements stated in the SupportFlo design document represent **target prototype requirements** and **canonical demo contracts**—they do **not** automatically prove that a given API, event, or behavior exists in real Workday.

---

## 2. SupportFlo Use-Case Requirements Extraction

All requirements below are extracted directly from [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md).

### 2.1 Business Objective
- Deliver a repeatable, nearly zero-touch enterprise employee offboarding demonstration in an isolated demo tenant using synthetic employees and simulated enterprise applications.
- Demonstrate dynamic discovery, dependency-aware planning, Policy Gate enforcement, AutomationEdge workflow execution, independent postcondition read-back verification, safe retries, durable long-running waits, selective human-in-the-loop (HITL) approvals, and truthful exception/clearance reporting.
- Flagship demo persona: **Rahul Mehta** (fictional, `EMP-10482`, `EMPLOYMENT-10482-IN`, Senior Manager, IT Operations), plus additional personas (Standard office worker, Finance manager, Sales director, Remote contractor, Cloud administrator, Internal transfer / concurrent worker).
- Non-goals: production Workday/vendor integration, real payroll calculations or settlement payments, full HRMS/IGA/ITSM replacement, unrestricted autonomous actions, persistent enterprise-wide context graph, real PII/credentials.

### 2.2 End-to-End Employee Offboarding Workflow
1. **Intake & Validation**: Receive approved exit event (default HR source: Workday; alternatives: contractor/sponsor feed or authorised emergency request). Validate tenant, schema, source authentication, source authority, `employment_id`, `approval_ref`, and `source_version`; deduplicate by `event_id`.
2. **Case Creation & Discovery**: Create/update parent ServiceNow case (`service_now` ITSM reference). Consult technology-family Specialists to discover identities, aliases, entitlements, devices, owned resources, approvals, and legal holds across configured P0 profiles. Track per-app discovery coverage (`COMPLETE`, `PARTIAL`, `FAILED`, `NOT_CONFIGURED`, `NOT_APPLICABLE`).
3. **Plan Compilation & Policy Gate**: Compile discovered resources into a versioned DAG (`plan_revision`) of typed task instances from the 90-item activity catalogue (with explicit inclusion/skip/blocked reasons). Policy Gate classifies actions (`S0`–`S4`) and decides `ALLOW`, `WAIT`, `DENY`, or `APPROVAL_REQUIRED`.
4. **Pre-Exit Preparation (Before T0)**: Perform authorised data preservation (checking Purview/legal holds first), obtain manager/successor approvals for ownership transfers (e.g., AutomationEdge workflows, SAP approvals, Salesforce accounts, M365 groups), and pre-stage asset logistics. Unfinished handover **must not** delay T0 security containment.
5. **Durable Wait & T0 Revalidation**: Persist durable Work Items until approved `effective_at` (`T0`, UTC with original timezone). At `T0`, revalidate latest Workday exit event and current employment state (`hr.get_exit` / catalogue activity `51`). Cancel/supersede stale work if rescinded or modified.
6. **Parallel Security Containment & Independent Verification**: Execute permitted security actions in parallel (AD, Entra ID, VPN, AWS/cloud, PAM/CyberArk, legacy portal via RPA, facilities badge, Intune device commands). Independently read back target state (`verify.get_state` / activity `65`, `79`) to prove postconditions.
7. **Clearance Tracking & Closure**: Track physical asset return (courier/HAM), financial clearance, and exceptions asynchronously. Case closure requires all mandatory security checks verified, preservation verified, and non-security items verified or covered by eligible approved exceptions.
8. **Post-Exit Reconciliation**: Run scheduled checks at `T0 + 24h`, `7d`, and `30d` (accelerated demo clock) against HR employment state and critical apps to detect recreated/re-enabled accounts or residual grants, plus future retention-expiry review.

### 2.3 Systems Involved (Section 4 Landscape)
- **P0 Profiles**: Workday, ServiceNow, Active Directory, Microsoft Entra ID, Microsoft 365 (Exchange/OneDrive/Teams/SharePoint), Purview/legal register, SAP, Salesforce, AWS, CyberArk, Intune, Legacy customer portal (browser/RPA only), AutomationEdge ownership registry, Facilities/HID badge portal (minimal), Asset/courier portal (minimal), Finance/payroll clearance (minimal), VPN (minimal).
- **P1 Profiles**: SailPoint, Slack, Jira/Confluence, GitHub, Azure/Kubernetes/OpenShift, Snowflake/Power BI, Concur/corporate cards/travel, Sentinel/Splunk, Corporate telecom, External client/vendor portals.

### 2.4 Actors and Responsibilities (Section 3)
| Actor / Role | Responsibilities in Design |
|---|---|
| HR operations | Authorise exit, classify employment, correct exit date, maintain employment status |
| Reporting manager / authorised successor | Confirm handover and approve new owners where policy requires |
| IAM | Own identity policies; resolve ambiguous identities or failed deprovisioning |
| Security / SOC | Handle urgent risk, privileged access, session containment, security exceptions |
| Legal / Privacy | Authorise legal holds, retention policies, and permitted data transfers |
| IT / asset team | Recover equipment, validate serial number/condition, maintain asset register |
| Application owner | Resolve local access, business ownership, and connector exceptions |
| Facilities | Remove physical access and recover keys/badges |
| Finance / Payroll | Approve settlement, dues, statutory and finance clearance |
| Service desk | Handle exceptions only (not manual coordinator for normal tasks) |
| SupportFlo | Discover, plan, dispatch, verify, notify, and track cases/Work Items/audit |

### 2.5 Required Employee & Exit Data (Workday-Related)
- **Entities to seed in Workday profile (Section 4)**: Workers, employments, exits, managers, pending HR tasks.
- **Exit Event Contract fields (Section 8.1)**:
  - `schema_version`, `tenant_id`, `source`, `event_id`, `exit_id`, `source_version`, `event_type`
  - `occurred_at`, `worker_id`, `employment_id`, `exit_type`, `effective_at`, `effective_timezone`, `country`, `manager_id`, `approval_ref`, `risk_flag`, `confidentiality`
- **Canonical Workday Demo Endpoints (Section 14.3 — explicitly labelled as non-vendor demo contracts)**:
  - `GET /v1/workday/exits/{exit_id}` — Latest exit version and approved authority
  - `GET /v1/workday/workers/{worker_id}/employments` — Active and ended employments
- **Canonical Tool Mapping**:
  - `hr.get_exit` (`exit_id`, `employment_id`) -> current version, state, approval, effective time

### 2.6 Employee Lifecycle Events (Section 8.1 & 15/18)
- Event types listed in design: `EXIT_APPROVED`, `EXIT_UPDATED`, `EXIT_RESCINDED`, `EMPLOYMENT_REACTIVATED`, `CONTRACT_END_APPROVED`, `EMERGENCY_EXIT_APPROVED`.
- Lifecycle variations tested in QA matrix (Section 18.1):
  - Planned resignation (`T01`), urgent approved exit (`T02`), withdrawn/rescinded exit before `T0` (`T03`) and during in-flight writes (`T33`), exit date extended (`T04`), backdated exit (`T05`), rehire before `T0` / stale event replay (`T06`), concurrent employment (`T07`), ambiguous identity (`T08`), Workday outage at `T0` (`T17`), bulk 500 exits (`T22`), malicious HR notes (`T23`), cancel after partial execution (`T30`), post-closure account recreation vs rehire (`T24`).

### 2.7 Business Rules, Dependencies & Activity Catalogue Touchpoints
Workday-touching activities in the 90-item catalogue:
- `01` Receive approved exit (`Workday`, Mode `A`)
- `02` Validate approval and employment (`Workday`, Mode `A`)
- `04` Resolve time zone and country policy (`Workday / policy`, Mode `A`)
- `06` Check concurrent employment, transfer and rehire (`Workday`, Mode `A`)
- `34` Reassign HR approvals and reporting responsibilities (`Workday`, Mode `P`)
- `51` Revalidate latest HR status and effective time (`Workday`, Mode `A`)

Key business rules:
- `worker_id` alone is insufficient; `employment_id` and `approval_ref` are required to authorise offboarding.
- Concurrent employment: remove only grants tied to the departing employment; do not disable shared active identity.
- Exact `effective_at` instant in UTC + `effective_timezone` required; never infer midnight/COB if DST causes ambiguity.
- Backdated approved events trigger immediate evaluation without backdating audit logs.
- HR notes are untrusted data (prompt-injection / fake authority protection); notes cannot override Policy Gate.

### 2.8 Security, Authorization, Exceptions & Unresolved Requirements
- **Security**: Synthetic workers only; outbound production connectors blocked; tenant-scoped auth; separate read vs mutation roles; authenticated HR event intake; no raw secrets/PII leakage; sensitive exit reasons restricted by role.
- **Failure / Exception Scenarios**: Duplicate events (`event_id`), out-of-order events (`source_version`), Workday outage at `T0` (default fail-safe: hold and escalate unless fresh signed approval / emergency confirmation policy applies), bulk exits (manifest digest, dual approval, batches of 25, pause on systemic failures), permission denied, malformed response.
- **Unresolved Requirements**: Whether the Workday simulator must expose real Workday REST/SOAP/RaaS/WQL API shapes, SupportFlo canonical endpoints, or both; exact Workday Business Process event trigger mechanics; exact AutomationEdge Workday connector expectations. (Tracked in [WORKDAY_OPEN_QUESTIONS.md](./WORKDAY_OPEN_QUESTIONS.md).)

---

## 3. Initial Platform Responsibility Map

The table below distinguishes **design-documented responsibilities** from **`UNVERIFIED` assumptions** requiring official Workday / AutomationEdge verification in Phases 1–2.

| Platform | Design-Documented Responsibilities | Status / Matters Requiring Investigation (`UNVERIFIED`) |
|---|---|---|
| **Workday** | Authoritative HRMS source of workers, employments, managers, pending HR tasks, and approved exits; emits/exposes exit lifecycle state (`EXIT_APPROVED`, updates, rescissions, rehires, concurrent employments); supports T0 revalidation (`hr.get_exit`) and HR approval/reporting reassignment (Activity `34`). | - `UNVERIFIED`: Whether terminating an employee in Workday automatically disables their Workday login/user account.<br>- `UNVERIFIED`: Whether Workday automatically triggers or disables external accounts (e.g., Microsoft Entra ID) natively vs requiring connectors/IGA/orchestration.<br>- `UNVERIFIED`: Which HR/BP operations (termination, rescind, date change, HR approval reassignment) are exposed via Workday REST APIs vs SOAP Web Services vs UI/Studio/Orchestrate.<br>- `UNVERIFIED`: How native outbound notifications/events work upon BP approval and what tenant/ISSG/domain security policies are required.<br>- `UNVERIFIED`: Whether a `200`/`201`/`202` API response means a Workday Business Process completed or merely initiated. |
| **Microsoft Entra ID** | Cloud IAM directory profile; receives block sign-in, session revocation, role/PIM eligibility removal, MFA factor revocation, guest removal, and independent read-back verification (`ENTRA` P0 profile). | - `UNVERIFIED`: Any direct native sync/provisioning contract between our Workday simulator and the Entra ID simulator (the SupportFlo design routes containment through SupportFlo + AutomationEdge rather than assuming Workday auto-disables Entra). |
| **AutomationEdge** | Executes parameterised discovery, mutation, read-back verification, and browser/RPA workflows; translates canonical SupportFlo tool requests to simulated app APIs/UIs; also appears as a P0 target profile (`AutomationEdge ownership registry` for employee-owned bots/schedules/connections). | - `UNVERIFIED`: Which Workday protocols (SOAP, REST, RaaS, WQL) and authentication mechanisms (OAuth 2.0, ISU basic/x509/WS-Security) AutomationEdge's actual Workday plugin/steps support.<br>- `UNVERIFIED`: How AutomationEdge handles Workday pagination, asynchronous BP tracking, and fault propagation. |
| **SupportFlo** | Cross-domain offboarding orchestrator: authenticates/deduplicates HR intake events, consults Specialists, builds case-scoped inventory, compiles validated DAG plans, enforces Policy Gate (`S0`–`S4`), manages Approvals & durable Work Item Engine, coordinates AutomationEdge, verifies postconditions, tracks milestones/exceptions/closure, runs post-exit reconciliation. | - `UNVERIFIED`: Exact adapter contract between SupportFlo/AutomationEdge and the Workday simulator (SupportFlo canonical `/v1/workday/...` vs real Workday REST/SOAP endpoints, or dual-surface support). |

### Explicit Non-Assumptions (Do Not Assume Without Evidence)
1. Do **not** assume Workday automatically disables Microsoft Entra accounts.
2. Do **not** assume terminating an employee automatically disables their Workday login.
3. Do **not** assume every Workday business process is available through a REST or SOAP API.
4. Do **not** assume a Workday API is available without tenant configuration, security domains, and business process security policies.
5. Do **not** assume AutomationEdge supports a particular Workday connector or authentication mechanism.
6. Do **not** assume a successful HTTP/SOAP response means a Workday business process has completed.

---

## 4. Workspace, Repository, and Environment Inspection

### 4.1 Repository & Workspace Structure
- **Workspace Root**: `D:\z_OtherProjects\Z_Simulators`
- **Git Repository Root**: `D:/z_OtherProjects/Z_Simulators`
- **Active Branch**: `feat/microsoft-entra-id-simulator`
- **Remote**: `origin` -> `https://github.com/narayanjagtap/Semulators-for-Offboarding-Orchestrator.git`
- **Working-Tree Status** (observed at baseline):
  - `D README.md` (deleted in working tree relative to HEAD)
  - Untracked directories: `AmazonWebServices/`, `Azure/`, `Microsoft365AndPurviewSimulator/`, `Workday/`
- **Workday Project Directory (`D:\z_OtherProjects\Z_Simulators\Workday`)**:
  - `Workday/md` (0 bytes, empty file)
  - `Workday/docs/Official documentation links/` (empty directory)
  - `Workday/docs/source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md` (96,897 bytes, 1,241 lines)
  - Existing README files in `Workday/`: None
  - Existing project config / code / tests / scripts in `Workday/`: None

### 4.2 Development Environment Findings
| Component | Observed Value / Status |
|---|---|
| Operating System | `Microsoft Windows NT 10.0.26300.0` (Windows 10/11 x64) |
| Shell | Windows PowerShell 5.1 |
| Python | `Python 3.11.9` via `py` (`C:\Users\Narayan\AppData\Local\Programs\Python\Python311\python.exe`); `uv`-managed `cpython-3.14.6` also installed (`uv 0.11.25`). Note: bare `python` invokes Windows Store App Execution Alias error. |
| Node.js / npm | Node.js `v22.20.0`, npm `10.9.3` |
| Docker / Compose | Docker `29.8.0` (build `88096ef`), Docker Compose `v5.5.1` |
| Java | Java `21.0.7` LTS (HotSpot 64-bit) |
| .NET | `dotnet` host present, **no .NET SDKs installed** |
| Databases | **PostgreSQL Server 16** (`postgresql-x64-16` Windows service `Running`, `postgres` listening on `0.0.0.0:5432`; `psql` CLI not on `PATH`); **SQLite 3.45.1** available via Python `sqlite3` (`sqlite3` CLI not on `PATH`); `mongod` not installed |
| Git / IDE | Git `2.45.1.windows.1`; VS Code `1.144.1` |

### 4.3 Sibling Simulator Conventions, Ports, and Config Audit (Observation Only)
Observed in existing sibling directories (recorded for port conflict avoidance only; Workday technology stack is **not** pre-decided):

| Sibling Directory | Backend Port | Frontend Port | Database Engine (default) | Currently Listening? |
|---|---|---|---|---|
| `AmazonWebServices/` | `8000` | `3000` | SQLite (`/data/db/s3_simulator.db`) | No |
| `Azure/` | `8010` | `3010` | SQLite (`/data/db/azure_simulator.db`) | No |
| `Microsoft365AndPurviewSimulator/` | `8020` | `3020` | SQLite (`./storage/db/ms365_simulator.db`) | No |
| `MicrosoftEntraID/` | `8030` | Not in compose | SQLite (`./data/entra_simulator.db`) | No |

- Active listening ports among `3000-3040`, `5173`, `5432`, `8000-8040`, `8080`, `27017`: **only `5432` (`postgres`)**.
- **Environment Files Audited (variable names and configuration state only; secret values omitted)**:
  - `AmazonWebServices/.env.example`: 24 variables (`APP_ENV`, `BACKEND_HOST`, `BACKEND_PORT`, `DATABASE_URL`, `SQLITE_BUSY_TIMEOUT_MS`, `SQLITE_WAL_ENABLED`, `OBJECT_STORAGE_DIR`, `MAX_UPLOAD_SIZE_BYTES`, `SIMULATOR_PUBLIC_S3_BASE_URL`, `S3_ADDRESSING_STYLE`, `S3_VIRTUAL_HOST_SUFFIX`, `DEFAULT_AWS_REGION`, `SIMULATOR_DEFAULT_ACCESS_KEY_ID`, `SIMULATOR_DEFAULT_SECRET_KEY` [empty], `SIMULATOR_CREDENTIAL_ENCRYPTION_KEY`, `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_SESSION_IDLE_TIMEOUT_SECONDS`, `AUTH_SESSION_ABSOLUTE_TIMEOUT_SECONDS`, `PRESIGNED_URL_DEFAULT_EXPIRY_SECONDS`, `PRESIGNED_URL_MAX_EXPIRY_SECONDS`, `CORS_ORIGINS`, `VITE_API_BASE_URL` — 23 configured, 1 empty). Also `.env` present.
  - `Azure/.env.example`: 27 variables (`APP_ENV`, `BACKEND_HOST`, `BACKEND_PORT`, `DATABASE_URL`, `SQLITE_BUSY_TIMEOUT_MS`, `SQLITE_WAL_ENABLED`, `JWT_SIGNING_KEYS_DIR`, `JWT_KEY_ID`, `JWT_ALGORITHM`, `AZURE_TOKEN_VERSION`, `AZURE_TOKEN_ISSUER_V1_BASE_URL`, `AZURE_TOKEN_ISSUER_V2_BASE_URL`, `AZURE_ARM_TOKEN_AUDIENCE`, `AZURE_ALLOWED_SCOPES`, `AZURE_DEFAULT_TOKEN_TTL_SECONDS`, `AZURE_AUTH_BASE_URL`, `AZURE_ARM_BASE_URL`, `AZURE_PUBLIC_ARM_BASE_URL`, `SIMULATOR_CREDENTIAL_ENCRYPTION_KEY`, `SIMULATOR_PRIVILEGED_SP_SECRET` [empty], `SIMULATOR_CONTRIBUTOR_SP_SECRET` [empty], `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_SESSION_IDLE_TIMEOUT_SECONDS`, `AUTH_SESSION_ABSOLUTE_TIMEOUT_SECONDS`, `CORS_ORIGINS`, `VITE_API_BASE_URL` — 25 configured, 2 empty). Also `.env` present.
  - `MicrosoftEntraID/.env.example`: 16 variables (`APP_ENV`, `ALLOW_REAL_MICROSOFT_ENDPOINTS`, `ENTRA_API_HOST`, `ENTRA_API_PORT`, `DATABASE_URL`, `SQLITE_BUSY_TIMEOUT_MS`, `ENTRA_ADMIN_API_KEY`, `ENTRA_QA_ORACLE_KEY`, `SIM_TOKEN_TTL_SECONDS`, `ADMIN_SESSION_TTL_SECONDS`, `SIM_COOKIE_SECURE`, `SIM_DEFAULT_CAPABILITIES`, `SIM_SEED_FIXTURE_VERSION`, `ENTRA_DEFAULT_TENANT_SLUG`, `LOG_LEVEL`, `LOG_FORMAT` — all 16 configured).
  - `Microsoft365AndPurviewSimulator/.env`: 27 variables (`APP_NAME`, `APP_ENV`, `BACKEND_HOST`, `BACKEND_PORT`, `FRONTEND_PORT`, `DATABASE_URL`, `SQLITE_BUSY_TIMEOUT_MS`, `SQLITE_WAL_ENABLED`, `FILE_STORAGE_DIR`, `JWT_SIGNING_KEYS_DIR`, `JWT_KEY_ID`, `SIMULATOR_CREDENTIAL_ENCRYPTION_KEY`, `QA_ORACLE_TOKEN`, `SIMULATOR_ADMIN_USERNAME`, `SIMULATOR_ADMIN_EMAIL`, `SIMULATOR_ADMIN_PASSWORD`, `SIMULATOR_M365_RW_SECRET`, `SIMULATOR_M365_RO_SECRET`, `SIMULATOR_PURVIEW_RO_SECRET`, `AUTH_COOKIE_NAME`, `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_SESSION_IDLE_TIMEOUT_SECONDS`, `AUTH_SESSION_ABSOLUTE_TIMEOUT_SECONDS`, `CLOCK_MODE`, `ALLOWED_TENANT`, `CORS_ORIGINS` — all 27 configured).
  - `Workday/`: No `.env` or `.env.example` exists yet.
