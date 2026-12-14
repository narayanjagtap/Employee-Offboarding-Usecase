# Microsoft Entra ID Simulator — Installation, Deployment & Operations Guide

## 1. Local & Container Architecture
- **Service**: Multi-stage Docker image (`node:22-alpine` React/Vite SPA build + `python:3.11-slim` FastAPI + SQLAlchemy 2.0 + Alembic backend) listening on `127.0.0.1:8030`.
- **Browser Entry Points**:
  - Runtime Portal UI: `http://127.0.0.1:8030/ui`
  - Separate Demo Scenario Admin Console: `http://127.0.0.1:8030/ui/admin`
  - OpenAPI Swagger Docs: `http://127.0.0.1:8030/docs`
- **Database**: SQLite `3.45+` in WAL mode (`PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, `BEGIN IMMEDIATE` write serialization) running single Uvicorn worker (`--workers 1`).
- **Safety Guards (`backend/app/core/config.py`)**:
  - Refuses startup when `APP_ENV=production`.
  - Refuses startup when `ALLOW_REAL_MICROSOFT_ENDPOINTS=true`.
  - `compose.yaml` blackholes `graph.microsoft.com` and `login.microsoftonline.com` to `127.0.0.1` via `extra_hosts`.

## 2. Docker Compose Deployment (Recommended)

```powershell
# 1. Inspect or copy .env template if overriding defaults
copy .env.example .env

# 2. Build image, apply Alembic head migrations (0001..0007), and start container
docker compose up -d --build

# 3. Verify health & database readiness
curl http://127.0.0.1:8030/health
curl http://127.0.0.1:8030/ready
```

## 3. Native Python Development Run (Windows / Virtual Environment)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8030 --workers 1
```

## 4. Seed Scenario, Smoke-Test & Postman Contract Verification

```powershell
# Run full Postman HTTPX contract suite against live container
.\backend\.venv\Scripts\python.exe scripts/run_postman_contract_runner.py --base-url http://127.0.0.1:8030

# Run full pytest suite (unit + DB + API + concurrency + E2E)
cd backend
.\.venv\Scripts\pytest.exe -v
```

## 5. Online SQLite WAL Backup & Integrity Check

```powershell
# Safe hot-backup via SQLite C backup API (never raw file copy while active)
.\backend\.venv\Scripts\python.exe scripts/backup_sqlite.py --source backend/data/entra_simulator.db --dest backend/data/backups/entra_backup.db
```

Inside Docker (`volume: entra_sim_data -> /data`):
```powershell
docker compose exec -T entra-sim-api python -c "import sqlite3; s=sqlite3.connect('/data/db/entra_simulator.db'); d=sqlite3.connect('/data/backups/entra_backup.db'); s.backup(d); print(d.execute('PRAGMA integrity_check').fetchone()[0])"
```
