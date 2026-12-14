# Microsoft Entra ID Simulator — Relational Database & State Model (`Phase 5.1 Corrected`)

> **Database Engine (`ENTRA_TECHNOLOGY_STACK_DECISION.md`)**: **SQLite `3.45+` (WAL Mode + `PRAGMA foreign_keys=ON` + `PRAGMA busy_timeout=5000` + `BEGIN IMMEDIATE` + single Uvicorn worker `--workers 1`)**, managed via **SQLAlchemy `2.0`** + **Alembic (`render_as_batch=True`)**. (PostgreSQL `16` remains configured fallback only if multi-process scaling is later required.)  
> **Entity Count Correction (`Phase 5.1 §9`)**: **`21` distinct relational tables** (`scenario_fixtures` and `fault_rules` cleanly separated).  
> **Ownership Boundary (`DEC-04`)**: Zero authoritative AD, M365, Purview, Intune, or native SaaS app-role tables, and zero candidate group/app-role tables (`ACT-19`–`22`) in initial P0 migrations.

---

## 1. Entity Relationship Diagram (`Mermaid — 21 Entities`)

```mermaid
erDiagram
    TENANTS ||--|| TENANT_CAPABILITY_PROFILES : "configures DEC-03"
    TENANTS ||--|| SCENARIO_CLOCKS : "owns logical clock"
    TENANTS ||--o{ SCENARIO_FIXTURES : "tracks seeds"
    TENANTS ||--o{ FAULT_RULES : "configures faults"
    TENANTS ||--o{ SIMULATOR_CLIENTS : "registers"
    TENANTS ||--o{ DIRECTORY_ROLE_DEFINITIONS : "defines"
    TENANTS ||--o{ USER_ACCOUNTS : "owns"
    TENANTS ||--o{ OPERATIONS : "tracks executions"
    TENANTS ||--o{ IDEMPOTENCY_RECORDS : "deduplicates"
    TENANTS ||--o{ EXCEPTION_RECORDS : "logs exceptions"
    TENANTS ||--o{ AUDIT_EVENTS : "emits immutable audit"

    SIMULATOR_CLIENTS ||--o{ OAUTH_ACCESS_TOKENS : "issues (tenant-scoped FK)"
    USER_ACCOUNTS ||--o{ USER_ALIASES : "has aliases (tenant-scoped FK)"
    USER_ACCOUNTS ||--o| GUEST_IDENTITY_METADATA : "guest meta (tenant-scoped FK)"
    USER_ACCOUNTS ||--o{ STANDING_ROLE_ASSIGNMENTS : "direct roles (tenant-scoped FK)"
    USER_ACCOUNTS ||--o{ ACTIVE_PIM_ASSIGNMENTS : "active PIM (tenant-scoped FK)"
    USER_ACCOUNTS ||--o{ ELIGIBLE_PIM_ASSIGNMENTS : "eligible PIM (tenant-scoped FK)"
    DIRECTORY_ROLE_DEFINITIONS ||--o{ STANDING_ROLE_ASSIGNMENTS : "defines (tenant FK)"
    DIRECTORY_ROLE_DEFINITIONS ||--o{ ACTIVE_PIM_ASSIGNMENTS : "defines (tenant FK)"
    DIRECTORY_ROLE_DEFINITIONS ||--o{ ELIGIBLE_PIM_ASSIGNMENTS : "defines (tenant FK)"
    USER_ACCOUNTS ||--o{ AUTHENTICATION_METHODS : "MFA factors (tenant-scoped FK)"
    USER_ACCOUNTS ||--o{ SESSION_REVOCATION_WATERMARKS : "cutoffs (tenant-scoped FK)"
    USER_ACCOUNTS ||--o{ SIGN_IN_TELEMETRY_EVENTS : "signIns (tenant-scoped FK)"
```

---

## 2. Complete Relational Schema (`21` Distinct Entities + Composite Tenant FKs)

All parent tables carry a composite unique key **`UQ(tenant_id, <entity_id>)`**, and every child entity enforces a **composite Foreign Key `(tenant_id, <parent_id>)`** with `PRAGMA foreign_keys = ON` verified on every SQLite session. Cross-tenant database links are prevented directly at the SQLite constraint layer, not solely in Python code. Timestamps use a UTC-normalized `UTCDateTime` `TypeDecorator` (ISO-8601 UTC / SQLite compatible) and structured maps use `JSON`.

### 2.1 Tenancy, Capabilities & Isolated Auth (`4` Tables)
| # | Table | PK & Composite Tenant FKs | Key Columns, Nullability & Types | Unique Constraints & Indexes | Lifecycle, Retention & Audit |
|---|---|---|---|---|---|
| `1` | **`tenants`** | PK `tenant_id (String(36))` | `slug (String(64) NOT NULL)`, `display_name (String(128) NOT NULL)`, `primary_domain (String(128) NOT NULL)`, `status (String(16) NOT NULL DEFAULT 'active')` | `UQ(slug)`, `UQ(primary_domain)` | Provisioned by scenario seed; cascading admin reset deletes synthetic run data only. |
| `2` | **`tenant_capability_profiles`** (`DEC-03`) | PK/FK `tenant_id` -> `tenants.tenant_id` (`ON DELETE CASCADE`) | `pim_directory_roles (Boolean NOT NULL DEFAULT 1)`, `sign_in_telemetry (Boolean NOT NULL DEFAULT 1)`, `audit_read (Boolean NOT NULL DEFAULT 1)`, `deleted_account_read (Boolean NOT NULL DEFAULT 1)`, `updated_at (UTCDateTime NOT NULL)` | `PK(tenant_id)` | Simulator capability gates (`DEC-03`); admin updates emit audit event. |
| `3` | **`simulator_clients`** | PK `client_pk (String(36))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `client_id (String(96) NOT NULL)`, `secret_hash (String(255) NOT NULL)`, `allowed_scopes (JSON NOT NULL)`, `status (String(16) NOT NULL DEFAULT 'active')`, `created_at (UTCDateTime NOT NULL)` | `UQ(client_id)`, **`UQ(tenant_id, client_pk)`**, `IX(tenant_id, status)` | Salted client secret hash (`simsec_...`); credential rotation replaces hash safely. |
| `4` | **`oauth_access_tokens`** | PK `token_id (String(36))`; Composite FK `(tenant_id, client_pk)` -> `simulator_clients` (`ON DELETE CASCADE`) | `token_hash (String(64) NOT NULL)`, `granted_scopes (JSON NOT NULL)`, `issued_at (UTCDateTime NOT NULL)`, `expires_at (UTCDateTime NOT NULL)`, `revoked_at (UTCDateTime NULL)` | `UQ(token_hash)`, `IX(tenant_id, expires_at)` | Opaque SHA-256 digest of `simtok_`; `ON DELETE CASCADE` on client revoke/reset. |

### 2.2 Identity, Aliases, Guest Metadata & Sessions (`4` Tables)
| # | Table | PK & Composite Tenant FKs | Key Columns, Nullability & Types | Unique Constraints & Indexes | Lifecycle, Retention & Audit |
|---|---|---|---|---|---|
| `5` | **`user_accounts`** | PK `account_id (String(36))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `worker_id (String(64) NULL)`, `user_principal_name (String(255) NOT NULL)`, `display_name (String(255) NOT NULL)`, `mail (String(255) NULL)`, `user_type (String(16) NOT NULL)` (`Member`/`Guest`), `on_premises_sync_enabled (Boolean NULL)`, `on_premises_immutable_id (String(128) NULL)`, `sign_in_allowed (Boolean NOT NULL DEFAULT 1)`, `sign_in_effective_at (UTCDateTime NULL)`, `sign_in_sessions_valid_from (UTCDateTime NOT NULL)`, `sessions_effective_at (UTCDateTime NULL)`, `lifecycle_state (String(24) NOT NULL DEFAULT 'active')`, `deleted_at (UTCDateTime NULL)`, `version (Integer NOT NULL DEFAULT 1)` | **`UQ(tenant_id, account_id)`**, `UQ(tenant_id, user_principal_name)` WHERE `lifecycle_state='active'`, `IX(tenant_id, worker_id)`, `IX(tenant_id, user_type, lifecycle_state)` | Soft-deleted retained `30` scenario days for `ACT-03` reconciliation; mutations increment `version` inside `BEGIN IMMEDIATE` & emit `audit_events`. |
| `6` | **`user_aliases`** | PK `alias_id (String(36))`; Composite FK `(tenant_id, account_id)` -> `user_accounts` (`ON DELETE CASCADE`) | `alias_type (String(32) NOT NULL)`, `alias_value (String(255) NOT NULL)` | `UQ(tenant_id, account_id, alias_type, alias_value)`, `IX(tenant_id, alias_value)` | Indexed alias correlation supporting `ACT-02` & decoy disambiguation. |
| `7` | **`guest_identity_metadata`** | PK `account_id (String(36))`; Composite FK `(tenant_id, account_id)` -> `user_accounts` (`ON DELETE CASCADE`) | `tenant_id (String(36) NOT NULL)`, `creation_type (String(32) NOT NULL DEFAULT 'Invitation')`, `external_user_state (String(24) NOT NULL)`, `external_state_changed_at (UTCDateTime NULL)`, `sponsor_worker_id (String(64) NULL)`, `home_tenant_domain (String(128) NOT NULL)` | `PK(account_id)`, `IX(tenant_id, sponsor_worker_id)` | Resource-tenant B2B metadata only (`home_tenant` sessions/creds never stored). |
| `8` | **`session_revocation_watermarks`** | PK `watermark_id (String(36))`; Composite FK `(tenant_id, account_id)` -> `user_accounts` (`ON DELETE CASCADE`); FK `(tenant_id, operation_id)` -> `operations` (`ON DELETE SET NULL` or explicit) | `cutoff_timestamp (UTCDateTime NOT NULL)`, `requested_at (UTCDateTime NOT NULL)`, `effective_at (UTCDateTime NOT NULL)`, `non_cae_residual_minutes (Integer NOT NULL DEFAULT 75)`, `b2b_home_unaffected (Boolean NOT NULL)` | `IX(tenant_id, account_id, requested_at)` | Append-only watermark history; individual session IDs never created (`unknown`). |

### 2.3 Directory Roles & Limited P0 PIM (`4` Tables — `DEC-03`)
| # | Table | PK & Composite Tenant FKs | Key Columns, Nullability & Types | Unique Constraints & Indexes | Lifecycle, Retention & Audit |
|---|---|---|---|---|---|
| `9` | **`directory_role_definitions`** | PK `role_definition_id (String(36))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `display_name (String(128) NOT NULL)`, `template_id (String(36) NOT NULL)`, `is_builtin (Boolean NOT NULL)`, `is_enabled (Boolean NOT NULL)`, `is_privileged (Boolean NOT NULL)` | **`UQ(tenant_id, role_definition_id)`**, `UQ(tenant_id, display_name)` | Seeded Entra directory roles (`Global Administrator`, etc.). |
| `10` | **`standing_role_assignments`** | PK `assignment_id (String(36))`; Composite FKs `(tenant_id, account_id)` -> `user_accounts` & `(tenant_id, role_definition_id)` -> `directory_role_definitions` (`ON DELETE CASCADE`) | `directory_scope_id (String(128) NOT NULL DEFAULT '/')`, `member_type (String(16) NOT NULL DEFAULT 'Direct')`, `status (String(24) NOT NULL DEFAULT 'Active')`, `effective_at (UTCDateTime NOT NULL)`, `revoked_at (UTCDateTime NULL)` | `UQ(tenant_id, assignment_id)`, `IX(tenant_id, account_id, status)` | Direct standing roles (`ACT-09`); `Group` member_type blocked from user-level delete. |
| `11` | **`active_pim_assignments`** (`ACT-10`) | PK `active_assignment_id (String(36))`; Composite FKs `(tenant_id, account_id)` & `(tenant_id, role_definition_id)` (`ON DELETE CASCADE`) | `directory_scope_id (String(128) NOT NULL DEFAULT '/')`, `assignment_type (String(16) NOT NULL)` (`Assigned`/`Activated`), `member_type (String(16) NOT NULL DEFAULT 'Direct')`, `start_at (UTCDateTime NULL)`, `end_at (UTCDateTime NULL)`, `status (String(24) NOT NULL DEFAULT 'Active')`, `revocation_justification (Text NULL)`, `effective_at (UTCDateTime NOT NULL)`, `revoked_at (UTCDateTime NULL)` | `UQ(tenant_id, active_assignment_id)`, `IX(tenant_id, account_id, status)` | Active/activated PIM roles; cleanly decoupled from Graph `scheduleInfo` uncertainty (`DEC-06`). |
| `12` | **`eligible_pim_assignments`** (`ACT-11`) | PK `eligible_assignment_id (String(36))`; Composite FKs `(tenant_id, account_id)` & `(tenant_id, role_definition_id)` (`ON DELETE CASCADE`) | `directory_scope_id (String(128) NOT NULL DEFAULT '/')`, `member_type (String(16) NOT NULL DEFAULT 'Direct')`, `start_at (UTCDateTime NOT NULL)`, `end_at (UTCDateTime NULL)`, `status (String(24) NOT NULL DEFAULT 'Eligible')`, `revocation_justification (Text NULL)`, `effective_at (UTCDateTime NOT NULL)`, `revoked_at (UTCDateTime NULL)` | `UQ(tenant_id, eligible_assignment_id)`, `IX(tenant_id, account_id, status)` | Separate JIT eligibility schedules (`ACT-11`). |

### 2.4 MFA Authentication Methods (`1` Table — `DEC-02`)
| # | Table | PK & Composite Tenant FKs | Key Columns, Nullability & Types | Unique Constraints & Indexes | Lifecycle, Retention & Audit |
|---|---|---|---|---|---|
| `13` | **`authentication_methods`** | PK `method_row_id (String(36))`; Composite FK `(tenant_id, account_id)` -> `user_accounts` (`ON DELETE CASCADE`) | `method_id (String(128) NOT NULL)`, `method_type (String(48) NOT NULL)`, `phone_type (String(24) NULL)`, `phone_number (String(48) NULL)`, `display_name (String(128) NULL)`, `model (String(128) NULL)`, **`is_default_azure_mfa (Boolean NOT NULL DEFAULT 0)`** (*hidden QA oracle!*), `status (String(24) NOT NULL DEFAULT 'Registered')`, `effective_at (UTCDateTime NOT NULL)`, `removed_at (UTCDateTime NULL)` | `UQ(tenant_id, account_id, method_id)` WHERE `status='Registered'`, `IX(tenant_id, account_id, method_type, status)` | Runtime `GET` strips `is_default_azure_mfa` (`GAP-06`); `DEC-02` checks inside `BEGIN IMMEDIATE` transaction. |

### 2.5 Operations, Idempotency, Exceptions, Audit, Telemetry & Scenarios (`8` Distinct Tables)
| # | Table | PK & Composite Tenant FKs | Key Columns, Nullability & Indexes | Purpose, Retention & Delete Rule |
|---|---|---|---|---|
| `14` | **`operations`** | PK `operation_id (String(64))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `execution_id`, `case_id`, `task_id`, `target_account_id`, `operation_type`, `status`, `outcome`, `message_code`, `error_provenance`, `error_payload (JSON NULL)`, `created_at`, `completed_at`, `observed_at`; **`UQ(tenant_id, operation_id)`**, `IX(tenant_id, case_id)` | Tracks §11.2 async/sync executions (`GET /v1/operations/{id}`). |
| `15` | **`idempotency_records`** | PK `id (String(36))`; Composite FK `(tenant_id, operation_id)` -> `operations` (`ON DELETE CASCADE`) | `idempotency_key (String(160))`, `http_method`, `route_path`, `request_hash (String(64))`, `response_status_code`, `response_body (JSON)`; **`UQ(tenant_id, idempotency_key, http_method, route_path)`** | Atomic replay cache guaranteeing duplicate calls & post-mutation timeouts return exact original envelope. |
| `16` | **`exception_records`** | PK `exception_id (String(64))`; Composite FKs `(tenant_id, account_id)` -> `user_accounts` (`ON DELETE CASCADE`) & `(tenant_id, operation_id)` -> `operations` | `exception_code`, `severity`, `detail`, `created_at`, `resolved_at`; `IX(tenant_id, account_id)` | Durable exception evidence (`DEC-02` default Azure MFA phone lock). |
| `17` | **`audit_events`** | PK `audit_event_id (String(36))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `actor_client_id`, `case_id`, `execution_id`, `request_id`, `operation_id`, `category`, `activity_name`, `target_type`, `target_id`, `result`, `result_reason`, `policy_decision_ref`, `error_provenance`, `before_state (JSON NULL)`, `after_state (JSON NULL)`, `scenario_timestamp`, `recorded_at`; `IX(tenant_id, scenario_timestamp)` | Append-only immutable table from runtime; scenario reset cleans only explicitly reset scenario unless audit preservation mode requested. |
| `18` | **`sign_in_telemetry_events`** | PK `signin_id (String(36))`; Composite FK `(tenant_id, account_id)` -> `user_accounts` (`ON DELETE CASCADE`) | `principal_name_logged (String(255))`, `app_display_name`, `ip_address`, `status_error_code (Integer)`, `failure_reason`, `created_at`; `IX(tenant_id, account_id, created_at)` | Historical telemetry (`sign_in_telemetry` gate `DEC-03`, lowercase guest home UPN). |
| `19` | **`scenario_clocks`** | PK/FK `tenant_id (String(36))` -> `tenants` (`ON DELETE CASCADE`) | `scenario_id (String(64))`, `clock_mode (String(16))`, `logical_now (UTCDateTime)`, `updated_at` | Deterministic logical time progression (`+notice`, `T0`, `+24h`, `+7d`, `+30d`). |
| `20` | **`scenario_fixtures`** | PK `fixture_id (String(36))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `scenario_id (String(64))`, `seed_version (String(64))`, `seeded_at (UTCDateTime)`, `active_lock (Boolean NOT NULL DEFAULT 0)`; `UQ(tenant_id, scenario_id)` | Tracks reproducible seed state (`rahul-mehta-v1`) & active-run reset protection (`§14.6`). |
| `21` | **`fault_rules`** | PK `rule_id (String(36))`; FK `tenant_id` -> `tenants` (`ON DELETE CASCADE`) | `scenario_id (String(64))`, `operation_name`, `target_account_id (String(36) NULL)`, `occurrence_no (Integer)`, `trigger_count (Integer NOT NULL DEFAULT 0)`, `fault_mode`, `retry_after_seconds (Integer NULL)`, `delay_seconds (Integer NULL)`, `is_active (Boolean NOT NULL DEFAULT 1)`; `IX(tenant_id, operation_name, is_active)` | Independent deterministic fault rules (§14.5) evaluated before domain execution. |

---

## 3. Alembic Migration Dependency Order & SQLite Concurrency Model

- **Vertical Migration Tiering** (implemented progressively in `DEV-01`..`DEV-09` using `alembic` `render_as_batch=True`):
  - **Tier 0 (`DEV-01` Core)**: `tenants`, `tenant_capability_profiles`, `scenario_clocks`, `scenario_fixtures`, `fault_rules` (plus `alembic_version`).
  - **Tier 1 (`DEV-02` Auth)**: `simulator_clients`, `oauth_access_tokens`.
  - **Tier 2 (`DEV-03` Identity)**: `user_accounts`, `user_aliases`, `guest_identity_metadata`.
  - **Tier 3 (`DEV-04`–`DEV-08` Operations & Subdomains)**: `operations`, `idempotency_records`, `session_revocation_watermarks`, `directory_role_definitions`, `standing_role_assignments`, `active_pim_assignments`, `eligible_pim_assignments`, `authentication_methods`, `exception_records`, `audit_events`, `sign_in_telemetry_events`.
- **SQLite Transaction Serialization**: Every mutating service call runs inside an explicit `BEGIN IMMEDIATE` SQLite transaction (upgrading immediately to write lock with `busy_timeout=5000` and bounded lock retry), ensuring atomic idempotency reservation, optimistic `version` update, and atomic audit emission in a single ACID commit.

---

## 4. Resource State Machines (`5` Entities)

| Domain Entity | States | Legal Transitions & Guards | Forbidden / Terminal Guarantees |
|---|---|---|---|
| **User / Guest** | `Active`, `SignInBlocked`, `GuestContained`, `SoftDeleted (<30d)` | `Active -> SignInBlocked` (`ACT-04`); `Guest Active -> GuestContained` (`ACT-17`, home untouched); `SoftDeleted` via fixture/admin S4 only | Runtime cannot soft-delete without `S4` (`POLICY_BLOCKED`). |
| **Sessions** | `ActiveBaseline`, `RevocationRequested`, `PropagationPending`, `CutoffWatermarkUpdated`, `VerifiedWatermark` *(live sessions = `unknown`)* | `ActiveBaseline -> RevocationRequested -> PropagationPending` (`effective_at > now`) `-> CutoffWatermarkUpdated -> VerifiedWatermark` | Never creates enumerated live session rows (`unknown` invariant). |
| **PIM & Standing** | Standing (`Active`/`Revoked`), Active PIM (`Active`/`RemovalRequested`/`Revoked`/`Partial`), Eligible PIM (`Eligible`/`RemovalRequested`/`Revoked`/`Partial`) | Direct/Active/Eligible -> `Revoked` via `POST .../entitlements/{eid}/remove` inside `BEGIN IMMEDIATE` | Group-inherited grants refused (`POLICY_BLOCKED`). |
| **Auth Methods** | `Registered`, `Removed`, `PolicyBlocked`, `PartiallyCompleted` | Non-default -> `Removed`; `mobile` w/ `alternateMobile` -> `PolicyBlocked`; Default Azure MFA phone -> `PolicyBlocked` + `exception_records` (`DEC-02`) | Default Azure MFA phone never removed via `ACT-14`. |
| **Operations** | `Accepted`, `Running`, `Completed`, `Failed`, `Retryable`, `UnknownOutcome`, `PartiallyCompleted` | Sync -> `Completed`; Delay -> `Accepted -> Completed`; Fault -> `Retryable`/`Failed`/`UnknownOutcome`; Partial MFA -> `PartiallyCompleted` | `Accepted` NEVER implies verified business state. |
