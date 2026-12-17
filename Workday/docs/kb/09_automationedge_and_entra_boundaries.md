# 09 — AutomationEdge Workday Integration & Microsoft Entra Boundaries

- **Document ID**: `WD-KB-09`
- **Status**: Phase 2 Complete *(subject to documented limitations: remote AE Server REST OpenAPI schemas `SRC-AE-028` and EPD portal require customer login)*
- **Last Updated**: 2026-12-14
- **Knowledge Base Categories Covered**: Category 16 (*AutomationEdge Integration Requirements*) & Category 17 (*Microsoft Entra ID Integration Boundaries*)
- **Evidence Sources**: `SRC-AE-001`–`028` ([AutomationEdge Reference Library](../External%20documentation%20links/AutomationEdge/README.md)), `SRC-MSFT-001`–`008` ([Microsoft Entra Reference Library](../External%20documentation%20links/Microsoft_Entra/README.md)), `SRC-WD-005`, `007`, `011`, `017`, `018`, `024`–`028`, `037`, `043`–`045`, `060`, `063`, `072`

---

## 1. Purpose & Scope

This knowledge base chapter establishes the verified technical realities connecting three platforms for **SupportFlo Enterprise Employee Offboarding**:
1. **AutomationEdge (`8.5.0` / `8.4.0`)**: Actual installed local Process Studios, Runtime Agents, synced plugin JARs, HTTP/REST/SOAP capabilities, credential handling, and workflow resilience patterns.
2. **Workday HCM APIs & Business Processes**: Phase 1 verified REST (`staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1`), SOAP `v47.1` (`Staffing`, `Human_Resources`, `Integrations`), RaaS, and Orchestrate boundaries.
3. **Microsoft Entra ID**: Direct Microsoft Workday HR provisioning (`Get_Workers` SOAP connector) vs SupportFlo + AutomationEdge policy orchestration, separating authoritative responsibilities.

---

## 2. Installed AutomationEdge Environment Inventory (Area A)

Read-only inspection of `D:\Applications\` and host services (`2026-12-14`, `SRC-AE-001`, `SRC-AE-002`) established:

| Component | Local Installation Path | Observed Version / Build / JRE | Role & Runtime Status | Synced / Installed Plugins Relevant to Workday | Source |
|---|---|---|---|---|---|
| **AutomationEdge Server** | *Not installed locally* | Remote HTTPS servers configured in PS/Agent properties *(URLs/org codes redacted)* | Central UI, tenant, credential vault, workflow scheduler, plugin repository | REST Engine `/aeengine/rest` OpenAPI schemas gated (`GAP-01`, `SRC-AE-028`) | `SRC-AE-001`, `005`, `028` |
| **PS-EDGEAI** | `D:\Applications\Process-Studio-EDGEAI` | **PS `8.5.0`**, JRE `21.0.11+10-LTS` | Authoring IDE (`105` plugins) | `Advanced-REST-Client` `6.5-R4.7`, `Web-Services` `4.4-R4.7` (`WebServiceMeta`, `HTTPPOSTMeta`, `HTTPMeta`, `RestMeta`), `XML` `6.1-R4.7`, `Human-in-Loop` `1.3-R4.7`, `AE-Core` `3.2-R4.7`, `OOTB-Plugin` `13.3-R4.7`, `Utility` `7.6-R4.7`, `Python-Script` `6.2-R4.7`, `Powershell-Script` `6.1-R4.7`. **Zero `workday` plugins.** | `SRC-AE-001`, `003` |
| **PS-NARAYAN_JAGTAP** | `D:\Applications\Process-Studio-NARAYAN_JAGTAP` | **PS `8.5.0`**, JRE `21.0.11+10-LTS` | Authoring IDE (`101` plugins) | `Advanced-REST-Client` `6.6-R4.8`, `XML` `6.1-R4.7`, `OOTB-Plugin` `13.4-R4.8`, `AE-Core` `3.2-R4.7`, `Utility` `7.6-R4.7`, `Python-Script` `6.2-R4.7`, `Powershell-Script` `6.1-R4.7`. **NO `Web-Services` & NO `Human-in-Loop`; zero `workday` plugins.** | `SRC-AE-001`, `003` |
| **PS-t4_US_MSP** | `D:\Applications\t4_Process-Studio-US_MSP` | **PS `8.5.0`**, JRE `21.0.11+10-LTS` | Minimal tenant IDE (`7` plugins) | Includes `Advanced-REST-Client` `6.5-R4.7`; minimal set only. | `SRC-AE-001` |
| **PS-Z_NARAYAN1** | `D:\Applications\Z_Process-Studio-NARAYAN_JAGTAP1` | **PS `8.4.0`**, JRE `21.0.9+10-LTS` | Legacy authoring IDE (`0` `psplugins` folder) | Empty local `psplugins/`. | `SRC-AE-001` |
| **Agent-Default** | `D:\Applications\Agent\ae-agent` | **AE `8.5.0` Build `12`**, JRE `21.0.11` | Registered unattended Agent (`registered=true`, stopped; local ports `8121`/`8105`) | **ONLY 4 synced plugins**: `292_Advanced-REST-Client` (`6.5-R4.7`), `297_AE-Core` (`3.2-R4.7`), `340_OOTB-Plugin` (`13.3-R4.7`), `357_Utility` (`7.6-R4.7`). | `SRC-AE-002`, `003` |
| **Agent-T4_US_MSP** | `D:\Applications\T4ae-agent-US_MSP\ae-agent` | **AE `8.5.0` Build `12`**, JRE `21.0.11` | Registered unattended Agent (`registered=true`, stopped; local ports `8100`/`8118`) | **ONLY 6 synced plugins**: `195_Advanced-REST-Client`, `199_AE-Core`, `203_OOTB-Plugin`, `211_Jira`, `226_Utility`, `266_ServiceNow`. | `SRC-AE-002` |

### Critical Deployment Finding: Process Studio vs Runtime Agent Plugin Skew
Per `SRC-AE-006` and `SRC-AE-007`, Process Studio only downloads plugins assigned to its tenant on AE Server, and Agents only sync enabled workflow plugins (`SRC-AE-013`). Currently, **neither local Runtime Agent has `Web-Services`, `XML`, `Human-in-Loop`, `Python-Script`, or `Powershell-Script` synced**, leaving only:
- HTTP transport: `AdvancedRestClientMeta` (`6.5-R4.7`),
- JSON/scripting/loop/delay/try-catch: `JsonInputMeta`, `JsonOutputMeta`, `LoopStartMeta`, `LoopContinueMeta`, `LoopBreakMeta`, `DelayMeta`, `TryMeta`, `CatchMeta`, `ScriptValuesMod`, `Janino` (`OOTB-Plugin 13.3-R4.7`),
- Core & string helpers: `FetchCredentialMeta`, `SetWorkflowResultMeta`, `AuditLogStepMeta`, `DebugLogStepMeta`, `IntermidiateStatusMeta` (`AE-Core 3.2-R4.7`), plus `RegexEvalMeta`, `ReplaceStringMeta`, `CalculatorMeta` (`Utility 7.6-R4.7`).

---

## 3. Dedicated Workday Connector Investigation (Area C)

**Result for `WD-OQ-011` (`Dedicated Workday Connector`)**: **`NOT_FOUND_AFTER_RESEARCH`** *(with EPD gated boundary noted)*

Evidence across four independent checks:
1. **Local Process Studio & Agent Syncs (`SRC-AE-001`, `SRC-AE-002`)**: Zero Workday JARs, steps, or entries across all 4 Process Studios (`105`, `101`, `7`, `0` plugins) and both Runtime Agents (`4`, `6` plugins).
2. **Local Official PDF Manual Archive (`SRC-AE-003`)**: Zero `workday` occurrences across all 7 extracted AutomationEdge PDF manuals (including `AE_R4.0_Standard_Plugin_Reference_Guide`).
3. **Public AutomationEdge Sitemaps (`SRC-AE-004`)**: Exhaustive URL check across all `1,748` URLs in `aeug/8.5` (`87`), `sag/8.5` (`18`), `psug/8.5` (`17`), `plugins/standard 4.7` (`274`) & `4.8` (`275`), and `plugins/advanced 4.7` (`536`) & `4.8` (`541`) returned **0 Workday plugin URLs**.
4. **Gated Enterprise Limitation (`SRC-AE-028`)**: `https://docs.automationedge.com/ais/ais-main/sitemap.xml` returned `HTTP 403`, and commercial AutomationEdge Electronic Product Distribution (EPD) packages behind `support.automationedge.com` require login. Therefore, we cannot prove absence of an unindexed commercial EPD add-on, **but our target environment relies exclusively on verified generic steps (`Advanced-REST-Client` + JSON/XML/scripting)**, which completely eliminates external vendor-plugin lock-in (`WD-OQ-011`).

---

## 4. Workday REST & SOAP Integration Capabilities in AutomationEdge (Areas D & E)

### 4.1 REST, WQL, and RaaS Calls (`SRC-AE-016`–`022`)
- **`Advanced REST Client` (`AdvancedRestClientMeta` `6.5-R4.7` synced on both Agents)**:
  - **Supported natively**: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`; dynamic URLs (`?{field}` / `${var}`); query parameters; custom HTTP headers (`Headers` tab with field substitution); `raw` JSON/XML bodies; retry on specific HTTP codes (`408, 429, 502, 503, 504`, `0–10` retries, `100–300,000 ms` delay); `60s` default request timeout; PKCS#12 mutual-TLS keystore & custom truststore; authenticated Proxy & `No-Proxy` hosts (`localhost;127.0.0.1`); full response capture (`ArcRespStatus`, `ArcRespTime`, `ArcResponseHeaders`, `ArcRespCookies`, `ArcRespBody`) and error hops (`SUPPORTS_ERROR_HANDLING`).
  - **Paired cleanly with**: `JSON Input` & `JSON Output` (`OOTB-Plugin 13.3-R4.7`, synced on both Agents) for extracting paginated `staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1`, and canonical JSON payloads.
  - **Gotcha (`SRC-AE-016`)**: Apache HttpClient strictly enforces RFC 3986 `%XX` hex validation in URLs (any unescaped `%` followed by non-hex throws `URISyntaxException`), and parameter keys must not share case-insensitive names with PS variables/fields.
- **Legacy HTTP Steps (`HTTPClient`, `HTTPPost`, `RESTClient` in `Web-Services 4.4-R4.7`)**: Missing `PATCH`, missing retry config, missing PKCS#12 mutual TLS keystore (`REST Client`), and **not synced onto Agents**. Avoid for Workday simulator integrations.

### 4.2 SOAP Web Services (`v47.1` Complex WSDLs vs Generic HTTP+XML) (`SRC-AE-003`, `016`, `018`, `019`)
1. **`Web Services Lookup` (`WebServiceMeta` in `Web-Services 4.4-R4.7`) — UNSUITABLE FOR WORKDAY**:
   - Missing from `PS-NARAYAN_JAGTAP` and both Runtime Agents (`SRC-AE-001`, `002`).
   - JAR error keys `UnsupportedOperation.ComplexType` / `UnsupportedOperation.MultipleArrays` and HTTP Basic-only auth confirm it cannot parse Workday's `3.15–4.02 MB` `v47.1` deeply nested complex WSDLs or inject WS-Security `UsernameToken` headers (`SRC-AE-003`).
   - AutomationEdge's own official guide (`SRC-AE-018`) advises using SOAP UI + raw HTTP POST for complex XML services.
2. **`Advanced REST Client` (Raw XML Envelope Mode) — VIABLE WITH XML PARSING WORKAROUND**:
   - Can POST raw SOAP 1.1/1.2 XML envelopes (`Content-Type: text/xml; charset=utf-8` + `SOAPAction` header) containing `<wsse:Security><wsse:UsernameToken>` (`{ISU}@{tenant}`) or OAuth `Bearer` header, and receive SOAP `<SOAP-ENV:Fault>` (`HTTP 500`) in `ArcRespBody` (`SRC-AE-016`).
   - **Limitation on currently synced Agents**: Because `XML 6.1-R4.7` (`GetDataFromXML`) and `Python-Script` are **not synced** on `Agent-Default`/`Agent-T4_US_MSP`, parsing verbose Workday SOAP XML responses requires either (a) AE Admin syncing `XML 6.1-R4.7` / `Python-Script 6.2-R4.7` onto the Agent, (b) `Modified Java Script Value` (`ScriptValuesMod`) / `Janino` (`javax.xml.parsers` / regex in `OOTB-Plugin`), or (c) exposing a **SupportFlo Canonical JSON REST API** alongside optional native SOAP/REST surfaces (`WD-OQ-001` Recommendation!).
3. **Async `Terminate_Employee` Tracking**: Even when AE submits a valid SOAP `Terminate_Employee` request, `ArcRespBody` only returns `Event_Reference` (`IN_PROGRESS`). AE workflows must extract the event WID and enter a `StartLoop` + `Delay` + `GET /businessProcess/v1/events/{ID}` (or `Get_Workers`) polling pattern before setting `SetWorkflowResult` (`SRC-AE-025`, `SRC-WD-044`).

---

## 5. Authentication, Credentials & Security Compatibility (Area F)

| Workday Auth Mechanism (`SRC-WD-*`) | AutomationEdge Support (`SRC-AE-*`) | Exact Compatibility & Workaround |
|---|---|---|
| **OAuth 2.0 Client Credentials / Refresh Token** (`Authorization: ID <base64>` header + form body `SRC-WD-026`, `60m` expiry) | **Partial** (`ARC 6.5-R4.7` / `4.8` built-in `OAuth 2.0` + `ARCRestUtil.class` bytecode `SRC-AE-003`, `017`) | Built-in `OAUTH2` emits `Basic <base64>` or body params — **NOT** Workday's `Authorization: ID <base64>`, and supports Client/Password grants only (no Refresh Token UI). Furthermore, `URL_ENCODE` body radio is `#commented out` in `ARC 6.5-R4.7`. **Required Workaround**: Call token endpoint via ARC `raw` body (`grant_type=client_credentials`) + explicit `Headers` tab `Authorization: ID ${base64_creds}` + `Content-Type: application/x-www-form-urlencoded`, parse `access_token` with `JSON Input`, and pass `Authorization: Bearer ?{access_token}` into downstream ARC steps. *(SupportFlo canonical endpoints can accept standard `Bearer` / `Basic` client credentials cleanly without custom `ID` prefixes.)* |
| **WS-Security `UsernameToken`** (`{ISU}@{tenant}` for SOAP `SRC-WD-025`) | **Manual XML only** (`SRC-AE-016`, `018`) | `Web Services Lookup` supports HTTP Basic only. With `Advanced REST Client`, embed `<wsse:Security>` / `<wsse:UsernameToken>` inside the raw SOAP XML envelope fed by `FetchAECredentialDetails` (`result.username`, `result.password`). |
| **AE Server Credential Vault & Secret Masking** (`SRC-AE-025`, `026`) | **Native (AE 8.5+)** | `FetchAECredentialDetails` (synced in `AE-Core 3.2-R4.7` on both Agents) reads Credentials/Pools encrypted via Key Management v2.0 (30-day rotation) and masks `Password`/`Encrypted1`/`Encrypted2`. **Caveat (`SRC-AE-025`)**: `Rename Fields` or string concatenation (`Calculator`) strips secret masking, and `SetWorkflowResult` requires `Plain Text = N` on secret output params (output param values capped at `128` chars!). |
| **mTLS / Custom TLS Truststore** | **Native** (`SRC-AE-016`) | `Advanced REST Client` supports PKCS#12 keystore (`client cert + key`) and truststore files (`Ignore SSL` checkbox available for dev only). |

---

## 6. Microsoft Entra ID Provisioning Boundary & Topology Comparison (Areas H & I)

Official Microsoft Learn references (`SRC-MSFT-001`–`008`) document Microsoft's prebuilt Workday connectors:
- **Inbound Apps**: *Workday to Active Directory User Provisioning* (`SRC-MSFT-002`, requiring an on-prem Windows Provisioning Agent + Entra Connect) and *Workday to Microsoft Entra User Provisioning* (`SRC-MSFT-006`, cloud-only). Both poll Workday SOAP **`Human_Resources.Get_Workers`** (default **`v21.1`**, or **`v30.0+`** with custom XPath expressions) using `{ISU}@{tenant}` credentials, incremental `Transaction_Log_Criteria_Data` + `As_Of_Effective_Date` watermarks, and **Workday `WID`** as the `SourceAnchor` matching key (`SRC-MSFT-004` warns: *use `WID`, NOT `Worker_ID` or `Employee_ID`*).
- **Provisioning Schedule**: Microsoft Graph `synchronizationJob` (`SRC-MSFT-005`) executes asynchronous polling cycles (e.g., `"interval": "PT20M"` in Graph v1.0 schema examples; multi-hour initial full syncs `SRC-MSFT-002`/`006`).
- **Writeback (`SRC-MSFT-008`)**: Uses separate *Workday Writeback* gallery app calling SOAP **`Change_Work_Contact_Information (v30.0)`** strictly for email, username, and phone numbers — never employment lifecycle or Workday account lock.
- **Documented Entra Connector Limitations (`SRC-MSFT-001`)**: No Workday calculated fields, no photo sync, **no advanced retrieval of workers whose Last Day of Work is due**, documented termination propagation delays in **APAC/ANZ**, and temporary attribute-revert quirks on future-dated worker conversions without a dedicated `Future-dated conversions` provisioning group.

### Three-Way Architecture Comparison for SupportFlo Prototype

| Dimension | Model A: Direct Entra HR Provisioning (`Workday -> Entra Sync`) | Model B: SupportFlo + AutomationEdge Orchestration (`Workday -> SupportFlo -> AE -> Targets`) | Model C: Coexisting Hybrid Enterprise Topology (`Entra HR Sync + SupportFlo/AE`) |
|---|---|---|---|
| **Trigger & Latency** | Periodic Entra `synchronizationJob` polling (`PT20M`+ cycles, initial multi-hour sync, documented APAC/ANZ delay; `SRC-MSFT-001`, `005`). | Deterministic `T0` scheduler + immediate push/poll intake (`SupportFlo Design §4`, `§8.1`). | Periodic Entra sync + immediate SupportFlo `T0` execution (race condition if both mutate Entra `accountEnabled`). |
| **Pre-T0 HR Revalidation (`Activity 51`)** | None — applies latest sync watermark blindly without `T0` gate or multi-app check. | Mandatory live Workday read (`hr.get_exit` / `workers/{ID}`) immediately prior to Entra `accountEnabled=false` (`Design §4`). | Duplicate or conflicting writes unless Entra connector scopes out managed leavers. |
| **Concurrent Jobs / Approvals (`Activities 06, 34`)** | Supports `Include_Additional_Jobs=1`, but **cannot** orchestrate SupportFlo Activity `34` pending HR approval reassignment or cross-system tickets. | Native multi-step orchestration across Workday, Entra (`8030`), M365 (`8020`), Azure (`8010`), AWS (`8000`), Intune (`5001`), ServiceNow, Jira. | Ownership split must be rigorously partitioned. |
| **Token / Session Revocation (`revokeSignInSessions`)** | Account disablement via sync (`accountDisabled`), optionally extended with separate Entra ID Governance Lifecycle Workflows (`SRC-MSFT-007`). | Explicit step sequence: disable login, revoke refresh tokens, strip privileged RBAC/PIM, remove groups, independently read back state. | Risk of partial/out-of-order state if Model A disables before Model B revokes/audits. |
| **Verdict for Workday Simulator** | **Unsuitable alone** — omits `T0` precision, Activity `34`, and SupportFlo orchestration (`WD-OQ-003`). | **Recommended Core Topology for SupportFlo** (`SupportFlo Design`) — Workday acts purely as HR System of Record; SupportFlo plans/schedules/verifies; AE executes; Entra owns cloud identity state. | Documented as realistic enterprise co-existence profile (disable/exclude Workday inbound leaver overwrite or model sync drift during reconciliation `T09`/`T25`). |

---

## 7. Workday Activities Mapping (`SupportFlo` -> Workday API -> AutomationEdge Step) (Area J)

| Activity | SupportFlo Requirement (`Design`) | Target Workday Mechanism (`Phase 1`) | Recommended AutomationEdge Execution Pattern (`Phase 2`) |
|---|---|---|---|
| **01** | Receive approved exit (`EXIT_APPROVED`, `CONTRACT_END_APPROVED`, `EMERGENCY_EXIT_APPROVED`) | SupportFlo canonical webhook push (or Tenant Orchestrate `SRC-WD-017`) / Pull via `GET /businessProcess/v1/events` or SOAP `Get_Workers` (`Transaction_Log_Criteria_Data`) (`WD-REQ-01`) | Push into AE Generic Integration Service / `/aeengine/rest` (`SRC-AE-027`, `028`) OR AE scheduled workflow polling via `Advanced REST Client` + `JSON Input` (`SRC-AE-016`, `023`) |
| **02** | Validate approval & employment | `GET /staffing/v7/workers/{ID}`, `GET /common/v1/workers/{ID}`, `GET /businessProcess/v1/events/{ID}` (`WD-REQ-02`, `05`) | `FetchAECredentialDetails` -> `Advanced REST Client` (`GET` + retry) -> `JSON Input` + `Filter Rows` / `Try-Catch` (`SRC-AE-016`, `023`, `025`) |
| **04** | Resolve timezone & country policy | Workday `dateTimeZone` / Worker Location & Country fields + tenant localization rules + SupportFlo policy engine (`WD-REQ-03`) | `Advanced REST Client` -> `JSON Input` -> `Modified Java Script Value` / `Formula` (lookup worker IANA TZ -> UTC `effective_at` if policy computed in AE/SupportFlo) |
| **06** | Check concurrent employment, transfer & rehire | `GET /staffing/v7/workers/{ID}` inspecting `primaryJob` + `additionalJobs[]` *(no `/workers/{ID}/jobs` path exists)*; SOAP `Get_Workers` (`WD-REQ-04`) | `Advanced REST Client` -> `JSON Input` parsing `additionalJobs[]` array length & status (`active` vs `terminated`) |
| **34** | Reassign HR approvals & reporting responsibilities | Discover steps via `GET /businessProcess/v1/events?status=IN_PROGRESS` & `/inProgressSteps`; mutate via `POST /businessProcess/v1/eventSteps/{ID}/reassign` or SOAP `Assign_Roles` (`WD-REQ-05`, `06`) | `StartLoop` over `inProgressSteps[]` -> `Advanced REST Client` (`POST .../reassign`) -> `ContinueLoop` -> `SetWorkflowResult` (`SRC-AE-016`, `025`) |
| **51** | Revalidate latest HR status & effective time at `T0` | Live re-read (`GET /staffing/v7/workers/{ID}`, `GET /businessProcess/v1/events/{ID}`, and/or canonical `hr.get_exit`) (`WD-REQ-07`) | `Advanced REST Client` (`Try/Catch` handling `429/500/503` -> fail closed without Entra mutation!) -> gate Entra workflow (`SRC-AE-016`, `025`) |

---

## 8. Technology Stack & Port Allocation Recommendation (`WD-OQ-017`)

Observed workspace sibling architecture (`2026-12-14`):
- **AmazonWebServices**: FastAPI `0.115.6` + Uvicorn + SQLAlchemy `2.0.36` + Alembic + SQLite (`WAL`), React `18.3.1` + Vite (`3000` UI / `8000` API).
- **Azure**: FastAPI `0.115.6` + SQLite (`WAL`), React `18.3.1` + Vite (`3010` UI / `8010` API).
- **Microsoft365AndPurviewSimulator**: Python/FastAPI + React + Vite + SQLite (`3020` UI / `8020` API).
- **MicrosoftEntraID**: FastAPI `0.138.0` + Pydantic `2.13` + SQLAlchemy `2.0.52` + Alembic + SQLite (`WAL`), React `19` + Vite (`3030` UI / `8030` API).
- **Intune_Simulator**: Python REST (`5001`).
- **Host DBs & AE Agent Ports**: PostgreSQL `16` listening on `5432`; MySQL on `3306`; AE Agent-Default configured on `8121`/`8105`; AE Agent-T4 on `8100`/`8118`.

**Stage 02 Stack Recommendation for Workday Simulator** *(pending Stage 02 approval)*:
- **Backend**: **Python `3.11.9` + FastAPI + SQLAlchemy + Alembic** (plus `lxml` / `defusedxml` ONLY if native SOAP `v47.1` XML surface is selected under `WD-OQ-001`) — aligns cleanly with all sibling simulators and host Python tooling.
- **Database**: **SQLite (`WAL` mode + Alembic migrations)** for zero-dependency single-node portability matching all 4 P0 sibling simulators, OR **PostgreSQL `16` (`5432`)** via SQLAlchemy URL configuration if 500-worker concurrent stress testing needs row-level locking without `SQLITE_BUSY`.
- **Frontend**: **React + TypeScript + Vite**.
- **Conflict-Free Port Allocation**: **Backend `8040` / Frontend `3040`** (directly follows `8000/3000` -> `8010/3010` -> `8020/3020` -> `8030/3030` progression; avoids `5001`, `5432`, `3306`, `8100`–`8121`).
