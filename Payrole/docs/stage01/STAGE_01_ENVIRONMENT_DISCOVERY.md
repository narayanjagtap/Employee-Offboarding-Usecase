# Stage 01 — Phase 0: Environment and Workspace Discovery

Discovery date: 2026-12-14. Machine: Windows 11 (10.0.26300), Git Bash and PowerShell 5.1.

Evidence labels used throughout the project: **VERIFIED** (observed directly by command or file read), **PARTIALLY VERIFIED**, **ASSUMED**, **UNVERIFIED**, **NOT APPLICABLE**.

## 1. Repository and workspace

| # | Item | Finding | Evidence |
|---|---|---|---|
| 1 | Repository root | `D:\z_OtherProjects\Z_Simulators` (one git repository for all simulators) | VERIFIED (`git rev-parse`) |
| 2 | Target folder | `D:\z_OtherProjects\Z_Simulators\Payrole` existed and was **empty** at start | VERIFIED |
| 3 | Sibling simulators (not modified) | `AmazonWebServices` (port 8000), `Azure` (8010), `MicrosoftEntraID` (127.0.0.1:8030), `Workday` HR simulator (8040, Postgres 127.0.0.1:5440), `Intune_Simulator`, `Microsoft365AndPurviewSimulator` | VERIFIED (compose files) |
| 4 | Backend technology of siblings | Python FastAPI + SQLAlchemy + Alembic (Entra, Workday); pytest; static HTML/JS or SPA consoles | VERIFIED |
| 5 | Python | `py -3.11` → Python 3.11.9 (`python` is not on PATH) | VERIFIED |
| 5 | Node.js / npm | Node v22.20.0, npm 10.9.3 | VERIFIED |
| 6 | Database software | No `sqlite3` or `psql` CLI installed; SQLite available through Python; Postgres only inside the sibling Workday container | VERIFIED |
| 7 | Docker / Compose | Docker Engine 29.8.0, Docker Compose v5.5.1, daemon running | VERIFIED |
| 8 | Authentication patterns in siblings | OAuth2 client-credentials with opaque/hashed tokens, admin key header for test plane (Entra) | VERIFIED (read-only inspection) |
| 9 | Configuration pattern | `pydantic-settings` + `.env` / `.env.example`, non-production guards | VERIFIED |
| 10 | API conventions | Canonical, versioned `/v1/...` simulator APIs, SupportFlo §11.2 result envelope | VERIFIED (SupportFlo spec + Entra docs) |
| 11 | Logging/audit | JSON logs with redaction; append-only audit tables | VERIFIED |
| 12 | Deployment | One `Dockerfile` + `compose.yaml` per simulator, bound to 127.0.0.1 | VERIFIED |
| 13 | Git branch / working tree | Branch `feat/microsoft-entra-id-simulator`. Pre-existing state: root `README.md` deleted (not by this work), sibling folders untracked. This project adds only `Payrole/` | VERIFIED (`git status`) |
| 14 | Tests | pytest in siblings; no tests existed in `Payrole/` | VERIFIED |
| 15 | Postman/Newman | Entra sibling has Postman evidence; Newman available via `npx newman@6` (6.2.3) | VERIFIED |
| 16 | AutomationEdge | Process Studio 8.5.0 installed (`D:\Applications\Process-Studio-NARAYAN_JAGTAP\process-studio`, plus 3 other copies), Agents 8.5.0 installed but stopped, **no AE Server installed**. Details in `STAGE_01_AUTOMATIONEDGE_RESEARCH.md` | VERIFIED |

## 2. Technology decision (made after inspection, not copied)

| Concern | Choice | Reason |
|---|---|---|
| API | Python 3.11 + FastAPI 0.138 + Pydantic 2 | Matches workspace standard; strict request validation (`extra=forbid`); auto OpenAPI |
| Persistence | SQLAlchemy 2.0 + Alembic, SQLite (WAL, `BEGIN IMMEDIATE`) by default | Independently deployable single container with no extra service; code uses `with_for_update` so PostgreSQL is a configuration change (ASSUMED portable — not executed against PostgreSQL) |
| UI | Static HTML/CSS/JS served by FastAPI | 12 screens with no build toolchain; Node is used only for Newman |
| Tests | pytest + httpx TestClient, Newman | Existing tooling |
| Packaging | Dockerfile + compose, port **127.0.0.1:8060** | 8000/8010/8030/8040 are taken by siblings |

## 3. Preservation statement

No file outside `Payrole/` was created, modified or deleted. Sibling projects were only read. Nothing was committed.
