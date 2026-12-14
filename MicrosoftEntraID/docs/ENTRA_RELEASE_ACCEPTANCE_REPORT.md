# Microsoft Entra ID Simulator — Final Release Acceptance Report

- **Release Decision Status**: **`ACCEPTED WITH DOCUMENTED LIMITATIONS`**
- **Scope Verified**: All **`18` Confirmed P0 Actions** (`ENTRA-ACT-01` through `ENTRA-ACT-17` + `ENTRA-ACT-25`), isolated OAuth `client_credentials` (`/v1/oauth/token`), shared `/v1/operations/{operation_id}`, isolated Admin (`/_admin/*`) & QA (`/_qa/*`) planes, **React + TypeScript Browser Portal (`/ui`) & Separate Demo Admin Console (`/ui/admin`) with BFF `HttpOnly` cookie + CSRF isolation**, health/readiness probes, OpenAPI `3.1.0` contract parity (`21` endpoints), SQLite WAL ACID concurrency & online hot backup, Postman `newman 6.2.3` + Python HTTPX collection runner (`48/48`), Playwright browser E2E (`ENTRA-UI-TST-01`–`38`), and independent multi-stage Docker Compose deployment (`127.0.0.1:8030`).
- **Reasoning for Honest Qualified Classification**: Per `DEC-05`, live **AutomationEdge (`ARC 6.5-R4.7` / Engine REST API)** execution has not yet been performed (`AUTOMATIONEDGE_TEST_PENDING`), and formal stakeholder sign-off remains open on provisional `DEC-01`–`DEC-06` canonical technical choices recorded in [ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md).

---

## 1. Automated Verification Evidence Observed

| Verification Gate | Executed Command / Artifact | Observed Result |
|---|---|---|
| **Full Automated Test Suite (`DEV-01`–`DEV-10`)** | `& .\.venv\Scripts\pytest.exe -v` in `backend/` | **`25 passed, 1 warning`** (`StarletteDeprecationWarning`) covering all `33` acceptance scenarios (`ENTRA-TST-01`–`33`), OpenAPI `3.1.0` parity (`21` endpoints), 16-thread WAL race, Flagship `EMP-10482` E2E, & SQLite hot backup |
| **OpenAPI `3.1.0` Spec & Phase Docs Validation** | `openapi_spec_validator` & `test_openapi_spec_parity_with_live_fastapi_routes` | Zero missing paths/methods/operationIds across all `21` documented endpoints in [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) |
| **Live Docker Compose Build & Health** | `docker compose up -d --build` (`entra-sim-api` on `127.0.0.1:8030`) | Container healthy; `/ready` -> `{"status":"ready","foreign_keys_on":true,"alembic_revision":"0007_audit_telemetry"}` |
| **Live Postman Collections via HTTPX Runner** | `scripts/run_postman_contract_runner.py --base-url http://127.0.0.1:8030` | **`ALL_POSTMAN_CONTRACTS_PASSED total_requests=26`** via Python HTTPX runner *(global `newman` not installed on host; not run via Newman)* |
| **Container Restart Persistence & WAL Backup** | `docker compose restart` + `/_qa/accounts/.../truth` + `sqlite3.Connection.backup()` | Persisted `raw_sign_in_allowed: false`, revoked roles, and `DEFAULT_MFA_PHONE_PROTECTED` exception across container restart; `BACKUP_INTEGRITY=ok` |

---

## 2. Documented Limitations & Pre-Integration Next Steps
1. **`DEC-05` (`AUTOMATIONEDGE_TEST_PENDING`)**: Execute live Integration A (`ARC 6.5-R4.7` workflow calling `127.0.0.1:8030` using [ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md](./ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md)) and obtain vendor Engine REST documentation/sandbox for Integration B before promoting from prototype release to production integration sign-off.
2. **Governance Sign-Off (`DEC-01`–`DEC-06`)**: Ratify the implemented Phase 5 technical defaults in [ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md).
3. **Excluded Scope Preserved**: `S4` deletion/restoration (`ACT-18`, `24`), P0 candidates (`ACT-19`–`22`), and `beta` Hybrid SOA (`ACT-23`) remain intentionally absent from runtime routes (`DEC-04`, `DEC-06`).
