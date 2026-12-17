# Workday – AutomationEdge – SupportFlo – Microsoft Entra ID Cross-System Boundary & Data Flow

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Phase**: Stage 01 | Phase 2
- **Last Updated**: 2026-12-14
- **Sources**: [`09_automationedge_and_entra_boundaries.md`](./kb/09_automationedge_and_entra_boundaries.md), `SupportFlo_Enterprise_Offboarding_Prototype_Design.md`, `SRC-WD-005`, `007`, `017`, `018`, `025`, `026`, `037`, `043`–`045`, `SRC-AE-001`–`028`, `SRC-MSFT-001`–`008`.

---

## 1. Platform Responsibility Matrix (Area I)

| Platform | Primary Authority & Responsibilities (Verified) | Must NOT Own (Hard Architectural Boundaries) |
|---|---|---|
| **Workday (System of Record)** | Authoritative worker identity (`WID`, `Employee_ID`), `Primary_Job` + `Additional_Jobs[]`, Supervisory Org hierarchy, `Termination_Date` (last day of work -> `00:00:01` next day local TZ termination), `Terminate Employee` / `End Contingent Worker` Business Process state (`IN_PROGRESS`, `COMPLETED`, `CANCELED`, `RESCINDED`, `DENIED`), pending HR approvals/To-Dos (`eventSteps`), optional tenant `Terminate User Account` step, transaction log & reconciliation source (`Get_Workers` / WQL / RaaS). | - **Must NOT** directly mutate or disable Microsoft Entra ID user accounts (`accountEnabled=false`), revoke Entra refresh tokens, or revoke M365/AWS/Azure/Intune access.<br>- **Must NOT** enforce SupportFlo's multi-app SLA/policy containment state. |
| **SupportFlo (Orchestrator & Control Plane)** | Offboarding request intake (`EXIT_APPROVED`, `CONTRACT_END_APPROVED`, `EMERGENCY_EXIT_APPROVED`), SLA & timezone normalization (`effective_at` UTC from Workday date + location TZ + country cutoff policy), T0 scheduling, gate decisions (block on concurrent active `additionalJobs[]`, rehire, or pre-T0 rescission), exception escalation, triggering AutomationEdge executions, independent cross-system verification, audit timeline, and reconciliation correlation. | - **Must NOT** impersonate HR authority or silently close an offboarding if Workday `T0` revalidation fails.<br>- **Must NOT** embed undocumented Workday internals as native REST operations without classifying them (`SIMULATOR_SPECIFIC`). |
| **AutomationEdge (Execution Plane)** | Secure credential retrieval (`FetchAECredentialDetails` / Key Mgmt v2.0), outbound REST/SOAP/WQL/RaaS execution (`Advanced REST Client` + loops/retries/try-catch), cross-system API calls (to Workday, Entra, M365, Azure, AWS, Intune, ServiceNow), status updates back to AE Server/SupportFlo (`SetWorkflowResult`), agent-pool execution logs. | - **Must NOT** make final policy exceptions (e.g., skipping T0 revalidation on Workday 503 outage; must fail closed).<br>- **Must NOT** store hardcoded client secrets in plaintext or depend on `Web Services Lookup`. |
| **Microsoft Entra ID (Cloud Identity Plane)** | Authoritative cloud identity (`user.id` GUID, `userPrincipalName`, `accountEnabled`), sign-in session & refresh token revocation (`revokeSignInSessions`), RBAC/PIM/group membership cleanup, conditional/provisioning state, independent read-back (`GET /v1.0/users/{id}`), Entra provisioning job state (`synchronizationJob` if Model A/C used). | - **Must NOT** override HR employment status or serve as source of truth for concurrent HR jobs, exit reason/notice, or HR approvals (`WD-REQ-04`, `05`). |

---

## 2. HR-to-Entra Topology Alternatives (Model A vs Model B vs Model C)

| Comparison Axis | Model A: Direct Entra HR Provisioning | Model B: SupportFlo + AutomationEdge Orchestration *(Recommended Prototype Baseline)* | Model C: Combined Enterprise Topology *(Optional Hybrid Profile)* |
|---|---|---|---|
| **Data Path** | `Workday SOAP Get_Workers` -> `Entra Provisioning Service` -> `AD / Entra ID` (`SRC-MSFT-001`, `002`, `006`) | `Workday (Webhook/Poll)` -> `SupportFlo` -> `AutomationEdge Agent` -> `Workday (Verify/Activity 34) + Entra + Downstream Apps` | `Workday` -> `Entra Provisioning` (joiners/movers + fallback sync) **AND** `Workday` -> `SupportFlo/AE` (policy-gated `T0` containment) |
| **API Used on Workday** | SOAP `Human_Resources.Get_Workers` (`v21.1`/`v30.0+`, `Transaction_Log_Criteria_Data`, `Include_Additional_Jobs=1`, `WID` anchor `SRC-MSFT-004`). | Dual: Canonical REST / Native `staffing/v7`, `businessProcess/v1`, `wql/v1`, SOAP `v47.1`. | Both paths active against Workday (`Get_Workers` + Orchestrate/REST). |
| **Timing & Latency** | Periodic async polling (`synchronizationJob` e.g. `PT20M`, `SRC-MSFT-005`), APAC/ANZ termination delay, no Last Day of Work filter (`SRC-MSFT-001`). | Deterministic `T0` execution + live `Activity 51` revalidation gate (`Design §4`). | **Race condition** unless Entra leaver disablement is disabled/scoped out or delayed past SupportFlo `T0`. |
| **Unsupported SupportFlo Steps in Model A** | No `Activity 34` HR step reassignment, no M365/AWS/Azure multi-app sequencing, no Workday `503` fail-closed revalidation gate. | Full 50-step prototype orchestration, fail-closed `T0` gate, full audit read-back. | Requires conflict resolution & reconciliation rules (`T09`, `T25` stale/out-of-band disable detection). |

---

## 3. End-to-End Cross-System Data & Control Flows

### 3.1 Approved Exit Intake & Pre-T0 Preparation (`Activities 01, 02, 04, 06, 34`)

```mermaid
sequenceDiagram
    autonumber
    participant WD as "Workday Simulator (HR SoR)"
    participant SF as "SupportFlo Control Plane"
    participant AE as "AutomationEdge (PS / Agent 8.5.0)"
    participant EN as "Microsoft Entra Simulator (8030)"

    Note over WD,SF: "Option 1 (Push): Tenant Orchestration / Canonical EXIT_APPROVED Webhook"
    WD-->>SF: "POST exit event (worker WID, Employee_ID, effective_date, reason, TZ)"
    Note over AE,WD: "Option 2 (Pull/Poll): AE Advanced REST Client"
    SF->>AE: "Trigger Offboarding Prep Workflow"
    AE->>WD: "FetchAECredentialDetails -> OAuth / Bearer Token -> GET /staffing/v7/workers/{ID}"
    WD-->>AE: "200 OK (workerData, primaryJob, additionalJobs[], Termination_Date)"
    AE->>WD: "GET /businessProcess/v1/events?worker={WID}&status=IN_PROGRESS"
    WD-->>AE: "200 OK (inProgressSteps[], pending APPROVAL/TO_DO steps)"
    alt "Worker has pending HR approvals (Activity 34)"
        AE->>WD: "POST /businessProcess/v1/eventSteps/{stepId}/reassign (new owner WID)"
        WD-->>AE: "200 OK (step reassigned)"
    end
    AE->>SF: "SetWorkflowResult (normalized effective_at UTC, active additionalJobs count, pending task status)"
    Note over SF,EN: "Pre-T0 checks: Entra untouched until exact scheduled T0 (except policy-allowed pre-notifications)"
```

### 3.2 `T0` Revalidation Gate, Access Containment & Read-Back Verification (`Activity 51` + Fail-Closed)

```mermaid
sequenceDiagram
    autonumber
    participant SF as "SupportFlo Scheduler (at T0)"
    participant AE as "AutomationEdge Agent (ARC 6.5-R4.7)"
    participant WD as "Workday Simulator (Live Re-check)"
    participant EN as "Microsoft Entra Simulator"

    SF->>AE: "Execute T0 Containment (correlation_id, worker_id, expected_effective_at)"
    AE->>WD: "Activity 51: Live GET /staffing/v7/workers/{ID} + GET /businessProcess/v1/events/{ID}"
    alt "Workday Outage / HTTP 429 / 503 after ARC Retries"
        WD-->>AE: "503 Service Unavailable (or Timeout)"
        AE->>SF: "SetWorkflowResult (Failure / Escalate — Fail Closed)"
        Note over EN: "ABORTED: Entra user remains untouched (Zero premature disablement)"
    else "Exit Rescinded, Rehired, Concurrent Active Job, or T0 Moved Later"
        WD-->>AE: "200 OK (BP=RESCINDED / new future effective_at / active additionalJobs >= 1)"
        AE->>SF: "SetWorkflowResult (Complete/Diverted — Cancel/Reschedule Offboarding)"
        Note over EN: "PROTECTED: Identity retained cleanly"
    else "Exit Confirmed Valid & Effective at T0"
        WD-->>AE: "200 OK (Termination confirmed effective, 0 remaining active jobs)"
        AE->>EN: "Disable account (accountEnabled=false) + revokeSignInSessions + remove groups/roles"
        EN-->>AE: "200 OK / 204 No Content"
        AE->>EN: "Independent Read-Back GET /v1.0/users/{id}"
        EN-->>AE: "200 OK (verified accountEnabled=false)"
        AE->>SF: "SetWorkflowResult (Success + Verified Evidence)"
    end
```

### 3.3 Authentication Boundary Diagram Across Platforms

```mermaid
flowchart LR
    SF["SupportFlo Control Plane"] -->|"Service Auth / AE Push"| AES["AutomationEdge Server (Vault & Key Mgmt v2.0)"]
    AES -->|"FetchAECredentialDetails (Masked Secrets)"| AEA["AE Runtime Agent (8.5.0 Build 12)"]
    AEA -->|"OAuth 2.0 Bearer (Header: ID <b64> -> Token) OR WS-Security {ISU}@tenant"| WD["Workday Simulator (8040 / REST + SOAP)"]
    AEA -->|"Entra OAuth 2.0 Client Credentials / Bearer"| EN["Entra Simulator (8030 / Microsoft Graph)"]
    WD -.->|"Optional Model C Only: Scheduled SOAP Get_Workers (v21.1/v30.0+) via ISU"| EN
```

---

## 4. Reconciliation & Exception Semantics (`T09`, `T24`–`T26`, Bulk `500`)

1. **Scheduled Reconciliation (`WD-REQ-13`)**:
   - Workday exposes delta/roster reads via REST `POST /wql/v1/data` (`10,000` rows/page within `1,000,000` query limit), SOAP `Human_Resources.Get_Workers` (`Transaction_Log_Criteria_Data` + `Response_Filter` `Count <= 999`), or RaaS JSON (`format=json`), plus SupportFlo canonical delta endpoints (`WD-OQ-001`).
   - SupportFlo compares Workday active/terminated ground truth against Entra `accountEnabled` to detect orphaned accounts (missed exit) or wrongly disabled active workers (rescinded/rehired without SupportFlo callback).
2. **Bulk 500 Exits (`WD-OQ-015`, `Design §18`)**:
   - Real Workday `POST /batch/v1/{tenantName}` handles `<= 375` subrequests (`25s` timeout) and cannot invoke `Terminate_Employee`, while SOAP `Import_Terminate_Employee` returns an asynchronous `Import_Process_Reference` (`IN_PROGRESS`, NOT completed).
   - Therefore, AE or SupportFlo must chunk batches (`e.g., 25` workers/chunk) and verify completion asynchronously rather than treating HTTP `200`/`202` intake acknowledgment as finished HR termination.
