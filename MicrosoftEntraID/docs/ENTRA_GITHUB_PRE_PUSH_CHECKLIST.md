# Microsoft Entra ID Simulator — GitHub Pre-Push Readiness Checklist

**Repository Root:** `D:\z_OtherProjects\Z_Simulators\MicrosoftEntraID`  
**Parent Branch Observed:** `feat/ms365-purview-simulator` *(no commits or pushes performed by this audit)*  
**Audit Date:** 2026-12-14

---

## 1. Repository Hygiene & Ignore Controls

| Check | Result | Verification Evidence |
|---|---|---|
| **`.env` excluded from Git & Docker** | **PASS** | `.gitignore` and `.dockerignore` ignore `.env`; scan found `0` unignored `.env` files |
| **SQLite DB, WAL, SHM & backups excluded** | **PASS** | `.gitignore` and `.dockerignore` ignore `*.db`, `*.db-wal`, `*.db-shm`, `*.bak`, `*.dump`, `data/`, `backend/data/`; repository scan found `0` DB artifacts outside ignored paths |
| **Build caches, venvs & test outputs excluded** | **PASS** | `.venv/`, `backend/.venv/`, `.pytest_cache/`, `__pycache__/`, `node_modules/`, `frontend/node_modules/`, `frontend/dist/`, `frontend/test-results/`, `frontend/playwright-report/` ignored properly |
| **`.env.example` contains placeholders only** | **PASS** | Verified dummy local development defaults (`dev_admin_key_change_before_staging_min_32_chars_001` / `_002`, `ALLOW_REAL_MICROSOFT_ENDPOINTS=false`, `SIM_COOKIE_SECURE=false`) |
| **Machine-specific `file-scheme` URI scan** | **PASS** | `scripts/validate_phase5.py` passed across all audited markdown documents (`0` machine-specific links) |
| **Real secrets / private keys / production MSFT tokens** | **PASS** | Pattern scan across all non-ignored source/docs files found `0` private keys, `0` GitHub/AWS keys, `0` outbound Microsoft Graph HTTP calls. Expected synthetic test strings (`simtok_...` negative redaction test and `ALLOW_REAL_MICROSOFT_ENDPOINTS="true"` negative startup guard test in `test_dev01_foundation.py`) and synthetic dev Postman variables in `Entra_Simulator_Environment.json` are strictly synthetic non-production test data. |

---

## 2. Dependency, Lockfile & Build Verification

| Component | Command | Result | Details |
|---|---|---|---|
| **Backend Dependency Integrity** | `.\backend\.venv\Scripts\python.exe -m pip check` | **PASS** | `No broken requirements found.` |
| **Python Vulnerability Scanner** | `.\.venv\Scripts\python.exe -m pip_audit` | **NOT INSTALLED** | `pip_audit` package not installed in `.venv` (no offline vulnerability feed run; dependencies pinned cleanly in `backend/requirements.txt`) |
| **Frontend Lockfile Present** | `Test-Path frontend/package-lock.json` | **PASS** | `package-lock.json` present (`True`) and consistent with Vite `6.4.6` / React `19` / TypeScript `5.7` |
| **Frontend Production npm Audit** | `npm audit --omit=dev --json` | **PASS (`0` vulnerabilities)** | Zero vulnerabilities across all shipped browser runtime dependencies |
| **Frontend Full npm Audit (incl. DevTools)** | `npm audit --json` | **3 Dev-Only Advisories** | `1` moderate (`@vitest/mocker` path traversal/code injection during local tests) + `2` critical (`vitest` / `tinypool` test-runner RCE gadget in dev-only `vitest 3.2.7`; major upgrade `vitest 5.x` available separately). Zero impact on compiled `/ui/assets/*.js` production bundle (`--omit=dev = 0`). |
| **TypeScript + Vite Production Build** | `npm run build` | **PASS** | Emits local bundle (`dist/index.html`, `dist/assets/index-*.css`, `dist/assets/index-*.js`) with zero external CDNs and zero embedded secrets (`LIVE_BUNDLE_SECRET_CHECK=OK`) |
| **Multi-Stage Docker Build & Startup** | `docker compose up -d --build --wait` | **PASS** | `entra-sim-api` starts cleanly on `127.0.0.1:8030` (`/ready -> 200`, `PRAGMA foreign_keys=ON`) |

---

## 3. Sibling Isolation & Git Status Guardrails

- **Sibling Simulators Untouched:** `git status --short AmazonWebServices Azure Microsoft365AndPurviewSimulator` reflects only pre-existing repository state; zero sibling simulator files, ports (`8000`, `8010`, `8020`, `3020`), containers, or databases were modified or stopped.
- **Persistent Volume Preserved:** `entra_sim_data` volume kept intact (`docker compose down -v` never executed).
- **Pre-Commit Cleanliness:** No commit or push was executed. Reviewing `git status --short` inside `MicrosoftEntraID/` shows only intended source, tests, frontend, Postman, Docker, and audit documentation ready for controlled staging (`git add MicrosoftEntraID`).
