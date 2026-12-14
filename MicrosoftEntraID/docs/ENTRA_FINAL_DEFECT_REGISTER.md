# Microsoft Entra ID Simulator — Final Defect & Disposition Register

- **Total Defects Identified & Resolved**: **`4`** (`DEF-01` through `DEF-04`, `0` remaining open software defects)
- **Open Governance / External Integration Gates**: `DEC-05` live AutomationEdge testing (`AUTOMATIONEDGE_TEST_PENDING`), `ACT-10` Graph wire ref (`PARTIALLY VERIFIED` under `DEC-06`), `DEC-01`–`DEC-06` stakeholder sign-off, and no live Microsoft test-tenant run.

---

## 1. Software & Contract Defects Identified and Fixed

| Defect ID | Priority | Affected Scope | Expected Behaviour | Actual Baseline Behaviour | Root Cause | Correction Applied | Regression Verification | Remaining Risk |
|---|---|---|---|---|---|---|---|---|
| **`DEF-01`** | **High** | [Entra_Simulator_Collection.json](../postman/Entra_Simulator_Collection.json), [run_postman_contract_runner.py](../scripts/run_postman_contract_runner.py) | All `21` catalog requests pass via Newman & HTTPX with token/op propagation & assertions | `10` runtime calls returned `401`/`404`; `assertions: 0` masked failures in Newman; HTTPX skipped nested folders | Seed step placed last; missing `pm.environment.set` & `pm.test` scripts; runner skipped `item[].item[]` | Reordered folders (`Health` -> `AdminSetup` -> `IsolatedAuth` -> Runtime -> `AdminAndQA` reset); added `pm.test` + env setters; added recursive `_iter_requests` in HTTPX runner | `newman 6.2.3` `21/21` assertions pass; HTTPX `48/48` pass | None |
| **`DEF-02`** | **Medium** | [fixture_service.py](../backend/app/domains/fixture_service.py), [Entra_Simulator_Environment.json](../postman/Entra_Simulator_Environment.json) | `account_id`, `role_definition_id`, and `entitlement_id` conform to OpenAPI `format: uuid` (`36` chars) | Prefixed IDs (`acc-87d349ed-...` = `40` chars, `ent-stand-...` = `37` chars) failed `FormatChecker` UUID checks & exceeded `String(36)` | Synthetic human-readable prefixes added onto UUID templates | Replaced constants with valid 36-char RFC 4122 UUIDs (`87d349ed-...`, `fe930be7-...`, `10000001-...`, etc.) & added `Draft202012Validator(FormatChecker)` to `test_dev10` | `0` schema errors across all endpoints in live HTTP & `pytest` (`25/25`) | None |
| **`DEF-03`** | **Low** | [Entra_Negative_Security_Tests.json](../postman/Entra_Negative_Security_Tests.json) | Collection succeeds standalone via `newman run` regardless of DB prior state | Token exchange step `02` assumed prior scenario seed | Missing pre-seed request inside collection | Added `00 Admin Seed Baseline (200)` at top of collection | `newman 6.2.3` `7/7` pass standalone | None |
| **`DEF-04`** | **Medium** | [ENTRA_CANONICAL_OPENAPI.yaml](./ENTRA_CANONICAL_OPENAPI.yaml) | Path parameter `{account_id}` matches both `uuid` and URL-encoded `#EXT#` UPN lookups (`ACT-01`/`TST-25`) | Parameter schema required `format: uuid`, contradicting `%23EXT%23` UPN requests | OpenAPI draft set `format: uuid` on path parameters instead of `type: string` | Updated `{account_id}` path parameter schema to `type: string` with UPN/UUID description | `OPENAPI_3_1_VALID=OK` & `%23EXT%23` live test `200 OK` | None |

---

## 2. External Blockers & Accepted Limitations (Non-Software)

1. **`DEC-05` (`AUTOMATIONEDGE_TEST_PENDING`)**: Live AutomationEdge `ARC 6.5-R4.7` (`Integration A`) and Engine REST (`Integration B`) executions have not run against an active AE server/agent. Target workflows, variable bindings, and prerequisites are documented in [ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md](./ENTRA_AUTOMATIONEDGE_INTEGRATION_GUIDE.md).
2. **`DEC-06` (`ACT-10` Graph Reference)**: Canonical active PIM removal (`POST .../entitlements/{eid}/remove`) is fully verified (`200 COMPLETED`), while the Microsoft Graph `adminRemove` wire-level `scheduleInfo` specification remains `PARTIALLY VERIFIED`.
3. **No Live Microsoft Tenant Execution**: Official Microsoft Learn documentation was used as the behavioral oracle (`ALLOW_REAL_MICROSOFT_ENDPOINTS=false`).
4. **Excluded P0-Candidate & `S4` Scope**: `ACT-18`/`24` (`S4` user delete/restore), `ACT-19`–`22` (Group `/$ref` & App Roles), and `ACT-23` (`/beta` Hybrid SOA) remain excluded per `DEC-03`, `DEC-04`, and `DEC-06`.
