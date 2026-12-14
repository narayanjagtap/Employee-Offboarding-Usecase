# Microsoft Entra ID Simulator — Technology Stack Evaluation & Selection (`Phase 5.1 Re-Evaluated`)

> **Evaluation Approach (`Part 3 §8` & `Part C §8`)**: Evaluates runtime options against real concurrency/durability workloads (`sqlite_concurrency_eval.py` executed against `SQLite 3.45.1`), local Windows `Python 3.11.9` tooling, independent deployment, and sibling simulator consistency.

---

## 1. Backend Framework Selection
- **Selected: Python `3.11+` (`3.11.9` verified on host) + FastAPI (`0.138+`) + Uvicorn + Pydantic `v2` (`2.13+`)**.
- **Rationale**: Type-safe OpenAPI `3.1` alignment, clean dependency injection (`TenantContext`, Auth, Capability gates), and zero runtime friction across FastAPI/Pydantic packages already present in the environment. Node.js/NestJS and Java/Spring Boot were rejected due to split test/ORM conventions and heavier container/iteration loops.

---

## 2. Database Engine Selection (`Part C §8` SQLite vs. PostgreSQL Evaluation)

| Criterion | **SQLite `3.45+` (WAL + `BEGIN IMMEDIATE`)** | **PostgreSQL `16` (Fallback Profile)** |
|---|---|---|
| **1. Suitability** | Zero-daemon, single-file relational DB (`ms_entra_simulator.db` on `/data/db` volume) suited to vertical offboarding workloads when configured with strict WAL pragmas and write serialization. | Multi-process client-server RDBMS for high-concurrency multi-worker deployments. |
| **2. Measured Concurrency & Idempotency (`VERIFIED (TEST)`)** | Tested via `sqlite_concurrency_eval.py` (`16` threads, `PRAGMA journal_mode=WAL`, `PRAGMA busy_timeout=5000`, `PRAGMA foreign_keys=ON`, `BEGIN IMMEDIATE` + bounded retry): **16-thread idempotency race -> `created=1, replayed=15` in `163.7ms` (zero lost updates, zero unhandled locks)**; **24 mixed RW PIM/read tasks -> `12 revoked, 12 reads` in `112.9ms`**. | Native MVCC + `SELECT ... FOR UPDATE`; higher memory & extra DB container operational footprint. |
| **3. Persistence, Backup & Restore (`VERIFIED (TEST)`)** | Native online hot backup (`sqlite3.Connection.backup()`) + engine close/reopen test verified **`sign_in_allowed=False`, `version=2`, `12/12` PIM revoked preserved**. | Native `pg_dump`/`pg_restore` + container volume persistence. |
| **4. Migration Reliability** | Deterministic **Alembic** migrations using **`render_as_batch=True`** (`batch_alter_table`) so SQLite schema alterations work cleanly. | Standard Alembic `ALTER TABLE`. |
| **5. Known Limits & Multi-Process Rule** | **Single-writer lock across OS processes**: container runtime MUST enforce **single Uvicorn API worker (`--workers 1`)** (`asyncio` + threadpool cleanly inside one process), strict `PRAGMA foreign_keys=ON` per connection, `BEGIN IMMEDIATE` on writes, and bounded lock-retry (`OperationalError`). | Required fallback ONLY if horizontal multi-process API workers (`--workers > 1`) are ever mandated. |

- **Selected Database**: **SQLite `3.45+` (WAL Mode + `BEGIN IMMEDIATE` + Single Uvicorn Worker `--workers 1`)**.
  - Passes all concurrency, atomic idempotency, mixed read/write, hot backup, and restart durability requirements verified empirically, while matching Windows local dev simplicity and independent single-volume deployment.
  - **Approved Fallback**: If future multi-process horizontal scaling breaks single-writer envelopes, switch cleanly via pure SQLAlchemy `2.0` DSN configuration to **PostgreSQL `16`** (`port 5432` internal / `127.0.0.1:5434` dev loopback).

---

## 3. ORM, Migrations, Validation, Testing & Deployment Stack

| Component | Selected Stack | Version Floor / Host Status | Notes & Limits |
|---|---|---|---|
| **ORM & Driver** | **SQLAlchemy `2.0+`** + stdlib **`sqlite3`** (`3.45.1`) | SA `2.0.52` on host | Pure SQLAlchemy expressions + custom `UTCDateTime` `TypeDecorator`; enforces per-connection SQLite `PRAGMA` hook. |
| **Migrations** | **Alembic** (`render_as_batch=True`) | Add to `backend/.venv` | Never rely on `create_all()` at app startup. |
| **Validation & Auth Crypto** | **Pydantic `v2`** + `pydantic-settings` + `argon2-cffi` / stdlib `hashlib` + `secrets` | Pydantic `2.13.4` on host (`argon2-cffi` to `.venv`) | Strict JSON Schema `2020-12` parity (`nullable` handled natively as `["type", "null"]`). |
| **Testing & OpenAPI Validation** | **`pytest` (`9.1+`) + `httpx` (`0.28+`) + `jsonschema` (`4.26+`) + `openapi-spec-validator`** | `pytest`/`httpx`/`jsonschema` on host (`openapi-spec-validator` to `.venv`) | Unit, API, DB concurrency, restart persistence, security, and Python/Postman contract tests. |
| **Containerization** | **Docker + Docker Compose (`compose.yaml`, port `8030`)** | Docker `29.8.0` & Compose `v5.5.1` running locally | Isolated `entra_sim_net`, persistent volume `entra_sim_data:/data`, single worker `--workers 1`. |
