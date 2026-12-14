# Microsoft Entra ID Simulator — Postman & Contract Runner Suite

Contains Postman v2.1.0 collections and environment covering all `21` canonical endpoints:
- `Entra_Simulator_Environment.json` — Local environment (`http://127.0.0.1:8030`, synthetic client credentials, Admin/QA keys, flagship Rahul `EMP-10482` and decoy `EMP-10483` IDs).
- `Entra_Authentication_Collection.json` — Isolated OAuth 2.0 Client Credentials flow & error verification.
- `Entra_EndToEnd_Offboarding_Collection.json` — Flagship Rahul Mehta offboarding workflow + `DEC-02` `409 POLICY_BLOCKED` exception + decoy verification + QA Oracle.
- `Entra_Negative_Security_Tests.json` — Auth plane separation, MFA query rejection, Graph `scheduleInfo` rejection, and decoy protection.
- `Entra_Simulator_Collection.json` — Complete 21-endpoint catalog.
- `Entra_Concurrency_Tests.md` — SQLite WAL concurrency & `Retry-After` verification guide.

## Executing via Newman or Automated HTTPX Runner

With the simulator running on `http://127.0.0.1:8030`:

```powershell
# Using included Python HTTPX Postman runner (no Node/Newman install required):
.\backend\.venv\Scripts\python.exe scripts/run_postman_contract_runner.py --base-url http://127.0.0.1:8030
```

Or with Newman if installed:
```powershell
newman run postman/Entra_EndToEnd_Offboarding_Collection.json -e postman/Entra_Simulator_Environment.json
```
