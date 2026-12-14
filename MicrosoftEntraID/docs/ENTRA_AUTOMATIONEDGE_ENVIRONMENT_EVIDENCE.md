# AutomationEdge Environment Evidence & Integration Analysis (Microsoft Entra ID Simulator)

> **Purpose**: Environment discovery, installed plugin inspection (`Process Studio`, `Runtime Agent`, `Advanced REST Client`, `Office365`, `Active Directory`, `Azure`, `OOTB-Plugin`/`Try-Catch`), bidirectional integration analysis (**Integration A** vs. **Integration B**), and safe connectivity verification record for the **Microsoft Entra ID** simulator.  
> **Scope Boundary**: Read-only environment verification and capability analysis only. Zero application code created, zero live tenant/account mutations performed, zero credentials or private tenant hostnames exposed, and no live AutomationEdge runtime compatibility claimed without actual execution evidence.

---

## 1. Evidence Sources & Classification Rules

| Classification | Basis in This Document |
| :--- | :--- |
| **`VERIFIED (ENV)`** | Observed directly in local filesystem directories (`D:\Applications\...`), JAR `META-INF/MANIFEST.MF` files, Java bytecode string/enum constants, `.properties` resource bundles, bundled local HTML plugin guides, and sanitized agent configuration files. |
| **`VERIFIED (AE-DOC)`** | Documented in fetched `docs.automationedge.com` guides (see [MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md](./Official%20documentation%20links/MICROSOFT_ENTRA_ID_TECHNICAL_KNOWLEDGE_BASE.md)). |
| **`VERIFIED (MSFT-DOC)`** | Documented in fetched Microsoft Learn documentation. |
| **`PARTIALLY VERIFIED`** | Partial confirmation from search-indexed vendor pages (`support.automationedge.com` SPA articles) or client JAR endpoint constants without full server-side schema/runtime verification. |
| **`ASSUMED`** | Engineering inference from observed plugin code/configuration; requires live execution test to confirm. |
| **`UNVERIFIED`** | Component not installed locally, inaccessible server API spec, or live test not yet executed. |
| **`NOT APPLICABLE`** | Installed plugin/capability outside Microsoft Entra ID simulator scope. |

**Security & Sanitization Note**: Local configuration files (`.aeconf`, `aeagent.properties`) contain sensitive deployment metadata (tenant org codes, external server URLs, agent keys, usernames). All such values were redacted automatically during inspection; only schema keys, version strings, protocol schemes (`https`), and non-secret capability flags are recorded here.

---

## 2. Installed AutomationEdge Environment Inventory (`Part A`)

### 2.1 Platform Components & Runtime Status

Inspection of `D:\Applications\`, Windows services, and active processes established the following **installed** (vs. inaccessible) components:

| Component | Installed / Accessible Paths | Installed Version (`VERIFIED (ENV)`) | Evidence Source | Runtime State During Inspection |
| :--- | :--- | :--- | :--- | :--- |
| **AutomationEdge Server** | **Not installed locally** (remote `https` server configured in PS `.aeconf` & Agent `aeagent.properties`) | **`UNVERIFIED`** | `.aeconf` / `aeagent.properties` show external `https` URLs (`len=30`), no local AE Server directory/service (`Get-Service` + `Win32_Process` empty) | Remote / Inaccessible (requires AE Server About screen or `/aeengine/rest/...` version query from authorized admin) |
| **Process Studio (`PS-EDGEAI`)** | `D:\Applications\Process-Studio-EDGEAI\process-studio` | **`8.5.0`** (Temurin JRE `21.0.11+10-LTS`) | `lib/process-studio-engine-8.5.0.jar` (`Implementation-Version: 8.5.0`), `auditlog-models-8.5.0.jar`, `java/release` | Installed on disk; not running |
| **Process Studio (`PS-NARAYAN`)** | `D:\Applications\Process-Studio-NARAYAN_JAGTAP\process-studio` | **`8.5.0`** (Temurin JRE `21.0.11+10-LTS`) | `lib/process-studio-engine-8.5.0.jar` (`Implementation-Version: 8.5.0`), `java/release`, bundled HTML refs | Installed on disk; not running |
| **Process Studio (`PS-T4_US_MSP`)** | `D:\Applications\t4_Process-Studio-US_MSP\process-studio` | **`8.5.0`** (Temurin JRE `21.0.11+10-LTS`) | `lib/process-studio-engine-8.5.0.jar` (`Implementation-Version: 8.5.0`), `java/release` | Installed on disk (minimal `7`-plugin `psplugins/`); not running |
| **Process Studio (`PS-Z_NARAYAN1`)** | `D:\Applications\Z_Process-Studio-NARAYAN_JAGTAP1\process-studio` | **`8.4.0`** (Temurin JRE `21.0.9+10-LTS`) | `lib/process-studio-engine-8.4.0.jar` (`Implementation-Version: 8.4.0`), `java/release` | Installed on disk; not running |
| **Runtime Agent (`Agent-Default`)** | `D:\Applications\Agent\ae-agent` | **`8.5.0` Build `12`** (Temurin JRE `21.0.11+10-LTS`) | `conf/aeagent.properties` (`ae.version = 8.5.0`, `ae.build.number = 12`), `lib/aeagent-app-8.5.0.jar`, `upgrade/aeagentupgrade-8.5.0-complete.jar`, `jre21.0.11/release` | Registered (`aeagent.registered = true`), historical logs present; **not running** during inspection |
| **Runtime Agent (`Agent-T4_US_MSP`)** | `D:\Applications\T4ae-agent-US_MSP\ae-agent` | **`8.5.0` Build `12`** (Temurin JRE `21.0.11+10-LTS`) | `conf/aeagent.properties` (`ae.version = 8.5.0`, `ae.build.number = 12`), `lib/aeagent-app-8.5.0.jar`, `upgrade/aeagentupgrade-8.5.0-complete.jar` | Registered (`aeagent.registered = true`); **not running** during inspection |

> **Evidence Gap for AutomationEdge Server (`UNVERIFIED`)**: To confirm the target AutomationEdge Server version (for example, whether it meets `5.1.x+` compatibility notes seen in plugins), the user must supply an authorized AutomationEdge Server **About / System Information** screenshot or authorized tenant admin UI version readout.

---

### 2.2 Installed Plugin Inventory (`psplugins/`)

Plugins in Process Studio and Runtime Agents reside inside `psplugins/` rather than `plugins/`. **Crucial Deployment Finding (`VERIFIED (ENV)`)**: Only `Advanced-REST-Client`, `AE-Core`, `OOTB-Plugin`, and `Utility` (plus `Jira`/`ServiceNow` on T4) are currently synced onto the Runtime Agents; **`Office365`, `active-directory`, and `Azure` are NOT present on either Runtime Agent**, and there is a **`4.7` vs. `4.8` plugin version skew** between `PS-NARAYAN` (`4.8`) and both Runtime Agents + `PS-EDGEAI`/`PS-T4_US_MSP` (`4.7`).

| Plugin | Artifact / Folder Name | `PS-EDGEAI` (`8.5.0`) | `PS-NARAYAN` (`8.5.0`) | `PS-T4_US_MSP` (`8.5.0`) | `Agent-Default` (`8.5.0`) | `Agent-T4_US_MSP` (`8.5.0`) | `MANIFEST.MF` / JAR Findings (`VERIFIED (ENV)`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Advanced REST Client** | `Advanced-REST-Client` (`292_*` / `195_*` on Agents) | `6.5-R4.7` (`4.7`) | **`6.6-R4.8` (`4.8`)** | `6.5-R4.7` (`4.7`) | `6.5-R4.7` (`4.7`) | `6.5-R4.7` (`4.7`) | Primary HTTP/REST step; `4.7` and `4.8` share nearly identical request/auth/retry/response fields (`4.8` adds `AEServerApi` & NTLM UI keys). |
| **Office365** | `Office365` | `11.5-R4.7` (`4.7`) | Installed | **Not present** | **Not synced** | **Not synced** | Contains **`25` `*Meta.class` files** (`23` documented steps in bundled `Office365_STEPS.htm` v11.4 R4.7). Missing block sign-in, `revokeSignInSessions`, PIM/roles, MFA methods, `appRoleAssignments`, audit/signIns. |
| **Active Directory** | `active-directory` | `10.1-R4.7` (`4.7`) | Installed | **Not present** | **Not synced** | **Not synced** | On-premises AD PowerShell steps only (`createaccount`, `disableaccount`, `removefromgroup`, `moveaccount`, etc.); not Entra ID. |
| **Azure** | `Azure` | `2.2-R4.7` (`4.7`) | Installed | **Not present** | **Not synced** | **Not synced** | Contains **only 4 VM action Meta classes**: `GetVMPropertiesMeta`, `StartVMMeta`, `StopVMMeta`, `RestartVMMeta` (**`NOT APPLICABLE`** to Entra ID). |
| **OOTB-Plugin (Try / Catch & JSON)** | `OOTB-Plugin` (`340_*` / `203_*` on Agents) | `13.3-R4.7` (`4.7`) | `13.4-R4.8` (`4.8`) | **Not present** | `13.3-R4.7` (`4.7`) | `13.3-R4.7` (`4.7`) | Houses **`TryMeta`**, **`CatchMeta`**, **`JsonInputMeta`**, and **`JsonOutputMeta`** (confirmed inside `ootb-plugin-13.3-R4.7-complete.jar`). |
| **AE-Core** | `AE-Core` (`297_*` / `199_*` on Agents) | `3.2-R4.7` (`4.7`) | `3.2-R4.7` (`4.7`) | **Not present** | `3.2-R4.7` (`4.7`) | `3.2-R4.7` (`4.7`) | Contains `AEFileUploadMeta`, `AEFileDownloadMeta`, `AuditLogStepMeta`, `DebugLogStepMeta`, `FetchCredentialMeta`, `IntermidiateStatusMeta`, `SetWorkflowResultMeta`, `SendEmailMeta`. |
| **Utility** | `Utility` (`357_*` / `226_*` on Agents) | `7.6-R4.7` (`4.7`) | `7.6-R4.7` (`4.7`) | **Not present** | `7.6-R4.7` (`4.7`) | `7.6-R4.7` (`4.7`) | Contains `45` workflow steps (`FilterRowsMeta`, `FormulaMeta`, `JavaFilterMeta`, `ReplaceStringMeta`, `WriteToLogMeta`, `SSHMeta`, etc.). |
| **Web-Services (Legacy REST/HTTP)** | `Web-Services` | `4.4-R4.7` (`4.7`) | Installed | **Not present** | **Not synced** | **Not synced** | Contains legacy `HTTPMeta`, `HTTPPOSTMeta`, `RestMeta`, `WebServiceMeta`, SFTP/FTP steps. |
| **Scripting & Other Full Catalog Plugins** | `Powershell-Script`, `Python-Script`, `LDAP`, `Intune`, `SalesforceREST`, `BMC-Remedy-REST` | Installed (`105` total) | Installed (`101` total) | Not present | Not synced | Not synced | Available locally in `PS-EDGEAI` / `PS-NARAYAN` (`execute-powershell-script-6.1-R4.7`, `pythonscript-6.2-R4.7`), not synced to Agents. |

> **Important Nuance on Plugin Documentation**: Where `active-directory`, `Azure`, or `Office365` lack dedicated Entra ID offboarding steps in their JAR `*Meta.class` inventory, that documents only their shipped native step catalog—generic extensibility via `Advanced-REST-Client`, `Web-Services`, `Powershell-Script`, or `Python-Script` remains an independent technical option.

---

## 3. Deep Binary & Configuration Analysis: Installed `Advanced REST Client`

Inspecting `advanced-rest-client-6.5-R4.7-complete.jar` (installed on both Runtime Agents & `PS-EDGEAI`/`PS-T4_US_MSP`), `advanced-rest-client-6.6-R4.8-complete.jar` (`PS-NARAYAN`), and the local `Advanced-REST-Client_STEPS.htm` (`Release 4.8`, `Plugin Version 6.5`) directly verifies every required capability below (`VERIFIED (ENV)` unless explicitly marked):

### 3.1 HTTP Request Configuration (`VERIFIED (ENV)`)

| Feature Investigated | Installed `6.5-R4.7` / `6.6-R4.8` Finding | Binary / Resource Evidence |
| :--- | :--- | :--- |
| **HTTP Methods** | Supports **`GET`**, **`PUT`**, **`DELETE`**, **`POST`**, **`HEAD`**, **`OPTIONS`**, **`PATCH`**, plus dynamic **`Get Method from field?`** (`MethodField`). | `AdvancedRestClient.Dialog.HttpMethods.ToolTip`; `Get Method from field?` |
| **Static & Variable URL** | Supports static URL text, `${VAR}` environment variable substitution (`environmentSubstitute`), AND **`Get URL from field?`** (`urlField`) from stream fields. | `substituteFieldAndVariableValues`; `URLField`; `AdvancedRestClientMeta` |
| **Base URL Handling** | **No dedicated Base URL field.** Full URL (or `${BASE_URL}/...` prefix in `URL` / upstream field) is configured per step. | `AdvancedRestClient.Dialog.URL.Label` |
| **Query & Path Parameters** | Dedicated **`Parameters` tab** (`Parameter Key`, `Parameter Value`, `Description`). **Constraint**: Parameter keys must **never** match Process Studio variable/field names (case-insensitive). Path params are embedded cleanly inside `URL` via variable/field substitution. | `local_ARC_STEPS.txt` L23, L154; `requestParamList` |
| **URL Encoding** | Built-in `smartEncode`, `smartEncodePath`, `percentEncode`, and `preEncodeHashInQueryString` helpers exist in `ARCRestUtil`. Strict **RFC 3986** validation rejects malformed `%XX` triplets with `URISyntaxException` (e.g., unescaped `%` or `#EXT#` in paths must be encoded carefully, e.g., `%23EXT%23`). | `ARCRestUtil.class`; `local_ARC_STEPS.txt` L24–52 |
| **Custom Headers / Content-Type / Accept** | Dedicated **`Headers` tab** supporting `Header Key`, static `Header Value`, and stream **`Header Value Field`** (`requestHeaderList`). Any custom header (such as `Authorization`, `Content-Type`, `Accept`, `ConsistencyLevel`, `client-request-id`) can be set dynamically or statically. | `AdvancedRestClient.Dialog.Tab.Headers.Title`; `ARCHttpHeader` |
| **Request Body Modes** | **`ARCReqBodyType` enum**: `none`, `raw` (`text/plain`, `text/html`, `application/xml`, `application/json`, `text/xml`, `Other`; supports `?{fieldname}` & `${var}` templates + `Get Fields` + `Beautify`), `form-data` (multipart via `MultipartEntityBuilder` with Text/File rows), `read from file` (file size limit check; `.txt/.json/.xml/.html/.js`), `read from field`, `binary`, `GraphQL (Beta)` (no subscriptions). **Gap**: `x-www-form-urlencoded` (`URL_ENCODE`) exists in `ARCReqBodyType` & `ARCRestUtil` (`UrlEncodedFormEntity`), **but its radio button label is `#commented out` in `messages_en_US.properties`** (UI visibility/usability in `4.7`/`4.8` needs live dialog check). | `ARCReqBodyType.class`; `ARCRestUtil.class`; `messages_en_US.properties` L125 (`#...`) |

### 3.2 Authentication Capabilities (`VERIFIED (ENV)`)

| Feature Investigated | Installed `6.5-R4.7` / `6.6-R4.8` Finding | Critical Architectural Finding |
| :--- | :--- | :--- |
| **Auth Types (`ARCAuthType`)** | `4.7`: **`No Auth`**, **`Basic Auth`** (with `Preemptive?` option), **`Bearer Token`** (automatically prepends `Bearer `), **`OAuth 2.0`**. `4.8` adds localization keys for **`NTLM Auth`** (`Domain`, optional `Workstation`). | `ARCAuthType.class`; `local_ARC_STEPS.txt` L170–175 |
| **OAuth 2.0 Grant Types (`ARCGrantType`)** | Supports **`Client Credentials`** (`CLIENT_CRED`) and **`Password Credentials`** (`PASSWORD_CRED`). Does **not** support Authorization Code or Device Code grants. | `ARCGrantType.class` |
| **Independent Token URL & Credentials** | **`Access Token URL` is completely decoupled from request `URL`.** Pointing Request `URL` to `http://localhost:.../v1.0/...` (Entra Simulator) **does NOT alter `Access Token URL`**. `Client ID`, `Client Secret`, `Access Token URL`, `Scope` (space-delimited or blank to omit), `Client Authentication` (`Send as Basic Auth header` vs `Send client credentials in body`), `Resource`, and `Audience` (Password grant) all support `${VAR}` variable substitution (`substituteFieldAndVariableValues`). | `ARCRequestAuthentication.class`; `ARCClientAuthentication.class`; `local_ARC_STEPS.txt` L200–248 |
| **Token Acquisition, Reuse & Expiry** | **`VERIFIED (ENV)` Critical Finding**: Inspecting `AdvancedRestClient.class` and `ARCRestUtil.class` shows `OAUTH2` calls `getOAuthTokenHttpResponse(ARCRequestAuthentication)` synchronously during step/row processing, reads JSON `access_token`, and injects `Bearer`. **No cross-step/cross-row token cache, `expires_in` tracking, or refresh-token reacquisition logic exists inside ARC.** For multi-step workflows, acquiring the token once in an initial REST call and passing `${ACCESS_TOKEN}` into downstream `Bearer Token` steps avoids N+1 token fetches (pending live perf test). | `AdvancedRestClient.class`; `ARCRestUtil.class`; `ARCRequestAuthentication.class` |
| **AE Server Host-Session Checkbox (`4.8` only)** | `4.8` adds `AutomationEdge Server Rest API` checkbox to reuse host PS/Agent session, **but requires AE Server `5.1.x+` AND Process Studio/Agent `8.5.1+`**. Because installed PS & Agents are **`8.5.0`**, this option stays disabled (`ENV` verified). | `messages_en_US.properties` DIFF L17–22; `local_ARC_STEPS.txt` L68–80 |

### 3.3 Response Handling & Downstream Field Mapping (`VERIFIED (ENV)`)

| Output Field (Default Variable Name) | Exposed Value & Downstream Mapping |
| :--- | :--- |
| **`Response Status`** (`ArcRespStatus`) | HTTP status line string (e.g., `"200 OK"`). |
| **`Response Code`** (`ArcRespCode`) | Integer HTTP status code (`200`, `404`, `500`) — **present in BOTH `6.5-R4.7` and `6.6-R4.8`** (clarifies earlier doc note referencing `4.8`). |
| **`Response Time`** (`ArcRespTime`) | Elapsed request duration in milliseconds (`long`). |
| **`Response Headers`** (`ArcResponseHeaders`) | JSON-serialized map of response headers (replaces deprecated `httpRespHeaderField`). |
| **`Response Cookies`** (`ArcRespCookies`) | JSON-serialized cookies returned via Apache `BasicCookieStore`. |
| **`Response Body`** (`ArcRespBody`) | Full response text body (`String`), or written to `Output File` (`ArcRespOutputFile`). |
| **Error Propagation & JSON Extraction** | `AdvancedRestClientMeta$1` exposes **`SUPPORTS_ERROR_HANDLING`** and **`SUPPORTS_LOOP`**. On transport exceptions (`UnknownHost`, SSL, timeout), failure routes to Process Studio error-handling hop (`Try`/`Catch` or step error hop) with `WorkflowFailureReason`. Structured HTTP `4xx`/`5xx` responses populate `ArcRespCode`/`ArcRespBody` cleanly for `Filter Rows` branching. JSON parsing (`@odata.nextLink`, `accountEnabled`, `value[]`) is performed by downstream **`JSON Input` (`JsonInputMeta` in `OOTB-Plugin`)**. |

### 3.4 Reliability, Runtime, SSL, Proxy & Pagination Behavior (`VERIFIED (ENV)`)

| Runtime Behavior | Observed Implementation in `6.5-R4.7` / `6.6-R4.8` |
| :--- | :--- |
| **Timeout Configuration** | `Request timeout in seconds` (default **`60`**s) sets Apache `HttpClient` `connectTimeout`, `connectionRequestTimeout`, and `socketTimeout`. |
| **Retry Count, Delay & Status Filter** | `Max Retries`: `0–10` (default `3`). `Retry Delay (ms)`: `100–300,000` (default `1,000`). `Retry on Status Codes`: rejects `2xx`, out-of-range, and non-retryable 4xx/5xx listed in `ARCRetryStatusCodes`; recommends `408, 429, 500, 502, 503, 504`. *(Note: Retries apply at workflow runtime, NOT when clicking `Test API` in Process Studio!)* |
| **Dynamic `Retry-After` Header Handling** | **NOT SUPPORTED.** `AdvancedRestClient.executeWithRetry` executes fixed `Thread.sleep(retryDelayMs)` and logs `"retrying (attempt {1} of {2}) after {3}ms"`. Handling Microsoft Graph `Retry-After` dynamically requires inspecting `ArcResponseHeaders` via `JSON Input` + scripted wait/loop outside ARC's built-in retry box. |
| **SSL Verification, Truststore & mTLS Keystore** | Supports default JVM truststore, optional **`Ignore SSL certificate verification?`** (`TrustEverythingStrategy` + `NoopHostnameVerifier` — insecure/demo only), custom **`Trust store file` + password**, and optional PKCS#12 **`Key store file` + password** (mTLS). |
| **Proxy Configuration** | Supports **`Use System Proxy`** (Process Studio/Agent proxy settings) or explicit HTTP/HTTPS proxy host, port, username, password, and semicolon-delimited **`Proxy Exceptions (Non-Proxy Hosts)`** (e.g., `localhost;127.0.0.1`). |
| **HTTP Redirects & `@odata.nextLink` Header Preservation** | Uses Apache `CloseableHttpClient` defaults (standard 30x redirect handling; NTLM docs note NTLM credentials are not forwarded across host redirects). Because Graph `@odata.nextLink` is **application-level JSON pagination** (`200 OK`, not HTTP `302`), `@odata.nextLink` must be extracted via `JSON Input` and looped in Process Studio to an ARC `Get URL from field?` step—and **every custom header (e.g., `ConsistencyLevel: eventual`) configured in that looped ARC step's `Headers` tab IS re-sent on each `@odata.nextLink` request**. |

---

## 4. Dual Integration Direction Analysis (`Part B`)

These two integration directions have **strictly separate initiation paths, protocols, and failure domains**:

### 4.1 Integration A — AutomationEdge Calls the Entra ID Simulator (`Workflow -> ARC -> Entra Simulator`)

- **Path**: `AutomationEdge Process Studio / Agent` → `Advanced REST Client` step → `HTTP/HTTPS Microsoft Graph-Compatible Entra ID Simulator`.
- **How Workflow Invokes & Constructs Calls (`VERIFIED (ENV)` + `ASSUMED` runtime flow)**:
  1. Workflow accepts case/target inputs (`user_id`, `userPrincipalName`, action mode, effective timestamp `T0`, simulator base URL) and calls OAuth2 token acquisition (or ARC built-in OAuth2 / `Bearer Token` header if simulator issues/validates bearer JWTs, or `No Auth`/header token matching simulator profile).
  2. ARC builds dynamic URLs via **`Get URL from field?`** or `${SIM_BASE_URL}/v1.0/users/${ENCODED_UPN}` and **`Get Method from field?`** (or dedicated per-method ARC steps: `GET`, `PATCH`, `POST`, `DELETE`).
  3. Authentication header is supplied via `Authorization: Bearer ${ACCESS_TOKEN}` or ARC `Bearer Token` / `OAuth 2.0` (`Access Token URL` decoupled from API destination!).
  4. Request payloads (`{"accountEnabled": false}`, PIM `adminRemove` JSON) are constructed upstream via `JSON Output` or inline `raw` body (`application/json` with `?{field}` / `${var}` templates).
  5. Outputs (`ArcRespCode`, `ArcRespBody`, `ArcResponseHeaders`) feed **`JSON Input`** + **`Filter Rows`** (`429`/`503` backoff, `404` handling, or `Try`/`Catch` error paths).
  6. **Replacing Real Graph Destination**: Completely feasible at configuration level because **both Request `URL` and OAuth `Access Token URL` are independent variable-driven fields** (`VERIFIED (ENV)`), though **untested live** (`ENV-UNVERIFIED`) against an Entra ID simulator.

### 4.2 Integration B — SupportFlo Invokes AutomationEdge Workflows (`SupportFlo -> AE Server Engine REST API -> Agent Execution`)

- **Path**: `SupportFlo Backend` → `AutomationEdge Server (/aeengine/rest/...)` → `Queued AE Request` → `Runtime Agent (8.5.0)` → `Workflow Execution`.
- **Evidence Breakdown (Separating Verified Binary Facts, Official User Guide Facts, and `GAP-01` Missing Server API Schemas)**:
  - **Server UI Operations (`VERIFIED (AE-DOC)`)**: AE Server queues requests across lifecycle states (`New`, `Cancelled`, `Execution Started`, `Complete`, `Failure` [10 categories], `Expired`, `Diverted`, `Intermediate Status`, `Terminated`, `Retry`, `Resubmitted` within `7` days, `Awaiting Input`, `Termination Initiated`). Agent logs retain `15` days (`5`-day filter window); Audit CSV caps at `10,000`/page (`GAP-01` cites `support.automationedge.com` articles).
  - **Installed Client JAR Evidence (`VERIFIED (ENV)`)**: Binary inspection of `aeagent-app-8.5.0.jar`, `common-utils-8.5.0.jar`, `process-studio-core-8.5.0.jar`, and `process-studio-ui-8.5.0.jar` confirms base path **`/aeengine/rest`**, header **`X-session-token`** (alongside PS/Agent variants `ps-session-token`, `agent-session-token`), and internal endpoints (`/aeengine/rest/logout`, `/aeengine/rest/ps/authenticate/v2`, `/aeengine/rest/sso/details`, `/aeengine/rest/tenants/%s/workflows`, `/aeengine/rest/agent/hil/tasks/...`).
  - **External Support Portal Evidence (`PARTIALLY VERIFIED` / `GAP-01` Unresolved)**: Both `support.automationedge.com` links remain JS-rendered SPA shells (`0` fetched body chars). Secondary web search summaries cite `POST /aeengine/rest/authenticate`, `POST /aeengine/rest/execute`, `POST /aeengine/rest/logout`, and `X-session-token`, **but exact production schemas, `8.5.x` server parameter serialization rules, multipart upload syntax, synchronous vs. asynchronous request polling endpoint paths, session-token TTL, and error JSON formats are NOT verified in primary vendor OpenAPI/reference docs**.

### 4.3 Side-by-Side Comparison: Integration A vs. Integration B

| Comparison Dimension | Integration A (`AE -> Entra ID Simulator`) | Integration B (`SupportFlo -> AE Engine`) |
| :--- | :--- | :--- |
| **Initiating Application** | AutomationEdge Runtime Agent / Process Studio workflow | SupportFlo Orchestrator backend |
| **Destination** | Microsoft Graph-compatible Entra ID Simulator REST API | AutomationEdge Server Engine REST API (`/aeengine/rest/...`) |
| **Primary Technology** | `Advanced REST Client` (`6.5-R4.7` on Agents / `6.6-R4.8` in PS) + `JSON Input` + `Try`/`Catch` | HTTP REST Client in SupportFlo targeting AE Engine API |
| **Authentication Mechanism** | Bearer Token / OAuth 2.0 Client Credentials (`Access Token URL` independent from API `URL`) | AE Server session authentication (`X-session-token` via `/aeengine/rest/authenticate` — exact contract `GAP-01`) |
| **Request Contract** | Graph-compatible REST calls (`GET/PATCH/POST/DELETE /v1.0/...`) | AE workflow submission (`workflowName`, `orgCode`, `params[]`, optional runtime file) |
| **Response Handling** | Immediate HTTP status (`ArcRespCode`), JSON body (`ArcRespBody`), headers (`ArcResponseHeaders`) | Async AE `requestId` submission + polling/callback for `Complete`/`Failure` status |
| **Installed Evidence Level** | **`VERIFIED (ENV)` at plugin binary & UI config level; `UNVERIFIED` live execution** | **`PARTIALLY VERIFIED` at client JAR constants & search snippets; Server not installed locally (`UNVERIFIED`)** |
| **Project Requirement Role** | **Required** to demonstrate AE executing Entra offboarding steps against Entra Simulator (unless adapter mocks AE). | **Required** for live SupportFlo -> AE orchestration dispatch; **optional / mockable** if prototype uses direct SupportFlo adapter stub until AE Server sandbox is provisioned. |

> *No final architectural boundary decision is made in this document; both directions remain open for API contract design subject to research closure.*

---

## 5. Safe Connectivity & Execution Verification (`Part C`)

| Test Item | Target Direction | Result | Exact Reason / Missing Prerequisite |
| :--- | :--- | :--- | :--- |
| `GET`, `POST` (JSON), custom header, query param, variable URL, status/body mapping, HTTP error handling, timeout | Integration A (`ARC -> Entra Simulator`) | **`NOT EXECUTED / UNAVAILABLE`** | 1. **No Entra ID simulator REST service exists yet** in `MicrosoftEntraID/` (strict scope prohibits writing code or endpoints to fabricate one).<br>2. Using production Microsoft Graph or external/sibling simulator apps without isolated test wiring is prohibited. |
| OAuth 2.0 Client Credentials test against isolated test IdP | Integration A (OAuth) | **`NOT EXECUTED / UNAVAILABLE`** | No authorized isolated non-production Entra ID test app registration / mock OAuth token endpoint is provisioned in this workspace. |
| AE Server Engine `/aeengine/rest/authenticate` & harmless test workflow submission | Integration B (`SupportFlo -> AE Server`) | **`NOT EXECUTED / UNAVAILABLE`** | 1. **AutomationEdge Server is not installed locally.**<br>2. Configured `.aeconf` / `aeagent.properties` URLs point to remote external HTTPS servers without authorization or designated harmless test workflow.<br>3. Both local Runtime Agents (`8.5.0`) are stopped. |

### Exact Prerequisites Required to Execute Part C Safe Verification Later
1. An isolated local or sandbox Entra ID Simulator (or HTTP echo/mock endpoint) exposing test `GET`, `PATCH`, `POST`, `DELETE`, mock `429 Retry-After`, and mock OAuth `/token` routes.
2. An authorized non-production AutomationEdge Server (`>= 8.5` or `5.1+`) + dedicated non-prod user/service credentials + a harmless no-op test workflow deployed on the tenant.
3. One started local Runtime Agent (`D:\Applications\Agent\ae-agent`) verified active (`psplugins` synced, optionally aligned between `6.5-R4.7` and `6.6-R4.8`).
