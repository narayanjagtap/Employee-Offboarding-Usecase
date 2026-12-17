# Workday Simulator — Implementation Scope Freeze

- **Date**: 2026-12-14
- **Status**: `ENGINEERING_SCOPE_FROZEN_FOR_STAGE_03` (an engineering decision taken by the implementing agent from the approved documents; it is **not** a stakeholder approval)
- **Inputs inspected**: `WORKDAY_COMPLETE_ACTION_INVENTORY.md`, `WORKDAY_API_SURFACE_AND_COMPATIBILITY_DECISION.md`, `WORKDAY_COMPLETE_API_CONTRACT.md`, `WORKDAY_SIMULATOR_OPENAPI.yaml`, `WORKDAY_DATA_MODEL_AND_STATE_MACHINE.md`, `WORKDAY_SIMULATOR_SECURITY_ARCHITECTURE.md`, `WORKDAY_PHASE2_DECISION_REGISTER.md`, `WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md`, `WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md`, SupportFlo design (`docs/source/…`), archived WSDLs (`v47.1`) and REST OAS files.

## 0. Missing Stage 02 documents (recorded deviation)

Six Stage 02 documents named in the Stage 02 brief were **never written**, because Stage 02 stopped at the user's status request: backend architecture, frontend UI specification, end-to-end workflow specification, test strategy, deployment architecture and the final blueprint. The decisions they would have held are taken here (§5–§8). The final developer guides written in Stage 03 replace them:
`WORKDAY_DEVELOPER_SETUP_GUIDE.md`, `WORKDAY_API_DEVELOPER_GUIDE.md`, `WORKDAY_END_TO_END_PROJECT_GUIDE.md`, `WORKDAY_TESTING_AND_VALIDATION_GUIDE.md` and `WORKDAY_DOCKER_DEPLOYMENT_GUIDE.md`.

## 1. Action inventory — authoritative counts

The counts were recomputed by script from the 64 rows of `WORKDAY_COMPLETE_ACTION_INVENTORY.md` §3–§8. Each action is counted **once**, under its **primary** class: the first class in the row's class column.

| Primary class | Count | Actions (`WD-ACT-…`) |
|---|---:|---|
| `P0_REQUIRED` | 38 | 002, 003, 004, 005, 006, 007, 010, 011, 012, 013, 014, 015, 016, 017, 018, 019, 020, 021, 022, 023, 024, 025, 026, 027, 028, 031, 032, 033, 037, 038, 039, 042, 043, 046, 047, 049, 052, 053 |
| `P0_SUPPORTING` | 16 | 001, 008, 009, 029, 030, 034, 036, 040, 044, 045, 048, 050, 051, 054, 055, 056 |
| `SIMULATOR_SPECIFIC` | 6 | 057, 058, 059, 061, 062, 063 |
| `TENANT_CONFIGURABLE` | 2 | 041, 060 |
| `FUTURE_ENHANCEMENT` | 2 | 035 (delegation), 064 (native `Hire_Employee` / `End_Additional_Job` / `Assign_Roles` / `Change_Job` SOAP) |
| `OUT_OF_SCOPE` | 0 | out-of-scope items are listed in inventory §8.1 and are not actions |
| **Total unique actions** | **64** | 38 + 16 + 6 + 2 + 2 = 64 |

Inventory §2 counted multi-class rows (for example `041` "TENANT_CONFIGURABLE + P0_REQUIRED") under every class they carry, so its columns do not sum to 64. That table is superseded by this one. Secondary classes are still honoured: for example, `041` is implemented to P0 standard.

**First release: 62 actions** (all except 035 and 064). **Excluded: 2**. No action appears twice; all 62 in-scope actions map to an implemented surface (see `WORKDAY_IMPLEMENTATION_PROGRESS.md`).

## 2. Implemented API allowlist

Only the operations below are implemented. Anything else in `WORKDAY_SIMULATOR_OPENAPI.yaml` that is not listed is **not built**, and the router returns 404/405 for it.

### 2.1 Runtime — OAuth (1)
`API-AUTH-01 POST /auth/v1/token`

### 2.2 Runtime — Canonical SupportFlo facade (11 + outbound webhook) — `SIMULATOR_SPECIFIC`
`API-CAN-01` … `API-CAN-11` exactly as the contract §5 describes; `API-CAN-WH-01` is delivered by the worker process.

### 2.3 Runtime — Native Workday REST (22) — archived OAS subset
- `staffing/v7`: `GET /workers`, `GET /workers/{ID}`, `GET /jobs`, `GET /jobs/{ID}` (no `/workers/{ID}/jobs`: jobs come back in `primaryJob` / `additionalJobs[]`).
- `common/v1`: `GET /workers/{ID}`, `GET /workers/{ID}/directReports`, `GET /supervisoryOrganizations/{ID}`.
- `businessProcess/v1`: the 13 operations in contract §6.3.
- `wql/v1`: `GET /data`, `POST /data` (restricted grammar, data source `allWorkers`).

### 2.4 Runtime — Native SOAP WWS `v47.1` (15 operations + WSDL)
| Service | Operations |
|---|---|
| Staffing | `Terminate_Employee`, `Import_Terminate_Employee`, `End_Contingent_Worker_Contract` |
| Human_Resources | `Get_Workers`, `Get_Workday_Account`, `Update_Workday_Account` |
| Integrations | `Get_Event_Detail`, `Cancel_Business_Process`, `Rescind_Business_Process`, `Reassign_Business_Process_Step`, `Approve_Business_Process`, `Deny_Business_Process`, `Send_Back_Business_Process`, `Get_Import_Processes`, `Get_Import_Process_Messages` |

`Approve_Business_Process`, `Deny_Business_Process` and `Send_Back_Business_Process` were added beyond the Stage 02 contract. They exist in `Integrations.wsdl`, have small request types (`Event_Reference` + comment, or step ID + comment), and give SOAP-only clients a route for actions 033/034.
**Not implemented**: `Get_Employee` and `Get_Contingent_Worker`. They exist in `Human_Resources.wsdl`, but they duplicate `Get_Workers`, have very large response types, and are not in the action inventory. They are listed in Known Limitations. A request for any operation outside the allowlist returns `SOAP-ENV:Client.validationError` with code `SIM-SOAP-UNSUPPORTED-OPERATION`.

### 2.5 Console (`/console/v1`) — browser plane
Implemented: `CON-01..03, 10, 11..13, 17..19 (19 = termination reasons, added for the termination form), 20..27, 30..36, 40..44, 50..56, 60..64 (64 = resume a paused import, added for the systemic-failure pause), 70..72, 80`; admin `A01..A07, A10..A13, A20..A29, A30..A32, A40..A44, A50..A52`.
**Dropped from the Stage 02 list**: `CON-14/15/16`. They are replaced by the `worker_id` / `target_ref` filters on `CON-21`, `CON-30` and `CON-80`, which removes three duplicate endpoints.

### 2.6 QA (7) and System
`API-QA-01..07` (disabled unless `WD_SIM_QA_API_ENABLED=true`). System: `/health`, `/health/live`, `/ready`, `/health/ready`, `/version`. The first four are aliases kept for the two naming styles in the briefs.

## 3. Requirement and test mapping checks

- 13 requirement groups `WD-REQ-01` … `WD-REQ-13` (traceability matrix) map to actions; the mapping is in `WORKDAY_REQUIREMENT_TO_TEST_TRACEABILITY.md`.
- SupportFlo acceptance IDs are used only as they appear in SupportFlo design §18.1 (`T01`–`T36`). Concurrent employment = **`T07`**; bulk exit = **`T22`**. The Phase 1 traceability matrix contains wrong T-ID references. The corrected mapping lives in the Stage 03 traceability document; no new T-IDs were invented. Simulator test IDs use the prefix `WDT-`.

## 4. Technology (verified in the environment on 2026-12-14)

| Component | Choice | Verified |
|---|---|---|
| Backend | Python 3.11.9 (`py -3.11`), FastAPI 0.115.6, Uvicorn 0.32.1 | yes |
| Validation | Pydantic 2.10.3, pydantic-settings 2.6.1 | yes |
| ORM / migrations | SQLAlchemy 2.0.36 (sync, psycopg 3.2.3), Alembic 1.14.0 | yes |
| XML | lxml 5.3.0. The archived WSDL-embedded XSDs compile in under 0.3 s each, so **requests and responses are validated against the real `v47.1` schema** | yes |
| Hashing / crypto | argon2-cffi 23.1.0, cryptography 44.0.0 | yes |
| Database | **PostgreSQL 16** (`postgres:16-alpine`, Docker) | image pulled |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS + React Router + TanStack Query (Node 22.20.0, npm 10.9.3) | yes |
| Tests | pytest, httpx (TestClient), jsonschema (native responses validated against the **archived Workday OAS schemas**), lxml XSD validation, Vitest + Testing Library, Playwright | — |
| Deployment | Docker Compose (Docker 29.8.0) | yes |

Deviation: React Hook Form, Zod and Radix (planned in Stage 02) are **not used**. The forms are small, so plain controlled components with local validation reduce dependencies. This is reversible.

## 5. Architecture (replaces the missing backend architecture document)

- **Modular monolith**: one FastAPI application (`backend/app`) and one PostgreSQL database. Layers: `api/` (thin routers per surface) → `services/` (domain logic, transactions) → `models/` (SQLAlchemy) + `schemas/` (Pydantic). Supporting packages: `soap/` (envelope parsing, XSD validation, XML builders, faults, WSDL subset), `security/` (OAuth, WS-Security, sessions, CSRF, RBAC, permissions registry), `core/` (config, DB, logging, errors, clock).
- All surfaces call the same services: `TerminationService`, `BusinessProcessEngine`, `WorkerService`, `AccountService`, `OutboxService`, `ImportService`, `ReconciliationService`, `AuditService`, `FaultService`, `ClockService`, `ScenarioService`.
- **Background worker**: `python -m app.worker`, using the same image and code. It claims jobs from the `jobs` table with `FOR UPDATE SKIP LOCKED` and handles import items, the temporal sweep, webhook deliveries, reconciliation runs and backups. There is no Redis.
- The prompt's module list (`persons`, `employments`, `approvals`, …) maps onto these services: persons are folded into workers (data model §3 #4); employments are `worker_jobs` with `employment_id`; approvals are BP steps. The mapping table is in the end-to-end project guide.

## 6. Database

PostgreSQL 16 in Docker; the host's native PostgreSQL service on 5432 is **not** used. Compose volume `workday_sim_pgdata`; host port `127.0.0.1:5440` (dev/test only). There are two roles: the owner role, used by migrations, and the app role, which has no `UPDATE/DELETE` on `audit_events`. Tests use the separate database `workday_sim_test` on the same container. This revises `WD-DEC-008`'s SQLite default. SQLite cannot provide `SKIP LOCKED` job claiming, concurrent writers from the API and worker processes, or row-level locking for BP transitions.

## 7. Authentication

Runtime: OAuth client credentials (`ID` and `Basic` schemes), opaque bearer tokens hashed at rest, ISU-mapped; SOAP accepts WS-Security UsernameToken (PasswordText) or a bearer token. Console: Argon2id passwords, server-side sessions, HttpOnly SameSite=Strict cookie, CSRF double-submit, roles per security architecture §6. QA: hashed API keys, disabled by default, created only through the CLI.

## 8. Ports and deployment (replaces the missing deployment document)

| Service | Port | Note |
|---|---|---|
| backend (runtime APIs, `/docs`) | `8040` | checked free |
| frontend (nginx, production-like; proxies `/api` → backend) | `3040` | checked free |
| frontend dev (Vite) | `3040` | use instead of the nginx container when developing the UI |
| postgres | `127.0.0.1:5440` | checked free; host 5432 is occupied by a native service and is left alone |

Sibling ports (8000/8010/8020/8030, 3000–3030, 5001, AE 8100/8105/8118/8121) and the volumes of the sibling simulators are not touched. Compose project name: `workday-simulator`.

## 9. Tenant-specific simulation defaults (demo profile `demo-enterprise`, not universal Workday defaults)

Termination BP: manager approval → HR Partner approval → HR Partner to-do → `Terminate User Account` service step (included; mode `SET_EXPIRATION`). Multiple jobs are enabled. Rescind and cancel are allowed. `Auto_Complete` is allowed. Event delivery is `IMMEDIATE`. SOAP dedupe on `wd-external-request-id` is off. Bulk chunk size is 25, with a systemic-failure pause after 5 consecutive systemic failures. SOAP `xsd:dateTime` output zone is `America/Los_Angeles`. Termination reasons are synthetic `TERM_*` IDs. RaaS is not offered (`raas_available=false`, informational).

## 10. Non-blocking limitations (carried to `WORKDAY_KNOWN_LIMITATIONS.md`)

1. Only the listed operations are built, and native responses contain only the fields the data model holds.
2. WQL is a restricted grammar with simulator-defined field names.
3. Workday's exact error message texts and some status descriptors are simulator-authored.
4. Workday timing of the `Terminate User Account` step for future-dated terminations is unverified; it is modelled as configurable.
5. A live AutomationEdge execution is not part of automated testing; a manual procedure is provided.
6. `Get_Workers` `User_Account_Data` carries only `User_Name`, per the XSD. This corrects contract §7.7, which listed `Account_Disabled` / `Account_Expiration_Date` there; those fields come from `Get_Workday_Account`.

## 11. Blockers

None. There is no API or data-model contradiction that cannot be resolved from the approved documents; the corrections above are recorded in `WORKDAY_IMPLEMENTATION_EXECUTION_LOG.md`.
