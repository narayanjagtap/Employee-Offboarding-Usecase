# Microsoft Entra ID Simulator — Full-System End-to-End Test Report

**Audit Date:** 2026-12-14  
**Deployment Verified:** Multi-stage Docker Compose container `entra-sim-api` (`127.0.0.1:8030`) backed by SQLite `3.46.1` WAL  

---

## 1. Execution Summary Across All Verification Layers

| Test Suite | Command / Runner | Result | Scope & Key Assertions Verified |
|---|---|---|---|
| **Live 44-Route Sweep** | `audit_all_44_endpoints.py` vs `127.0.0.1:8030` | **`44/44 PASSED (0 failed)`** | Every canonical runtime (`13`), OAuth (`1`), Health (`2`), Admin (`7`), QA (`1`), UI BFF (`12`), SPA (`4`), and built-in docs (`4`) route verified positive + negative |
| **Backend `pytest` Suite** | `.\.venv\Scripts\python.exe -m pytest -v` | **`27/27 passed`** (`19.15s`) | Migrations (`0001`–`0007`), OAuth token hashing/expiry/rotation, 33 `ENTRA-TST` acceptance behaviors, 16-thread WAL race, hot backup, BFF cookie+CSRF, Admin/QA isolation, `reconcile-drift` tenant guard |
| **Frontend Vitest Unit Suite** | `npm test` (`vitest run`) | **`5/5 passed`** (`3.63s`) | `X-CSRF-Token` attachment on mutations, `409 DEFAULT_MFA_PHONE_PROTECTED` parsing, `CapabilityUnavailablePanel`, `ExceptionPanel`, `OperationResultBanner` poll, `ConfirmDialog` `Escape` |
| **Playwright Live Browser E2E** | `npm run test:e2e` (`playwright test`) | **`4/4 test groups passed`** (`15.7s`, covering `ENTRA-UI-TST-01`–`38`) | Full browser offboarding of Rahul `EMP-10482`, Decoy `EMP-10483` untouched, `Unknown` sessions, 3-step MFA + `DEC-02`, Guest containment, Admin Console, capability-disabled views, `ACCEPTED` polling, Fabrikam isolation, `1440px`/`768px`/`390px` viewports, zero console/page/5xx/external-network errors |
| **Postman Newman (`6.2.3`)** | `npx.cmd --yes newman run ...` across `5` collections | **`64/64` requests & assertions passed** | `48/48` across the 4 baseline collections + `16/16` across [Entra_Extended_Admin_And_BFF_Collection.json](../postman/Entra_Extended_Admin_And_BFF_Collection.json) |
| **Python HTTPX Runner** | `scripts/run_postman_contract_runner.py --include-extended` | **`64/64` passed** | Independent non-Node HTTPX verification of all `5` Postman collections |
| **SQLite WAL & Safe Restore** | Live Docker `sqlite3` + `Connection.backup()` | **`RESTORE_INTEGRITY=ok`** | `SQLITE_VERSION=3.46.1`, `JOURNAL_MODE=wal`, `FK=1`, `BUSY_TIMEOUT=5000`, `21` app tables + `alembic_version`; online backup restored safely to separate test path with intact rows |
| **Container Persistence & Restart** | `docker compose restart entra-sim-api` | **Healthy on `8030`** | Persists SQLite volume `entra_sim_data` safely across restarts |

---

## 2. Flagship E2E Offboarding Convergence (`Rahul Mehta — EMP-10482` vs Decoy `EMP-10483`)
Executed consistently across canonical REST (`curl`/HTTPX), Newman, `pytest`, and Playwright Browser UI:
1. **Identity Correlation (`ACT-01..03`, `ACT-16`):** Querying `worker_id=EMP-10482` returns both Rahul Member (`87d349ed-0001-4000-8000-000000010482`, `on_premises_sync_enabled=true`) and Rahul Guest (`87d349ed-0003-4000-8000-000000020482`, `#EXT#`), while excluding Decoy `EMP-10483` and inspecting soft-deleted `87d349ed-0004-4000-8000-000000030999` read-only via `?lifecycle_state=soft_deleted`.
2. **Containment & Sessions (`ACT-04..06`, `ACT-17`):** Disabling Rahul Member and Guest returns `COMPLETED`; revoking sessions updates `sign_in_sessions_valid_from`; inspecting `/sessions` reports `observable=false`, `live_sessions_status="unknown"`, and non-CAE variable `60–90` min vs CAE residual caveats.
3. **Directory Roles & Limited P0 PIM (`ACT-07..12`):** Direct standing role, active PIM schedule, and eligible PIM schedule revoke cleanly to `0` remaining active/eligible individual privileges, while Group-inherited standing role (`10000001-0002-...`) cleanly rejects direct deletion (`409 POLICY_BLOCKED`).
4. **MFA Sequence & `DEC-02` Partial Exception (`ACT-13..15`):** `PATCH mobile` (`Path A`) succeeds -> deleting `alternateMobile` succeeds (`409 ALTERNATE_MOBILE_DEPENDENCY` enforced if `mobile` attempted first) -> deleting safe `fido2`/`email` succeeds -> attempting deletion of protected default mobile triggers `409 POLICY_BLOCKED (DEFAULT_MFA_PHONE_PROTECTED)`, creating a durable `ExceptionRecord` while leaving prior safe containment intact.
5. **Audit, Decoy Guard & Multi-Tenant Isolation (`ACT-25`):** Correlated `AuditEvent` records (`case_id`, `execution_id`, `operation_id`, `request_id`) persist; Decoy `EMP-10483` stays untouched (`raw_sign_in_allowed=true` in QA Oracle, ownership mismatch guarded with `409`); Fabrikam token receives `404` on Contoso resources.
