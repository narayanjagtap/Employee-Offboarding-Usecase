# Entra Simulator Concurrency & Retry-After Test Guide

1. **Idempotent 16-Thread Race (`BEGIN IMMEDIATE` SQLite WAL Serialization)**
   - Automated via `backend/app/tests/test_dev09_admin_concurrency.py::test_sqlite_wal_16_thread_idempotent_disable_race`.
   - Fires `16` concurrent workers with identical `idempotency_key` (`idem-race-16-threads`).
   - Expected outcome: all `16` requests return `HTTP 200`, `user_accounts.version` advances cleanly from `1` -> `2` once, and `audit_events` logs exactly `1` operation event.

2. **Rate-Limit `HTTP 429` & `Retry-After` Compliance (`DEC-05` / `ARC 6.5-R4.7` Workaround)**
   - Inject rule via `PUT /_admin/faults` with `fault_mode="HTTP_429"`, `occurrence_no=1`, `retry_after_seconds=2`.
   - Caller #1 observes `HTTP 429` (`RETRYABLE_ERROR`) + `Retry-After: 2` header.
   - Caller #2 (explicit retry loop) converges cleanly with `HTTP 200` and preserves single audit trail.

3. **Run Automated Concurrency Suite**
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v app/tests/test_dev09_admin_concurrency.py
```
