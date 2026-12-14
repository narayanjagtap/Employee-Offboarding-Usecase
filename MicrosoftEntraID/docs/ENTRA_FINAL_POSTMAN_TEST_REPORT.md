# Microsoft Entra ID Simulator — Final Postman & Newman Test Report

- **Target Runtime**: `http://127.0.0.1:8030` (Docker container `entra-sim-api`, SQLite `3.45+ WAL`, `PRAGMA foreign_keys=ON`, Alembic `0007_audit_telemetry`)
- **Primary Collection Runner**: **Postman Newman `6.2.3`** (executed via `npx.cmd --yes newman run ... -e postman/Entra_Simulator_Environment.json`)
- **Secondary Verification Runner**: **Python HTTPX Contract Runner** ([run_postman_contract_runner.py](../scripts/run_postman_contract_runner.py))
- **Live Microsoft Endpoint Verification**: **Not performed** (`ALLOW_REAL_MICROSOFT_ENDPOINTS=false`; official Microsoft Learn specs used as behavioral oracle)
- **Live AutomationEdge Workflow Execution (`DEC-05`)**: **`AUTOMATIONEDGE_TEST_PENDING`** (deferred to integration stage)

---

## 1. Execution Inventory & Exact Metrics (`Postman / Newman 6.2.3`)

| Collection File | Requests Executed | Passed Requests | Failed Requests | Assertions Executed | Assertions Passed | Assertions Failed | Blocked | Sanitized Evidence |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [Entra_Authentication_Collection.json](../postman/Entra_Authentication_Collection.json) | `4` | `4` | `0` | `4` | `4` | `0` | `0` | [newman_auth_sanitized.txt](./ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/newman_auth_sanitized.txt) |
| [Entra_EndToEnd_Offboarding_Collection.json](../postman/Entra_EndToEnd_Offboarding_Collection.json) | `16` | `16` | `0` | `16` | `16` | `0` | `0` | [newman_e2e_sanitized.txt](./ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/newman_e2e_sanitized.txt) |
| [Entra_Negative_Security_Tests.json](../postman/Entra_Negative_Security_Tests.json) | `7` | `7` | `0` | `7` | `7` | `0` | `0` | [newman_negative_sanitized.txt](./ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/newman_negative_sanitized.txt) |
| [Entra_Simulator_Collection.json](../postman/Entra_Simulator_Collection.json) | `21` | `21` | `0` | `21` | `21` | `0` | `0` | [newman_catalog_sanitized.txt](./ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/newman_catalog_sanitized.txt) |
| **Total (`4` Collections — Newman `6.2.3`)** | **`48`** | **`48`** | **`0`** | **`48`** | **`48`** | **`0`** | **`0`** | `100.0%` eligible pass |
| **Fallback Runner (`HTTPX`)** | **`48`** | **`48`** | **`0`** | `48` status checks | `48` | `0` | `0` | [httpx_runner_48_requests.txt](./ENTRA_FINAL_POSTMAN_TEST_EVIDENCE/httpx_runner_48_requests.txt) |

---

## 2. Major Findings Resolved During Postman Audit
1. **Catalog Collection Execution & Script Defect (`DEF-01`, Resolved)**: Initial `newman run` on `Entra_Simulator_Collection.json` revealed missing `accessToken` / `lastOperationId` environment assignments, missing `pm.test(...)` scripts, and `AdminAndQA` seed running last — causing `10` runtime endpoints to fail silently with `401`/`404`. Reordered folders (`01_Health` -> `02_AdminSetup` -> `03_IsolatedAuth` -> ... -> `08_AdminAndQA` cleanup reset), added `pm.test` assertions on all `21` endpoints, and updated `scripts/run_postman_contract_runner.py` to recurse into folders cleanly.
2. **Negative Collection Standalone Precondition (`DEF-03`, Resolved)**: Added `00 Admin Seed Baseline (200)` to `Entra_Negative_Security_Tests.json` so it runs cleanly standalone regardless of DB prior state.
3. **Strict UUID Parity (`DEF-02`, Resolved)**: Replaced non-RFC-4122 prefixed seed IDs (`acc-87d349ed-...`, `ent-stand-...`) with valid 36-char RFC 4122 UUIDs across `fixture_service.py` and `Entra_Simulator_Environment.json`.
4. **Sanitized Hygiene Confirmed**: Zero real `simtok_`, `simsec-`, Admin/QA keys, or production Microsoft credentials remain in saved evidence or Postman environment files.
