# Microsoft Entra ID Simulator — Phase 5 Architecture & Implementation Readiness Review

> **Review Scope**: Comprehensive quality and readiness audit of all Phase 5 architecture deliverables (`ENTRA_ARCHITECTURE_DESIGN.md`, `ENTRA_TECHNOLOGY_STACK_DECISION.md`, `ENTRA_DATA_MODEL.md`, `ENTRA_AUTHENTICATION_SECURITY_DESIGN.md`, `ENTRA_CANONICAL_API_DESIGN.md`, `ENTRA_CANONICAL_OPENAPI.yaml`, `ENTRA_DEPLOYMENT_OPERATIONS_DESIGN.md`, `ENTRA_IMPLEMENTATION_ROADMAP.md`) against SupportFlo business design, `DEC-01`–`DEC-06`, AutomationEdge environment evidence, and Microsoft Entra behavioral documentation.

---

## 1. Phase 5 Design Summary & Open Governance Checks

### Key Decisions & Technical Recommendations Recorded
- **`DEC-01` (Canonical Surface & Isolated Auth)**: Standardized canonical `{app}` path slug to **`entra`** (per SupportFlo §14.2 `profiles/entra/` `L808`), confirmed shared operation status at **`GET /v1/operations/{operation_id}`** (`§14.3 L866`), separated Microsoft Graph `v1.0` strictly as behavioral reference (`no Graph wire adapter`), and recommended **Isolated OAuth 2.0 Client Credentials with opaque `SHA-256`-hashed `simtok_` Bearer tokens** via `POST /v1/oauth/token` (`Pending formal approval`).
- **`DEC-02` (Default MFA Phone Refusal)**: Defined `PROJECT-CANONICAL` refusal behavior (`HTTP 409 Conflict`, `status: "POLICY_BLOCKED"`, `outcome: "exception"`, `message_code: "DEFAULT_MFA_PHONE_PROTECTED"`) creating an immutable `exception_records` entry while allowing other safe tasks (`disable`, `revoke-sessions`, PIM cleanup) to finish (`Pending product/security sign-off on exact refusal payload & SLA`).
- **`DEC-03` (Limited P0 PIM & Capability Profile)**: Scoped PIM solely to standing, active PIM, and eligible PIM directory roles (`zero PIM for Groups / full P2 emulation`) and designed a configurable **`tenant_capability_profiles`** model (`pim_directory_roles`, `sign_in_telemetry`, `audit_read`, `deleted_account_read`) avoiding full Microsoft SKU emulation (`Pending formal sign-off on default/disabled fixtures`).
- **`DEC-04` (Separate Ownership)**: Zero duplicated AD, M365, Purview, Intune, or SaaS app-role tables in SQLite (or Postgres fallback); candidate actions `ACT-19`–`22` excluded from initial P0 migrations/routes.
- **`DEC-05` (Deferred Live AutomationEdge Gate)**: Preserved `Process Studio 8.4.0/8.5.0`, `Runtime Agents 8.5.0 b12`, and `ARC 6.5-R4.7` limits; proposed milestone deadline **`Before Final Simulator Release Acceptance`** (`[TBD target date awaiting formal approval]`) for Integration A execution logs (`Integration B` contingent on vendor Engine REST specs).
- **`DEC-06` (Honest Safe Outcomes, `beta` Exclusion & `ACT-10`)**: Preserved `GET .../sessions -> unknown`, excluded `ACT-23` `beta` Hybrid SOA from initial P0, and specified a clean `PROJECT-CANONICAL` `POST .../entitlements/{eid}/remove` contract for `ACT-10` **without** importing Graph's unverified `scheduleInfo` object (retaining `PARTIALLY VERIFIED` on the Graph reference note).

### Accepted Limitations Carried Forward Safely
1. Microsoft Graph `v1.0` hides whether a phone factor is the user's default Azure MFA method until deletion refuses (`GAP-06`).
2. Individual Entra sessions remain unobservable (`unknown`), non-CAE access tokens survive `60–90` min, and B2B home-tenant sessions are unaffected by resource-tenant `revoke-sessions`.
3. `ARC 6.5-R4.7` lacks cross-step OAuth caching and `Retry-After` parsing; workflows acquire tokens once and inspect `ArcResponseHeaders` explicitly.
4. Host environment currently has Python `3.11.9` (`fastapi`, `pydantic`, `sqlalchemy`, `pytest`, `httpx`, `pyyaml`) and `docker.exe`, while `alembic` and `newman` must be included via container/venv `requirements.txt` or `npx newman` (`NOT preinstalled globally`).

---

## 2. Domain-by-Domain Readiness Assessment (`Part 11 §35`)

| Readiness Dimension | Status | Evidence & Rationale | Remaining Conditional Approval |
|---|---|---|---|
| **1. Architecture Readiness** | **`READY`** | Modular monolith (`entra-sim-api` + SQLite `3.45+` WAL) cleanly separates API, Auth/Tenant, Identity, Session, PIM/Roles, MFA, Operations/Idempotency, Audit, Admin & QA planes (`ENTRA_ARCHITECTURE_DESIGN.md`). | None blocking `DEV-01` scaffolding |
| **2. Technology Selection Readiness** | **`READY`** | Empirical SQLite vs. Postgres benchmark (`sqlite_concurrency_eval.py`) confirmed Python `3.11` / FastAPI / **SQLite `3.45+` WAL + `BEGIN IMMEDIATE` (`--workers 1`)** / SQLAlchemy `2.0` / Alembic (`render_as_batch=True`) / Pydantic `v2` / Docker on port `8030` (`PostgreSQL 16` fallback retained). | Standard Phase 6 kickoff ratification |
| **3. Canonical API Schema Readiness** | **`CONDITIONAL`** | SupportFlo §14.3 baseline routes verified and all missing schemas (`PIM`, `MFA`, `deleted`, `audit`, `sign-ins`, `auth`) completed in `ENTRA_CANONICAL_API_DESIGN.md` & valid OpenAPI `3.1.0` (`ENTRA_CANONICAL_OPENAPI.yaml`). | Lead approval of `PROVISIONAL` (`x-provisional: true`) `PROJECT-CANONICAL` schemas & `entra` slug (`DEC-01`), plus `DEC-02` refusal payload |
| **4. Authentication Readiness** | **`CONDITIONAL`** | Three options evaluated across `11` criteria; `POST /v1/oauth/token` opaque SHA-256-hashed Bearer mechanism selected as recommended design matching `ARC 6.5-R4.7` (`ENTRA_AUTHENTICATION_SECURITY_DESIGN.md`). | Stakeholder sign-off on recommended isolated OAuth design (`DEC-01`) |
| **5. Database Design Readiness** | **`READY`** | All **`21`** SQLite relational entities (`scenario_fixtures` & `fault_rules` separated) specified with composite `(tenant_id, ...)` FKs (`PRAGMA foreign_keys=ON`), partial unique indexes, ER diagram, zero sibling duplication (`DEC-04`), and `5` state machines (`ENTRA_DATA_MODEL.md`). | Capability flags (`DEC-03`) confirmation for default/disabled tenant fixtures |
| **6. Security Readiness** | **`READY`** | Strict non-prod guardrails, DB-enforced tenant isolation (body `tenant_id` never trusted), salted client secrets, hashed tokens, secret log redaction, and Admin/QA key separation (`ENTRA_AUTHENTICATION_SECURITY_DESIGN.md`, `ENTRA_DEPLOYMENT_OPERATIONS_DESIGN.md`). | Confirmation of `DEC-02` exception policy details |
| **7. Deployment Readiness** | **`READY`** | Independent container topology on non-conflicting port `8030` (AWS=`8000`, Azure=`8010`, M365=`8020`), `.env.example` inventory, `alembic upgrade head`, volume backup/restore & runbook defined (`ENTRA_DEPLOYMENT_OPERATIONS_DESIGN.md`). | None |
| **8. Testing Readiness** | **`READY`** | All `33` acceptance scenarios (`TST-01`–`33`) mapped across unit, API, security, concurrency, fault, restart persistence, and collection tests executable offline without real MSFT/AE credentials (`ENTRA_IMPLEMENTATION_ROADMAP.md`). | Integration-stage AE test run covered separately below |
| **9. Integration Readiness** | **`DEFERRED (`DEC-05`)`** | `Integration A` (`ARC 6.5-R4.7` -> Canonical API) & `Integration B` (`/aeengine/rest/*`) safely deferred until integration stage per `DEC-05`; installed version constraints preserved cleanly. | Approval of milestone-based evidence deadline (`Before Release Acceptance`) + AE sandbox access later |

---

## 3. Overall Final Phase 5 Readiness Recommendation

### Verdict: **`READY WITH LIMITED PRE-IMPLEMENTATION APPROVALS`**

**Why this verdict is strictly accurate**:
- **Engineering foundations are complete and unambiguous**: Architecture, stack, `21`-table SQLite WAL schema, transaction/concurrency/idempotency design, deployment topology, OpenAPI `3.1.0` spec, security isolation, and the 10-task roadmap (`DEV-01`–`DEV-10`) are ready for Phase 6 execution (`DEV-01` foundation can start cleanly).
- **Why not unqualified `READY TO START DEVELOPMENT` across all tasks**: Specific formal stakeholder ratifications under `DEC-01`–`DEC-06` are explicitly required before locking production contracts in `DEV-02`–`DEV-08` — namely formal approval of the recommended opaque Bearer `POST /v1/oauth/token` mechanism (`DEC-01`), `PROJECT-CANONICAL` provisional extension schemas (PIM/MFA/deleted/audit) & `entra` slug, `409 POLICY_BLOCKED` default-phone refusal SLA (`DEC-02`), `tenant_capability_profiles` default vs disabled test toggle (`DEC-03`), confirmation that `ACT-19`–`22` stay excluded from P0 (`DEC-04`), and formal milestone deadline sign-off for deferred live AutomationEdge testing (`DEC-05`).
