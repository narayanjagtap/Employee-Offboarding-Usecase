# Microsoft Entra ID Simulator — Development Progress & Action Status Ledger

> **Final Execution Status**: **`DEV-01` through `DEV-10` + Frontend Portal/Admin Console COMPLETE (`27/27 pytest` passed + `5/5 Vitest` passed + `4/4 Playwright UI E2E suites (ENTRA-UI-TST-01..38)` passed + `48/48` live Docker `newman 6.2.3` & Python HTTPX requests passed + `docker compose restart` persistence & SQLite WAL hot-backup `integrity_check=ok`)**. Live AutomationEdge workflow execution remains **`AUTOMATIONEDGE_TEST_PENDING` (`DEC-05`)**.

---

## 1. Execution Status Summary
- **Runtime Environment**: Python `3.11.9` (`backend/.venv`), SQLite `3.45.1` (WAL + `PRAGMA foreign_keys=ON` + `BEGIN IMMEDIATE` + `--workers 1`), Docker Engine `29.8.0` / Compose `v5.5.1`.
- **Database Decision (`Part C §8`)**: **SQLite `3.45+`** empirically verified (`16`-thread race `163.7ms`, 16-thread FastAPI idempotency convergence verified in `test_dev09_admin_concurrency.py`, online `sqlite3.Connection.backup()` `integrity_check=ok` verified both in pytest & live Docker container).
- **Schema & Migrations (`7` Vertical Alembic Revisions)**: `0001_initial_foundation` -> `0002_isolated_auth` -> `0003_identity_domain` -> `0004_operations_sessions` -> `0005_roles_pim` -> `0006_mfa_exceptions` -> `0007_audit_telemetry` (`21` tables, composite tenant FKs).
- **OpenAPI `3.1.0` Parity**: Live FastAPI `/openapi.json` matches all `21` documented paths and `operationId`s in [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml).
- **Docker & Persistence**: Built `entra-sim-api` on `127.0.0.1:8030`, passed `/ready`, passed `26/26` Postman HTTPX contract requests, survived `docker compose restart` cleanly with persisted offboarding state, verified online SQLite backup inside `/data/backups/`, and stopped cleanly (`docker compose down`).

---

## 2. Confirmed P0 Action Status Ledger (`18` Actions — All Verified via Automated Tests)

| Action ID | Logical Operation | Final Runtime Status | Test & Verification Evidence |
|---|---|---|---|
| `ENTRA-ACT-01` | Resolve Account Detail (`GET .../accounts/{id}`) | `VERIFIED (TEST)` | `test_dev03_identity.py`, `test_dev10_e2e_and_contract_parity.py`, Postman `04` (UUID & URL-encoded `%23EXT%23`) |
| `ENTRA-ACT-02` | Discover & Correlate Accounts (`GET .../accounts`) | `VERIFIED (TEST)` | `test_dev03_identity.py` (`worker_id`, alias `rmehta`, cursor pagination, `EMP-10483` decoy excluded) |
| `ENTRA-ACT-03` | Soft-Deleted Account Read (`?lifecycle_state=soft_deleted`) | `VERIFIED (TEST)` | `test_dev03_identity.py` (`30`-day scenario retention window & `403 CAPABILITY_DISABLED` gate) |
| `ENTRA-ACT-04` | Block Cloud Sign-In (`POST .../disable`) | `VERIFIED (TEST)` | `test_dev04_containment.py`, `test_dev09_admin_concurrency.py`, `test_dev10` (idempotent, `DELAY_PROPAGATION`, decoy guard) |
| `ENTRA-ACT-05` | Revoke Supported Sessions (`POST .../revoke-sessions`) | `VERIFIED (TEST)` | `test_dev04_containment.py`, `test_dev10` (watermark reset, `60–90` min / `~75` min avg non-CAE & separate CAE caveats, `SUCCESS_NO_MUTATION` caught) |
| `ENTRA-ACT-06` | Verify Account & Session Watermark (`GET .../accounts/{id}` & `/sessions`) | `VERIFIED (TEST)` | `test_dev04_containment.py`, Postman `07` (`observable=false`, `live_sessions_status="unknown"`, watermark propagation) |
| `ENTRA-ACT-07` | Discover Standing & Active PIM Roles (`GET .../entitlements`) | `VERIFIED (TEST)` | `test_dev05_roles_pim.py` (standing direct, group-inherited, and activated PIM distinguished) |
| `ENTRA-ACT-08` | Discover Eligible PIM Roles (`GET .../entitlements?assignment_kind=eligible_pim_directory_role`) | `VERIFIED (TEST)` | `test_dev05_roles_pim.py` (eligible PIM list & `pim_directory_roles=false` `403` denial) |
| `ENTRA-ACT-09` | Revoke Direct Standing Role (`POST .../entitlements/{eid}/remove`) | `VERIFIED (TEST)` | `test_dev05_roles_pim.py` (`Direct` revoked; `Group`-inherited blocked `409 POLICY_BLOCKED`) |
| `ENTRA-ACT-10` | Revoke Active/Activated PIM Role (`POST .../entitlements/{eid}/remove`) | `VERIFIED (TEST)` | `test_dev05_roles_pim.py` (`scheduleInfo` rejected `400`; `PARTIALLY VERIFIED` Graph wire note preserved per `DEC-06`) |
| `ENTRA-ACT-11` | Revoke Eligible PIM Role (`POST .../entitlements/{eid}/remove`) | `VERIFIED (TEST)` | `test_dev05_roles_pim.py` (revoked independently from active PIM + `ALREADY_IN_DESIRED_STATE`) |
| `ENTRA-ACT-12` | Verify Privilege Removal (`GET .../entitlements`) | `VERIFIED (TEST)` | `test_dev05_roles_pim.py`, `test_dev10` (zero direct/active/eligible remaining; Decoy standing role untouched) |
| `ENTRA-ACT-13` | Discover MFA Methods (`GET .../auth-methods`) | `VERIFIED (TEST)` | `test_dev06_mfa.py` (`is_default_azure_mfa` omitted; arbitrary query params rejected `400 unsupported`) |
| `ENTRA-ACT-14` | Update / Remove MFA Methods (`PATCH`/`POST .../auth-methods/{mid}/remove`) | `VERIFIED (TEST)` | `test_dev06_mfa.py`, Postman `12`–`13` (`alternateMobile` order, Path A `PATCH`, `400 unsupported`, **`409 DEFAULT_MFA_PHONE_PROTECTED` `DEC-02`**) |
| `ENTRA-ACT-15` | Verify MFA State & Exceptions (`GET .../auth-methods`) | `VERIFIED (TEST)` | `test_dev06_mfa.py`, `test_dev10` (preserves default phone + `ExceptionRecord` durable partial state) |
| `ENTRA-ACT-16` | Discover Associated Guest Accounts (`GET .../accounts?account_type=Guest`) | `VERIFIED (TEST)` | `test_dev03_identity.py`, `test_dev10` (`#EXT#` B2B guest correlated with `external_home_authority_managed=False`) |
| `ENTRA-ACT-17` | Non-Destructive Guest Containment (`POST .../disable`) | `VERIFIED (TEST)` | `test_dev04_containment.py`, Postman `08` (resource-tenant disabled, `lifecycle_state="active"`, home tenant untouched, S4 delete excluded) |
| `ENTRA-ACT-25` | Audit Events & Sign-In Telemetry (`GET /audit-events` & `/sign-ins`) | `VERIFIED (TEST)` | `test_dev08_audit_reconcile.py` (`execution_id`/`request_id` correlation, lowercase Guest home UPN telemetry, `+24h` AD resync & recreated account checks, `DEC-03` `403` gates) |

---

## 3. Excluded Scope & Pending Release Gates
- **Excluded Boundaries (`DEC-03`, `DEC-04`, `DEC-06`)**: `ACT-18`/`ACT-24` (`S4` user delete/restore), `ACT-19`–`22` (P0 candidates: Cloud Groups `/$ref` & App Role Assignments), `ACT-23` (`/beta` Hybrid SOA transfer), and Microsoft Graph `/v1.0` wire cloning are intentionally excluded from runtime endpoints.
- **Pending Release Gates**:
  1. `DEC-05` live AutomationEdge `ARC 6.5-R4.7` execution evidence (`AUTOMATIONEDGE_TEST_PENDING`).
  2. Formal stakeholder ratification of provisional `DEC-01`–`DEC-06` canonical technical choices (`ENTRA_DECISION_REGISTER.md`).
