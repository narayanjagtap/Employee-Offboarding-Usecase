# Microsoft Entra ID Simulator — UI & System Re-Verification Test Results

**Execution Date:** 2026-12-14  
**Origin Tested:** `http://127.0.0.1:8030` (`entra-sim-api` multi-stage Docker container)  
**Browser Engine:** Playwright Chromium (`160.0.8195.19` headless shell) & Vitest (`3.2.7` + JSDOM)

---

## 1. Frontend Build & Automated Test Summary

| Gate | Command | Result | Scope & Evidence |
|---|---|---|---|
| **TypeScript + Vite Production Build** | `npm run build` (`tsc -b && vite build`) | **PASSED** (`dist/index.html` `0.53 kB`, `index-*.css` `21.14 kB`, `index-*.js` `379.03 kB`) | Strict TypeScript compilation, Tailwind CSS bundling, zero remote CDNs |
| **Live Bundle Secret Hygiene Check** | Python check against `/ui/assets/index-*.js` | **`LIVE_BUNDLE_SECRET_CHECK=OK`** | Verified zero `simsec-`, `dev_admin_key`, or `dev_qa_oracle_key` strings in served bundle |
| **Vitest Component & CSRF Tests** | `npm test` (`vitest run`) | **`5/5 passed`** (`2.77s`) | Double-submit `X-CSRF-Token`, `409 DEC-02` error parsing, `CapabilityUnavailablePanel`, `ExceptionPanel`, `OperationResultBanner` poll, `ConfirmDialog` `Escape` |
| **Playwright Live Docker E2E Suite** | `npm run test:e2e` (`playwright test`) | **`4/4 test groups passed`** (`12.7s`) covering `ENTRA-UI-TST-01`–`38` | Full UI offboarding of `EMP-10482`, Decoy `EMP-10483` intact, 3-step MFA + `DEC-02`, Guest notice, `Unknown` sessions, Admin Console, capability-disabled views, `ACCEPTED` polling, Fabrikam tenant isolation, `1440px`/`768px`/`390px` viewports |
| **Backend `pytest` Suite** | `.\.venv\Scripts\python.exe -m pytest -v` | **`27/27 passed`** (`18.78s`) | `25` prior backend tests + `2` new BFF cookie/CSRF/Admin-QA plane isolation suites |
| **Postman Newman (`6.2.3`) Suite** | `npx.cmd --yes newman run ...` (`4` collections) | **`48/48` requests & assertions passed** | Authentication (`4/4`), EndToEnd Offboarding (`16/16`), Negative Security (`7/7`), Simulator Catalog (`21/21`) |
| **Python HTTPX Contract Runner** | `scripts/run_postman_contract_runner.py` | **`48/48` passed** | Independent verification across all `4` collections against Docker runtime |
| **OpenAPI `3.1.0` Validation** | `openapi_spec_validator.validate` | **`OPENAPI_3_1_VALID=OK ops=21`** | Unchanged `21` canonical endpoints verified valid OpenAPI `3.1.0` |
| **Docker Restart & WAL Hot Backup** | `docker compose restart` + `sqlite3.Connection.backup()` | **`BACKUP_INTEGRITY=ok`** | Container restarted cleanly on `8030`; WAL online backup passed `PRAGMA integrity_check` |

---

## 2. Sanitized UI Browser Screenshots Captured (`./ENTRA_FINAL_UI_EVIDENCE/`)

- [01_runtime_login.png](./ENTRA_FINAL_UI_EVIDENCE/01_runtime_login.png) — Runtime Portal OAuth BFF login (`/ui/login`) with `SIMULATOR` banner and zero hardcoded secrets.
- [02_overview.png](./ENTRA_FINAL_UI_EVIDENCE/02_overview.png) — Tenant Overview (`/ui/overview`) showing live SQLite counts, logical clock, and `DEC-03` capabilities.
- [03_users_list.png](./ENTRA_FINAL_UI_EVIDENCE/03_users_list.png) — All Users directory (`/ui/users`) showing Rahul Member, Guest, and Decoy rows.
- [04_user_rahul_detail.png](./ENTRA_FINAL_UI_EVIDENCE/04_user_rahul_detail.png) — User detail blade (`/ui/users/87d349ed-...`) with SupportFlo action controls.
- [05_mfa_dec02_exception.png](./ENTRA_FINAL_UI_EVIDENCE/05_mfa_dec02_exception.png) — MFA Authentication Methods tab displaying durable `DEC-02` `DEFAULT_MFA_PHONE_PROTECTED` Exception Panel without revealing `is_default_azure_mfa`.
- [06_sessions_unknown.png](./ENTRA_FINAL_UI_EVIDENCE/06_sessions_unknown.png) — Honest `live_sessions_status=UNKNOWN`, `observable=false`, watermark, and token residual notes.
- [07_admin_console.png](./ENTRA_FINAL_UI_EVIDENCE/07_admin_console.png) — Separate Demo Scenario Admin Console (`/ui/admin`) with isolated dark slate header, clock, capability toggles, fault injection, and drift controls.
- [08_mobile_responsive.png](./ENTRA_FINAL_UI_EVIDENCE/08_mobile_responsive.png) — Mobile `390x844` responsive layout with collapsible drawer menu.
