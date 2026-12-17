# Operations Guide

All admin calls need header `X-Admin-Key: <ADMIN_API_KEY>`. The same actions are available on the UI **Scenario management** screen (SIM-ADMIN).

## 1. Reset and test data
| Task | Call |
|---|---|
| Reset to seeded baseline (keeps audit log) | `POST /_admin/reset` |
| List scenarios | `GET /_admin/scenarios` |
| Load scenario S01–S15 | `POST /_admin/scenarios/S07/load` |
| Wipe everything incl. audit | `docker compose down -v` (or delete `backend/data/payroll_simulator.db`) |

Seed data (synthetic): tenants `demo-enterprise`, `other-enterprise`; workers `EMP-1001`…`EMP-1014` with employments `EMPLOYMENT-<n>-<CC>`, terminations `TERM-<n>-<CC>` (authority `HRAPP-<n>-<CC>`), inputs `PIN-<n>-<CC>-NN`, obligations `OBL-<n>-<CC>-NN`. Notable: EMP-1012 is BR (no profile), EMP-1013 has IN and US employments, EMP-1009 terminates outside the current period. Reviewers: REV-PAY-01 (payroll), REV-FIN-01 (finance), REV-HR-01 (HR), REV-SELF-1001 (worker EMP-1001, for self-approval tests), SIM-ADMIN.

## 2. Driving payroll truth and callbacks
| Task | Call |
|---|---|
| Partner/native settlement progresses (changes source of truth, returns a ready callback) | `POST /_admin/processing/{operation_id}/advance {"state":"COMPLETED","deliver_callback":false}` |
| Same, and deliver the signed callback through the real callback path | `... "deliver_callback": true` |
| Sign a callback body for manual tests | `POST /_admin/callbacks/sign` |
| Rejected callbacks | `GET /_admin/rejected-callbacks` |
| Test oracle | `GET /_qa/clearances/{id}/truth` with `X-QA-Key` |

## 3. Fault injection
`POST /_admin/faults {"operation": "...", "mode": "...", "match_ref": "EMPLOYMENT-1014-IN", "remaining": 1}`; list `GET /_admin/faults`; clear `DELETE /_admin/faults`.
| Operation | Modes |
|---|---|
| provider.submit | TIMEOUT_BEFORE_ACCEPT, TIMEOUT_AFTER_ACCEPT, REJECT, HTTP_503 |
| provider.list_inputs | UNAVAILABLE |
| provider.get_status | UNAVAILABLE |
| provider.cancel | UNAVAILABLE |

## 4. Demo clock
`POST /_admin/clock {"advance_seconds": 86400}`; reset `{"reset": true}`. The offset persists in `sim_state`.

## 5. Monitoring
- `/health` (process), `/ready` (DB). Docker healthcheck uses `/ready`.
- Logs: JSON on stdout with `correlation_id`; request history is in the audit table (`GET /v1/finance/clearances/{id}/audit`, UI Audit log screen).
- Reports: `GET /v1/finance/reports/settlement-status|pending-approvals|outstanding-obligations|failed-delayed`.

## 6. Troubleshooting
| Symptom | Cause / fix |
|---|---|
| Container exits at start with a ValueError | A guard fired: production mode, real payments/endpoints enabled, or admin/QA/UI secrets short or equal |
| `401 INVALID_TOKEN` after reset | Tokens survive restarts but not a volume wipe; request a new token |
| `invalid_client` after changing `.env` secrets | Clients were seeded with old secrets; reset the data volume |
| `409 IDEMPOTENCY_KEY_REUSED` | Same key sent with a different body; use a new key for a new intent |
| `504 UNKNOWN_OUTCOME` on final pay | Call `POST .../final-pay/retry` — it reconciles with the provider first, never blind resubmission |
| Verify returns `UNKNOWN` | Payroll source unreadable (fault injected?); clear faults and verify again |
| Case `ON_HOLD TERMINATION_CHANGED` | Revalidate with the new termination version |
| Newman failures on second run | Collection expects a fresh baseline: `POST /_admin/reset` first |
| `database is locked` | Another process holds the SQLite file; run one instance per DB file |
| Port 8060 busy | Set a different host port in `compose.yaml` (`PAYROLL_SIM_PORT`) |

## 7. Backup
Stop the container and copy the volume's `payroll_simulator.db` (plus `-wal`/`-shm` if present).
