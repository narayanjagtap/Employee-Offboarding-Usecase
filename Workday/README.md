# Workday Simulator — v1 demo

A local, **synthetic-data** simulator of the Workday HCM surfaces that SupportFlo's offboarding flow depends on: a Termination business process with approvals, the Workday account, and the integration events. It is **not Workday** and makes no calls to Workday, Microsoft or AutomationEdge.

Workday owns only the HR side: the termination BP, employment end and the Workday sign-in account. Entra ID / AD disablement and the offboarding orchestration belong to SupportFlo and are **not** implemented here.

## What v1 demonstrates

| Area | Included |
|---|---|
| Console (React, :3040) | Sign-in by role. HR starts a termination; the manager approves; the HR partner approves and completes the to-do. Workers, terminations, tasks, Workday accounts, integration events, audit log, scenario reset and logical clock. |
| SupportFlo canonical REST (`/v1/workday/*`) | Exit status (with `employment_id` disambiguation), versions, event feed, pending tasks and reassign, Workday account, direct reports, manager-role transfer. |
| Native Workday REST | `staffing/v7` workers and jobs, `common/v1` workers, `businessProcess/v1` events and steps (approve, deny, send back, reassign, cancel, rescind), WQL. |
| SOAP v47.1 (`/ccx/service/{tenant}/{Service}/v47.1`) | 15 operations across Staffing, Human_Resources and Integrations (Terminate_Employee, Get_Workers, Get_Workday_Account, Update_Workday_Account, Get_Event_Detail, the BP actions, Import_Terminate_Employee and the import status operations). Requests and responses are validated against the archived WSDL schema. |
| Auth | OAuth client credentials (Basic or ID scheme) for REST; WS-Security UsernameToken or bearer token for SOAP; console session cookie plus CSRF. |
| Timing | Workday's next-day 00:00:01 rule in the worker's time zone, an optional exact effective instant, and a per-tenant logical clock so that "effective" can be demonstrated immediately. |

Also built and tested, though not part of the demo script: bulk CSV/SOAP imports, webhooks, reconciliation, fault injection, and the QA oracle API (off by default).

## Run it

```bash
python scripts/init_env.py          # creates .env with random secrets (never commit it)
docker compose up -d --build        # db, migrate+seed, backend :8040, worker, frontend :3040
```

The one-time console and integration credentials are written to the private volume, never printed:

```bash
docker compose exec backend cat /var/lib/wdsim-secrets/seed-credentials.json
```

Open http://localhost:3040.

## Demo script (about 5 minutes)

1. Sign in as `hr.partner`. Go to **Workers**, search `EMP-10482` (Rahul Mehta), then **Start termination**: date 2026-12-11, reason *Resignation*, submit. Result: `exit-2026-482`, *Pending approval*.
2. Sign in as `manager.anita`. Go to **My tasks** and approve.
3. Sign in as `hr.partner` again. Approve the HR step, then mark the to-do done. The exit is now *Approved* and an `EXIT_APPROVED` event exists.
4. As SupportFlo (client `supportflo-ae`):
   ```bash
   TOKEN=$(curl -s -u supportflo-ae:<secret> -d grant_type=client_credentials localhost:8040/auth/v1/token | jq -r .access_token)
   curl -s -H "Authorization: Bearer $TOKEN" "localhost:8040/v1/workday/exits/exit-2026-482?employment_id=EMPLOYMENT-10482-IN"
   curl -s -H "Authorization: Bearer $TOKEN" localhost:8040/v1/workday/events
   curl -s -H "Authorization: Bearer $TOKEN" localhost:8040/v1/workday/workers/EMP-10482/account
   ```
5. Sign in as `scenario.admin`. Go to **Scenario & clock** and advance by `P3D`. The exit becomes *Effective* and the Workday account *Expired*. SOAP `Get_Workers` now shows `Terminated=1`.
6. To repeat the demo, use **Scenario & clock → Reset to planned-manager-v1**.

## Tests (run locally against the test database)

```bash
cd backend && . scripts/devenv.sh test && PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests -q
cd frontend && npx vitest run
bash scripts/e2e.sh                  # Playwright at 1440 / 768 / 390, against the running stack
```

## Known limitations (v1)

- Only the listed operations exist. Native responses carry only the fields the data model holds.
- WQL is a restricted grammar with simulator-defined field names.
- Error texts and some status descriptors are authored by the simulator.
- No live AutomationEdge or Workday run has been performed. AE compatibility is tested with generic HTTP patterns only.
- Bulk imports are processed at about 8 items per second by a single worker.
