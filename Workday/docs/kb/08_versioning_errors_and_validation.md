# 08 — API Versioning, Errors, Dates/Timezones, and Bulk Operations

- **Purpose**: Consolidate official Workday evidence on API versioning/deprecation, HTTP/SOAP headers and error contracts, rate limits/timeouts, date/timezone/effective-dated semantics, and bulk/large-scale operation mechanisms.
- **Scope**: Research Areas 10, 11, and 12.
- **Primary Sources**: `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-009`, `SRC-WD-011`, `SRC-WD-020`, `SRC-WD-023`, `SRC-WD-024`, `SRC-WD-025`, `SRC-WD-026`, `SRC-WD-030`, `SRC-WD-032`, `SRC-WD-033`, `SRC-WD-034`, `SRC-WD-039`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-052`, `SRC-WD-053`, `SRC-WD-059`, `SRC-WD-060`, `SRC-WD-062`, `SRC-WD-063`, `SRC-WD-064`, `SRC-WD-073`
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED` for REST/SOAP error codes, headers, batch limits, rate-limit HTTP codes, and date/timezone rules.

---

## 1. API Versioning, Headers & Operational Behavior

### 1.1 REST & SOAP Versioning (`SRC-WD-007`, `SRC-WD-011`, `SRC-WD-030`, `SRC-WD-044`)
- **REST Versioning**: Independent per service (`staffing/v7`, `person/v4`, `common/v1`, `businessProcess/v1`, `wql/v1`, `batch/v1`). Services progress through `experimentalServices` (`labs`, `v1Alpha`, `v2Beta`, `v9998Alpha`), `previewConfidenceLevel`, `productionConfidenceLevel`, and `archivedServices` (`staffing` `v1`–`v6`) (`SRC-WD-007`, `SRC-WD-011`).
- **SOAP Versioning**: Monotonically incremented across releases (`v9`–`v47.1` in production directory; Preview tenants host preview versions). Unversioned SOAP calls default to `v15` (discouraged). Workday provides **>= 18 months End-of-Life notice** before retiring an API version/operation (`SRC-WD-030`).

### 1.2 Standard Request Headers (`SRC-WD-023`, `SRC-WD-039`)
- **Tracking Headers** (max 50 chars, truncated if longer; logged by Workday): `wd-external-request-id`, `wd-external-application-id` (recommended for partners; requests without it may be rejected), `wd-external-originator-id`.
- **Validate-Only**: `x-validate-only: 1` (REST POST/PUT/PATCH/DELETE; returns `200` if valid without persisting) and `X-Validate-Only: 1` (SOAP `v27.0+`; returns `<wd:Validate_Only>1</wd:Validate_Only>`).
- **Warning Action**: `wd-warning-action: updateonwarning` (REST only; allows persistence on `Warning` validations, mutually exclusive with `x-validate-only`, still blocks `Critical` errors).
- **Request Timeout**: `wd-request-timeout: <ms>` (REST default `600,000` ms = 10 min, max `1,800,000` ms = 30 min; SOAP example up to 6 hours = `21,600,000` ms). Note: WCP API Gateway enforces **5-minute** client timeout for synchronous REST/SOAP/RaaS/WQL (`3 min` for Graph) (`SRC-WD-029`).

### 1.3 Documented Errors, Status Codes & Rate Limits (`SRC-WD-024`, `SRC-WD-033`, `SRC-WD-039`)
- **REST Auth & Access Errors**:
  - `401 Unauthorized` / `Invalid Access Token` (`S19`)
  - `403 Not Authorized` / `Permission Denied` (`S22`, `S33`, `S34`)
  - `404 Not Found: {value}` (`S21`)
  - `405 Method not Allowed` (`S12`)
- **REST Validation & System Errors**:
  - `400 Bad Request` (`S3`, `S5`–`S11`, `S14`–`S18`, `S20`, `S25`, `S28`–`S32`; application validation codes like `A6`, `A212`, `A219`, `A390`, `A2443` with `severity`: `Critical` or `Warning`).
  - `499 Client Closed Request` (`S26` — client `wd-request-timeout` elapsed).
  - `500` (`S1`, `S2`, `S4`, `S13`, `S23`, `S24`), `503 Service Unavailable` / `504 Transaction Timeout` (`S27` server timeout, `S38` **Post Update Transaction Timeout** — *"The update was successful, but the operation timed out while waiting for the response. Verify the update in the target system before retrying."* — matches SupportFlo QA Scenario `T15`!).
- **SOAP Faults**: Always HTTP **`500 Internal Server Error`** with `<SOAP-ENV:Fault>` (`SOAP-ENV:Client.authenticationError`, `SOAP-ENV:Client.validationError`, `SOAP-ENV:Server.error`, `ns0:Server`) (`SRC-WD-025`).
- **Rate Limits & Throttling** (`SRC-WD-033`):
  - **REST & RaaS**: Return **`429 Too Many Requests`** under high load or excessive invalid-request error spikes.
  - **SOAP & RaaS**: Can return **`500 Internal Service Error`** under throttling.
  - **Workday Guidance**: Implement exponential backoff retry + caching; avoid tight page-1 timeouts on paged calls. Numeric tenant RPS ceilings are **not** publicly disclosed for standard REST/SOAP (only MCP Tool calls list `2,000` concurrent / `500` burst, `SRC-WD-033`).

---

## 2. Dates, Timezones, and Effective-Dated Semantics (`WD-OQ-012`)

Verified directly from `SRC-WD-005`, `SRC-WD-033`, `SRC-WD-044`:
1. **Workday Date-Only Fields (`xsd:date` / `YYYY-MM-DD`)**:
   - `Termination_Date`, `Last_Day_of_Work`, `Pay_Through_Date`, `Hire_Date`, and `Effective_Date` are **date-only** (`YYYY-MM-DD`), **not** UTC timestamps.
   - `SRC-WD-033` explicitly notes: *"Workday uses YYYY-MM-DD format for date fields. When you add a time zone value to this date field, Workday removes it before persisting the field."*
2. **When a Termination Takes Effective Status (`SRC-WD-005`)**:
   - `Termination_Date` is the employee's **last day of employment**.
   - Up until midnight (`23:59:59`) on `Termination_Date` in the **employee's time zone**, the worker remains Active.
   - Immediately following midnight (`00:00:01` the next calendar day in the employee's time zone), the worker appears as **Terminated** (e.g., London worker flips 5 hours before New York worker).
3. **DateTime Fields & Timezone Rules (`SRC-WD-033`, `SRC-WD-044`, `SRC-WD-052`, `SRC-WD-062`)**:
   - **REST API DateTime & Time Zones (`SRC-WD-052`)**: Request `dateTime` fields accept any ISO 8601 UTC offset (note `24:00` is invalid; use `23:59`), whereas REST response `dateTime` fields always return UTC with `Z` (`yyyy-mm-ddThh:mm:ss.SSSZ`). Endpoints requiring timezone awareness use `dateTimeZone` (`{timeZone, dateTime}` using IANA timezone names; defaults to GMT or user local TZ if opted into `Workday 32 - Time Zones` without ISU).
   - **SOAP DateTime & ISU Pacific Time Bias (`SRC-WD-033`, `SRC-WD-044`, `SRC-WD-062`)**: `Account_Expiration_Date` (`Update_Workday_Account`), `As_Of_Entry_DateTime`, and SOAP `dateTime` responses operate in ISO 8601, with **SOAP responses returned in Pacific Time (`UTC-07:00` or `UTC-08:00`)** and **ISU accounts always retrieving data based on Pacific Time** (including `Response_Filter` when `As_Of_Effective_Date` is omitted, `SRC-WD-062`).
4. **Mapping to SupportFlo's `T0` Instant (`effective_at` UTC + `effective_timezone`)**:
   - Workday itself does **not** natively store an arbitrary `effective_at` containment timestamp (like `18:00 IST`) on the `Terminate_Employee` object (except `Account_Expiration_Date` on `Workday Account` or custom/Orchestrate policy logic).
   - Therefore, deriving SupportFlo's `T0` instant from Workday requires an **explicit policy/integration mapping rule** (e.g., `Termination_Date` end-of-day/midnight in worker's location timezone, or an `Account_Expiration_Date` / custom attribute / emergency timestamp) — resolving `WD-OQ-012` as `PARTIALLY_RESOLVED` (`PRODUCT_DECISION_PENDING` for exact demo mapping).

---

## 3. Bulk & Large-Scale Operations (`WD-OQ-015` — 500 Synthetic Exits)

| Mechanism | Scope & Limits | Failure & Atomicity Behavior |
|---|---|---|
| **REST Batch Protocol** (`POST /batch/v1/{tenant}`) (`SRC-WD-024`) | Max **375 subrequests** per batch; **25-second** batch timeout. | Transactional rollback by default; `continueOnFailure: true` allows partial errors inside `200` body (`status` per item). **Cannot initiate terminations** because no REST terminate endpoint exists. |
| **SOAP `Import_Terminate_Employee`** (`Staffing/v47.1`) (`SRC-WD-044`, `SRC-WD-063`) | High-volume asynchronous import (`0..*` `Terminate_Employee_Information_HV` elements per request; `2 GB` max incoming import request, `SRC-WD-033`). Bulk imports support `x-bulk-processing-mode-override` (`high-concurrency`, `low-concurrency`, `serial`). | Returns `Import_Process_Reference`; status/errors checked asynchronously via `Integrations`: `Get_Import_Processes` and `Get_Import_Process_Messages` (`SRC-WD-039`, `SRC-WD-044`, `SRC-WD-063`). |
| **Inbound EIB** (`SRC-WD-033`, `SRC-WD-038`) | XML up to `1 GB`, XLSX up to `300 MB`; up to `5` concurrent EIB integrations; 5h inbound runtime. | Produces `ErrorsAndWarningsSpreadsheet.xml` / `FailureReport.html`; bad loads recovered via `Mass Cancel` or `Mass Rescind` (`SRC-WD-038`). |
| **BP Event API** (`businessProcess/v1`) (`SRC-WD-043`) | **No bulk support** (`SRC-WD-043`: *"process individually row by row"*). | High simultaneous volume impacts tenant BP framework health. |

**500 Synthetic Exits Implication (`T22`)**: Submitting 500 terminations via `Import_Terminate_Employee` or EIB initiates 500 BP instances (unless `Auto_Complete=true`), and each BP's completion/approvals still run per worker. SupportFlo's 25-worker batching + manifest approval + canary pause is an **orchestrator safety pattern** layered above Workday's asynchronous import/BP execution.

---

## 4. Known Limitations, Tenant Dependencies & Unresolved Questions
- **Limitations**: Numeric REST/SOAP rate-limit thresholds (`requests/sec`) are not published in public Workday docs; only HTTP `429`/`500` throttling behavior is documented.
- **Unresolved Questions**: `WD-OQ-012` (exact Workday-to-`T0` mapping rule) and `WD-OQ-015` (exact bulk ingestion interface for `T22`) await Phase 2 `PRODUCT_DECISION` alongside AutomationEdge capability checks.
