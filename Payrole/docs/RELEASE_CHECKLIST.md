# Release Checklist

| # | Item | Status | Evidence / note |
|---|---|---|---|
| 1 | Work confined to `Payrole/`; no sibling simulator modified | ☑ | `git status` shows only `Payrole/` added by this work |
| 2 | No secrets committed: `.env` git-ignored; only dev placeholders in `.env.example`/`config.py` | ☑ | `.gitignore`, `.dockerignore` |
| 3 | Real payments / Workday endpoints impossible (guards) | ☑ | `core/config.py` |
| 4 | Alembic migration matches models | ☑ | autogenerate diff empty |
| 5 | `pytest` 54/54 | ☑ | `docs/evidence/pytest_run.txt` |
| 6 | Docker image builds; container healthy | ☑ | `docker compose up -d --wait` |
| 7 | Newman 89/89 assertions against container | ☑ | `docs/evidence/newman_run_1.txt` |
| 8 | Restart persistence (app and container) | ☑ | test + `docker_restart_persistence.txt` |
| 9 | UI 12 screens verified | ☑ | `ui_browser_check.txt` |
| 10 | Logs free of secrets | ☑ | `log_secret_scan.txt` |
| 11 | All 15 scenarios load and pass | ☑ | `test_scenarios.py` |
| 12 | All 25 business rules traced to tests | ☑ | testing report §3 |
| 13 | Stage 01 documents (5) | ☑ | `docs/stage01/` |
| 14 | Phase 9 documents (15) | ☑ | `README.md` + `docs/` |
| 15 | Postman collection + environment | ☑ | `postman/` (regenerate: `python scripts/build_postman.py`) |
| 16 | AE workflow validated and sealed | ☑ | `automationedge/Payroll_Clearance_Sim_Integration/` |
| 17 | Live AE workflow execution | ☐ **BLOCKED** | needs AE Server/agent or a manual Process Studio run |
| 18 | Replace dev placeholder secrets before any shared deployment | ☐ owner action | `.env` |
| 19 | Commit / push | ☐ owner decision | not done (no instruction given) |
