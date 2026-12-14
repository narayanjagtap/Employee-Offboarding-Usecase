# Microsoft Entra ID Simulator — System Architecture Design (`Phase 5`)

> **Scope & Design Boundary**: Architectural blueprint for an independent **SupportFlo Canonical Microsoft Entra ID Simulator** (`{app} = entra`, SupportFlo §14.2 `L808`, §14.3 `L853–866`), incorporating `DEC-01`–`DEC-06` ([ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md)).  
> **Guardrails**: Reproduces selected Entra P0 offboarding business behaviors through canonical REST interfaces (`NOT` a Microsoft Graph wire clone and `NOT` a full Entra ID / IGA platform). Excludes candidate Group/AppRole mutations (`ACT-19`–`22`), `S4` deletions (`ACT-18`, `24`), and `beta` Hybrid SOA (`ACT-23`) from confirmed initial P0 runtime routes.

---

## 1. Architecture Pattern Evaluation (`Part 3 §7`)

| Candidate Architecture | Independent Deployment | Transactional State & Concurrency | Auth / Tenant & Admin Separation | Operational Complexity (Local Windows & Docker) | Evaluation Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Option 1: Modular Monolithic API Service (`entra-sim-api`, `--workers 1`) + SQLite WAL Database** | **Yes** — single container (`entra-sim-api`, host port `8030`) with isolated Docker network `entra_sim_net` and persistent `/data/db` volume | **Verified (`sqlite_concurrency_eval.py`)** — ACID writes via `BEGIN IMMEDIATE` + `WAL` + `busy_timeout=5000` + `PRAGMA foreign_keys=ON` (`16` threads passed cleanly; Postgres fallback retained) | **Clean** — separate FastAPI router trees (`/v1/oauth/token`, `/v1/apps/entra/...`, `/v1/operations/...`, `/_admin/...`, `/_qa/...`) with independent auth dependencies | **Lowest** — zero separate DB container needed locally/Docker (`--workers 1` enforced), simple `pytest` & `sqlite3.backup()` | **SELECTED** |
| **Option 2: Multiple Microservices** (Auth svc, Users svc, PIM svc, MFA svc, Audit svc) | Over-fragmented (`6+` containers) | Cross-service sagas / distributed transactions needed to keep mutation + idempotency + audit atomic | Complex mTLS/service-to-service token forwarding | **High** — unjustifiable overhead for `18` P0 actions and synthetic fixtures | **Rejected** (violates simplicity / maintainability) |
| **Option 3: Separate Runtime API Service + Dedicated External Admin Service sharing One DB** | Moderate (`3` containers) | Shared DB migrations across two codebases create schema coupling & drift risk | Marginally stronger OS-level process split, but network-plane / dependency isolation inside Option 1 achieves equivalent admin/QA segregation cleanly | **Medium** — extra deployment unit & duplicated SQLAlchemy model packaging unless UI/traffic demands it | **Deferred** (can extract `/_admin` & `/_qa` later via existing module boundary if ever needed) |

**Selected Architecture**: **Modular Monolith (`entra-sim-api`, `--workers 1`) backed by SQLite `3.45+` WAL (`ms_entra_simulator.db` / `entra_simulator.db` on `/data/db`)**, isolating internal domain boundaries cleanly inside `backend/app/` while communicating exclusively over HTTP REST (`port 8030`). PostgreSQL `16` remains documented as an optional multi-process fallback. No separate large UI is created.

---

## 2. Internal Module Structure & Responsibilities

```text
MicrosoftEntraID/                     # Independent repository root (outside sibling simulators)
  compose.yaml                        # entra-sim-api (8030, --workers 1) + /data SQLite WAL volume
  .env.example                        # Isolated non-prod environment template
  backend/
    alembic/                          # Deterministic relational migrations
    app/
      main.py                         # App factory, lifespan, correlation middleware, router mounting
      core/
        config.py                     # Pydantic Settings (no hardcoded secrets, non-prod guards)
        database.py                   # SQLAlchemy 2.0 engine, session scope, retryable deadlock helpers
        logging.py                    # Structured JSON logger with token/secret/PII redaction
        clock.py                      # Scenario/Demo logical clock service (UTC real vs scenario time)
        security.py                   # SHA-256 token/secret hashing, constant-time compare, Admin key guard
        errors.py                     # SupportFlo §11.2 / canonical error builder & provenance mapping
        faults.py                     # §14.5 deterministic fault injector (HTTP_503, 429, CONFLICT, lag, no-op)
      api/
        dependencies.py               # Auth context, TenantContext extractor, capability-profile gate
        auth/token.py                 # Isolated OAuth 2.0 Client Credentials token endpoint (/v1/oauth/token)
        runtime/
          accounts.py                 # ACT-01, 02, 03(prov), 04, 05, 06, 16, 17, 25(prov)
          entitlements.py             # ACT-07, 08, 09, 10, 11, 12 (standing, active PIM, eligible PIM)
          auth_methods.py             # ACT-13, 14, 15 (method-specific MFA routes — provisional)
          operations.py               # GET /v1/operations/{operation_id} shared status endpoint
        admin/router.py               # /_admin/... seeding, scenario reset, demo clock, fault rules
        qa/router.py                  # /_qa/... fixture-truth inspection oracle (blocked to runtime tokens)
      domains/                        # Pure business state machines & domain services (zero FastAPI HTTP coupling)
        tenant_context.py             # Capability profile enforcement (DEC-03 flags) & tenant boundary checks
        identity_service.py           # User/Guest lifecycle, decoy isolation, hybrid sync hazard, deleted check
        session_service.py            # Disable vs revoke-sessions watermark, honest `unknown` live sessions
        pim_role_service.py           # Standing role, active PIM, eligible PIM state machines & removal
        mfa_service.py                # Phone mobile/alternateMobile dependency, default Azure MFA refusal (DEC-02)
        operation_service.py          # Async/sync §11.2 operation lifecycle, idempotency_key dedup, lock/retry
        audit_service.py              # Immutable before/after audit records & synthetic sign-in telemetry
        fixture_service.py            # Reproducible Rahul Mehta / EMP-10482 & decoy EMP-10483 seed/reset
      models/                         # SQLAlchemy 2.0 ORM tables (strictly Entra-owned state only)
      schemas/                        # Pydantic v2 canonical request/response schemas & §11.2 envelopes
    tests/                            # unit/, api/, integration/, security/, concurrency/, postman/
```

### Mandatory Separation of Concerns (`Part 3 §7`)
1. **API Layer (`api/`)**: Thin route handlers extracting `TenantContext`, validating Pydantic inputs, catching domain exceptions into canonical HTTP statuses, and returning §11.2/canonical responses. Zero SQL or domain logic in routers.
2. **Authentication & Tenant Context (`api/auth/`, `api/dependencies.py`, `domains/tenant_context.py`)**: Resolves `tenant_id` **exclusively** from the validated Bearer token's database-bound client registration—never trusting caller-supplied JSON `tenant_id` without strict equality enforcement (`§16`). Enforces capability profile gates (`DEC-03`).
3. **Domain Layer (`domains/`)**: Houses independent state machines for Identity/Guest (`identity_service`), Session Watermarks (`session_service`), Directory Roles & Limited P0 PIM (`pim_role_service`), Method-Specific MFA (`mfa_service`), Idempotent Operations (`operation_service`), and Audit (`audit_service`). Zero duplicated state from AD, M365, Purview, Intune, or SaaS apps (`DEC-04`).
4. **Administrative & QA Planes (`api/admin/`, `api/qa/`)**: Completely separate path prefixes (`/_admin/...`, `/_qa/...`) and independent admin/QA credentials (`X-Admin-Api-Key` / `X-QA-Oracle-Key`), **never** accepting runtime simulator OAuth tokens.

---

## 3. System Context & Internal Component Architecture Diagrams

### 3.1 System & Integration Boundaries (`DEC-01`, `DEC-04`, `DEC-05`)

```mermaid
flowchart LR
    SF["SupportFlo Orchestrator"] -->|"Integration B (Deferred: DEC-05)"| AE["AutomationEdge Server / Agent 8.5.0 (ARC 6.5-R4.7)"]
    SF -.->|"Optional Direct Canonical Test Adapter"| CAN["Canonical Simulator API (/v1/apps/entra/... & /v1/operations/...)"]
    AE -->|"Integration A (Deferred Live: DEC-05) - Canonical HTTP Only"| CAN
    AE -->|"Isolated Auth (DEC-01)"| AUTH["Isolated Token Endpoint (/v1/oauth/token)"]
    QA["QA Runner / Scenario Console"] -->|"Admin & QA Credentials Only"| ADM["Admin / QA Plane (/_admin & /_qa)"]

    subgraph ENTRA_SIM["Entra ID Simulator Service (Modular Monolith - Port 8030)"]
        AUTH
        CAN
        ADM
        DOM["Domain State Machines (Identity, Session, PIM, MFA, Operation, Audit)"]
        CAN --> DOM
        ADM --> DOM
    end

    DOM --> DB[("SQLite 3.45+ WAL + BEGIN IMMEDIATE (/data/db/entra_simulator.db)")]

    SIB_M365["M365 & Purview Simulator (Port 8020)"]
    SIB_AD["AD / AWS (8000) / Azure (8010)"]
    ENTRA_SIM -.->|"Zero Shared DB / Zero Duplicated State (DEC-04)"| SIB_M365
```

### 3.2 Request Execution, Fault Injection & Verification Flow

```mermaid
sequenceDiagram
    autonumber
    participant Client as AutomationEdge ARC / SupportFlo
    participant Auth as Auth & Tenant Guard
    participant Ops as Idempotency & Fault Filter
    participant Dom as Entra Domain Service (Tx)
    participant DB as SQLite 3.45+ (WAL + BEGIN IMMEDIATE)

    Client->>Auth: POST /v1/apps/entra/accounts/{id}/disable (Bearer token + idempotency_key)
    Auth->>DB: Lookup SHA-256 token hash -> active tenant_id & scopes
    Auth-->>Client: 401/403 PERMISSION_DENIED if invalid token, wrong tenant, or missing scope
    Auth->>Ops: Forward verified TenantContext
    Ops->>DB: Check fault_rules (§14.5) matching app/operation/target/occurrence
    alt Fault Rule Active (e.g. HTTP_503 / 429 Retry-After / CONFLICT / timeout_after_mutation)
        Ops-->>Client: Controlled fault response (or commit DB first on timeout_after_mutation)
    else Normal Execution
        Ops->>DB: BEGIN IMMEDIATE -> Check idempotency_records(tenant_id, key)
        alt Duplicate Idempotency Key
            DB-->>Ops: Return stored original canonical response (no duplicate mutation!)
        else New Execution
            Ops->>Dom: Check optimistic version & update under serialized write lock
            Dom->>DB: Validate state & update sign_in_allowed=false (+ optional delayed_until clock)
            Dom->>DB: Insert operation_record + audit_event (before/after JSON) + idempotency_record
            Dom->>DB: COMMIT TX
            Ops-->>Client: 200 OK / 202 ACCEPTED (§11.2 envelope: COMPLETED or ACCEPTED)
        end
    end
    Note over Client,DB: Independent Verification Required Regardless of Write Ack
    Client->>Auth: GET /v1/apps/entra/accounts/{id} (verify.get_state)
    Auth->>DB: Read persisted current account state (respecting scenario clock & delayed_until)
    DB-->>Client: 200 OK {sign_in_allowed: false, observed_at, ...}
```

---

## 4. Key Architectural Invariants Preserved From Phases 1–4.3.1

1. **Non-Wire Compatibility Discipline (`DEC-01`)**: Zero `/v1.0/users` or `/roleManagement/...` routes are mounted unless a future formal change request approves a Graph adapter; canonical routes (`{app}=entra`) reflect SupportFlo §14.3 and `PROJECT-CANONICAL` extensions cleanly.
2. **Honest Partial & Unknown Outcomes (`DEC-02`, `DEC-06`)**:
   - `GET /v1/apps/entra/accounts/{account_id}/sessions` returns explicit **`unknown`** (`observable: false`) for individual Entra live sessions alongside the `sign_in_sessions_valid_from` cutoff watermark (`L856`).
   - Deleting a seeded default Azure MFA phone refuses mutation with HTTP `409 Conflict` / canonical **`POLICY_BLOCKED`** + creates an explicit exception record, leaving safe non-phone operations unaffected (`DEC-02`).
   - `ENTRA-ACT-10` uses a clean project-canonical active-PIM removal payload without importing Microsoft Graph's unverified `scheduleInfo` field (`DEC-06`), while traceability metadata documents the Graph wire caveat (`PARTIALLY VERIFIED`).
3. **Separate Sibling Ownership (`DEC-04`)**: No M365 mailbox/license tables, no Purview legal hold tables, no Intune device tables, no on-prem AD OU/GPO tables, and no authoritative native SaaS application role tables exist inside the Entra simulator SQLite database. Candidate operations (`ACT-19`–`22`) stay outside active P0 mutation routers until ratified.
4. **Delayed Propagation & Audit Separation**: Delayed propagation works via timestamp gating (`effective_at` vs scenario clock) backed by durable database state—so simulator restarts (`ENTRA-TST-28`) preserve exact committed mutations, and audit records (`audit_events`) never masquerade as live entity state.
