# Workday Simulator — Open Questions & Evidence Gaps Register

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Phase**: Phase 0 Complete | Phase 1 Complete *(subject to `OFFICIAL_GATED` Resource Center docs `SRC-WD-046`–`051` and tenant-specific limitations)* | Official Reference Library Organized | **Phase 2 Complete with Documented Limitations — Ready for Stage 02** | Simulator Implementation Not Started
- **Last Updated**: 2026-12-14
- **Governance Rule**: Do **not** close a question merely because a likely answer exists. Every closure requires documented evidence from official sources, verified tenant behavior, AutomationEdge inspection, or an explicit product architecture decision.

---

## Allowed Status Values (Phase 1+)
- `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`
- `PARTIALLY_RESOLVED`
- `TENANT_VERIFICATION_REQUIRED`
- `AUTOMATIONEDGE_RESEARCH_PENDING`
- `PRODUCT_DECISION_PENDING`
- `OFFICIAL_DOCUMENTATION_GATED`
- `NOT_FOUND_AFTER_RESEARCH`
- `STILL_OPEN`

---

## Phase 2 Status Summary (2026-12-14)

All 17 IDs (`WD-OQ-001`–`WD-OQ-017`) are preserved. Phase 2 evidence: [`kb/09_automationedge_and_entra_boundaries.md`](./kb/09_automationedge_and_entra_boundaries.md), [`WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md`](./WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md), [`WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md`](./WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md), [`WORKDAY_PHASE2_DECISION_REGISTER.md`](./WORKDAY_PHASE2_DECISION_REGISTER.md). External source IDs (`SRC-AE-*`, `SRC-MSFT-*`) live in [`External documentation links/`](./External%20documentation%20links/). **No recommendation below is a stakeholder approval**; every `WD-DEC-*` is `APPROVAL_PENDING` for Stage 02 unless stated.

| ID | Phase 1 Status | Phase 2 Status | Phase 2 Change | Linked Decision |
|---|---|---|---|---|
| `WD-OQ-001` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | AE research complete; Dual Surface recommended | `WD-DEC-001` |
| `WD-OQ-002` | `PARTIALLY_RESOLVED` | `PARTIALLY_RESOLVED` | No new evidence; tenant-profile choice moved to Stage 02 | — |
| `WD-OQ-003` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | Entra native connector researched; Model B recommended | `WD-DEC-003` |
| `WD-OQ-004` | `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE` | unchanged (closed) | — | — |
| `WD-OQ-005` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | AE push/poll paths evidenced; dual mode recommended | `WD-DEC-004` |
| `WD-OQ-006` | `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE` | unchanged (closed) | AE polling pattern added | — |
| `WD-OQ-007` | `PARTIALLY_RESOLVED` | `PARTIALLY_RESOLVED` | AE auth mapping added; Workday gated docs remain | `WD-DEC-002` |
| `WD-OQ-008` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | WID anchor (Entra) confirmed; Position_ID mapping recommended | `WD-DEC-005` |
| `WD-OQ-009` | `PARTIALLY_RESOLVED` | `PARTIALLY_RESOLVED` | AE call path for reassignment confirmed | — |
| `WD-OQ-010` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | AE can call WQL and RaaS; scope choice remains | `WD-DEC-001` |
| `WD-OQ-011` | `AUTOMATIONEDGE_RESEARCH_PENDING` | **`NOT_FOUND_AFTER_RESEARCH`** (closed with documented limitation) | No dedicated Workday connector; generic ARC path verified | `WD-DEC-002` |
| `WD-OQ-012` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | Deterministic temporal policy recommended | `WD-DEC-006` |
| `WD-OQ-013` | `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE` | unchanged (closed) | No AE-imposed version; v47.1 pin recommended | `WD-DEC-001` |
| `WD-OQ-014` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | AE ARC retry codes documented; synthetic limits needed | `WD-DEC-008` (config) |
| `WD-OQ-015` | `PARTIALLY_RESOLVED` | `PRODUCT_DECISION_PENDING` | Async import/BP state machine recommended | `WD-DEC-007` |
| `WD-OQ-016` | `TENANT_VERIFICATION_REQUIRED` | `TENANT_VERIFICATION_REQUIRED` | No new evidence; seed-fixture choice in Stage 02 | — |
| `WD-OQ-017` | `PRODUCT_DECISION_PENDING` | `PRODUCT_DECISION_PENDING` | Environment re-inspected; stack/ports recommended | `WD-DEC-008` |

---

## Open Questions Register

### WD-OQ-001 — API Surface Scope: Real Workday Contracts vs SupportFlo Canonical Contracts
- **Topic**: API Contract Strategy
- **Status**: `PRODUCT_DECISION_PENDING` *(AutomationEdge research complete in Phase 2)*
- **Priority**: `BLOCKER`
- **Current Answer**: Real Workday **does not** expose SupportFlo's canonical `/v1/workday/exits/{exit_id}` or `/v1/workday/workers/{worker_id}/employments` routes, nor does Workday's REST API expose `Terminate Employee` or `Update Workday Account` (`NOT_FOUND` across all 4 tiers of `services_oas3.json`). Real Workday uses a hybrid of SOAP `v47.1` (`Staffing`, `Human_Resources`, `Integrations`), REST (`staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1`), and RaaS/Orchestrate.
- **Phase 2 Update (2026-12-14)**: AutomationEdge has no dedicated Workday connector (`WD-OQ-011`). The only transport present on both Runtime Agents is `Advanced REST Client 6.5-R4.7`, which can call both canonical JSON REST and native Workday REST, and can POST raw SOAP 1.1 XML. Parsing SOAP XML responses on the current Agents requires either syncing `XML 6.1-R4.7` (present in Process Studio, not yet on either Agent) or script-based parsing. Recommendation **`WD-DEC-001` Option C — Dual Surface**: SupportFlo canonical JSON REST `/v1/workday/*` (labelled `SIMULATOR_SPECIFIC`) plus a narrow native Workday adapter (REST `staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1`, `oauth2/token`; SOAP v47.1 offboarding subset) over one shared state engine.
- **Evidence Supporting Answer**: `SRC-WD-007` (`services_oas3.json` & OAS3 JSONs), `SRC-WD-044`, `SRC-WD-045`, [WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md](./kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md).
- **Source IDs**: `SRC-WD-007`, `SRC-WD-011`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-045`. **Phase 2:** `SRC-AE-001`, `SRC-AE-002`, `SRC-AE-003`, `SRC-AE-016`, `WD-DEC-001`.
- **What Remains Unknown**: Only the Stage 02 approval of `WD-DEC-001` and the exact native endpoint subset. AE calling capability is no longer unknown.
- **Can Be Closed?**: **No** — awaiting Stage 02 approval of `WD-DEC-001`.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02 Contract Freeze).
- **Remaining Implementation Impact**: Defines final endpoint routes, XML/SOAP vs JSON/REST surface, and auth headers.

### WD-OQ-002 — Workday Termination vs Workday Login / Account Deactivation
- **Topic**: Worker Lifecycle & Security State
- **Status**: `PARTIALLY_RESOLVED` (`TENANT_VERIFICATION_REQUIRED` for target tenant BP configuration)
- **Priority**: `BLOCKER`
- **Current Answer**: **Terminating an employee in Workday does NOT automatically disable their Workday login account.** Official Workday Education documentation (`SRC-WD-005`) explicitly states disabling a Workday Account is a separate activity (`Security Profile > Edit Workday Account` or SOAP `Human_Resources/Update_Workday_Account`), and becomes automatic during termination **only if** the tenant's `Termination` Business Process definition includes and configures the **`Terminate User Account`** service step.
- **Phase 2 Update (2026-12-14)**: No new Workday evidence in Phase 2. In the Model B topology (`WD-DEC-003`), Workday-account disablement remains a Workday-side state (`Update_Workday_Account` or the `Terminate User Account` BP step) and is separate from Entra `accountEnabled`, which SupportFlo/AE handle in the Entra Simulator. Recommendation for Stage 02: make `Terminate User Account` a configurable tenant-profile flag and test both settings.
- **Evidence Supporting Answer**: `SRC-WD-005` (*Disable Account for Terminated Workers*), `SRC-WD-044` (`Human_Resources/Update_Workday_Account` with `Account_Disabled` & `Account_Expiration_Date`).
- **Source IDs**: `SRC-WD-005`, `SRC-WD-044`.
- **What Remains Unknown**: Whether our simulated enterprise tenant profile models `Terminate User Account` enabled on the `Termination` BP by default or tests both enabled/unconfigured cases.
- **Can Be Closed?**: **No** (platform rule is `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`, but tenant BP configuration choice remains).
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02 tenant simulation profile).
- **Remaining Implementation Impact**: Simulator must keep `Worker.Active` and `WorkdayAccount.Account_Disabled` as separate state fields and support a configurable `Terminate User Account` BP step.

### WD-OQ-003 — Workday vs Microsoft Entra ID Provisioning Boundary
- **Topic**: Cross-System Identity Boundary
- **Status**: `PRODUCT_DECISION_PENDING` *(boundary researched in Phase 2)*
- **Priority**: `HIGH`
- **Current Answer**: Workday core HCM APIs (`Staffing`, `Human_Resources`, `Identity_Management`) contain no native built-in Microsoft Entra ID account-disablement operation (`NOT_FOUND` in `services_oas3.json` and `v47.1` WSDLs). External synchronization from Workday requires an integration/provisioning connector (such as Orchestrate/Studio/EIB outbound or Entra ID inbound provisioning/SupportFlo + AutomationEdge).
- **Phase 2 Update (2026-12-14)**: Microsoft Entra's native Workday inbound provisioning connector polls SOAP `Get_Workers` (default WWS v21.1, v30.0+ supported) with `Transaction_Log_Criteria_Data` watermarks, anchors on Workday `WID`, runs as an asynchronous Graph `synchronizationJob`, and has documented limitations (no Last-Day-of-Work retrieval, APAC/ANZ termination delay, no calculated fields). It has no T0 revalidation gate and does not cover Activity 34. Recommendation **`WD-DEC-003`**: Model B (`Workday → SupportFlo → AutomationEdge → Entra`) as the prototype topology, with an optional Model C sync-drift scenario for reconciliation tests (`T09`/`T25`). The Workday Simulator never calls the Entra Simulator directly.
- **Evidence Supporting Answer**: `SRC-WD-007`, `SRC-WD-017`, `SRC-WD-038`, `SRC-WD-044`.
- **Source IDs**: `SRC-WD-007`, `SRC-WD-017`, `SRC-WD-038`, `SRC-WD-044`. **Phase 2:** `SRC-MSFT-001`–`SRC-MSFT-008`, `WD-DEC-003`; see `WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md`.
- **What Remains Unknown**: Stage 02 approval of Model B and whether the optional Model C drift scenario is in scope.
- **Can Be Closed?**: **No** — awaiting Stage 02 approval of `WD-DEC-003`.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02).
- **Remaining Implementation Impact**: Prevents invalid cross-simulator coupling.

### WD-OQ-004 — REST vs SOAP Coverage for Termination, Rescission, Date Changes, and Rehires
- **Topic**: Workday REST API & SOAP Web Services Parity
- **Status**: `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`
- **Priority**: `BLOCKER`
- **Current Answer**: Verified across `services_oas3.json` (all 4 tiers) and `v47.1` WSDLs:
  - **Terminate Employee / End Contingent Worker / Add & End Additional Job / Rehire (`Hire_Employee`) / Update Workday Account**: **SOAP only** (`Staffing/v47.1` & `Human_Resources/v47.1`; `NOT_FOUND` in REST).
  - **Rescind BP / Cancel BP / Reassign BP Step**: **Both REST (`businessProcess/v1`) and SOAP (`Integrations/v47.1`)**. (Note: SOAP `Cancel_Business_Process` cannot cancel steps awaiting participation; REST `POST /events/{ID}/cancel` works).
  - **Correct Termination / Change Termination Date (completed BP)**: **UI-only (`Correct Termination`)** (`NOT_FOUND` in REST and `Staffing_v47.1.wsdl`); in-progress BPs can be sent back or canceled.
- **Evidence Supporting Answer**: Full audit of `services_oas3.json` (`SRC-WD-007`), `Staffing_v47.1.wsdl`, `Human_Resources_v47.1.wsdl`, `Integrations_v47.1.wsdl` (`SRC-WD-044`, `SRC-WD-045`), and `SRC-WD-005`.
- **Source IDs**: `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-045`.
- **What Remains Unknown**: Nothing regarding public REST vs SOAP operation availability.
- **Can Be Closed?**: **Yes** (`RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`).
- **Remaining Resolution Channel**: None.
- **Remaining Implementation Impact**: Guides protocol capability boundaries in the simulator.

### WD-OQ-005 — Outbound Exit Events (`EXIT_APPROVED`, Updates, Rescissions) vs Polling
- **Topic**: Event Intake & Outbound Integration Pattern
- **Status**: `PRODUCT_DECISION_PENDING` *(integration options evidenced in Phase 2)*
- **Priority**: `BLOCKER`
- **Current Answer**: Workday has no generic webhook subscription API (`NOT_FOUND`). Outbound push is implemented via BP `Orchestration Service` steps (`SRC-WD-017`), BP `Integration` steps (Studio/EIB/Connectors, `SRC-WD-038`, `SRC-WD-040`), or BP Status-Change Orchestrations for `Cancel`/`Rescind`/`Correct`/`Deny` (`SRC-WD-018` — which have a documented **~15-minute scheduler launch delay**). Pull alternatives include `Get_Workers` with `Transaction_Log_Criteria_Data` (`SRC-WD-037`), `businessProcess/v1` `/events`, WQL (`wql/v1`), and RaaS.
- **Phase 2 Update (2026-12-14)**: AE-side intake paths are evidenced: (a) push into AE Server through the Generic Integration Service or AE Server REST (`SRC-AE-027`; exact `/aeengine/rest` schema `OFFICIAL_GATED`, `SRC-AE-028`); (b) AE polling of Workday via `Advanced REST Client` + loop/delay (`GET /businessProcess/v1/events`, `POST /wql/v1/data`, SOAP `Get_Workers` with Transaction Log). Recommendation **`WD-DEC-004`**: simulator supports both an outbound webhook (representing tenant Orchestrate / SupportFlo canonical intake, with configurable delivery delay and failure injection) and pollable event/transaction-log APIs.
- **Evidence Supporting Answer**: `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-028`, `SRC-WD-037`, `SRC-WD-038`, `SRC-WD-040`, `SRC-WD-043`.
- **Source IDs**: `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-028`, `SRC-WD-037`, `SRC-WD-038`, `SRC-WD-040`, `SRC-WD-043`. **Phase 2:** `SRC-AE-016`, `SRC-AE-027`, `SRC-AE-028`, `WD-DEC-004`.
- **What Remains Unknown**: Stage 02 freeze of the webhook payload, signing and retry policy, and of the poll endpoints.
- **Can Be Closed?**: **No** — awaiting Stage 02 approval of `WD-DEC-004`.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02).
- **Remaining Implementation Impact**: Determines webhook emitter and/or pollable event endpoints in simulator.

### WD-OQ-006 — Business Process Execution Semantics: Synchronous Response vs Async Completion
- **Topic**: Business Process Lifecycle & API Response Semantics
- **Status**: `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE` *(with `OFFICIAL_TENANT_SPECIFIC` note on tenant BP step definitions)*
- **Priority**: `BLOCKER`
- **Current Answer**: Submitting a SOAP BP like `Terminate_Employee` **does NOT mean the BP is completed or that the worker is terminated**. Unless `Business_Process_Parameters/Auto_Complete=true` (and `Run_Now=true`), the BP enters `In Progress` with approvals/To-Dos/reviews in place and returns only `Event_Reference` (`SRC-WD-044`). Furthermore, even after the BP reaches `Successfully Completed`, a future-dated termination leaves the worker `Active` until `00:00:01` the day after `Termination_Date` in the worker's timezone (`SRC-WD-005`). Also, when an ISU initiates `Terminate_Employee`, initiation-step validations are ignored (`SRC-WD-044`).
- **Phase 2 Update (2026-12-14)**: AE implementation pattern documented: after a SOAP `Terminate_Employee` POST, the workflow extracts `Event_Reference` from the response, then loops (`StartLoop` + `Delay`) on `GET /businessProcess/v1/events/{ID}` or `Get_Workers` before reporting via `SetWorkflowResult`. Submission is never reported as completed termination.
- **Evidence Supporting Answer**: `SRC-WD-005`, `SRC-WD-043`, `SRC-WD-044`.
- **Source IDs**: `SRC-WD-005`, `SRC-WD-043`, `SRC-WD-044`.
- **What Remains Unknown**: Specific approval/To-Do routing rules of an individual customer tenant (addressed under `kb/10_tenant_dependencies_and_parity.md`).
- **Can Be Closed?**: **Yes** for platform BP semantics (`RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`).
- **Remaining Resolution Channel**: None for platform semantics.
- **Remaining Implementation Impact**: Simulator must separate `Event.status` (`In Progress`, `Successfully Completed`, `Canceled`, `Rescinded`, `Process Terminated`) from `Worker.Active`/`Terminated`.

### WD-OQ-007 — Workday Authentication, OAuth 2.0 Flows, and ISU/ISSG Permissions
- **Topic**: Authentication & Authorization
- **Status**: `PARTIALLY_RESOLVED` (`OFFICIAL_DOCUMENTATION_GATED` & `TENANT_VERIFICATION_REQUIRED`)
- **Priority**: `HIGH`
- **Current Answer**: OAuth 2.0 flows (`client_credentials`, `authorization_code`, `pkce`, `refresh_token`), `Authorization: ID <base64>` token endpoint headers, 60-min access token expiry, refresh-token invalidation on user deactivation, and `{ISU}@{tenant}` SOAP WS-Security are verified (`SRC-WD-025`, `SRC-WD-026`). REST requires `Report/Task Permissions` (`View`/`Modify`) even for ISUs, while SOAP requires `Integration Permissions` (`Get`/`Put`) (`SRC-WD-013`). Exact REST security domain names for `staffing/v7`, `common/v1`, `businessProcess/v1`, and `wql/v1` are verified in OAS3 specs (`SRC-WD-007`, `SRC-WD-037`).
- **Phase 2 Update (2026-12-14)**: AutomationEdge auth mapping (`WD-DEC-002`): `Advanced REST Client` supports Basic, Bearer/custom headers, PKCS#12 client certificates and truststores. Its built-in OAuth2 option does **not** emit Workday's `Authorization: ID <base64>` token header, so the workaround is a manual token request (custom header + form body) followed by a `Bearer` header downstream. SOAP WS-Security `UsernameToken` must be written into the raw XML envelope. Secrets come from AE Server credentials via `FetchAECredentialDetails` (`AE-Core 3.2-R4.7`, on both Agents); renaming or concatenating secret fields removes masking. Workday-side gated items are unchanged.
- **Evidence Supporting Answer**: `SRC-WD-007`, `SRC-WD-013`, `SRC-WD-015`, `SRC-WD-025`, `SRC-WD-026`, `SRC-WD-027`, `SRC-WD-037`.
- **Source IDs**: `SRC-WD-007`, `SRC-WD-012`, `SRC-WD-013`, `SRC-WD-015`, `SRC-WD-025`, `SRC-WD-026`, `SRC-WD-027`, `SRC-WD-037`, `SRC-WD-046`–`SRC-WD-051`. **Phase 2:** `SRC-AE-003`, `SRC-AE-016`, `SRC-AE-017`, `SRC-AE-025`, `SRC-AE-026`, `SRC-MSFT-003`.
- **What Remains Unknown**: Exact per-operation Constrained Security matrix (`SRC-WD-051`) and Admin Guide security setup details (`SRC-WD-046`–`SRC-WD-049`) are `OFFICIAL_GATED`; exact tenant ISSG policies are tenant-specific.
- **Can Be Closed?**: **No**.
- **Remaining Resolution Channel**: `WORKDAY_TENANT` / `OFFICIAL_GATED` Community access.
- **Remaining Implementation Impact**: Simulator can implement OAuth 2.0 / `{user}@{tenant}` auth and verified REST/SOAP domain checks, with configurable constrained/unconstrained ISSG flags.

### WD-OQ-008 — Worker, Employment, Concurrent Employment, and Rehire Data Model
- **Topic**: HCM Core Data Model
- **Status**: `PRODUCT_DECISION_PENDING` *(mapping recommended in Phase 2)*
- **Priority**: `BLOCKER`
- **Current Answer**: Workday models `Worker` (`WID`, `Employee_ID` / `Contingent_Worker_ID`) holding one `Primary_Job` (`Position_ID`) and 0..N `Additional_Jobs` (`Add_Additional_Job`, `End_Additional_Job`, `Switch_Primary_Job`), with `Worker_Status_Data` + `Termination_Status_Data`. There is **no** standalone `employment_id` entity in Workday (`SRC-WD-007`, `SRC-WD-044`). On rehire (`Hire_Employee` with `Former_Worker_Reference` / existing pre-hire), `Employee_ID` persists unless explicitly overridden (`SRC-WD-044`). `Get_Former_Workers` is strictly for legacy non-Workday historical hires; terminated Workday employees stay in `Get_Workers` (`SRC-WD-044`).
- **Phase 2 Update (2026-12-14)**: The Entra native connector anchors on Workday `WID` (`SRC-MSFT-004`), confirming `WID` must stay a first-class immutable key. Recommendation **`WD-DEC-005`**: keep `WID` and `Employee_ID` as native Workday keys; map SupportFlo's `employment_id` 1:1 to a simulator-specific `external_employment_id` alias on each job (`Position_ID`, primary and additional jobs). No native Workday "employment" resource is invented; the alias appears only on the canonical surface.
- **Evidence Supporting Answer**: `SRC-WD-005`, `SRC-WD-007` (`staffing_v7.json`), `SRC-WD-037`, `SRC-WD-044`.
- **Source IDs**: `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-031`, `SRC-WD-037`, `SRC-WD-038`, `SRC-WD-044`. **Phase 2:** `SRC-MSFT-001`, `SRC-MSFT-004`, `WD-DEC-005`.
- **What Remains Unknown**: Stage 02 approval of `WD-DEC-005` and the DB schema.
- **Can Be Closed?**: **No** — awaiting Stage 02 approval of `WD-DEC-005`.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02 schema).
- **Remaining Implementation Impact**: Core database schema design (`workers`, `positions_jobs`, `worker_status`).

### WD-OQ-009 — HR Approval Reassignment and Reporting Responsibilities (Activity 34)
- **Topic**: Business Process Security & Delegation / Reassignment
- **Status**: `PARTIALLY_RESOLVED` (`TENANT_VERIFICATION_REQUIRED`)
- **Priority**: `HIGH`
- **Current Answer**: Workday supports:
  - Inspecting worker BP events (`GET /events?worker=...` + `/inProgressSteps`) and reassigning steps via REST `POST /eventSteps/{ID}/reassign` or SOAP `Reassign_Business_Process_Step` (excluding DocuSign steps, `SRC-WD-043`, `SRC-WD-045`).
  - Note: `GET /workers/{id}/inboxTasks` (`common/v1`) only reads the **current authenticated user's** inbox (`SRC-WD-042`), not another worker's.
  - Supervisory Organization manager/role reassignment is handled via SOAP `Assign_Roles` / `Assign_Organization_Roles` or `Assign Roles` subprocess in Termination (`SRC-WD-005`, `SRC-WD-044`).
  - UI `Manage Business Processes for Worker` / `Auto-Manage Business Processes Service` handles worker-level task cleanup (`SRC-WD-005`).
- **Phase 2 Update (2026-12-14)**: AE call path confirmed: `Advanced REST Client` POST to `/businessProcess/v1/eventSteps/{ID}/reassign` (JSON) or raw-XML SOAP `Reassign_Business_Process_Step` (`COMPATIBLE` in the compatibility matrix). Tenant routing rules remain tenant-specific; the simulator should seed configurable fixtures.
- **Evidence Supporting Answer**: `SRC-WD-005`, `SRC-WD-042`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-045`.
- **Source IDs**: `SRC-WD-005`, `SRC-WD-042`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-045`.
- **What Remains Unknown**: Which BP steps/roles are configured to auto-reassign vs require admin action in a specific tenant (`SRC-WD-049` is also `OFFICIAL_GATED`).
- **Can Be Closed?**: **No**.
- **Remaining Resolution Channel**: `WORKDAY_TENANT` + `PRODUCT_DECISION` (Phase 2).
- **Remaining Implementation Impact**: Shapes Activity `34` simulation endpoints and fixtures.

### WD-OQ-010 — RaaS and WQL Role in Discovery, T0 Revalidation, and Reconciliation
- **Topic**: Reporting & Query Interfaces
- **Status**: `PRODUCT_DECISION_PENDING` *(AE capability confirmed in Phase 2)*
- **Priority**: `MEDIUM`
- **Current Answer**: WQL (`wql/v1` `GET/POST /data`) is a standardized JSON SQL-like API capping overall query results at **1 million rows** (queries exceeding 1M without a SQL `LIMIT <= 1000000` clause fail) and paginating results up to **10,000 rows per page** via `limit`/`offset` across a 30-min session cache (`offset=0` bypass; note `wql_v1_20261128_oas3.json` still displays generic `max=100` REST boilerplate), with no Global business object field access (`SRC-WD-028`, `SRC-WD-059`, `SRC-WD-060`). RaaS exposes custom reports (`https://api.workday.com/raas/{user}/{report_name}?format=json`) up to 2 GB with no instance row limit (`SRC-WD-016`, `SRC-WD-033`, `SRC-WD-059`), but custom reports are 100% tenant-authored.
- **Phase 2 Update (2026-12-14)**: `Advanced REST Client` + `JSON Input` + loop can execute `POST /wql/v1/data` with `limit`/`offset` pagination, and `GET` RaaS JSON reports (`COMPATIBLE`; large RaaS payloads limited by Agent memory/timeout). Recommendation (part of `WD-DEC-001`): implement `wql/v1` for T0 revalidation/reconciliation; RaaS optional, as a fixed sample report, since real reports are tenant-authored.
- **Evidence Supporting Answer**: `SRC-WD-007` (`wql_v1_20261128_oas3.json`), `SRC-WD-015`, `SRC-WD-016`, `SRC-WD-021`, `SRC-WD-028`, `SRC-WD-033`, `SRC-WD-059`, `SRC-WD-060`, `SRC-WD-061`.
- **Source IDs**: `SRC-WD-007`, `SRC-WD-015`, `SRC-WD-016`, `SRC-WD-021`, `SRC-WD-028`, `SRC-WD-033`, `SRC-WD-059`, `SRC-WD-060`, `SRC-WD-061`. **Phase 2:** `SRC-AE-016`, `SRC-AE-023`, `WD-DEC-001`.
- **What Remains Unknown**: Stage 02 decision on whether to include a sample RaaS endpoint.
- **Can Be Closed?**: **No**.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02).
- **Remaining Implementation Impact**: Decides whether simulator implements `wql/v1` and/or sample RaaS endpoints.

### WD-OQ-011 — AutomationEdge Workday Connector & Authentication Capabilities
- **Topic**: AutomationEdge Integration
- **Status**: `NOT_FOUND_AFTER_RESEARCH` *(dedicated Workday connector)* — generic connectivity **verified**; closed with documented limitation
- **Priority**: `BLOCKER`
- **Current Answer**: Not investigated in Phase 1 (deferred strictly to Phase 2 per scope rules).
- **Phase 2 Update (2026-12-14)**: **Dedicated connector: `NOT_FOUND_AFTER_RESEARCH`.** No Workday plugin, JAR, step or entry exists in any of the 4 local Process Studio installs (105 / 101 / 7 / 0 plugins), in either Runtime Agent (`Agent-Default`: 4 plugins; `Agent-T4_US_MSP`: 6), in the 7 local AE PDF manuals, or in the public `docs.automationedge.com` plugin documentation for 8.5 / 4.7 / 4.8. **Generic connectivity: verified.** `Advanced REST Client 6.5-R4.7`, `AE-Core 3.2-R4.7`, `OOTB-Plugin 13.3-R4.7` and `Utility 7.6-R4.7` are present on both Agents (AE 8.5.0 Build 12) and support all HTTP verbs, custom headers, raw JSON/XML bodies, retries on 408/429/502/503/504, PKCS#12 mTLS and proxies. `Web Services Lookup` (`Web-Services 4.4-R4.7`) is **unsuitable** for Workday (complex WSDL types unsupported; Basic auth only). **Limitations:** (1) The commercial EPD portal and `/aeengine/rest` schemas are `OFFICIAL_GATED` (`SRC-AE-028`), so an unindexed commercial package cannot be ruled out without AE admin confirmation. (2) The AE Server is remote and was not inspected; tenant-level plugin assignment is unverified. Agents sync plugins on demand, so `XML`, `Web-Services`, `Human-in-Loop` and `Python-Script` being absent from the Agents means "not yet synced", not "cannot be synced". (3) No live Workday tenant call was made (prohibited); compatibility is established from documentation and bytecode/config inspection, not an end-to-end run.
- **Evidence Supporting Answer**: Phase 0 observation only (sibling `MicrosoftEntraID` docs mention `AutomationEdge ARC 6.5-R4.7`).
- **Source IDs**: None in Workday Phase 1. **Phase 2:** `SRC-AE-001`–`SRC-AE-004`, `SRC-AE-013`, `SRC-AE-016`–`SRC-AE-018`, `SRC-AE-025`, `SRC-AE-028`, `WD-DEC-002`; `WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md`.
- **What Remains Unknown**: Only gated items: EPD commercial package catalog and AE Server tenant plugin assignment (requires AE admin). Optional: an AE admin confirmation that no Workday package exists on EPD.
- **Can Be Closed?**: **Yes, for Phase 2 purposes**: the blocker is answered (`NOT_FOUND_AFTER_RESEARCH` + verified generic path). Reopen only if an AE admin finds a Workday package on EPD.
- **Remaining Resolution Channel**: None blocking. Optional: `AUTOMATIONEDGE_ADMIN` confirmation of EPD catalog and tenant plugin assignment.
- **Remaining Implementation Impact**: Critical input to `WD-OQ-001`.

### WD-OQ-012 — Timezone, Daylight Saving, and Effective Date Semantics in Workday
- **Topic**: Temporal & Timezone Rules
- **Status**: `PRODUCT_DECISION_PENDING` *(deterministic policy recommended in Phase 2)*
- **Priority**: `HIGH`
- **Current Answer**: Verified Workday rules (`SRC-WD-005`, `SRC-WD-033`, `SRC-WD-044`, `SRC-WD-052`, `SRC-WD-062`):
  - `Termination_Date` and `Last_Day_of_Work` are date-only (`YYYY-MM-DD`; Workday strips any timezone offset before persisting date fields).
  - `Termination_Date` is the **last day of employment**; the worker transitions to `Terminated` at **`00:00:01` the following day in the employee's time zone** (`SRC-WD-005`).
  - REST response `dateTime` fields return ISO 8601 UTC (`Z`), while `dateTimeZone` uses an explicit IANA `timeZone` + `dateTime` (`SRC-WD-052`).
  - SOAP `dateTime` responses (and `Account_Expiration_Date`) use **Pacific Time (`UTC-07:00` / `UTC-08:00`)**, and ISUs always retrieve data based on Pacific Time (including omitting `As_Of_Effective_Date` in `Response_Filter`, `SRC-WD-033`, `SRC-WD-044`, `SRC-WD-062`).
- **Phase 2 Update (2026-12-14)**: Recommendation **`WD-DEC-006`**: store native date-only `termination_date` and `last_day_of_work` plus an IANA `worker_timezone`. Default derived `effective_at_utc` = `00:00:01` on the day after `termination_date` in `worker_timezone` (the documented Workday rule). For SupportFlo scenarios needing an exact intra-day T0, store an explicit simulator-specific `exact_effective_at` (canonical surface only; optionally reflected in `Account_Expiration_Date`). Native endpoints never return a time on `Termination_Date`.
- **Evidence Supporting Answer**: `SRC-WD-005`, `SRC-WD-033`, `SRC-WD-044`, `SRC-WD-052`, `SRC-WD-062`.
- **Source IDs**: `SRC-WD-005`, `SRC-WD-033`, `SRC-WD-044`, `SRC-WD-052`, `SRC-WD-062`. **Phase 2:** `WD-DEC-006`.
- **What Remains Unknown**: Stage 02 approval of `WD-DEC-006` and the demo-clock design.
- **Can Be Closed?**: **No** — awaiting Stage 02 approval of `WD-DEC-006`.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02).
- **Remaining Implementation Impact**: Date/time schema and demo-clock evaluation logic.

### WD-OQ-013 — API Versioning, Releases, and Deprecation Behavior
- **Topic**: API Versioning & Lifecycle
- **Status**: `RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`
- **Priority**: `HIGH`
- **Current Answer**: REST services are versioned per service (`staffing/v7`, `person/v4`, `common/v1`, `businessProcess/v1`, `wql/v1`, `batch/v1`) across `productionConfidenceLevel`, `experimentalServices`, `previewConfidenceLevel`, and `archivedServices` (`SRC-WD-007`, `SRC-WD-011`). Production SOAP WWS is currently at **`v47.1`** on Community (`SRC-WD-044`), while `soap_versions.json` in the Developer Explorer bundle stops at `v40.1` (`SRC-WD-009`). Versionless SOAP requests fall back to `v15`; Workday gives >= 18 months EOL notice (`SRC-WD-030`).
- **Phase 2 Update (2026-12-14)**: No AutomationEdge-imposed Workday version exists (no dedicated connector; ARC is version-agnostic). Recommended pins: SOAP `v47.1` and REST `staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1` (`WD-DEC-001`). The Entra connector's default WWS `v21.1` (`SRC-MSFT-001`) matters only if the Model C drift scenario is built.
- **Evidence Supporting Answer**: `SRC-WD-007`, `SRC-WD-009`, `SRC-WD-011`, `SRC-WD-030`, `SRC-WD-044`.
- **Source IDs**: `SRC-WD-007`, `SRC-WD-009`, `SRC-WD-011`, `SRC-WD-030`, `SRC-WD-044`.
- **What Remains Unknown**: Which specific version (e.g., `v47.1` vs an older version required by AutomationEdge) to pin in Phase 2.
- **Can Be Closed?**: **Yes** for Workday's versioning model (`RESOLVED_BY_PUBLIC_OFFICIAL_EVIDENCE`); version pinning is part of `WD-OQ-011`/`WD-OQ-001`.
- **Remaining Resolution Channel**: None for Workday facts.
- **Remaining Implementation Impact**: URL versioning and WSDL namespace headers.

### WD-OQ-014 — Error Payloads, Rate Limits, Pagination, and Outage Semantics
- **Topic**: Errors, Validation & Resilience
- **Status**: `PRODUCT_DECISION_PENDING` *(numeric RPS limits remain `NOT_FOUND_AFTER_RESEARCH`)*
- **Priority**: `MEDIUM`
- **Current Answer**: Verified REST errors (`400`/`401`/`403`/`404`/`405`/`429`/`499`/`500`/`503`/`504`, system codes `S1`–`S38` including `S38` Post Update Transaction Timeout, validation codes `A*` with `Critical`/`Warning` severity per `SRC-WD-073`), SOAP faults (`HTTP 500` `<SOAP-ENV:Fault>` with `Client.authenticationError`, `Client.validationError`, `Server.error`, plus `HTTP 500` throttling), pagination (`limit` 20–100 REST with ascending instance ID sort `SRC-WD-053`, `Response_Filter` `Count` def 100 / max 999 + `As_Of_Entry_DateTime` 2h cache SOAP `SRC-WD-062`, WQL `10,000` rows/page within `1,000,000` total row cap `SRC-WD-028`/`SRC-WD-060`), and timeouts (`wd-request-timeout` max 30m, WCP Gateway 5m).
- **Phase 2 Update (2026-12-14)**: The AE `Advanced REST Client` retries 0–10 times on `408`, `429`, `502`, `503`, `504` (`SRC-AE-016`), so simulator `429`/`503` injection will exercise AE's native retry. SOAP faults return HTTP 500 and are **not** retried by those codes; workflows must parse them explicitly. Recommendation: configurable synthetic rate limits and fault injection in the simulator config (Stage 02).
- **Evidence Supporting Answer**: `SRC-WD-011`, `SRC-WD-020`, `SRC-WD-024`, `SRC-WD-025`, `SRC-WD-028`, `SRC-WD-029`, `SRC-WD-033`, `SRC-WD-039`, `SRC-WD-053`, `SRC-WD-060`, `SRC-WD-062`, `SRC-WD-073`.
- **Source IDs**: `SRC-WD-011`, `SRC-WD-020`, `SRC-WD-024`, `SRC-WD-025`, `SRC-WD-028`, `SRC-WD-029`, `SRC-WD-033`, `SRC-WD-039`, `SRC-WD-053`, `SRC-WD-060`, `SRC-WD-062`, `SRC-WD-073`. **Phase 2:** `SRC-AE-016`.
- **What Remains Unknown**: Exact numeric per-second/per-minute rate-limit thresholds for standard REST/SOAP (not published in public Workday documentation; only MCP tool limits `2,000` concurrent / `500` burst are published).
- **Can Be Closed?**: **No** (if exact numeric throttling thresholds are needed for simulator defaults, choose configurable synthetic values in Stage 02 — see Phase 2 Update).
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (synthetic fault/rate-limit thresholds in Phase 2).
- **Remaining Implementation Impact**: Error JSON/XML templates and `T13`/`T17`/`T26` fault injection.

### WD-OQ-015 — Bulk Exit Handling (500 Synthetic Workers) in Workday
- **Topic**: Bulk Operations & Integration Patterns
- **Status**: `PRODUCT_DECISION_PENDING` *(pattern recommended in Phase 2)*
- **Priority**: `MEDIUM`
- **Current Answer**: Workday REST `batch/v1` supports up to 375 subrequests (25s timeout), **but cannot initiate terminations**; `businessProcess/v1` explicitly states no bulk support (`SRC-WD-043`). High-volume terminations in Workday use SOAP `Staffing/Import_Terminate_Employee` (returning asynchronous `Import_Process_Reference`, inspected via `Get_Import_Processes` / `Get_Import_Process_Messages`) or Inbound EIB (`SRC-WD-033`, `SRC-WD-039`, `SRC-WD-044`), which still spawn per-worker BP events.
- **Phase 2 Update (2026-12-14)**: Recommendation **`WD-DEC-007`**: chunked bulk intake (simulator-specific batch endpoint / fixture loader) plus an optional SOAP `Import_Terminate_Employee` tracker, returning `202 Accepted` and an import reference, then progressing each worker's BP individually with configurable delays and partial failures. Bulk acceptance never equals completed termination.
- **Evidence Supporting Answer**: `SRC-WD-024`, `SRC-WD-033`, `SRC-WD-039`, `SRC-WD-043`, `SRC-WD-044`.
- **Source IDs**: `SRC-WD-024`, `SRC-WD-033`, `SRC-WD-039`, `SRC-WD-043`, `SRC-WD-044`. **Phase 2:** `WD-DEC-007`.
- **What Remains Unknown**: Stage 02 approval of `WD-DEC-007` and the `T22` test contract.
- **Can Be Closed?**: **No** — awaiting Stage 02 approval of `WD-DEC-007`.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02).
- **Remaining Implementation Impact**: Bulk fixture seeding and import/batch simulation endpoints.

### WD-OQ-016 — Tenant-Specific Confidentiality, Exit Reason, and Country Policy Rules
- **Topic**: Tenant Configuration & Privacy
- **Status**: `TENANT_VERIFICATION_REQUIRED`
- **Priority**: `MEDIUM`
- **Current Answer**: Verified in `SRC-WD-005` & `SRC-WD-044`: `Primary_Reason_Reference`, `Secondary_Reason_Reference`, `Local_Termination_Reason_Reference` (country-localized via `Maintain Localization Settings`), `Involuntary` flag, `Retirement`, `Manager Reason`, `Regrettable_Reference`, and `Eligible_for_Hire_Reference` are standard fields whose *values*, *visibility* (BP template Section Group domain security), and *country notice periods* are tenant-configured. No standard `confidentiality` or `risk_flag` enum from SupportFlo §8.1 exists natively on `Terminate_Employee` (would require custom fields/objects or SupportFlo policy mapping).
- **Phase 2 Update (2026-12-14)**: No new evidence in Phase 2 (AutomationEdge and Entra research do not change tenant-specific reason/confidentiality rules). Stage 02 should define seed fixtures and role-based redaction for the demo tenant.
- **Evidence Supporting Answer**: `SRC-WD-005`, `SRC-WD-044`.
- **Source IDs**: `SRC-WD-005`, `SRC-WD-044`.
- **What Remains Unknown**: Exact custom attributes/domain redaction rules to seed for the SupportFlo demo tenant.
- **Can Be Closed?**: **No**.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02 seed fixtures).
- **Remaining Implementation Impact**: Seed fixture schema and role-based redaction.

### WD-OQ-017 — Simulator Technology Stack, Persistence, and Port Allocation
- **Topic**: Simulator Architecture & Runtime Environment
- **Status**: `PRODUCT_DECISION_PENDING`
- **Priority**: `MEDIUM`
- **Current Answer**: Deferred until Phase 2 completes AutomationEdge & API-surface freeze (`WD-OQ-001`, `WD-OQ-011`). Phase 1 confirms SOAP XML/WSDL support may be required alongside JSON REST if native Workday termination/account/worker APIs are exposed.
- **Phase 2 Update (2026-12-14)**: Environment re-inspected 2026-12-14. Sibling simulators use FastAPI + SQLAlchemy + Alembic + SQLite (WAL) + React/Vite on 8000/3000 (AWS), 8010/3010 (Azure), 8020/3020 (M365), 8030/3030 (Entra); Intune uses 5001; local AE Agents use 8100/8105/8118/8121. Ports 8040 and 3040 were free (netstat). Recommendation **`WD-DEC-008`**: Python 3.11 + FastAPI + SQLAlchemy 2.0 + Alembic (+ `lxml`/`defusedxml` for the SOAP subset), SQLite WAL default with PostgreSQL 16 compatibility, React + TypeScript + Vite UI, backend `8040` / frontend `3040`. The stack is chosen for workspace consistency and SOAP support, not copied blindly; Stage 02 must approve it.
- **Evidence Supporting Answer**: Phase 0 environment findings (`Python 3.11.9`, `Node 22.20`, `Docker 29.8`, `PostgreSQL 16` on `5432`, `SQLite 3.45.1`) + Phase 1 SOAP/REST findings.
- **Source IDs**: Phase 0 baseline + `SRC-WD-007`, `SRC-WD-044`. **Phase 2:** `WD-DEC-008`.
- **What Remains Unknown**: Stage 02 approval of `WD-DEC-008`.
- **Can Be Closed?**: **No**.
- **Remaining Resolution Channel**: `PRODUCT_DECISION` (Stage 02).
- **Remaining Implementation Impact**: Backend framework, XML/SOAP handling, DB, and port selection.
