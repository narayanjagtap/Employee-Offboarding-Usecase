# M365 + Purview Simulator (SupportFlo offboarding v1)

A lean, synthetic-data simulator covering two platforms of the SupportFlo Enterprise Offboarding demo: **Microsoft 365** (Exchange mailboxes, OneDrive, Teams/SharePoint ownership, licences) and **Purview** (legal holds, retention). It replaces `Microsoft365AndPurviewSimulator/`, which has no source code (only compiled `.pyc` files). That folder is left untouched.

It is **not Microsoft Graph**. It is a canonical demo contract (design spec §14.3), and no Microsoft endpoint is ever called (`ALLOW_REAL_MICROSOFT_ENDPOINTS` must stay `false`).

## Run

```cmd
start_simulator.bat          :: creates .venv on first run, serves http://127.0.0.1:8020
```

- Portal UI: http://127.0.0.1:8020/ui (user `sim.admin`, password `UI_DEMO_PASSWORD`, dev default `DemoPass!2026`)
- OpenAPI: http://127.0.0.1:8020/docs
- Tests: `.venv\Scripts\python -m pytest -q` (45 tests)

Copy `.env.example` to `.env` to change secrets. Never commit `.env`.

## Seed: `planned-manager-v1`

| Item | Value |
|---|---|
| Departing worker | Rahul Mehta `EMP-10482`, `rahul.mehta@contoso.sim` |
| Decoy (never touch) | Rahul S. Mehta `EMP-10483`, `rahul.mehta2@contoso.sim` |
| Manager (handover target in the SupportFlo workflow) | Anita Desai `EMP-20001`, `anita.desai@contoso.sim` (same name as Workday and ServiceNow) |
| Successor | Priya Nair `EMP-20002` |
| Resources | `mbx-10482` (2 delegates, external forwarding), `od-10482`, `team-itops-monitoring` (sole owner), `site-itops-cab` |
| Licences | `lic-10482-e5` (E5), `lic-10482-visio` |
| Legal hold | `hold-lit-2026-017` on MAILBOX + ONEDRIVE, active, so licences must be retained |
| Recurring meetings Rahul organises (`CALENDAR_EVENT`) | `mtg-itops-weekly-cab` (Tue, Anita, Priya, external vendor), `mtg-oncall-handover` (Fri, Anita, Priya) |
| Microsoft 365 group (`M365_GROUP`) | `grp-itops-oncall`, Rahul is the only owner |
| OneDrive documents (`od-10482.attributes.documents`) | `doc-oncall-runbook`, `doc-cab-tracker` (BUSINESS), `doc-personal-tax` (PERSONAL) |

The meetings, group and documents were added after v1. `/_admin/reset` seeds them, and on startup they are added to an existing database **only if missing** (existing records and their state are never overwritten).

## Runtime API (Bearer token from `POST /v1/oauth/token`, client `ae-m365-runtime`)

| Method and path | Behaviour |
|---|---|
| `GET /v1/m365/workers/{worker_id}/footprint` | Discovery: resources, ownership, licences, delegations, coverage |
| `GET /v1/m365/resources/{resource_id}` | Independent read-back for verification |
| `POST /v1/m365/resources/{id}/preserve` | Async. `202 ACCEPTED` + `operation_id`; becomes `VERIFIED` after `M365_PRESERVE_SECONDS` |
| `POST /v1/m365/resources/{id}/transfer` | Team/site owner change, or OneDrive share to the successor. Needs `approval_ref` |
| `POST /v1/m365/mailboxes/{id}/remove-delegation` | Clears delegates and forwarding |
| `GET /v1/m365/workers/{worker_id}/licenses` | Licence assignments |
| `POST /v1/m365/licenses/{assignment_id}/reclaim` | `409 POLICY_BLOCKED` while a hold is active or preservation is unverified |
| `GET /v1/purview/workers/{worker_id}/holds?data_scope=` | Holds, restrictions, retention policies (each with `applies_to_resource_ids`), `freshness` (`LIVE`, `STALE`, `UNKNOWN`). Optional `data_scope`: `ALL` or a comma list of kinds, e.g. `MAILBOX,ONEDRIVE` |
| `GET /v1/purview/workers/{worker_id}/preservation` | Per-resource preservation, `all_verified`, plus evidence per resource (`policy_ref`, `operation_id`, `verified_at`, `hold_ids`, `retention_policy_ids`) and a `preserved` list |
| `GET /v1/operations/{operation_id}` | Async operation state |
| `GET /v1/m365/workers/{worker_id}/calendar/organized-meetings` | Meetings the worker organises (read-back) |
| `POST /v1/m365/workers/{worker_id}/calendar/cancel-organized-meetings` | Body `{expected_worker_id, preview_only?}`. Models `Remove-CalendarEvents -CancelOrganizedMeetings` (`-PreviewOnly`): meetings become `CANCELLED`, `attendees_notified: true`. Preview changes nothing (`would_cancel`). Replay: `ALREADY_IN_DESIRED_STATE`. Not blocked by the hold (`hold_note`: cancelled items stay in Recoverable Items). Fault operation `cancel_meetings` |
| `POST /v1/m365/resources/{id}/transfer` with `document_ids` | OneDrive only: shares just the listed documents with the successor (owner kept). Any `PERSONAL` item: `409 POLICY_BLOCKED`, `reason: PERSONAL_CONTENT`, nothing shared. Without `document_ids` the behaviour is unchanged. Meetings: `400`, `reason: ORGANIZER_CHANGE_NOT_SUPPORTED` |
| `POST /v1/m365/resources/{id}/delete` | Deletion guard, always `409 POLICY_BLOCKED` and audited (`RESOURCE_DELETE_BLOCKED`). `reason`: `HOLD_STATUS_UNKNOWN`, `LEGAL_HOLD_ACTIVE`, `RETENTION_POLICY`, or `DELETION_NOT_AUTHORISED_IN_DEMO`; `deleted: false`. Nothing is ever deleted |

Every write needs `expected_worker_id` (a mismatch returns `409 CONFLICT`, `reason: IDENTITY_MISMATCH`) and accepts an `Idempotency-Key` header (a replay returns the original response). Result codes: `COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `RETRYABLE_ERROR`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `POLICY_BLOCKED`, `UNKNOWN_OUTCOME` (504, injected timeout after the change was applied), `CROSS_TENANT_FORBIDDEN`.

- **Licence reclaim under hold**: `409 POLICY_BLOCKED`, `reason: LEGAL_HOLD_ACTIVE`, plus `reason_detail`: Exchange Online returns an error when a licence is removed from a mailbox under hold, because it cannot disconnect a mailbox whose content must be retained. While hold status is `UNKNOWN` or `STALE`, reclaim returns `reason: HOLD_STATUS_UNKNOWN` (design §10.2: WAIT for destructive actions).
- **Tenant**: an optional `X-Tenant-Id` header that differs from `SIM_TENANT_ID` (default `demo-enterprise`) returns `403 CROSS_TENANT_FORBIDDEN` with no data, audited as `CROSS_TENANT_REJECTED`. Tokens are opaque and have no tenant claim. With no header, behaviour is unchanged.

## Admin plane (header `X-Admin-Key`; never given to agents or AutomationEdge)

`GET /_admin/state`, `POST /_admin/reset`, `POST|DELETE /_admin/faults`, `POST /_admin/clock/advance`, `POST /_admin/holds`, `GET /_admin/audit`.

Fault rule: `{"operation": "preserve|transfer|remove_delegation|reclaim_license|get_holds|cancel_meetings", "mode": "HTTP_503|HTTP_429|PERMISSION_DENIED|SUCCESS_NO_MUTATION|DELAY|TIMEOUT_AFTER_MUTATION|HOLD_STATUS_UNKNOWN|HOLD_STATUS_STALE", "occurrence": 1, "target_id": null}`.

- `TIMEOUT_AFTER_MUTATION` (write operations only): the change is applied and audited, then the call returns `504 UNKNOWN_OUTCOME`. A retry (same `Idempotency-Key` or not) returns `ALREADY_IN_DESIRED_STATE`; for `preserve` it returns the existing operation (`202 ACCEPTED`) until it completes.
- `HOLD_STATUS_UNKNOWN` / `HOLD_STATUS_STALE` (`get_holds` only; `target_id` = worker id, or none for all): persistent until the faults are cleared, not one-shot. `UNKNOWN`: holds return `freshness: UNKNOWN`, `has_active_hold: null`, no hold data. `STALE`: the last known data with an `observed_at` 26 hours old.

## Portal (`/ui`)

- **Deep links** (hash routing, survives the login screen): `/ui#overview`, `#people`, `#mailboxes`, `#collab`, `#licenses`, `#holds`, `#operations`, `#audit`, `#scenario`. `#audit/<filter>` pre-fills the audit filter, e.g. `/ui#audit/OFF-10482-68E3`. Nav clicks update the hash.
- **Audit log**: each entry has a human-readable detail with before -> after (for example `Owner Rahul Mehta -> Anita Desai`, `Reclaim blocked: LEGAL_HOLD_ACTIVE (hold-lit-2026-017)`) and a correlation column: `Idempotency-Key`, `execution_id`, and the SupportFlo case id (`OFF-xxxxx-xxxx`) derived from the key prefix. These are recorded at write time inside the existing `audit_events.detail` JSON column, so no schema migration is needed. Rows written by an older version get a derived summary, and their key is recovered from the idempotency store by request id.
- **Licences** show an effective status (`RETAINED — legal hold` with the hold id, `RECLAIMED`, or `ASSIGNED`) and the last reclaim attempt from the audit trail.
- **Overview** lists all SupportFlo activity on EMP-10482's resources and licences in time order.
- **Admin actions** (Preserve, Remove delegation, Transfer owner / Share OneDrive, Reclaim licence) ask for confirmation in the browser and show the result code. They use the session cookie plus the `X-Requested-With: m365sim-ui` header, like the other `/_ui/*` writes, and call the same service functions as the runtime API, so the same policy applies (identity check, `approval_ref`, faults, legal hold, preservation gate; preserve is async). The audit actor is `portal:<user>`.

| Portal endpoint (`/_ui`, session + UI header) | Body |
|---|---|
| `POST /_ui/actions/preserve` | `{resource_id, policy_ref?}` (default `RET-OFFBOARDING-7Y`) |
| `POST /_ui/actions/remove-delegation` | `{resource_id}` |
| `POST /_ui/actions/transfer` | `{resource_id, successor_worker_id, approval_ref}` |
| `POST /_ui/actions/reclaim` | `{assignment_id}` |
| `POST /_ui/actions/transfer` (scoped) | `{resource_id, successor_worker_id, approval_ref, document_ids}` |
| `POST /_ui/actions/cancel-meetings` | `{worker_id, preview_only}` |
| `POST /_ui/actions/delete` | `{resource_id}` (always refused, audited) |

New portal screens: **Calendar** (`#calendar`: meetings, Preview cancel / Cancel meetings), OneDrive documents with per-item share on **OneDrive & Teams**, and on **Legal holds** the hold-status freshness, retention policies covering Rahul's resources, preservation evidence, and a deletion guard (Try delete buttons plus the `RESOURCE_DELETE_BLOCKED` audit rows). The faults screen lists the new operation and modes. `/_ui/state` adds `retention_policies`, `hold_status` and `preservation`.

## Real-product limits (what this simulator deliberately does not do)

- **No meeting organiser reassignment.** Exchange Online cannot change a meeting's organiser. The simulator cancels the future meetings the user organises (`Remove-CalendarEvents -CancelOrganizedMeetings`, with a preview mode) and attendees are notified; the successor must create a new series.
- **No licence pricing or savings.** Microsoft Graph has no licence prices. `monthly_cost_usd` is illustrative seed data, and there is no savings endpoint.
- **Deletion is never executed.** Every delete is refused and audited. In the real products a held mailbox is preserved (deleting a held user's mailbox makes it inactive, not purged), and OneDrive or SharePoint sites under a retention policy or hold cannot be deleted.
- **Licence removal under hold fails.** Exchange Online cannot disconnect a mailbox whose content must be retained, so the licence stays (`RETAINED — legal hold`).
- **OneDrive ownership is not transferred.** Business files (whole folder or chosen items) are shared with the successor; the departing owner is kept for retention. Items tagged `PERSONAL` are never shared.
| `GET /_ui/audit?worker_id=&q=&order=asc\|desc` | filtered audit |

On startup an existing database is corrected in place (manager `EMP-20001` "Anita Rao" -> "Anita Desai"). A running instance must be restarted to load new code; a reset from an old process re-seeds with that process's old seed.
