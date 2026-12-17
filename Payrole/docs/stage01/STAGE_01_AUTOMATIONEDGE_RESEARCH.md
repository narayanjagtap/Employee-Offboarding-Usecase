# Stage 01 — Phase 2: AutomationEdge Research

Research date: 2026-12-14. Method: direct inspection of the local AutomationEdge installations under `D:\Applications`, the plugin folders, the Process Studio workspaces, the sibling evidence file `MicrosoftEntraID/docs/ENTRA_AUTOMATIONEDGE_ENVIRONMENT_EVIDENCE.md` (re-checked, not trusted blindly), and the Advanced REST Client (ARC) step knowledge base.

## 1. Findings against the 18 required questions

| # | Question | Finding | Evidence |
|---|---|---|---|
| 1 | AE Server version | **No AutomationEdge Server is installed locally.** Agent configs point to remote HTTPS servers for which no authorised test access exists | VERIFIED (absent) |
| 2 | Process Studio version | 8.5.0 (`lib/process-studio-ui-8.5.0.jar`, `process-studio-engine-8.5.0.jar`); other copies include 8.4.0 | VERIFIED |
| 3 | Workday-related connectors/plugins | **None.** `psplugins/` contains no Workday or payroll plugin | VERIFIED (absent) |
| 4 | Connector version | Not applicable (no connector) | NOT APPLICABLE |
| 5 | Payroll-related actions | None available | VERIFIED (absent) |
| 6 | Generic REST/SOAP mechanism | **Advanced REST Client** plugin (`psplugins/Advanced-REST-Client`, 6.5-R4.7 on agents, 6.6-R4.8 in PS) and OOTB-Plugin | VERIFIED |
| 7 | Authentication configuration | ARC `auth` block: NONE, BASIC, BEARER_TOKEN, **OAUTH2** (CLIENT_CRED / PASSWORD_CRED; client auth via Basic header or body) | VERIFIED (plugin KB) |
| 8 | Credential handling | `secret=Y` workflow parameters or AE Credential parameters; ARC secret fields are encrypted by PS on save | VERIFIED (plugin KB) |
| 9 | Configurable endpoints | URL is a literal, `${parameter}` or a row field, so a simulator base URL is configurable | VERIFIED |
| 10 | Workflow input fields | Workflow parameters (runtime / configuration-time) | VERIFIED |
| 11 | Workflow output fields | `SetWorkflowResult` status, message and output fields | VERIFIED |
| 12 | Variable mapping | `${var}` substitution in step fields; `?{field}` in raw bodies; JsonInput (JSONPath) to parse responses | VERIFIED |
| 13 | Error handling | Step error hops / Try-Catch; HTTP status is returned in a field (not thrown) | VERIFIED |
| 14 | Timeout | `requestTimeoutSeconds` per step (default 60) | VERIFIED |
| 15 | Retry | No built-in Retry-After support; retry must be a bounded loop with a fixed delay | VERIFIED |
| 16 | Base URL / port | Free-form in the URL | VERIFIED |
| 17 | HTTPS/SSL | Truststore/keystore and ignore-verification switch; the delivered workflow keeps verification on | VERIFIED |
| 18 | Callback/async support | No inbound webhook listener in a workflow; async completion must be **polled** (or delivered to SupportFlo, not AE) | VERIFIED (no listener step) / ASSUMED for server-side features |

## 2. Workflow evidence search

- `ps-workspace` folders of all Process Studio copies were searched for payroll, clearance or Workday `.psw`/`.psp` files: **none found**. VERIFIED.
- No exported workflow, screenshot or connector configuration for a Workday payroll integration exists in the workspace. VERIFIED.

## 3. Headless execution check (Phase 8B precondition)

| Runner | Result | Evidence |
|---|---|---|
| `com.automationedge.ps.pan.Pan` (Process Studio 8.5.0) | Prints *"This functionality is no longer available! Please use Process Studio or AutomationEdge to execute workflows."* | VERIFIED (executed 2026-12-14) |
| `com.automationedge.ps.kitchen.Kitchen`, `com.automationedge.ps.pkg.JarPan` | Stub classes (< 1.5 KB), no execution | VERIFIED |
| Local AE agents | Installed, stopped; no AE Server to register with | VERIFIED |

The runner is deliberately disabled by the vendor and was **not** worked around: a self-made harness would not be AutomationEdge execution evidence.

## 4. Proven integration mechanism

The only integration path available in this installation is: **Process Studio workflow → Advanced REST Client step (OAuth2 client credentials) → simulator canonical REST API**. A ready-to-import, validator-clean workflow implementing FIN-ACT-01 and FIN-ACT-02 was authored (`automationedge/Payroll_Clearance_Sim_Integration/WF_Finance_Initiate_Clearance.psw`). Its exact HTTP requests were replayed against the running simulator and accepted.

## 5. Conclusion

| Item | Status |
|---|---|
| Native Workday payroll connector | **NOT AVAILABLE** |
| ARC-based integration design | VERIFIED (configuration evidence) |
| Live AutomationEdge workflow execution | **BLOCKED**: no AE Server, agents stopped, headless runner disabled. Needs a manual run in Process Studio dev mode or an AE Server + agent |
