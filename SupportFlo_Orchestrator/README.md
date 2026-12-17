# SupportFlo Orchestrator (Demo V1)

The single orchestrator for the SupportFlo employee-offboarding demo. It owns case state, sequences the nine stages
(Workflow 1 = Steps 1-6, Workflow 2 = Steps 7-12), runs the four HITL checkpoints, catches the six template emails, and
streams every step to the Control Centre. Architecture: `../docs/SupportFlo_Demo_V1_Architecture.md`.

## Run

```
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

It also starts the mail catcher on `127.0.0.1:2525` and a re-check ticker (every `ORCH_RECHECK_SECONDS`, default 30)
that resumes halted cases (KT pending, devices pending, finance) without anyone pressing a button.

Configuration lives in the git-ignored `.env`: simulator URLs and `SIM_SHARED_DEMO_TOKEN`, ServiceNow
(`SN_BASE_URL`, `SN_USERNAME`, `SN_PASSWORD`, `SN_TICKET_TABLE=sc_req_item`), AutomationEdge (`AE_*`),
`ORCH_API_TOKEN` (the `P_Orchestrator_Token` AE uses), and the Workday console demo users.

## Control Centre (the central UI)

Open **http://127.0.0.1:8000** once the orchestrator runs (it serves the built UI from `control_centre/dist`).

| Screen | Purpose |
|---|---|
| Dashboard | System health, KPIs, every case with its six tracks, start a case (choose executor), Workday requests |
| Live execution | Real-time audit log of every step (SSE), filters by case/system/problems/HITL, running stages |
| Case detail | Steps 1-12 tracker with the 4 HITL points, pending reviews inline, timeline, emails, context, ServiceNow link, Re-check, demo shortcuts |
| HITL queue | The four checkpoints with their evidence; Approve / Reject (comment required to reject) |
| Inbox | Every template email caught on SMTP :2525 |
| Systems | Simulators, ServiceNow demo data, AutomationEdge login and agent state |
| Demo controls | Reset everything (option: notice period running), ServiceNow setup, assets, Intune laptop online/offline, payroll |

**Open in system (deep links).** Every timeline row that touched a system has an "Open … ↗" chip, and the case page has
a *See it in each system* card. Both open the exact record that the step changed in that simulator's own portal
(Workday exit, Entra user, M365/Purview view, Intune queue, Payroll case or Final pay, ServiceNow ticket/approval/assets).
They are navigation only. Links are computed server-side in `app/ui_links.py` from the case context. Portal base URLs
can be overridden with `WORKDAY_UI_URL`, `ENTRA_UI_URL`, `M365_UI_URL`, `INTUNE_UI_URL` and `PAYROLL_UI_URL`.
Presenter guide: `../docs/DEMO_RUNBOOK.md`. Start everything with `../start_demo.bat`.

Development with hot reload: `cd control_centre && npm install && npm run dev` (http://localhost:3000, proxies `/api` to :8000).
Rebuild for :8000: `npm run build`.

## Executors

| Executor | Who runs the stage logic |
|---|---|
| `python` | Built-in test executor (`app/stages.py`), same step names and outcomes as the AE stages |
| `ae_staged` | Orchestrator triggers each AE stage workflow; AE posts the result to `/v1/stage-runs/{run_id}/result` |
| `ae_e2e` | One AE master workflow `Offboarding_E2E_Orchestrator` runs Steps 1-12, creates HITL tasks and polls them |

Gating is **design-safe** (decision of 14 Dec 2026): containment starts once the exit is effective and the ticket exists
(C1); notice-incomplete is re-evaluated (C2); legal hold keeps licences (C3); devices gate only settlement/closure (C4).

## Demo flow (verified live on 14 Dec 2026)

1. `POST /api/scenario/reset`: resets all five simulators, prepares Rahul's approved and effective Workday exit, closes demo tickets, re-issues the demo assets. Use `{"notice_complete": false}` to demo the notice-period filter.
2. `POST /api/scenario/servicenow/setup` (once per instance): demo users, Rahul's five tagged assets, the catalogue item.
3. `POST /api/cases {"employee_id":"EMP-10482","executor":"python"}`.
4. Approve HITL #1 and #2 (`POST /api/hitl/{id}/decision {"decision":"APPROVED"}`).
5. Manager approves KT in ServiceNow, or use the shortcut `POST /api/scenario/cases/{case}/kt/approve`.
6. Return the devices (`POST /api/scenario/devices/returned`), approve HITL #3 and #4.
7. Finance reviewers approve in the Payroll portal (shortcut `POST /api/scenario/payroll/EMP-10482/approve-clearance`).
8. Payroll partner confirms (`POST /api/scenario/payroll/EMP-10482/complete-payment`); the case closes.

Shortcuts stand in for humans acting in each system's own UI; the stage workflows never use them.

## AE callback API (Bearer `ORCH_API_TOKEN`)

`POST /v1/events` (Timestamp, Workflow_Name, Employee_ID, Ticket_Number, Step_Name, HITL_Stage, Status, Error_Details),
`GET|PATCH /v1/cases/{id}/context`, `POST /v1/cases/{id}/stage-runs`, `POST /v1/stage-runs/{run_id}/result`,
`POST /v1/cases/{id}/hitl`, `GET /v1/hitl/{task_id}`.

## ServiceNow notes

The ticket is an `sc_req_item` under an `sc_request`: this instance's ACLs (admin override off) only allow
`sysapproval_approver.approver` on request items, requests and changes, not incidents. Approvals are looked up by
`sysapproval` because `document_id` is write-protected. Close = state 3 (Closed Complete).

## Tests

`.venv\Scripts\python -m pytest` (engine gating, HITL, re-check, failure/retry, AE callback API, templates).
