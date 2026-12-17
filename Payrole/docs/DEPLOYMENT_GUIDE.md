# Deployment Guide

## 1. Prerequisites
| Option | Needs |
|---|---|
| Docker | Docker Engine 24+ with Compose v2 (verified on 29.8.0 / v5.5.1) |
| Local | Python 3.11 (`py -3.11` on Windows) |
| Tests | Node 18+ for `npx newman@6` |

Port **8060** (sibling simulators use 8000, 8010, 8030, 8040).

## 2. Environment variables (`.env`, template `.env.example`)
| Variable | Default | Purpose |
|---|---|---|
| APP_ENV | development | `production` is refused |
| ALLOW_REAL_PAYMENTS / ALLOW_REAL_WORKDAY_ENDPOINTS | false | must stay false (startup fails otherwise) |
| API_PORT | 8060 | local uvicorn port reference |
| DATABASE_URL | `sqlite:///./data/payroll_simulator.db` | Docker: `sqlite:////data/payroll_simulator.db` (override with `DOCKER_DATABASE_URL`) |
| SQLITE_BUSY_TIMEOUT_MS | 10000 | lock wait |
| ADMIN_API_KEY, QA_ORACLE_KEY, UI_SESSION_SECRET | dev placeholders | distinct, ≥ 32 chars |
| CLIENT_SECRET_AE_RUNTIME, CLIENT_SECRET_APPROVAL_CHANNEL, CLIENT_SECRET_HR_SOURCE, CLIENT_SECRET_PARTNER_IN, CLIENT_SECRET_NATIVE_PAYROLL, CLIENT_SECRET_OTHER_TENANT | dev placeholders | seeded OAuth client secrets |
| CALLBACK_HMAC_PARTNER_IN, CALLBACK_HMAC_NATIVE_PAYROLL | dev placeholders | callback signing keys |
| CALLBACK_TOLERANCE_SECONDS | 300 | signature timestamp window |
| TOKEN_TTL_SECONDS / UI_SESSION_TTL_SECONDS | 3600 | lifetimes |
| COOKIE_SECURE | false | set true behind HTTPS |
| UI_DEMO_PASSWORD | `DemoPass!2026` | reviewer UI password |
| DEMO_BASE_DATE | 2026-12-11 | anchor date for seeded periods/terminations |
| DEFAULT_TENANT_SLUG | demo-enterprise | |
| AUTO_SEED | true | seed when DB empty |
| LOG_LEVEL | INFO | |
| PAYSIM_SKIP_MIGRATIONS | unset | `1` skips startup migration (tests) |

Secrets are seeded into the DB on first start; changing a client secret later requires a reset (or a new volume).

## 3. Docker
```bash
cd Payrole
cp .env.example .env        # edit secrets for anything beyond local use
docker compose up -d --build --wait
docker compose ps           # payroll-sim healthy
curl http://127.0.0.1:8060/ready
docker compose logs -f payroll-sim
docker compose down         # keep data
docker compose down -v      # delete data volume
```
Image: `python:3.11-slim`, non-root `appuser`, single uvicorn worker, healthcheck on `/ready`, volume `payroll_sim_data:/data`.

## 4. Local
```bash
cd Payrole/backend
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m alembic upgrade head      # optional; startup does it
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8060
```

## 5. Post-deployment check
1. `GET /ready` → `{"status":"ready","database":"ok"}`
2. `GET /docs` opens the OpenAPI UI.
3. Run the Newman collection (expects a fresh reset): 49 requests, 89 assertions, 0 failures.
4. Sign in to `/ui/` as `SIM-ADMIN`.

## 6. AutomationEdge connection
See `AUTOMATIONEDGE_INTEGRATION_GUIDE.md` §2. For an AE agent on another host, change the compose port binding to a reachable interface and put a TLS reverse proxy in front; set `COOKIE_SECURE=true`.
