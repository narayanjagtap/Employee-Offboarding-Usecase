# Workday Simulator — Phase 2 Architecture Decision Register

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Phase**: Stage 01 | Phase 2 (Input to Stage 02 Design & Contract Freeze)
- **Last Updated**: 2026-12-14
- **Governance Rule**: Decisions below represent **evidence-backed Phase 2 recommendations** for Stage 02 approval. **No decision is marked as finally approved here without Stage 02 sign-off.**

---

## Decision Index

| Decision ID | Linked OQ | Topic | Recommended Option | Final Stage 02 Sign-Off |
|---|---|---|---|---|
| `WD-DEC-001` | `WD-OQ-001` | Workday Simulator API Surface Strategy | **Option C: Dual Surface (SupportFlo Canonical JSON REST `/v1/workday/*` + Verified Native Workday REST & SOAP `v47.1` Adapter)** | `APPROVAL_PENDING` |
| `WD-DEC-002` | `WD-OQ-011` | AutomationEdge Integration Pattern | **Generic Synced Transport (`Advanced REST Client` 6.5-R4.7 + `OOTB-Plugin 13.3-R4.7` JSON/Loops/Try-Catch)** *(Dedicated Workday plugin `NOT_FOUND_AFTER_RESEARCH`)* | `ACCEPTED_BY_ENV_EVIDENCE` *(EPD gated caveat logged)* |
| `WD-DEC-003` | `WD-OQ-003` | Workday <-> Microsoft Entra Boundary | **Model B Core Topology** (`Workday -> SupportFlo -> AE -> Entra`) with optional toggleable Model C drift profile | `APPROVAL_PENDING` |
| `WD-DEC-004` | `WD-OQ-005` | Outbound Exit Event Delivery | **Dual Mode: Canonical/Orchestrate Webhook Push + Pollable Events / Transaction Log** (with configurable Scheduler Latency flag) | `APPROVAL_PENDING` |
| `WD-DEC-005` | `WD-OQ-008` | Synthetic `employment_id` Mapping | **Map canonical `employment_id` cleanly onto Workday `Position_ID` (`primaryJob` + `additionalJobs[]`)** while retaining `WID` & `Employee_ID` as primary Workday keys | `APPROVAL_PENDING` |
| `WD-DEC-006` | `WD-OQ-012` | Effective Date & Timezone Policy | **Workday `YYYY-MM-DD` `Termination_Date` (`00:00:01` next day local TZ rule) + Explicit Worker TZ Profile -> Deterministic SupportFlo UTC `effective_at` (`Account_Expiration_Date` for intra-day overrides)** | `APPROVAL_PENDING` |
| `WD-DEC-007` | `WD-OQ-015` | Bulk 500-Worker Exit Simulation | **Async Import/BP State Machine (`Import_Process_Reference` + chunked canonical batch `/exits/bulk`)** — HTTP accept never equates to instant completed termination | `APPROVAL_PENDING` |
| `WD-DEC-008` | `WD-OQ-017` | Tech Stack, DB & Port Allocation | **Python 3.11 + FastAPI + SQLAlchemy + Alembic + SQLite (`WAL`) / PostgreSQL option + React Vite UI on Backend `8040` / Frontend `3040`** | `APPROVAL_PENDING` |

---

## Detailed Decision Records

### WD-DEC-001 (`WD-OQ-001`) — Workday Simulator API Surface Strategy
- **Question**: Should the simulator expose native Workday REST/SOAP contracts, SupportFlo canonical JSON endpoints, or both?
- **Options**:
  - *Option A (Native Workday Only: REST `staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1` + SOAP `v47.1`)*: Highest protocol fidelity (`SRC-WD-007`, `044`), **but** AutomationEdge Agents currently lack `XML 6.1-R4.7` and `Web-Services 4.4-R4.7` (`SRC-AE-002`), and native Workday has no `Correct Termination Date` API (`WD-OQ-004`).
  - *Option B (SupportFlo Canonical JSON REST `/v1/workday/*` Only)*: Matches `Design §8.1`/`§14.3` and runs effortlessly on `Advanced-REST-Client 6.5-R4.7` + `JSON Input`, **but** loses Workday SOAP `Terminate_Employee`, `Get_Workers`, `staffing/v7`, and Entra provisioning parity.
  - *Option C (Dual Surface — Recommended)*: Expose:
    1. **Core SupportFlo Canonical JSON REST API (`/v1/workday/...`)** clearly labeled `SIMULATOR_SPECIFIC` for SupportFlo UI/AutomationEdge friction-free execution, **plus**
    2. **Verified Native Workday Adapter Endpoints** (`GET /staffing/v7/workers/{ID}`, `GET /common/v1/workers/{ID}`, `businessProcess/v1` `/events` / `/eventSteps/{ID}/reassign` / `/cancel` / `/rescind`, `POST /wql/v1/data`, `POST /oauth2/token`, and core SOAP `v47.1` operations `Get_Workers`, `Terminate_Employee`, `Import_Terminate_Employee`, `Update_Workday_Account`, `Rescind_Business_Process` over raw HTTP POST XML) backed by a **single shared stateful domain engine**.
- **Benefits**: Zero lock-in; enables both rapid AutomationEdge REST integration and realistic Workday native/Entra connector testing against one source of truth.
- **Risks**: Slightly larger Stage 02 OpenAPI/SOAP surface definition; mitigated by a narrow, offboarding-scoped native endpoint subset (`WD-REQ-01`–`13`).
- **Remaining Approval Requirement**: Stage 02 Architecture & Contract Freeze sign-off.

### WD-DEC-002 (`WD-OQ-011`) — AutomationEdge Integration Architecture
- **Question**: What AE components execute Workday calls, and how is OAuth/SOAP handled?
- **Evidence**: Dedicated Workday connector is `NOT_FOUND_AFTER_RESEARCH` (`SRC-AE-001`–`004`). `Web Services Lookup` fails on complex Workday WSDLs (`SRC-AE-003`, `018`). Both Runtime Agents (`8.5.0 Build 12`) have `Advanced-REST-Client 6.5-R4.7`, `AE-Core 3.2-R4.7`, `OOTB-Plugin 13.3-R4.7`, and `Utility 7.6-R4.7` synced.
- **Recommended Option**: Standardize AE workflows on **`Advanced REST Client` + `FetchAECredentialDetails` + `JSON Input/Output` + `StartLoop`/`Delay` + `Try/Catch` + `SetWorkflowResult`**, accepting both standard `Bearer` client credentials and Workday `Authorization: ID <base64>` token flows. If SOAP XML parsing in AE Agents is tested later, document either syncing `XML 6.1-R4.7` to the Agent or parsing XML in `ScriptValuesMod`/`Janino`.
- **Remaining Approval Requirement**: Confirm whether EPD login should ever be checked for unindexed commercial packages (`SRC-AE-028`), or accept generic HTTP+JSON/XML as final AE strategy.

### WD-DEC-003 (`WD-OQ-003`) — Workday <-> Microsoft Entra Boundary
- **Question**: How should Workday interact with Microsoft Entra Simulator (`8030`)?
- **Evidence**: Microsoft's native Workday provisioning connector (`SRC-MSFT-001`–`006`) polls `Get_Workers` (`v21.1`/`v30.0+`) asynchronously, uses `WID` anchors, lacks `Last Day of Work` filtering, has APAC/ANZ termination lag, and skips Activity `34` / `T0` revalidation.
- **Recommended Option**: **Model B** as primary topology (Workday Simulator serves solely as HR Source of Truth; SupportFlo/AE orchestrates Entra Simulator containment after `Activity 51` revalidation). Optionally include a toggleable simulation scenario mimicking an asynchronous Entra provisioning job (`Model C` drift) solely for `T09`/`T25` reconciliation testing.
- **Remaining Approval Requirement**: Stage 02 sign-off on cross-simulator separation rules.

### WD-DEC-004 (`WD-OQ-005`) — Outbound Exit Events & Push vs Pull
- **Question**: How do SupportFlo/AE detect approved, modified, or rescinded exits?
- **Evidence**: Real Workday has no generic webhook API; push uses BP `Orchestration Service` (`SRC-WD-017`) or ~15-min scheduled Status-Change Orchestrations (`SRC-WD-018`), while pull uses `businessProcess/v1/events`, SOAP `Get_Workers` `Transaction_Log_Criteria_Data` (`SRC-WD-037`), `wql/v1`, or RaaS.
- **Recommended Option**: Support both **outbound webhook delivery** (representing Tenant Orchestrate / SupportFlo canonical intake with optional configurable `delivery_delay` & outage failure injection) AND **pollable event/transaction-log APIs** (`GET /businessProcess/v1/events`, `POST /wql/v1/data`, `Get_Workers`) so Activity `01` and reconciliation `WD-REQ-13` both work realistically.
- **Remaining Approval Requirement**: Stage 02 webhook payload & retry policy freeze.

### WD-DEC-005 (`WD-OQ-008`) — Synthetic `employment_id` Mapping
- **Question**: How does SupportFlo's `employment_id` (`EMPLOYMENT-10482-IN`) map to Workday's schema?
- **Evidence**: `GET /staffing/v7/workers/{ID}` returns `workerData` with `primaryJob` and `additionalJobs[]` (`GET /workers/{ID}/jobs` does **not** exist); `GET /jobs/{ID}` exposes `Position_ID` (`jobData`); `WID` is required by Entra (`SRC-MSFT-004`).
- **Recommended Option**: Store first-class Workday `Worker` (`wid`, `worker_id` / `employee_id`), `Worker_Status`, `Workday_Account`, and `Worker_Job[]` (`position_id`, `is_primary`, `job_status`), mapping SupportFlo canonical `employment_id` deterministically onto a stable `external_employment_id` alias linked 1:1 to `position_id` (preserving `WID` and `Employee_ID` untouched for native endpoints).
- **Remaining Approval Requirement**: Stage 02 DB schema approval.

### WD-DEC-006 (`WD-OQ-012`) — Effective Date & Timezone Mapping Policy
- **Question**: How do we reconcile Workday date-only `Termination_Date` (`YYYY-MM-DD`) with SupportFlo's UTC `effective_at` (`2026-12-11T12:30:00Z`)?
- **Evidence**: Workday persists date-only `Termination_Date` (worker becomes `Terminated` at `00:00:01` the next day in the employee's local timezone `SRC-WD-005`), whereas `Account_Expiration_Date` (`Human_Resources.Update_Workday_Account`) and REST `dateTimeZone` carry time + timezone (`SRC-WD-052`).
- **Recommended Option**: Store native Workday `termination_date` (`DATE`, date-only) + `last_day_of_work` (`DATE`) + `worker_timezone` (`IANA string`, e.g., `Asia/Kolkata`, `America/New_York`) alongside an explicit `Tenant Simulation Profile` rule computing `effective_at_utc` (`00:00:01` next day in `worker_timezone`, OR explicit prototype `exact_effective_at` timestamp when intra-day SupportFlo test scenarios `T05`/`T06` specify an exact minute `T0`).
- **Remaining Approval Requirement**: Stage 02 temporal & demo-clock policy approval.

### WD-DEC-007 (`WD-OQ-015`) — Bulk 500-Worker Exit Pattern
- **Question**: How should the 500 synthetic worker exits (`Design §18`) work without false synchronous completion?
- **Evidence**: Workday `batch/v1` caps at 375 subrequests / 25s and cannot call `Terminate_Employee`; bulk terminations use SOAP `Import_Terminate_Employee` returning `Import_Process_Reference` (`SRC-WD-044`, `063`), processed asynchronously per worker BP.
- **Recommended Option**: Support chunked bulk intake/seeding (`SIMULATOR_SPECIFIC` batch endpoint & CSV/JSON fixture loader + optional SOAP `Import_Terminate_Employee` job tracker) returning `202 Accepted` + `import_process_wid` with explicit per-worker BP progression and configurable processing delays/partial failures.
- **Remaining Approval Requirement**: Stage 02 scenario test contract approval.

### WD-DEC-008 (`WD-OQ-017`) — Technology Stack, Database & Ports
- **Question**: What runtime stack, persistence, and ports best match the workspace and Workday simulator requirements?
- **Evidence**: Phase 0 host (`Python 3.11.9`, `Node 22.20`, `Docker 29.8`, `PostgreSQL 16` port `5432`, `SQLite 3.45.1`); sibling simulators (`AmazonWebServices` `8000/3000`, `Azure` `8010/3010`, `M365` `8020/3020`, `Entra` `8030/3030` all use FastAPI + SQLAlchemy + Alembic + SQLite WAL + React/Vite TypeScript; `Intune` uses `5001`; AE Agents use `8100/8105/8118/8121`).
- **Recommended Option**: **Python `3.11` + FastAPI + SQLAlchemy `2.0` + Alembic** (with optional `lxml`/`defusedxml` for SOAP `v47.1`), **SQLite (`WAL`)** default with **PostgreSQL `16`** SQLAlchemy compatibility, **React + TypeScript + Vite** Admin/HR Portal UI, bound to **Backend `8040` / Frontend `3040`**.
- **Remaining Approval Requirement**: Stage 02 stack & containerization approval.
