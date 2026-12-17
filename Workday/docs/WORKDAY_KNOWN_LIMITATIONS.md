# Workday Simulator v1 — Known Limitations

1. **Not Workday.** It is a contract-faithful subset for SupportFlo offboarding: 15 SOAP v47.1 operations, the listed native REST paths and the canonical `/v1/workday/*` API. It is not a full HCM.
2. **No live integration evidence.** AutomationEdge compatibility is tested only with generic HTTP patterns. No live AE Server or Workday tenant run has been performed.
3. **Native response fidelity.** Native responses contain only the fields the data model holds. Error texts, some descriptors and WQL field names are simulator-authored.
4. **WQL** is a restricted grammar: simple `WHERE` with `=`, `AND`, `ORDER BY`, `LIMIT`. There is no `IS NULL` / `IS NOT NULL`, joins or functions.
5. **Out of scope by design:** Entra ID / AD disablement, session revocation and offboarding orchestration (SupportFlo owns these). The Workday account is auto-disabled only when the tenant profile requires it.
6. **Throughput.** A single worker processes imports at about 8 items/s (500 rows took about 63 s).
7. **Backup/restore.** Backups via `pg_dump` exist; a full restore drill has not been run.
8. **Browser coverage.** E2E runs on Chromium only. State-changing UI flows are exercised at 1440 px only.
9. **Docs.** v1 ships README (demo guide), scope freeze, execution log, this file and the E2E report. The separate API, database, security, AE, testing and Docker guides from the original plan are not written. Their content is partly in README and the scope freeze.
10. **Credentials** persist across tenant resets by design (clients, ISUs, console users, webhook subscriptions).
