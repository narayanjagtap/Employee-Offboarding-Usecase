# Workday Payroll & Finance Clearance Simulator

A persistent, independently deployable **simulator** for the SupportFlo Enterprise Offboarding *Finance / Payroll* profile (P0). AutomationEdge workflows use it to initiate a payroll/finance clearance case for an approved exit, track payroll and finance approvals, track final-pay / external payroll processing, accept an authorised completion callback, verify completion independently, and keep clearance evidence.

> **This is not Workday.** It exposes a *simulator-specific canonical REST API* (SupportFlo spec §14.3). It does not emulate any Workday SOAP/REST endpoint, calculates no payroll, executes **no payment**, and holds only synthetic people and amounts. Workday *behaviours* it reproduces are cited in `docs/WORKDAY_PAYROLL_PLATFORM_RESEARCH.md`.

## Quick start

### Docker (recommended)
```bash
cd Payrole
cp .env.example .env            # optional; dev defaults are built in
docker compose up -d --build --wait
curl http://127.0.0.1:8060/ready  # {"status":"ready","database":"ok"}
```
UI: http://127.0.0.1:8060/ui/ (reviewers `REV-PAY-01`, `REV-FIN-01`, `REV-HR-01`, admin `SIM-ADMIN`; password = `UI_DEMO_PASSWORD`, dev default `DemoPass!2026`).
API docs: http://127.0.0.1:8060/docs (OpenAPI at `/openapi.json`).

### Local Python
```bash
cd Payrole/backend
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8060
```
Migrations (`alembic upgrade head`) and seeding run automatically at startup.

### Tests
```bash
cd Payrole/backend && .venv/Scripts/python -m pytest          # 76 tests
cd Payrole && npx newman@6 run postman/Payroll_Clearance_E2E.postman_collection.json \
     -e postman/Payroll_Simulator_Local.postman_environment.json   # against a running instance
```

## Sample end-to-end flow (India, external partner)
1. `POST /v1/oauth/token` (client `ae-finance-runtime`)
2. `POST /v1/finance/clearances` `{worker_id: EMP-1001, employment_id: EMPLOYMENT-1001-IN, authority_ref: HRAPP-1001-IN}` + `Idempotency-Key`
3. Resolve obligations and decide approvals (client `finance-approval-channel`, named reviewers)
4. `POST /v1/finance/clearances/{id}/final-pay` → `202 ACCEPTED`, `operation_id`
5. Partner completes (admin `advance`), signed callback → `202 CALLBACK_RECORDED_VERIFICATION_REQUIRED`
6. `POST /v1/finance/clearances/{id}/verify` → `PASS` only after independent read-back → case `COMPLETED`
7. `GET /v1/finance/clearances/{id}/report` → `CLEARED`, `final_report: true`

## SupportFlo offboarding additions (migration 0002, additive)

| Addition | Detail |
|---|---|
| Rahul (EMP-10482) salary advance | Seeded obligation `ADV-10482`: `ADVANCE`, `RECOVERABLE_FROM_EMPLOYEE`, 15000 INR (activity 74, reconcile loans/advances). Resolve with `RECOVERED_IN_FINAL_PAY`. Final-pay summary keeps `pending_amount` = payable items only (6200) and adds `recoverable_amount` (23450 = advance 15000 + card balance 8450), `recoverable_items`, `net_settlement_amount` (-17250, negative = due from employee). Existing DBs get the advance only after `POST /_admin/reset`. |
| Outbound completion webhook | Optional `callback_url` on `POST /v1/finance/clearances`. When the case's `finance_state` becomes `CLEARED`, `EXCEPTION` or `CANCELLED`, the simulator POSTs `{event_id, event_type, event_version (monotonic per case), tenant_id, clearance_id, operation_id, execution_id, supportflo_case_id, state, case_status, occurred_at, ...}` after commit (background thread, timeout `OUTBOUND_WEBHOOK_TIMEOUT_SECONDS`). Signed with `X-Callback-Timestamp` / `X-Callback-Signature` (HMAC-SHA256 of `ts.body`, `OUTBOUND_WEBHOOK_SECRET`); if unset, sent unsigned with `X-Signature-Status: unsigned`. Delivery failure never changes case state; polling (`GET /v1/operations/{id}`, `GET /v1/finance/clearances/{id}`) is the source of truth. One attempt per event (no automatic retry). |
| Delivery log | `GET /v1/finance/clearances/{id}/outbound-webhooks` (read scope), `GET /_admin/outbound-webhooks` (admin), UI Callback history + case Callbacks tab. |
| Runtime faults | `POST /_admin/faults` with `operation` `clearance.initiate` or `final_pay.submit`, `mode` `HTTP_503` or `HTTP_429`, `remaining` = occurrences, optional `match_ref` (employment_id, clearance_id, worker_id or supportflo_case_id). Checked before any business write, so nothing is created; response carries `Retry-After` (`FAULT_RETRY_AFTER_SECONDS`). Webhook faults: `webhook.outbound` `DROP` (not sent, recorded) / `DUPLICATE` (sent twice, same `event_id`). |
| Audit by SupportFlo case | Every case-linked audit row stores the case's `supportflo_case_id` (column and `detail`). Filter: `GET /v1/finance/audit-events?supportflo_case_id=...` or `GET /_ui/audit?supportflo_case_id=...`; UI Audit log has a SupportFlo case filter. |

New env vars: `OUTBOUND_WEBHOOK_SECRET`, `OUTBOUND_WEBHOOK_TIMEOUT_SECONDS` (default 3), `OUTBOUND_WEBHOOK_ASYNC` (default true), `FAULT_RETRY_AFTER_SECONDS` (default 5).

### Runbook: Rahul needs the HR termination event first
Rahul's employment is seeded ACTIVE with no termination. `POST /v1/finance/clearances` returns 422 `TERMINATION_AUTHORITY_INVALID` until the approved exit is relayed as a `TERMINATION_APPROVED` HR event (`POST /v1/finance/hr-events`, client `workday-hr-source`, `termination_ref` = Workday `exit_id`, `authority_ref` = Workday `approval_ref`). The SupportFlo orchestrator already does this in `open_finance_clearance` (stage "Payroll - Relay approved exit (HR event)") right before initiating. Manual runs must do the same. To get the outbound webhook and the case-id audit filter, the initiate call must also send `supportflo_case_id` and `callback_url`; the orchestrator does not send them yet.

## Real-product limits (not in payroll)
A payroll / full-and-final settlement system computes and records settlement, recovers loans/advances/dues by deduction, tracks approvals for its own clearance, and can notify subscribers when a settlement completes. These are **not** payroll functions and are deliberately absent (documented gaps, owned by other systems):
- **Blocking or cancelling corporate cards**: card issuer / expense-management system. Payroll only records an unreconciled card balance as a recoverable item.
- **Financial approval-authority delegation or revocation** (signing limits, approval hierarchies): ERP / finance system.
- **Expense and travel claims processing**: expense/travel system. Payroll only receives the approved amount as a payable reference.
- **Money movement**: no payment, bank file or transfer is ever executed. `ALLOW_REAL_PAYMENTS=true` makes the simulator refuse to start.

## Layout
```
Payrole/
├── backend/            FastAPI app, Alembic migrations, pytest suite
│   ├── app/api         HTTP layer (runtime API, admin/QA/UI planes)
│   ├── app/services    domain services (cases, inputs, approvals, obligations, final pay, provider adapter, callbacks, verification)
│   └── app/web         12-screen admin/testing UI (static)
├── postman/            Newman E2E collection + local environment
├── automationedge/     Process Studio project (ARC workflow, sealed)
├── scripts/            build_postman.py
└── docs/               research, design, test and release documents + evidence
```

## Documentation
| Document | Purpose |
|---|---|
| `docs/stage01/STAGE_01_*.md` | Environment discovery, Workday research, AE research, evidence register, open questions |
| `docs/WORKDAY_PAYROLL_PLATFORM_RESEARCH.md` | Workday behaviours reproduced, with evidence |
| `docs/AUTOMATIONEDGE_INTEGRATION_GUIDE.md` | How to call the simulator from AutomationEdge |
| `docs/PAYROLL_ACTION_INVENTORY.md` | FIN-ACT operations |
| `docs/API_CONTRACTS.md` / `docs/COMPATIBILITY_MATRIX.md` | Exact contracts and the compatibility source of truth |
| `docs/ARCHITECTURE.md`, `docs/DATABASE_DESIGN.md`, `docs/WORKFLOW_DOCUMENTATION.md` | Design |
| `docs/AUTHENTICATION_AND_SECURITY.md` | Auth, scopes, callback signing, secrets |
| `docs/TESTING_AND_VERIFICATION_REPORT.md` | Test results with counts |
| `docs/DEPLOYMENT_GUIDE.md`, `docs/OPERATIONS_GUIDE.md` | Run, reset, troubleshoot |
| `docs/OPEN_QUESTIONS_AND_ASSUMPTIONS.md`, `docs/RELEASE_REPORT.md`, `docs/RELEASE_CHECKLIST.md` | Release |

## Known limitations
- Live AutomationEdge execution is **BLOCKED** (no AE Server; agents stopped; Process Studio headless runner disabled). The ARC workflow is validated, not executed.
- Only US (native, On Demand) and IN (external partner) profiles are modelled; other countries return `PAYROLL_PROFILE_NOT_CONFIGURED`.
- SQLite single-node persistence; PostgreSQL portability is designed but not executed.
