# Database Design

Engine: SQLite 3 (WAL journal, `foreign_keys=ON`, busy timeout 10 s, writers serialised with `BEGIN IMMEDIATE`). ORM: SQLAlchemy 2.0; migrations: Alembic (`backend/alembic/versions/0001_initial_payroll_clearance_schema.py`). Default file `backend/data/payroll_simulator.db` (local) or `/data/payroll_simulator.db` (Docker volume `payroll_sim_data`). All timestamps are stored as UTC (`UTCDateTime`). Schema and models were compared with Alembic autogenerate: **26 tables, no differences** (2026-12-14).

## 1. Tables
| Group | Table | Purpose | Key constraints |
|---|---|---|---|
| Identity | `tenants` | tenant (demo-enterprise, other-enterprise) | slug unique |
| | `api_clients` | OAuth clients: argon2 `secret_hash`, scopes, `source_code` for callback sources | client_id unique |
| | `access_tokens` | **SHA-256 hash** of issued tokens, scopes, expiry (token value never stored) | PK token_hash |
| | `reviewers` | named reviewers, roles CSV, `worker_ref` (self-approval check), argon2 UI password hash | |
| Reference | `payroll_profiles` | country profile: payroll_model, provider_code, native_end_inputs, end_inputs_autocomplete, end_date_rule, final_pay_modes, required_approvals, evidence | |
| | `workers` | synthetic workers (`is_synthetic=true`) | |
| | `employments` | per-employment country, profile, pay group, current period, last completed period, synthetic final-pay fixture | |
| | `terminations` | versioned termination (APPROVED/RESCINDED), authority ref, dates | |
| | `hr_events` | HR feed events with payload hash and outcome | dedup by event_id |
| Payroll | `payroll_inputs` | ongoing/one-time inputs; `source` WORKDAY_NATIVE / EXTERNAL_PROVIDER; `amount_basis` | |
| | `pay_results` | REGULAR / ON_DEMAND synthetic results, status, settlement status/reference | |
| Case | `clearance_cases` | the clearance; status, discovery, hold, residual actions, settlement ref, `row_version` | unique (tenant, termination) → one case per termination |
| | `input_end_requests` | proposed/applied input ends, handling, eligibility reason, termination_version | |
| | `financial_obligations` / `obligation_adjustments` | dues, resolution evidence, amount adjustments | |
| | `approval_requests` / `approval_decisions` | approvals with revision + `workday_step` label; immutable decision history (actor, role, client) | |
| Processing | `processing_requests` | final-pay / external processing; **id = operation_id (FPO-…)**; source allowed to report completion; attempt; references; last_event_version | |
| | `provider_jobs` | simulated partner's own records (independent truth) | unique (provider_code, client_request_ref) → idempotent submission |
| Callbacks | `callback_events` | accepted/recorded callbacks with payload hash and outcome | unique (tenant, source_code, event_id) |
| | `rejected_callbacks` | auth/signature/validation rejections (no secrets) | |
| Evidence | `verification_records` | PASS/FAIL/UNKNOWN with check-by-check evidence JSON | |
| | `audit_events` | append-only audit with global `seq`, actor, action, prev/new state, correlation id, result, error code | kept across scenario resets |
| Platform | `idempotency_records` | (tenant, client, key, endpoint) → request hash, status, stored response | |
| | `fault_rules` | injected provider faults (operation, match_ref, mode, remaining, fired) | |
| | `sim_state` | demo clock offset, current scenario | |

## 2. Integrity and concurrency
- One clearance per termination (unique constraint) + dedup lookup inside the serialised transaction: 8 concurrent initiations → exactly 1 created (test).
- Approval decisions: status checked inside the write transaction; concurrent conflicting decisions → one winner, one history row (test).
- Callback dedup by unique key; concurrent duplicates → one APPLIED (test).
- Optimistic `row_version` on cases; `with_for_update` used for PostgreSQL portability.

## 3. Setup and migration
```bash
cd backend
.venv/Scripts/python -m alembic upgrade head        # explicit (also runs automatically at startup)
.venv/Scripts/python -m alembic current
```
Set `PAYSIM_SKIP_MIGRATIONS=1` to skip automatic migration (tests do this after building a template DB). Seeding runs when `AUTO_SEED=true` and the database is empty. Reset: `POST /_admin/reset` or delete the DB file / Docker volume.

## 4. Data classification
All people, employments, inputs and amounts are synthetic. Secrets are stored only as argon2 (client secrets, UI passwords) or SHA-256 (tokens) hashes. No real personal or bank data exists in the schema.
