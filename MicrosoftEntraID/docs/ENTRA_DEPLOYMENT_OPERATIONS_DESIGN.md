# Microsoft Entra ID Simulator — Deployment, Security & Operations Design (`Phase 5.1 Unified`)

> **Scope & Restrictions**: Design specification aligned with `Part C §8` (`SQLite 3.45+ WAL + BEGIN IMMEDIATE`, `--workers 1`) and `Part D §9`. Zero sibling simulator files modified.  
> **Port Allocation Across `Z_Simulators`**: Siblings occupy `8000` (AWS), `8010` (Azure), `8020`/`3020` (M365 & Purview). The Entra ID simulator uses non-conflicting host port **`8030`** (`127.0.0.1:8030 -> 8030`). *(If optional PostgreSQL `16` fallback profile is later activated, Postgres uses internal `5432` and optional loopback-only dev inspect port `127.0.0.1:5434`.)*

---

## 1. Container Topology (`Part 8 §25, §27` — SQLite WAL Single-Worker Architecture)

```text
Docker Network: entra_sim_net (isolated bridge)
  └── Service: entra-sim-api (multi-stage: node:22-alpine frontend build -> python:3.11-slim, non-root user `appuser`)
        ├── Host Port: 127.0.0.1:8030 -> 8030 (/ui portal, /ui/admin console, /v1/* APIs, /docs)
        ├── Volume: entra_sim_data:/data (persists /data/db/entra_simulator.db + backups)
        ├── Entrypoint: alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8030 --workers 1
        ├── Extra Hosts Guard: graph.microsoft.com:127.0.0.1, login.microsoftonline.com:127.0.0.1
        └── Healthcheck: GET http://127.0.0.1:8030/ready
```
> **Multi-Process Rule (`Part I §19`)**: Because SQLite allows one writer across OS processes, Uvicorn runs strictly with **`--workers 1`** while `BEGIN IMMEDIATE` + `busy_timeout=5000` + WAL handle concurrent async/threadpool requests cleanly (`16`-thread race & `24`-task benchmarks verified). Never launch `--workers > 1` against SQLite!

---

## 2. Unified Environment Variable Inventory (`Part D §9`)

| Variable | Default / Example (`Non-Prod`) | Purpose & Security Constraint |
|---|---|---|
| `APP_ENV` | `development` / `test` | Refuses startup if set to `production` without explicit test override. |
| **`ALLOW_REAL_MICROSOFT_ENDPOINTS`** | **`false`** *(unified env var name!)* | **Application-level outbound guard** (disables any outbound HTTP helper toward Microsoft hosts). **Not a standalone network firewall** — pair with Docker `extra_hosts` loopback blackhole & host/VPC egress rules! |
| `ENTRA_API_HOST` / `ENTRA_API_PORT` | `0.0.0.0` / `8030` | FastAPI/Uvicorn listen binding (`--workers 1`). |
| `DATABASE_URL` | `sqlite:////data/db/entra_simulator.db` | Local dev override: `sqlite:///./data/entra_simulator.db`; Postgres fallback: `postgresql+psycopg://...` (`5432`/`127.0.0.1:5434`). |
| `SQLITE_BUSY_TIMEOUT_MS` | `5000` | Enforced via SQLAlchemy `connect` hook alongside `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA synchronous=NORMAL`. |
| `ENTRA_ADMIN_API_KEY` | `<random-dev-admin-key>` | Authorizes `/_admin/*` seeding, reset, clock, fault controls (never accepted on runtime routes). |
| `ENTRA_QA_ORACLE_KEY` | `<random-dev-qa-key>` | Authorizes `/_qa/*` ground-truth inspection (never accepted on runtime routes). |
| `SIM_TOKEN_TTL_SECONDS` | `3600` | Default opaque Bearer token TTL issued by `POST /v1/oauth/token`. |
| `SIM_DEFAULT_CAPABILITIES` | `pim_directory_roles,sign_in_telemetry,audit_read,deleted_account_read` | Default capability profile (`DEC-03`). |
| `SIM_SEED_FIXTURE_VERSION` | `rahul-mehta-v1` | Reproducible seed baseline (`Rahul Mehta — EMP-10482`, decoy `EMP-10483`). |
| `LOG_LEVEL` / `LOG_FORMAT` | `INFO` / `json` | Structured JSON logs with automatic `Authorization` / `simtok_` / `simsec_` / Admin/QA key redaction. |

---

## 3. Security, Backups, Migrations & Recovery (`Part 8 §26–27`)

1. **No Direct DB Exposure to AutomationEdge**: SQLite file `/data/db/entra_simulator.db` stays strictly inside container volume `entra_sim_data`; AutomationEdge calls HTTP REST `port 8030` only.
2. **Alembic Startup & Readiness**: Container entrypoint executes `alembic upgrade head` (`render_as_batch=True`) before `exec uvicorn ... --workers 1` (`PID 1` handles `SIGTERM` cleanly). `/ready` runs `SELECT 1`, checks `PRAGMA foreign_keys == 1`, and confirms Alembic `HEAD`.
3. **Hot Backup & Restore (`sqlite3.Connection.backup`)**: Python/CLI online backup copies `/data/db/entra_simulator.db` safely in WAL mode (`python -m app.scripts.backup_db --out /data/backups/entra.bak` / restore on stopped container), verified against `sqlite_concurrency_eval.py`.
4. **Log Redaction & Non-Root User**: Container executes as non-root `appuser`, redacts secrets from structured logs, and resets scenario state cleanly via `POST /_admin/scenarios/reset` without touching sibling simulators.
