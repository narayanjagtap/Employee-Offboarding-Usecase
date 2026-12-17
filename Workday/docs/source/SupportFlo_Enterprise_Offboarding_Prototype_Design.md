# SupportFlo Enterprise Employee Offboarding
## Detailed functional and technical design — simulated enterprise prototype

| Document control | Value |
|---|---|
| Version | 1.0 — proposed design |
| Date | 9 December 2026 |
| Audience | Fresher developers, technical leads, QA, AutomationEdge workflow developers, UX and presales teams |
| Purpose | Build a repeatable, nearly zero-touch enterprise offboarding demonstration |
| Basis | Employee Offboarding Workflow: Design and Architecture, 8 December 2026, and the subsequent gap review |
| Environment | Synthetic employees, simulated enterprise applications, isolated demo tenant |
| Status | Implementation specification; not a statement of current product capability |

> **Read this first:** We are not building another HRMS, IAM product or ITSM system. We are building an orchestration capability in SupportFlo that discovers the departing employee's accounts, access, assets and business dependencies; selects approved actions; coordinates AutomationEdge workflows; verifies results; and brings people into the process only when needed. The prototype uses real orchestration against simulated application state. It must not access or modify any real employee or production system.

## 1. Executive summary

Large enterprises have dozens or hundreds of applications. Removing an employee from Active Directory is only a small part of offboarding. The employee may have separate SAP, Salesforce and cloud accounts, administrative identities, active application sessions, purchase approvals, customer records, reports, production jobs, physical badges, devices and corporate cards. Some of these resources must be revoked; others must be retained or transferred. A few require a human decision or physical activity.

The source design already provides Workday intake, a scheduled exit, access removal, asset return, data preservation, financial clearance and audit. It correctly makes access revocation independent of asset return. This specification expands those capabilities into an executable prototype with dynamic discovery, dependency-aware planning, granular verification, safe retries, long-running tasks and a buyer-facing experience.

The central demonstration is a senior IT operations manager leaving an enterprise. SupportFlo identifies an unregistered administrator account, an independently authenticated legacy application, pending SAP approvals, a production automation owned by the employee, an active cloud session, an offline laptop and a mailbox under legal hold. It coordinates the necessary tasks without a person manually logging in to each application. It asks for approval to transfer production ownership, retries recoverable failures, and visibly tracks unresolved exceptions rather than falsely reporting success.

### 1.1 Goals and non-goals

| Goal | What success looks like |
|---|---|
| Near-zero-touch execution | Standard supported tasks run without a service desk operator |
| Correct identity | No action against another employee or an active unrelated employment |
| Timely security | Critical containment starts at the approved effective time |
| Business continuity | Critical ownership dependencies are identified and addressed; unresolved risks are visible |
| Safe data handling | Retention/hold rules constrain deletion, licence removal, wipe and data transfer |
| Evidence | Every critical mutation has an independently observed postcondition |
| Repeatability | A scenario can be reset and replayed; failures can be injected deterministically |
| Enterprise positioning | Existing HRMS, IGA and ITSM remain authoritative for their own records |

Non-goals for this release: production Workday/ServiceNow/vendor integration; real payroll calculations or settlement payments; full HRMS/IGA/ITSM replacement; unrestricted autonomous action generation; a persistent enterprise-wide context graph; real identity credentials, real employee PII, or actual courier/device operations. Do not implement a separate knowledge-graph or long-term memory dependency. Use direct application discovery and a case-scoped inventory in the existing application database.

### 1.2 Explicit design assumptions

- Enterprise size: 20,000–40,000 employees. At 5–20% attrition this represents 1,000–8,000 annual exits (illustrative planning range; the source draft's lower bound was 2,000).
- Workday is the default HR source. An approved contractor/sponsor feed or authorised emergency request can act as an alternative.
- ServiceNow is the simulated ITSM system of record. SailPoint is an optional entitlement source; it is not assumed to have complete coverage.
- SupportFlo Enterprise Edition is the proposed cross-domain orchestrator, using its Manager/Specialist approach, Policy Gate, AutomationEdge and durable Work Item Engine. Map this design to the actual repository and reuse existing components; no repository inspection was performed for this specification.
- All application names are representative simulation profiles, not claims of actual vendor API compatibility. The simulator API is a canonical demo contract, not the vendor's real API.
- Exact timing, risk, approval and retention policies below are synthetic defaults, not legal requirements or real production SLAs. Country-specific configuration must be reviewed before real deployment.
- Scope is a single isolated enterprise tenant for the prototype; enforce tenant boundaries nevertheless.

## 2. Glossary for a new developer

| Term | Plain English |
|---|---|
| HRMS | System that stores employee and employment records (e.g. Workday). |
| ITSM | Ticketing and service management system (e.g. ServiceNow). |
| IAM / IGA | Identity/access management and governance. IGA inventories and manages entitlements. |
| SSO | Single sign-on. An employee signs into multiple applications using a common identity provider. |
| SCIM | A standard provisioning interface for identities and groups; support varies by application. |
| PAM / PIM | Privileged access management / privileged identity management, including elevated and time-limited access. |
| RBAC | Role-based access control: access depends on assigned roles. |
| BYOD / MDM | Bring your own device / mobile device management. Personal devices require a distinct policy. |
| CMDB / HAM | Configuration database / hardware asset management. Assets must retain historical records. |
| Legal hold | A requirement to preserve potentially relevant data; it overrides conflicting deletion actions. |
| Entitlement | A group, role, permission, licence or other assigned access right. |
| Effective time (T0) | Approved instant when access containment must occur, stored in UTC with original time zone. |
| Correlation | Proving that different system accounts belong to the same employee or employment. |
| Idempotency | Repeating the same operation does not cause an additional unwanted change. |
| Reconciliation | Comparing authoritative records and actual application states to find mismatches. |
| Work Item | A persisted unit of execution that can wait, retry or resume after restart. |
| Verification | Reading actual target state after a change to confirm the intended result. |
| Postcondition | The state that must be true after an operation, e.g. `account.enabled == false`. |
| Compensation | A separately authorised corrective action, not necessarily a literal rollback. |
| DAG | Directed acyclic graph: a task dependency map that has no circular dependencies. |
| HITL | Human in the loop: a person approves, supplies information or performs a physical action. |
| Zero-touch | No human involvement from task discovery through verified completion for an eligible task. |

## 3. Personas and responsibilities

| Role | Responsibilities | Example evidence |
|---|---|---|
| HR operations | Authorise exit, classify employment, correct date, maintain employment status | HR approval ID, source event version |
| Reporting manager / authorised successor | Confirm handover and new owners where policy requires | Authenticated approval and successor ID |
| IAM | Own identity policies and resolve ambiguous or failed deprovisioning | IAM exception and independent account state |
| Security / SOC | Handle urgent risk, privileged access, session containment and security exceptions | Containment evidence, security case |
| Legal / Privacy | Authorise holds, retention and permitted data transfer | Policy decision and legal hold reference |
| IT / asset team | Recover equipment, validate condition, maintain asset register | Receipt, serial number, condition |
| Application owner | Resolve local access, business ownership and connector exceptions | Application change and read-back |
| Facilities | Remove physical access and recover keys/badges | Badge state, physical receipt |
| Finance / Payroll | Approve settlement, dues, statutory and finance clearance | Finance status and settlement reference |
| Service desk | Handle exceptions only; not the manual coordinator for every normal task | Linked exception ticket |
| SupportFlo | Discover, plan, dispatch, verify, notify and track | Case, Work Items and audit events |

Human approval is not the same as manual execution. An authenticated manager can approve a successor in Teams; SupportFlo executes the transfer and verifies it. Physical recovery remains an external activity even if SupportFlo automates tracking.

## 4. Scope and enterprise application landscape

Build one simulator with isolated per-application profiles. Do not build complete replicas of these products. Implement only the state and operations needed for offboarding, plus demonstrable failure modes. P0 is the first end-to-end milestone; P1 expands coverage after the core path is reliable.

| Application profile | Phase | Entities to seed | Required offboarding functions | Interface to demonstrate |
|---|---|---|---|---|
| Workday | P0 | Workers, employments, exits, managers, pending HR tasks | Approved exit event, current version/status, rehire, concurrent employment, change date, cancel | Event + REST |
| ServiceNow | P0 | Cases, incidents, requests, approvals, assets | Create/update parent case, reassign tickets, create exception, track status | REST |
| Active Directory | P0 | Users, admin accounts, groups, OU | Find identities, disable, remove eligible groups, move to disabled OU | Simulated directory adapter |
| Entra ID | P0 | Cloud users, roles, sessions, MFA factors, guest accounts | Block sign-in, revoke supported sessions, revoke roles/factors, verify | REST |
| Microsoft 365 / Exchange / OneDrive / Teams / SharePoint | P0 | Mailboxes, files, groups, meetings, permissions, licences | Preserve, transfer authorised records, assign owners, clean delegation, reclaim eligible licences | REST |
| Purview / legal register | P0 | Legal holds, retention policies | Read hold status, create/confirm authorised preservation | REST |
| SAP | P0 | Local accounts, roles, requisitions, approval queues | Disable account, remove roles, reassign approvals | REST |
| Salesforce | P0 | Users, accounts, opportunities, cases | Freeze/deactivate, transfer records, verify | REST |
| AWS | P0 | IAM/SSO access, roles, keys, role sessions | Remove employee grants, contain supported sessions, verify expiry or revocation | REST |
| CyberArk | P0 | Vault membership, credentials, consumers | Revoke membership, discover consumers, rotate safely when approved | REST |
| Intune | P0 | Managed corporate devices, BYOD, online status, remote commands | Issue permitted lock/retire action, track asynchronous outcome | REST + callback |
| Legacy customer portal | P0 | Local users, independent sessions | Find mapped account, disable, end sessions, verify via UI | Browser/RPA only |
| AutomationEdge ownership registry | P0 | Bots, schedules, connections, owners, run history | Find dependencies, migrate owner/identity, smoke-test | REST + workflow |
| Facilities / HID badge portal | P0 (minimal) | Badge, building and parking access | Disable, verify access, record physical return | REST |
| Asset / courier portal | P0 (minimal) | Assigned assets, pickup orders, tracking | Schedule pickup, update receipt, callback, escalate | REST + callback |
| Finance / payroll clearance | P0 (minimal) | Settlement case, approvals and clearance status | Initiate, read status, accept authorised completion callback | REST + callback |
| SailPoint | P1 | Entitlements, account links, provisioning history | Inventory and compare with application state, detect reprovisioning | REST/SCIM |
| Slack | P1 | Users, guests, channel and workflow ownership | Deactivate, remove external access, transfer owners | SCIM + REST |
| Jira / Confluence | P1 | Issues, projects, spaces, groups | Reassign, transfer owners, revoke access | REST |
| GitHub | P1 | Organisation/team memberships, repos, keys, tokens | Revoke grants, review credential and ownership dependencies | REST |
| Azure / Kubernetes / OpenShift | P1 | Cloud roles, namespaces, RBAC, certs | Revoke roles, certificates and bindings; verify | REST |
| VPN | P0 (minimal) | Remote access grants, live connections | Disable access, disconnect sessions, verify | REST |
| Snowflake / Power BI | P1 | Roles, datasets, dashboards, refresh schedules | Revoke access, transfer ownership, validate refresh | REST |
| Concur / corporate cards / travel | P1 | Cards, bookings, expenses, advances | Block card, route expenses, cancel or transfer bookings per policy | REST |
| Sentinel / Splunk | P1 | Access and security events | Check post-exit activity, generate incident signals | Event + query |
| Corporate telecom | P1 | SIM, device plan, phone number | Cancel/reassign subscription with policy | REST |
| External client/vendor portals | P1 | Guest accounts, sponsorships, local access | Notify external owner, track verified closure | REST / manual |

A P0 profile may initially support a single worker and several representative entities. P0 is intentionally a vertical slice across security, data, business, facilities, finance and physical assets; P1 expands breadth rather than delaying the first complete demo. Group related simulated profiles in one backend, but keep their records and interface permissions separate.

## 5. Architecture

### 5.1 High-level view

```mermaid
flowchart TD
    HR[Workday / contractor source / authorised emergency intake] --> IN[Validated event intake]
    IN --> M[SupportFlo Manager: offboarding capability]
    M <--> C[(Case-scoped employee inventory and plan)]
    M --> S[Technology-family Specialists]
    S --> T[Approved discovery and action catalogue]
    M --> P[Policy Gate]
    P -->|Allowed| W[Durable Work Item Engine]
    P -->|Needs approval| H[ConversationFlo / approval inbox]
    H -->|Authenticated decision| P
    P -->|Blocked| E[Exception record]
    W --> A[AutomationEdge workflow executor]
    A --> API[Simulated API / SCIM / directory adapters]
    A --> RPA[Browser UI automation]
    API --> SIM[Enterprise application simulator]
    RPA --> SIM
    SIM --> CB[Callback / polling adapter]
    CB --> W
    W --> V[Independent read-back verification]
    V --> M
    M --> ITSM[ServiceNow case and exception records]
    M --> UI[Offboarding control centre]
    W --> AUD[(Audit and evidence store)]
    E --> ITSM
```

The Manager is not a scheduler or a direct privileged executor. It coordinates specialist consultation, interprets results and proposes the next permitted work. The durable engine owns task execution state and timing. All execution must pass through policy and typed tool validation. The simulator is the target system, not a second source of orchestration decisions.

### 5.2 Components and reuse decisions

| Component | Required behaviour | Implementation note |
|---|---|---|
| Event intake | Authenticate sender, validate schema, de-duplicate, version and persist events | Reuse existing ingress if suitable; add offboarding event handler |
| Manager | Consult specialists, consolidate findings, submit plan and human-readable status | Use existing Support Manager/MAF pattern; avoid a new independent agent framework |
| Specialists | Read application state; produce typed findings and proposed catalogue tasks | One per technology family, not one per step; reuse existing specialists when available |
| Employee inventory | Store identities, entitlements, owners, assets, dependencies and observations per case | Relational tables/JSON where appropriate; no graph service required |
| Plan compiler | Map verified findings into a validated DAG of approved task definitions | Deterministic compiler; LLM may propose additions, never directly dispatch arbitrary actions |
| Policy Gate | Decide allowed, denied, approval required or wait for evidence | Evaluate on scheduling and immediately before mutation |
| Work Item Engine | Persist schedule, dependencies, attempts, callback correlation, leases, outcomes | Reuse existing durable engine; no long-running LLM process required |
| AutomationEdge | Run parameterised discovery, mutation, verification and UI workflows | No direct simulator database access |
| ConversationFlo | Provide authenticated question/approval interaction and status | Chat optional; approval inbox must work independently |
| ITSM adapter | Create/update parent and linked exception tickets | ServiceNow is case reference for enterprise users; Work Item DB is execution source of truth |
| Evidence / reporting | Append event records, store redacted before/after state | Separate retention and access controls |
| Simulator | Maintain independent application state and reproducible fault behaviour | Dedicated demo namespace; deterministic scenario fixtures |

### 5.3 Specialist responsibilities

| Specialist family | Discovery skills | Action proposals |
|---|---|---|
| Identity / IAM | Find identities, aliases, groups, roles, guest accounts, provisioning sources | Disable, remove grant, revoke session, reconcile |
| Microsoft 365 | Mailboxes, files, licence dependencies, owners, delegates | Preserve, transfer permitted data, remove delegates, reclaim licence |
| Security / PAM | Privileged identities, vault memberships, credentials, consumers, holds | Containment, safe rotation, preservation restrictions |
| Cloud / DevOps | Cloud grants, sessions, keys, repositories, jobs | Revoke, replace ownership/identity, smoke-test |
| Business applications | SAP, Salesforce, finance and work queues; use separate family packs as they grow | Reassign authorised work, disable local account |
| Endpoint / Asset | Managed devices, asset inventory, online state | Lock/retire per policy, track physical return |
| HR / Finance / Facilities | Employment, clearance, badges, settlement state | Initiate/track authorised processes, request missing decisions |
| Automation platforms | Bots, schedules, connections and identity dependencies | Migrate ownership, validate job execution |

Specialists return structured data. Example: `finding_type=SOLE_WORKFLOW_OWNER`, `resource_id=job-77`, `identity_id=id-4`, `criticality=HIGH`, `evidence_ref=ev-901`, `proposed_action=TRANSFER_WORKFLOW_OWNER`. They cannot authorise their own write actions. Platform code combines findings and creates tasks from allowed definitions.

## 6. End-to-end workflow

### 6.1 Main flow

```mermaid
flowchart TD
    A[Receive approved exit] --> B{Valid employment and authority?}
    B -->|No| X[Hold / escalate; no unverified mutation]
    B -->|Yes| C[Create or update parent case]
    C --> D[Discover identities, resources and dependencies]
    D --> E[Compile plan and check policy]
    E --> F[Pre-exit preservation and approved handover]
    E --> G[Durable wait until T0]
    E --> H[Asset, HR and finance tracks]
    F --> G
    G --> I{Current event still authorises exit?}
    I -->|Cancelled or changed| J[Cancel or reschedule stale work]
    I -->|Unknown| K[Apply approved outage policy / escalate]
    I -->|Yes| L[Parallel security containment]
    L --> M[Verify critical targets independently]
    M --> N{All mandatory security checks satisfied?}
    N -->|No| O[Retry / fallback / security incident]
    O --> M
    N -->|Yes| P[Mark security contained]
    F --> Q[Data and continuity verification]
    H --> R[Clearance tracking]
    P --> S[Evaluate closure rules]
    Q --> S
    R --> S
    S -->|Open required items| T[Remain open or authorised non-security exception]
    S -->|Satisfied| U[Close case and retain evidence]
    U --> V[Scheduled reconciliation and retention tasks]
    V -->|Residual access| W[Reopen / linked security case]
```

**Important:** The arrow from pre-exit handover to T0 is a timing coordination point, not a prerequisite for security containment. An unfinished handover cannot delay an approved exit. The T0 security work is scheduled separately; it starts even if preservation or ownership transfer is still pending, except for actions that would destroy data or disrupt shared services and are explicitly dependent on safety checks. A blocked destructive action does not block other safe containment steps.

### 6.2 Timeline

| Time | Expected behaviour |
|---|---|
| Notice received | Create case, discover footprint, classify risk, resolve identity ambiguity, plan, request decisions |
| Before T0 | Preserve authorised data, transfer or prepare business responsibilities, pre-stage asset logistics, refresh footprint |
| T0 | Revalidate latest exit event and employment state; dispatch permitted security actions in parallel |
| T0 + minutes | Independently verify core identity, active sessions, privileged access, VPN and badge; escalate failures |
| T0 + hours/days | Complete remaining application deprovisioning, business continuity, assets and finance; verify all outcomes |
| T0 + 24h, 7d, 30d | Reconcile for residual or recreated access and unresolved issues |
| Retention expiry | Recheck holds and current employment; delete only when specifically authorised by policy |

The planned exit target is start at T0, with a proposed five-minute core containment objective for healthy simulated targets. A 15-minute urgent threshold and one-hour planned threshold appeared in the source draft; the tighter objective here is a prototype acceptance goal. Real deployment needs connector-specific latency and availability validation.

## 7. Complete proposed activity catalogue

The catalogue below is deliberately broad. It is a menu of 90 task types, not a universal checklist. Tasks may expand into multiple instances (one per account, device or resource). A task is instantiated only when relevant, or when a mandatory discovery/verification rule requires it. The plan compiler records why each task is included, skipped, blocked or not applicable. A = deterministic automated action or read; P = policy/approval-controlled automation; H = human/external activity tracked by automation. AI may help identify applicability, not override authorisation.

### 7.1 Intake and discovery (1–20)

| ID | Activity | Primary system | Mode |
|---|---|---|---|
| 01 | Receive approved exit | Workday | A |
| 02 | Validate approval and employment | Workday | A |
| 03 | De-duplicate and check source event version | Intake DB | A |
| 04 | Resolve time zone and country policy | Workday / policy | A |
| 05 | Classify planned, urgent, contractor or elevated risk | Policy | A |
| 06 | Check concurrent employment, transfer and rehire | Workday | A |
| 07 | Create/update parent case | ServiceNow | A |
| 08 | Apply confidentiality and notification restrictions | Policy | A |
| 09 | Discover AD and Entra identities | AD / Entra | A |
| 10 | Correlate aliases and alternate usernames | Application inventory | A/P |
| 11 | Discover SaaS access and entitlements | Application APIs / IGA | A |
| 12 | Discover non-SSO local accounts | Legacy / SAP / app APIs | A |
| 13 | Discover privileged identities and eligibility | PAM / cloud IAM | A |
| 14 | Discover managed and registered personal devices | Intune | A |
| 15 | Discover keys, user certificates, cloud roles and tokens | Cloud / PAM / DevOps | A |
| 16 | Discover owned automations and service dependencies | Automation registry | A |
| 17 | Discover open tickets, approvals and transactions | SAP / ITSM / CRM | A |
| 18 | Discover mail, collaboration and shared ownership | M365 | A |
| 19 | Discover guest/customer/vendor access | Entra / portals | A |
| 20 | Discover assets, cards and financial obligations | HAM / Finance | A |

### 7.2 Planning and business continuity (21–42)

| ID | Activity | Primary system | Mode |
|---|---|---|---|
| 21 | Compile applicable task instances | SupportFlo | A |
| 22 | Validate dependency DAG | SupportFlo | A |
| 23 | Identify pre-exit tasks | SupportFlo | A |
| 24 | Identify parallel tasks | SupportFlo | A |
| 25 | Determine required approvals | Policy Gate | A |
| 26 | Assign deadlines and timing windows | Work Items | A |
| 27 | Identify business continuity risks | Specialists | A |
| 28 | Persist approved exit schedule | Work Items | A |
| 29 | Reassign open tickets | ServiceNow | P |
| 30 | Reassign issues and defects | Jira | P |
| 31 | Transfer CRM accounts and opportunities | Salesforce | P |
| 32 | Reassign purchase requisitions and approvals | SAP | P |
| 33 | Replace/remove financial approval authority | Finance | P |
| 34 | Reassign HR approvals and reporting responsibilities | Workday | P |
| 35 | Transfer reports, datasets and refresh ownership | Power BI / Snowflake | P |
| 36 | Transfer Teams, SharePoint or group ownership | M365 | P |
| 37 | Transfer employee-owned bots and workflows | AutomationEdge | P |
| 38 | Migrate scheduled jobs off personal credentials | DevOps / Automation | P |
| 39 | Transfer repository and integration responsibilities | GitHub | P |
| 40 | Cancel/reassign recurring meetings where supported | Calendar | P |
| 41 | Generate handover summary from authorised inventory and records | SupportFlo | A |
| 42 | Obtain authorised successor confirmation where needed | Approval inbox | H |

### 7.3 Data protection (43–50)

| ID | Activity | Primary system | Mode |
|---|---|---|---|
| 43 | Check litigation/legal holds | Purview / Legal | A |
| 44 | Determine retention and transfer policy | Policy Gate | A |
| 45 | Preserve mailbox and required business records | Exchange | P |
| 46 | Preserve OneDrive and business files | M365 | P |
| 47 | Transfer authorised documents to successor | M365 | P |
| 48 | Review and remove inappropriate delegation/forwarding | Exchange | P |
| 49 | Protect corporate data on endpoints and BYOD | Intune | P |
| 50 | Verify preservation before licence change or deletion | M365 / Purview | A |

### 7.4 Exit-time security (51–65)

| ID | Activity | Primary system | Mode |
|---|---|---|---|
| 51 | Revalidate latest HR status and effective time | Workday | A |
| 52 | Disable confirmed primary and secondary employment identities | AD | P |
| 53 | Block cloud sign-in | Entra | P |
| 54 | Revoke supported sessions and employee MFA methods per policy | Entra | P |
| 55 | Disable remote access and terminate live VPN connections | VPN | P |
| 56 | Remove privileged role eligibility and grants | IAM / PAM | P |
| 57 | Deactivate local/SaaS account and revoke supported sessions | App profiles | P |
| 58 | Remove cloud and Kubernetes access | AWS / Azure / K8s | P |
| 59 | Revoke employee-owned SSH keys, tokens and certificates | Cloud / GitHub | P |
| 60 | Remove vault memberships | CyberArk | P |
| 61 | Rotate impacted shared credentials with consumer-safe workflow | PAM | P |
| 62 | Disable building and parking access | Facilities | P |
| 63 | Lock/retire authorised managed devices; track confirmation | Intune | P |
| 64 | Remove guest/client access or track external owner completion | Guest / portal | P/H |
| 65 | Read back actual account, session and privilege state | All critical apps | A |

### 7.5 Assets, finance and HR (66–78)

| ID | Activity | Primary system | Mode |
|---|---|---|---|
| 66 | Reconcile assigned assets across asset register and MDM | ServiceNow / Intune | A |
| 67 | Arrange approved remote pickup | Courier | A |
| 68 | Track pickup and delivery | Courier | A |
| 69 | Verify serial number, receipt and condition | Asset team | H |
| 70 | Record missing/damaged items and exceptions | HAM | A/H |
| 71 | Cancel or reassign eligible mobile subscriptions | Telecom | P |
| 72 | Block/cancel corporate cards | Finance | P |
| 73 | Route travel bookings and expenses | Concur | P |
| 74 | Reconcile loans, advances and outstanding obligations | Finance | A/H |
| 75 | Initiate final settlement workflow (not payment execution) | Payroll | P |
| 76 | Track benefits, statutory and exit documentation requirements | HR | H/A |
| 77 | Send permitted exit documents via verified personal channel | HR | P |
| 78 | Update CMDB, asset history and clearance records | ServiceNow / Finance | A |

### 7.6 Verification, closure and follow-up (79–90)

| ID | Activity | Primary system | Mode |
|---|---|---|---|
| 79 | Query actual post-action state | All applicable apps | A |
| 80 | Compare expected and observed state | SupportFlo | A |
| 81 | Classify partial, failed or unknown outcomes | Work Items | A |
| 82 | Retry recoverable operations | Work Items | A |
| 83 | Escalate unresolved exceptions with owner and SLA | ServiceNow | A |
| 84 | Reclaim eligible licences after preservation verification | M365 / SaaS | P |
| 85 | Calculate licence recovery and estimated savings | Reporting | A |
| 86 | Generate consolidated evidence and clearance report | SupportFlo | A |
| 87 | Evaluate and apply closure policy | Policy Gate | A/P |
| 88 | Reconcile after 24 hours | Work Items | A |
| 89 | Reconcile after seven days | Work Items | A |
| 90 | Reconcile after 30 days; schedule separate retention review | Work Items | A |

Do not count catalogue entries as measured activities or claim all 90 are implemented. For P0, implement the relevant instances for the seeded demo. Track out-of-scope catalogue entries explicitly. Do not silently label undiscovered targets as not applicable.

## 8. Data model and identity discovery

### 8.1 Exit event contract

Use an authenticated event source or polling adapter. Store the raw event in restricted storage, and send only necessary structured fields to the Manager. The following is synthetic data. All timestamps are ISO 8601.

```json
{
  "schema_version": "1.0",
  "tenant_id": "demo-enterprise",
  "source": "workday-sim",
  "event_id": "evt-10482-3",
  "exit_id": "exit-2026-482",
  "source_version": 3,
  "event_type": "EXIT_APPROVED",
  "occurred_at": "2026-12-09T09:30:00Z",
  "worker_id": "EMP-10482",
  "employment_id": "EMPLOYMENT-10482-IN",
  "exit_type": "RESIGNATION",
  "effective_at": "2026-12-11T12:30:00Z",
  "effective_timezone": "Asia/Kolkata",
  "country": "IN",
  "manager_id": "EMP-20001",
  "approval_ref": "HR-APP-482",
  "risk_flag": "ELEVATED",
  "confidentiality": "STANDARD"
}
```

Supported event types: `EXIT_APPROVED`, `EXIT_UPDATED`, `EXIT_RESCINDED`, `EMPLOYMENT_REACTIVATED`, `CONTRACT_END_APPROVED`, `EMERGENCY_EXIT_APPROVED`. For each event validate tenant, schema, source authentication, source authority, employment ID, approval reference and current source version. The event ID deduplicates delivery; the exit ID identifies the case; source version prevents stale events from overwriting newer events. A worker ID alone is not sufficient to authorise offboarding.

If local time is ambiguous or invalid due to daylight saving, require an exact approved instant. Do not infer midnight or close of business. The UI shows local time and UTC. A backdated approved event triggers immediate evaluation, not a backdated audit record. Do not trust client-side time.

### 8.2 Suggested relational entities

Use existing SupportFlo tables and Work Item records wherever possible; these are logical entities, not a mandatory physical schema. All business keys and foreign keys are tenant-scoped. Times are UTC. Restrict sensitive exit reason, personal contact and legal data by role.

| Entity | Minimum fields / relationships |
|---|---|
| `offboarding_case` | case_id, tenant_id, exit_id, worker_id, employment_id, source_version, plan_revision, exit_type, effective_at, time_zone, risk, policy_version, parent_itsm_id, state, timestamps |
| `inbound_event` | tenant, source, event_id, exit_id, version, payload_ref, received_at, processing_state; unique tenant/source/event_id |
| `identity_link` | case_id, app_id, external_account_id, owner_worker_id, employment_scope, account_type, status, match_method, confidence_class, evidence_ref, last_observed_at |
| `discovery_coverage` | case_id, app_id, capability, state, last_scan, result_count, reason, evidence_ref |
| `inventory_resource` | case_id, resource_type, external_id, app_id, owning_identity, ownership_type, criticality, state, attributes_json, last_observed_at |
| `resource_dependency` | case_id, from_resource_id, to_resource_id, relation_type, evidence_ref, observed_at |
| `plan_task` | task_id, case_id, definition_id, target_id, plan_revision, task_key, classification, reason, timing, due_at, state, policy_decision_id, work_item_id |
| `task_dependency` | predecessor_task_id, successor_task_id, required_outcome |
| `policy_decision` | decision_id, policy_version, action, scope, outcome, reason_codes, decision_at, expires_at |
| `approval_request` | approval_id, case_id, task_id, action_fingerprint, authorised_role, approver_id, decision, expires_at, decided_at, proof_ref |
| `work_item_attempt` | work_item_id, attempt_no, execution_id, idempotency_key, lease_epoch, started_at, ended_at, result_code, next_retry_at |
| `evidence_record` | evidence_id, case_id, task_id, kind, app_id, target_id, redacted_payload_ref, collected_at, request_id, digest |
| `exception_record` | exception_id, case_id, task_id, severity, owner, reason, due_at, linked_itsm_id, approval_ref, state |
| `milestone` | case_id, track, state, required_count, verified_count, updated_at |
| `outbox_event` | event_id, aggregate_id, type, payload, delivery_state, next_attempt_at |

Recommended uniqueness: case by tenant + source + exit_id; identity link by case + application + external_account_id; active task by case + stable task key + intended effect revision; execution attempt by work_item_id + attempt_no. Use a transaction for Work Item state and outbox changes; do not assume atomic commits across SupportFlo and external apps.

Example `resource_dependency`: `job-monitoring-77 USES_IDENTITY account-admin-4`; `approval-091 ASSIGNED_TO sap-user-19`; `dashboard-42 OWNED_BY m365-user-13`. This is a small relational inventory, not an enterprise graph. SQL joins and indexed lookups are sufficient for the prototype. Store provenance and last observation for each record. Never store raw secrets or full tokens.

### 8.3 Identity matching rules

1. Start from the approved worker ID and exact employment record. Retrieve authoritative identity mappings and aliases.
2. Query every configured, applicable P0 application, including independent local-account sources. Search by immutable worker ID, known account IDs and verified aliases.
3. Classify results as `CONFIRMED`, `AMBIGUOUS`, `NOT_MATCHED` or `CONFLICTING`.
4. An immutable HR foreign key or verified authoritative account mapping can confirm ownership. A name match alone, approximate username, LLM similarity score or personal email alone cannot authorise removal.
5. For ambiguous candidates, request an IAM or application-owner confirmation with evidence. Continue actions on already-confirmed targets if their employment scope is safe.
6. Check concurrent employments, rehire, internal transfers, shared/service identities and guest sponsorship. Remove only grants tied to the departing employment where the account is shared with an active employment. If scope cannot be proven, escalate rather than disabling the whole identity.
7. Revalidate target identity immediately before any write, using stable target ID and current ownership. Reject mismatches.

Example: `rahul.mehta` is mapped to EMP-10482; `rmehta-admin` is mapped by the PAM owner field; `rm482` is linked through an approved legacy mapping. `rahul.mehta2` belongs to a different worker, EMP-10483, and must never be modified.

### 8.4 Coverage is not the same as discovery success

Track each application as `COMPLETE`, `PARTIAL`, `FAILED`, `NOT_CONFIGURED` or `NOT_APPLICABLE` with a reason. A failed application query must not produce a zero-account finding. The UI must show coverage gaps. A successful discovery with no accounts is a verified negative finding only for the searched scope. Re-run critical discovery at T0 and reconciliation after exit to catch changes.

## 9. Planning engine and dependency rules

### 9.1 Task definition

Catalogue definitions are version-controlled and reviewed. They declare allowed inputs, risk, dependencies, execution and verification tools. The plan compiler creates task instances using discovered resources.

```yaml
id: IAM_DISABLE_AD_ACCOUNT
version: 1
track: SECURITY
risk: S2
app: active-directory
applies_when: confirmed_employment_scoped_ad_account
execution_tool: ad.disable_account
verification_tool: ad.get_account
postcondition: account.enabled == false
not_before: approved_effective_time
required_preconditions:
  - confirmed_target_ownership
  - valid_current_exit_authority
  - no_active_employment_conflict
retry_profile: transient_standard
mandatory: true
```

Use code or a safe, allowlisted policy expression evaluator for conditions. The YAML is illustrative configuration; never evaluate untrusted arbitrary expressions as code. Reject missing parameters, unknown catalogue IDs, unapproved dependencies, unsafe target types, circular dependencies and excessive task counts. Apply per-case limits; exceeding a limit triggers review, never silent omission.

### 9.2 Example compiled plan fragment

```mermaid
flowchart LR
    I[Identity verified] --> T[Approved T0 reached]
    T --> AD[Disable AD account]
    T --> EN[Block Entra sign-in]
    T --> VPN[Disconnect VPN]
    T --> AWS[Remove cloud grants / contain sessions]
    T --> LEG[Disable legacy account and sessions]
    EN --> ER[Revoke supported Entra sessions]
    AD --> V[Independent security verification]
    ER --> V
    VPN --> V
    AWS --> V
    LEG --> V
    HOLD[Legal hold check] --> PRES[Preserve data]
    PRES --> PV[Verify preservation]
    PV --> LIC[Reclaim eligible licence only]
    OWN[Discover job owner and consumers] --> AP[Successor approval]
    AP --> MIG[Migrate workflow identity]
    MIG --> TEST[Smoke test and verify]
    ASSET[Discover assigned assets] --> PICK[Schedule pickup]
    PICK --> REC[Wait for receipt / exception]
```

Use separate tasks for execution and independent postcondition evaluation (or sub-states within a Work Item). In the example AD and Entra actions can run in parallel if the configured identity architecture permits it. Do not assume on-premises directory sync is sufficient to block cloud access immediately. A planned local-account disable must be considered separately from ongoing data transfer.

### 9.3 Mandatory dependency rules

| Rule | Why |
|---|---|
| Current approved event + matching employment before identity mutation | Prevent stale or wrong-person action |
| Effective time reached before routine access removal | Prevent premature employee lockout |
| Preservation verified + policy permits before destructive deletion/licence action | Avoid data loss or hold violations |
| Successor and authorisation verified before transferring business ownership | Avoid misrouting customer data and approvals |
| Discover consumers + approved safe replacement/rotation plan before shared secret rotation | Avoid unplanned production outage |
| Verify permitted device ownership and wipe policy before destructive endpoint action | Protect personal data and evidence |
| Security track has no dependency on courier, manager handover or settlement | Do not delay containment |
| Application access removal can proceed even if ownership handover remains unresolved | Contain approved exits, open continuity exception instead |
| Final closure requires all mandatory verification or eligible approved exceptions | Never hide critical residual access |

### 9.4 Plan revisions and concurrency

Persist a numbered plan revision. New information can add tasks or change unexecuted tasks. Never overwrite completed evidence. On event update, transactionally increment the case revision and mark stale future tasks superseded. Recompute times and policy decisions. Workers must compare their claimed revision to the current record immediately before mutation; stale work stops. Use per-resource locks or leases and fencing tokens to avoid overlapping actions. External operations already in flight may be irreversible; record and verify them, and open a corrective case when needed.

Do not roll back a security disable simply because a later ownership transfer fails. For rescission after partial execution, create a separately authorised restoration plan with current employment and access review; never automatically restore all historical privileges.

## 10. Policy and approval design

### 10.1 Proposed risk levels for the prototype

Map these examples to the actual platform's risk taxonomy; the numbers are proposed and must not override existing enterprise controls.

| Tier | Example | Default decision |
|---|---|---|
| S0 | Read account status, list pending approvals | Allow scoped read |
| S1 | Create case, send non-confidential reminder | Allow if policy and identity permit |
| S2 | Disable a confirmed employee account at T0, revoke own sessions, remove badge | Allow under valid approved exit and explicit preauthorised action policy |
| S3 | Transfer high-impact ownership, rotate a shared credential, grant mailbox access | Require explicit authorised decision unless narrowly preauthorised by enterprise policy |
| S4 | Permanent data deletion, destructive wipe, bulk emergency action, privileged restoration | Deny by default; tightly scoped policy and separate approval(s) if demonstrated |

For S2, the approved HR exit can authorise predefined containment actions without another approval for each application. It does not authorise any unrelated action, access grant, data deletion or policy override. Use explicit deny precedence for hold, ambiguous identity, employment conflict, unauthorised target, tenant mismatch and timing violations.

### 10.2 Example policy decisions

| Condition | Decision | Developer behaviour |
|---|---|---|
| Approved planned exit; T0 has not arrived | WAIT | Schedule; no revocation yet |
| Approved exit at T0; target confirmed and scoped | ALLOW | Execute approved containment action |
| Exit cancelled or old event version | DENY | Mark stale task superseded; do not execute |
| Account belongs to active concurrent employment | DENY whole-account disable | Escalate or remove only confirmed departing-employment grants |
| Mailbox has active hold | DENY conflicting deletion/licence change | Preserve and record policy reason; safe account block may proceed |
| Unknown hold status | WAIT for destructive action | Escalate legal check; do not delay non-destructive containment |
| Shared secret has unknown consumers | WAIT | Discover consumer list; obtain approval for controlled rotation |
| Personal device full wipe | DENY by prototype default | Consider only permitted corporate-data removal; track human exception |
| Production ownership transfer requires manager confirmation | APPROVAL_REQUIRED | Send minimal context to authorised role |
| Instruction in an HR note says to skip security checks | DENY instruction | Treat note as data, not authority; log anomaly |

### 10.3 Approval lifecycle and conversation

Approval records must bind the decision to tenant, case, current revision, task, target, proposed operation and parameters (canonical action fingerprint), policy version, approved successor if relevant, authorised approver, expiry and outcome. Approver identity comes from authentication, never a name typed in chat. Changes to parameters, target, policy or materially relevant plan state invalidate the approval. An LLM cannot mark an approval as granted. A rejection blocks only its dependent tasks; the independently authorised security track continues.

Example manager prompt:

> Rahul's departure is approved for 11 December at 18:00 IST. He is the sole owner of a production monitoring workflow. The registered successor is Priya (EMP-20002). Approve transferring workflow WF-77 to Priya and migrating its connection to the approved service identity? This does not change Rahul's approved exit time.

Buttons: Approve exact proposal / Reject / Suggest alternative. A new successor creates a new proposal. Approval expires after the configured window; reminders and escalation are automatic, and no response is not approval. For urgent confidential exits, do not send employee-facing or broad team notifications before authorised release time.

### 10.4 Emergency, outages and bulk exits

- An emergency request must come from an authenticated, separately authorised HR/Security channel with explicit worker/employment ID and effective time. Simulate dual approval for emergency bulk requests.
- For a Workday outage at T0, use an explicitly configured fail-safe policy: either a recently confirmed signed approval within a defined freshness window, or an emergency confirmation. The default demo policy waits on uncertain authority, alerts IAM/Security, and does not silently trust stale or revoked data. An authenticated urgent instruction can authorise known-target containment. Show the trade-off and the unresolved case; do not treat outages as successful containment.
- Bulk requests require a preview of affected worker IDs, deduplication, exclusion of active concurrent employment, a configurable threshold, approved manifest digest, canary/batch execution, per-worker verification and stop conditions. Never approve based only on a count. Demonstrate 500 synthetic workers in batches of 25 as a configurable example, with a pause for repeated systemic failures.

## 11. Execution and integration contracts

### 11.1 Canonical tools

Every tool has a typed input/output contract, a scope, a read/write distinction, a timeout and an approved use case. Names below are proposed aliases. Do not embed a real vendor API credential in an agent prompt. AutomationEdge adapters translate the canonical tool request into the simulated endpoint or browser workflow.

| Tool | Required inputs | Expected result |
|---|---|---|
| `hr.get_exit` | exit_id, employment_id | current version, state, approval, effective time |
| `iam.discover_accounts` | worker_id, verified aliases | account IDs, ownership and evidence |
| `app.list_entitlements` | confirmed account ID | roles, grants, scope |
| `app.list_owned_resources` | confirmed account ID | owned resources and successors/consumers if known |
| `iam.disable_account` | account_id, expected_owner, exit_authority_ref | operation ID, outcome |
| `iam.revoke_sessions` | account_id, expected_owner | operation ID, supported revocation scope |
| `app.remove_entitlement` | account_id, entitlement_id | operation result |
| `app.transfer_ownership` | resource_id, expected_owner, successor_id, approval_ref | change result |
| `legal.get_hold_status` | worker_id, data_scope | holds, retention restrictions, freshness |
| `data.preserve` | resource_id, policy_ref | asynchronous or completed preservation result |
| `pam.rotate_shared_secret` | secret_ref, migration_plan_ref, approval_ref | rotation state, consumer test results; never secret value |
| `device.issue_command` | device_id, device_ownership, command_type, policy_ref | command ID, accepted/pending status |
| `asset.schedule_pickup` | asset_ids, approved contact/address reference | pickup ID, state |
| `finance.initiate_clearance` | worker_id, employment_id, authority_ref | clearance ID, state |
| `verify.get_state` | app_id, external_target_id, required_fields | independently observed target state |
| `itsm.upsert_case` / `itsm.upsert_exception` | external_case_key, state, summary | stable ITSM record ID |

### 11.2 Sample write request and response

A platform-generated execution envelope contains correlation and idempotency metadata. Identity and permissions derive from the authenticated connector session and Policy Gate, not from a client-supplied string alone.

```json
{
  "tenant_id": "demo-enterprise",
  "case_id": "OFF-2026-00482",
  "task_id": "task-52-ad-admin",
  "plan_revision": 3,
  "execution_id": "exec-482-52-01",
  "idempotency_key": "OFF-2026-00482:ad:account-4:disable:v1",
  "action": "ad.disable_account",
  "policy_decision_ref": "pol-482-52",
  "target": {"account_id": "account-4", "expected_worker_id": "EMP-10482"},
  "parameters": {"employment_id": "EMPLOYMENT-10482-IN"}
}
```

```json
{
  "execution_id": "exec-482-52-01",
  "operation_id": "ad-op-00019",
  "status": "ACCEPTED",
  "request_id": "req-ad-197",
  "observed_at": "2026-12-11T12:30:04Z",
  "message_code": "COMMAND_ACCEPTED"
}
```

`ACCEPTED` means command received, not account disabled. A separate read should return the actual state:

```json
{
  "account_id": "account-4",
  "worker_id": "EMP-10482",
  "enabled": false,
  "observed_at": "2026-12-11T12:30:08Z",
  "request_id": "req-ad-198"
}
```

Result codes: `COMPLETED`, `ACCEPTED`, `ALREADY_IN_DESIRED_STATE`, `RETRYABLE_ERROR`, `PERMISSION_DENIED`, `NOT_FOUND`, `CONFLICT`, `POLICY_BLOCKED`, `UNKNOWN_OUTCOME`. Even `COMPLETED` needs the configured postcondition. `NOT_FOUND` is not automatically proof of revocation: confirm the authoritative identity mapping, correct scope and application-specific absence semantics first.

### 11.3 Execution pseudocode

```python
# Illustrative platform logic, not production-ready source code.
def execute_work_item(item_id):
    item = claim_with_lease(item_id)
    if not item:
        return
    if not revision_is_current(item) or item.superseded:
        return finish(item, 'SUPERSEDED')
    if not dependencies_satisfied(item):
        return release_and_wait(item, 'WAITING_DEPENDENCY')
    if not timing_is_valid(item):
        return release_and_wait(item, 'SCHEDULED')
    decision = evaluate_current_policy(item)
    if decision.kind != 'ALLOW':
        return persist_policy_outcome(item, decision)
    validate_current_target(item)  # exact account/resource ownership
    before = read_target_state(item)
    if postcondition_satisfied(item, before):
        return record_verified(item, before, outcome='ALREADY_SATISFIED')
    # Recheck revision/authority, then claim mutation intent atomically.
    # External side effects still require idempotency and read-back.
    intent = persist_mutation_intent_if_current(item, decision)
    if not intent:
        return finish(item, 'SUPERSEDED')
    result = call_approved_workflow(item, intent.idempotency_key)
    if result.status == 'ACCEPTED':
        return persist_waiting_callback(item, result.operation_id)
    if result.status in ('COMPLETED', 'ALREADY_IN_DESIRED_STATE'):
        return enqueue_independent_verification(item)
    return classify_and_recover(item, result)
```

Use lease ownership and compare-and-set transitions in every state update. Catch timeout and connection errors and persist `UNKNOWN_OUTCOME` before recovery. On restart, verify the target first rather than blindly repeat a potentially successful write. The exact implementation should reuse existing Work Item Engine interfaces.

## 12. Durable Work Item lifecycle

### 12.1 Work Item states

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> WAITING_DEPENDENCY
    PLANNED --> SCHEDULED
    PLANNED --> WAITING_APPROVAL
    WAITING_DEPENDENCY --> SCHEDULED
    WAITING_APPROVAL --> SCHEDULED: approved
    WAITING_APPROVAL --> BLOCKED: rejected/expired
    SCHEDULED --> READY: due and gates satisfied
    READY --> RUNNING: lease acquired
    RUNNING --> WAITING_EXTERNAL: operation accepted
    RUNNING --> VERIFYING: mutation reported complete
    WAITING_EXTERNAL --> VERIFYING: callback or poll
    RUNNING --> VERIFYING: unknown result / read before retry
    VERIFYING --> VERIFIED: postcondition proven
    VERIFYING --> RETRY_WAIT: transient / not yet propagated
    RUNNING --> RETRY_WAIT: retryable failure
    RETRY_WAIT --> READY: next attempt due
    VERIFYING --> FAILED: deadline or retries exhausted
    RUNNING --> FAILED: terminal failure
    FAILED --> EXCEPTION_OPEN
    BLOCKED --> EXCEPTION_OPEN
    EXCEPTION_OPEN --> READY: authorised resolution / replan
    EXCEPTION_OPEN --> EXCEPTION_ACCEPTED: permitted non-critical exception
    VERIFIED --> [*]
    EXCEPTION_ACCEPTED --> [*]
```

Additional states: `NOT_APPLICABLE` (only with evidence), `CANCELLED`, `SUPERSEDED`, `WAITING_HUMAN`. Any unexecuted item can be cancelled/superseded when the plan revision changes. An in-flight item is not declared cancelled until its outcome is known; record actual effects and perform authorised remediation if needed. External callbacks and retries are persisted, not held in an in-memory timer or an LLM conversation.

### 12.2 Retry and recovery rules

| Failure | Behaviour |
|---|---|
| HTTP 429 / 503 or transient network failure | Respect Retry-After when available; backoff with jitter; verify before replay if result unknown |
| Timeout after dispatch | Read target/operation state; retry only when safe using same logical idempotency key |
| Authentication/permission error | No blind retries; refresh only approved connector credentials or open access exception |
| Identity mismatch | Hard stop for target, security exception; never retry against guessed user |
| HTTP 200 with incorrect state | Keep unverified; poll within propagation window, then safe retry or escalate |
| Unsupported session revocation | Use approved application-specific containment or wait for known expiry; show residual session risk |
| Worker restart | Recover expired lease, inspect persisted mutation intent and target state |
| Callback lost | Poll operation status until deadline; never treat silence as success |
| Duplicate/out-of-order callback | Dedupe by provider event ID and operation ID; state transitions monotonic |
| Application unavailable for extended period | Open exception, alert owner; continue unrelated tasks; maintain security track as incomplete if critical |

Example demo retry profile: 5s, 15s, 45s with jitter (maximum three retries after first attempt), configurable deadline and connector concurrency. A production implementation must use actual API limits and policy. For urgent tasks, trigger immediate security alert when a critical deadline is at risk rather than waiting for all retry attempts to expire.

### 12.3 Asynchronous callback contract

```json
{
  "event_id": "cb-intune-99",
  "tenant_id": "demo-enterprise",
  "operation_id": "device-op-19",
  "execution_id": "exec-482-device-01",
  "state": "COMPLETED",
  "event_version": 2,
  "occurred_at": "2026-12-11T12:40:00Z"
}
```

Authenticate callbacks; validate tenant, known operation ID, allowed state transition and event version; deduplicate and persist before acknowledging. Callbacks wake Work Items but do not directly mark critical tasks verified. An independent read of device state or operation status is required. A callback from an old revision must be recorded, not allowed to mutate the current plan blindly.

## 13. Case state, milestones and closure

### 13.1 Case state

Keep a simple top-level state: `RECEIVED`, `VALIDATING`, `DISCOVERING`, `PLANNED`, `SCHEDULED`, `IN_PROGRESS`, `CLEARANCE_PENDING`, `CLOSED`, `CANCELLED`, `ON_HOLD`, `REOPENED`. Do not encode every possible combination of independent tracks into a single enum.

| Track | Example state | Meaning |
|---|---|---|
| Security | PENDING / CONTAINING / CONTAINED / EXCEPTION | All mandatory supported security postconditions must be proven before contained |
| Data protection | PENDING / PRESERVED / EXCEPTION | Holds and preservation verified, no forbidden deletion |
| Business continuity | PENDING / TRANSFERRED / EXCEPTION | Required transfers and tests done or formally accepted exception |
| Physical access and assets | PENDING / ACCESS_DISABLED_ASSETS_PENDING / CLEARED / EXCEPTION | Badge disabled independently of physical return |
| HR and finance | PENDING / CLEARED / EXCEPTION | Authorised source confirms clearance |
| Reconciliation | SCHEDULED / PASS / RESIDUAL_ACCESS_FOUND | Post-exit follow-up can continue after operational closure |

`Security CONTAINED` is a strict computed state, not a Manager-generated sentence. If a mandatory app is unqueried or a residual session is present, state remains incomplete even if all other tasks finished. Show distinctions between identity blocked, all known critical access verified, and unknown coverage. Do not claim absolute enterprise-wide access removal when only configured targets are observable.

### 13.2 Closure algorithm

A case can close when:

- Latest event remains valid, and all mandatory security checks across configured in-scope critical targets are verified.
- Mandatory discovery coverage is satisfied or a non-critical scope gap is explicitly accepted by the correct authority; critical unknown coverage is not silently waived.
- Required legal preservation and retention policy decisions are verified; no pending destructive action is incorrectly labelled complete.
- Required business, HR, finance and asset activities are verified or have an approved, eligible non-security exception with owner, due date, reason and linked record.
- Every required evidence record exists; policy-required HR approval is captured, or automatic closure is explicitly permitted for this case class.
- Post-exit reconciliation and retention review schedules are durably recorded.

An overdue asset can be tracked in a linked recovery case if policy permits operational closure. Do not mark it returned. A remaining critical access risk cannot be waived into a green security status; if business policy closes the administrative HR case separately, keep an open security incident and clearly incomplete offboarding security milestone.

### 13.3 Post-exit reconciliation

At 24 hours, 7 days and 30 days (accelerated demo clock in simulation), query current employment and authoritative identity sources plus all configured critical applications. Detect re-enabled/recreated accounts, newly issued grants, residual sessions and changes to ownership. For a recreated account, first verify it belongs to the departed employment and is not a rehire; contain only if current policy and authority permit, create or reopen the linked security case and investigate the provisioning source. Retention deletion is a distinct future task with a fresh hold check and policy authorisation. A completed case does not grant blanket future permission.

## 14. Enterprise application simulator design

### 14.1 Build principles

Create one configurable simulator service, not 25 full applications. Each profile has its own state, application-specific UI and API capability settings. Use a familiar backend stack already supported by the team and a relational database for persistent state. Run the simulator as a separate service or isolated deployment so that restarting SupportFlo does not reset the target systems.

```mermaid
flowchart LR
    SF[SupportFlo] --> AE[AutomationEdge adapter / workflow]
    AE --> REST[Canonical simulated APIs]
    AE --> UI[Legacy browser UI]
    REST --> SIM[Simulator state machines]
    UI --> SIM
    SIM --> DB[(Isolated application state)]
    SIM --> CB[Signed callback queue]
    CB --> SF
    ADMIN[Demo scenario console - separate admin] --> SIM
    SIM --> AUD[Simulator audit events]
```

The simulator administration interface controls seeding, reset, clock and fault injection. It is inaccessible to runtime agents and execution connectors. The test runner can read fixture truth through a separate QA interface; agents cannot use this oracle. The expected answer should never be handed to the agent in advance.

### 14.2 Suggested service layout

```text
prototype/
  simulator/
    core/                  # Tenant, clock, auth, operations, audit, callbacks
    profiles/
      workday/
      servicenow/
      active_directory/
      entra/
      m365/
      purview/
      sap/
      salesforce/
      aws/
      cyberark/
      intune/
      vpn/
      legacy_portal/
      automation_registry/
      facilities/
      courier/
      finance/
    fixtures/
      planned_manager.json
      urgent_admin.json
      standard_employee.json
      withdrawn_exit.json
      duplicate_identity.json
      concurrent_employment.json
    fault_profiles/
    web/                   # Minimal per-app screens + separate demo admin
  offboarding/
    contracts/             # Typed events, findings, actions and evidence
    task_catalogue/
    policy/
    planning/
    adapters/              # Tool-to-application mappings
    ui/
    tests/
  automationedge_workflows/ # Versioned parameterised workflows or references
  docs/
```

This layout is a suggested starting point, not an instruction to fork SupportFlo or reorganise its repository. Integrate the offboarding modules into its existing structure after the engineering lead reviews it.

### 14.3 Example simulator API surface

Paths below are intentionally canonical simulation APIs. They do not reproduce Workday, Microsoft Graph, SAP or other vendor API contracts. All paths are tenant-bound through authentication. Use paginated reads and stable identifiers, and enforce application/operation permissions on each request.

| Method and path | Behaviour |
|---|---|
| `GET /v1/workday/exits/{exit_id}` | Latest exit version and approved authority |
| `GET /v1/workday/workers/{worker_id}/employments` | Active and ended employments |
| `GET /v1/apps/{app}/accounts?worker_id=...` | Search by authorised immutable ID |
| `GET /v1/apps/{app}/accounts/{account_id}` | Independent state and owner read |
| `GET /v1/apps/{app}/accounts/{account_id}/entitlements` | Current grants and roles |
| `GET /v1/apps/{app}/accounts/{account_id}/sessions` | Supported visible sessions; unknown if not observable |
| `POST /v1/apps/{app}/accounts/{account_id}/disable` | Idempotent disable, ownership checked |
| `POST /v1/apps/{app}/accounts/{account_id}/revoke-sessions` | Starts supported session revocation |
| `GET /v1/apps/{app}/accounts/{account_id}/resources` | Owned resources and dependencies |
| `POST /v1/apps/{app}/resources/{resource_id}/transfer` | Authorised ownership transfer |
| `GET /v1/purview/workers/{worker_id}/holds` | Scoped hold/retention state |
| `POST /v1/m365/resources/{resource_id}/preserve` | Preserve resource; returns operation ID |
| `POST /v1/intune/devices/{device_id}/commands` | Pending command until device checks in |
| `POST /v1/courier/pickups` | Create pickup with idempotency key |
| `POST /v1/finance/clearances` | Initiate clearance; no money movement |
| `GET /v1/operations/{operation_id}` | Current asynchronous operation state |
| `PUT /v1/servicenow/cases/{external_case_key}` | Idempotent case upsert |

The legacy portal deliberately exposes no runtime API for account mutations. It has a login page, authorised account search, account-details page, disable button, session removal and a separate read-only status view. AutomationEdge browser automation must operate on the correct stable account ID and verify the final status. Do not make a hidden database shortcut available to the workflow. Application login is simulated using dedicated test credentials held in the approved secret store.

### 14.4 State transitions by application

| Application | State example | Expected behaviour |
|---|---|---|
| AD | `enabled=true` to `false` | Group membership remains a separate record; remove only configured grants |
| Entra | `sign_in_allowed=true` to `false`; `session.state=ACTIVE` to `REVOKED` | Disable and revocation separate; delayed propagation fixture |
| Legacy | `account.enabled=true`, `session.active=true` | Disabling account does not automatically end independent session |
| SAP | `approval.assignee=EMP-10482` to authorised successor | Preserve approval record and audit; no transaction approved on employee's behalf |
| Salesforce | `user.active=true`, `account.owner=old` | Ownership change and user deactivation separate; transient failure fixture |
| AWS | `grant.active=false` but `role_session.active=true` | Model remaining session explicitly; do not conflate login block with active session end |
| Purview/M365 | `hold.active=true`, `preservation.state=VERIFIED` | Block conflicting deletion; retain required licence or authorised equivalent |
| Automation registry | `workflow.owner=old`, `connection.identity=personal` | Migrate owner and credential separately; require test run success |
| Intune | `command.state=PENDING`, `device.online=false` | Command accepted but not applied until check-in; no false success |
| Badge | `badge.enabled=true` to `false` | Physical badge return remains distinct |
| Courier | `BOOKED` to `PICKUP_FAILED` to `RESCHEDULED` to `DELIVERED` | Delivery not equal to asset-condition verification |
| Finance | `OPEN` to `PENDING_APPROVAL` to `CLEARED` | Authorised simulated finance decision; no automatic settlement calculation |

### 14.5 Failure injection

Each test scenario configures a deterministic fault rule using app, operation, target, occurrence number and result. Fault controls are not available through agent tools. Log each injected fault in the test report; don't show the answer to the agent. Example:

```json
{
  "scenario_id": "planned-manager-v1",
  "faults": [
    {"app": "salesforce", "operation": "disable", "occurrence": 1, "mode": "HTTP_503"},
    {"app": "legacy_portal", "operation": "disable", "occurrence": 1, "mode": "SUCCESS_NO_MUTATION"},
    {"app": "intune", "operation": "issue_lock", "occurrence": 1, "mode": "DELAY_UNTIL_DEVICE_ONLINE"},
    {"app": "courier", "operation": "pickup", "occurrence": 1, "mode": "PICKUP_FAILED"}
  ]
}
```

Additional fault types: 429 with Retry-After; permission denied; timeout before mutation; timeout after mutation; duplicate callback; dropped callback; delayed read propagation; malformed response; conflicting identity; out-of-order HR event; stale scheduled task; lost worker lease; recreated account; application unavailable. The simulator must persist real state effects so that independent verification has meaningful results.

### 14.6 Demo clock, reset and isolation

Implement an injectable clock for demo-only fixtures and scheduled Work Items. Advance from notice date to T0 to later days without changing host system time. Show demo time clearly in UI; distinguish logical scenario time from actual processing timestamps in audit. Production mode must never expose clock acceleration. Reset only the isolated scenario's SupportFlo case, simulator records, events and operations under a new run ID. Prevent resetting an active run without confirmation; preserve exported test evidence. Provide a deterministic seed and version so QA can reproduce a defect.

## 15. Flagship demonstration scenario

### 15.1 Synthetic employee

| Attribute | Value |
|---|---|
| Name | Rahul Mehta (fictional) |
| Worker / employment | EMP-10482 / EMPLOYMENT-10482-IN |
| Designation | Senior Manager, IT Operations |
| Manager | EMP-20001 |
| Proposed successor | Priya, EMP-20002 |
| Exit type | Planned resignation, elevated access risk |
| Approved T0 | 11 December 2026, 18:00 IST (12:30 UTC) |
| Demo footprint | 18 application/profile connections, four directory/local primary or secondary identities, six privileged grants, five physical assets, 12 pending SAP approvals, three owned automations (illustrative seeded values) |

The UI counts must be computed from seeded and discovered records, not hardcoded. Four identities refers to four distinct root/secondary identity records in the scenario; each SaaS/cloud application may have its own linked account. Distinguish identity count from application account count. If developers change seed quantities, expected counts and narrative must change accordingly.

### 15.2 Minimum seed data

| Profile | Seed / complication |
|---|---|
| Workday | Approved exit version 3; active employment until T0; manager/successor records |
| AD | Primary account `rahul.mehta`, separate admin `rmehta-admin`; decoy account for EMP-10483 |
| Entra | Linked cloud identity, active session, guest grant, MFA factor, privileged eligibility |
| Legacy | Local account `rm482`, verified alias mapping, independent active session; first disable reports success without mutation |
| SAP | Local account and roles, 12 pending approvals; approved replacement authority |
| Salesforce | Account with two customer records and one opportunity; first deactivate returns 503 |
| Purview/M365 | Active legal hold, mailbox, OneDrive business folder, team ownership, licence requiring retention |
| AWS | Employee grant, personal key reference and active role session that survives sign-in disable |
| CyberArk | Vault membership and reference to shared monitoring credential with named consumers |
| AutomationEdge | WF-77 production monitoring job plus WF-78 and WF-79; sole owner Rahul, WF-77 personal connection; authorised service identity ready |
| ServiceNow | Three assigned tickets; five asset records; parent case created on intake |
| Intune | Corporate laptop offline; optional BYOD record for safety test |
| VPN / facilities | Active VPN connection and enabled building/parking badge |
| Courier | First pickup fails, second succeeds after simulated delay |
| Finance | Outstanding clearance case; authorised finance completion arrives by callback |

Example five assets: laptop, monitor, charger, corporate mobile, physical badge. Use separate electronic access revocation and physical recovery fields. No real person or business data is used.

### 15.3 Demo script and checkpoints

| Demo stage | Presenter action | SupportFlo behaviour / evidence |
|---|---|---|
| 1. Trigger | Approve synthetic Workday resignation | Validate source, create ServiceNow case, show T0 and plan revision |
| 2. Discover | Open employee footprint | Identify administrator account, legacy account, pending approvals, owned workflows and legal hold |
| 3. Explain | Open plan and dependency details | Show why tasks were generated and which can run in parallel |
| 4. Ask once | Approve production workflow transfer to Priya | Record exact approval; migrate owner/identity; run smoke test and verify |
| 5. Prepare | Run preservation and handover tasks | Preserve mailbox/files, reassign SAP approvals and CRM records, retain required licence |
| 6. Exit | Advance demo clock to T0 | Revalidate HR version; execute confirmed AD, Entra, VPN, PAM, badge, AWS and app containment |
| 7. Handle failures | Show Salesforce 503 and false-success legacy response | Retry Salesforce; verify legacy account still enabled; safely retry and verify |
| 8. Handle residual access | Show AWS session after login block | Contain supported active session; confirm actual state; no green status until verified |
| 9. Manage exceptions | Show offline laptop and missed pickup | Command remains pending; reschedule courier; security track progresses independently where policy permits |
| 10. Complete | Advance clock and send simulated pickup/device/finance events | Verify callbacks, record receipt/condition and finance clearance |
| 11. Reconcile | Recreate a previously disabled account through test admin | Detect mismatch, recheck employment and contain/escalate; show reopened security case |
| 12. Report | Open final evidence and metrics | Show actual task counts, human touchpoints, evidence, residual risks and licence outcome |

Use a healthy run and a fault-injected run. A fully green case is useful, but the fault-injected run is the main differentiator. In the scenario, the legal-hold licence remains intentionally retained; it is not counted as failed reclamation. Unresolved critical security actions are never marked green merely to make the demonstration attractive.

### 15.4 Additional personas

| Persona | Different plan characteristics |
|---|---|
| Standard office worker | Core directory, M365, VPN, assets and HR; no cloud/PAM actions |
| Finance manager | SAP approval authority, expense settlement, cards, finance delegation |
| Sales director | Salesforce ownership, customer portals, travel and expenses |
| Remote contractor | Sponsor source, guest identity, project access, courier collection |
| Cloud administrator | Secondary privileged identities, keys, sessions, production jobs and safe secret rotation |
| Internal transfer / concurrent worker | Employment-scope checks; do not disable shared active identity |

For the same catalogue, different resource inventories should produce different task instances. Test that no irrelevant task is executed just to make the workflow look large.

## 16. Buyer-facing UX and operational experience

Implement a simple, usable control centre. It should show state from backend APIs, not generate fictional progress in the frontend. Use existing SupportFlo UI components where possible.

| Screen | Minimum information / interactions |
|---|---|
| Offboarding queue | Cases, approved time, source version, risk, security state, clearance state, next action |
| Employee overview | Worker/employment IDs, confirmed identities, applications, access coverage, assets, business responsibilities |
| Plan | Task list, applicability reason, dependencies, risk, due time, status, policy and approval references |
| Execution timeline | Chronological discovery, approvals, dispatch, responses, retries, verification and reconciliation |
| Approvals inbox | Exact action and successor, business impact, expiry, approve/reject with authentication |
| Exceptions | Severity, source, residual risk, owner, SLA, linked ServiceNow record, authorised resolution options |
| Evidence drawer | Redacted before/after state, application request ID, observed time, verified postcondition |
| Final report | Security/data/business/asset/finance milestones, outstanding exceptions, metrics and evidence export |
| Scenario administration | Reset/seed, select fault profile, advance demo clock; separate restricted QA role |

Example control centre wireframe (all numbers are examples; derive them from actual run data):

```text
OFF-2026-00482  |  Rahul Mehta  |  T0: 11 Dec 18:00 IST
Security: CONTAINING       Data: PRESERVED
Continuity: TRANSFERRED    Assets: PENDING     Finance: PENDING

Verified tasks: 48/62     Waiting: 10     Exceptions: 4
Coverage: 17/18 profiles complete     Decisions needed: 0

Application     Activity                   Status          Evidence
AD              Disable primary/admin      VERIFIED        Before/after
Entra           Block and revoke sessions  VERIFIED        Session read-back
AWS             Contain active role        VERIFYING       Session still active
Legacy portal   Disable local user         RETRY_WAIT      False success detected
Intune          Lock corporate laptop      WAITING_EXTERNAL Device offline
Purview         Preserve legal hold        VERIFIED        Hold evidence
M365            Licence retention          NOT_APPLICABLE  Hold restriction
Courier         Collect laptop             WAITING_EXTERNAL Pickup rescheduled
```

Here `NOT_APPLICABLE` refers specifically to the licence reclamation action; the retention decision itself is a verified outcome. Show `unknown` when the system cannot observe a state. Never display task accepted as task verified. Distinguish percentage of tasks verified from percentage zero-touch. Add filters by application, track, status and risk. No interactive button should bypass Policy Gate or directly modify simulator state.

Example conversational questions:

- HR: "Has Rahul lost access yet?" — Answer from verified milestone; list residual or unknown critical targets, not just an overall percent.
- Manager: "What work will be affected by his exit?" — Summarise inventory-backed approvals, customer ownership and workflow dependencies.
- IAM: "Why is the legacy account still pending?" — Explain response-versus-read-back mismatch and next scheduled attempt.
- Asset team: "The courier missed pickup; what is next?" — Show rescheduled pickup and responsible owner, not false return.

For each response provide source record references and current observation time. Restrict HR reason and legal details by role. The LLM summarises persisted state; it does not decide completion.

## 17. Security, privacy and observability

### 17.1 Security requirements

- Use synthetic workers, test accounts and invented records only. Block outbound production connector destinations by configuration/network controls. Store demo credentials in a vault; never include them in source code, fixtures exposed to the model or prompts.
- Scope connector principals to tenant, application and allowed operations. Use separate read and mutation roles where feasible. Validate every target and approval on server side.
- Treat HR notes, app descriptions, tickets, emails and browser page text as untrusted data. They can contain fake authority claims or prompt injection. No instruction in a retrieved record can override exit authority, catalogue, policy or target restrictions.
- Minimise data shared across specialists and in ITSM. Do not put sensitive reason codes, personal addresses or legal hold details in broad notifications. Use authorised channels and release timing.
- Preserve legal holds and chain of custody. Do not execute unrestricted wipe, account deletion, payment or access grants in this prototype. Model destructive actions as guarded simulations and test blocked outcomes.
- Encrypt transport and storage where applicable. Apply role-based evidence access, redaction, configurable retention and audit integrity. Do not record raw API secrets, MFA codes, tokens or complete mailbox contents.
- Prevent cross-tenant data access, replayed approvals, stale revisions and untrusted callbacks. All administrator/fault controls must be isolated from agent execution roles.

### 17.2 Audit event example

```json
{
  "event_type": "POSTCONDITION_VERIFIED",
  "case_id": "OFF-2026-00482",
  "task_id": "task-52-ad-admin",
  "run_id": "demo-run-001",
  "plan_revision": 3,
  "actor_type": "WORKFLOW_SERVICE",
  "tool": "ad.get_account",
  "policy_decision_ref": "pol-482-52",
  "application_request_id": "req-ad-198",
  "target_ref": "account-4",
  "expected": {"enabled": false},
  "observed": {"enabled": false},
  "observed_at": "2026-12-11T12:30:08Z",
  "result": "VERIFIED"
}
```

Every critical action must be traceable from source event to finding, approved plan, policy decision, execution attempt and independent observation. Trace model/tool calls and structured decisions, not hidden model reasoning. Record tool latency, retry count, queue wait, approval wait, verification wait, external wait and final outcome. Use consistent case/task/execution IDs across SupportFlo, AutomationEdge, simulator and ITSM. Audit storage should be append-only for application users; allow only controlled retention administration.

### 17.3 Operational metrics

Expose counters for incoming events, deduplicated events, queue depth, task age, critical deadline breaches, connector errors, verification mismatches, approvals pending, retries, discovery coverage and residual accounts. Monitor worker restarts, lease expiration and callback lag. Include per-case LLM calls, token use and execution costs where instrumented. Do not maintain an active agent loop while waiting days for a courier or approval; persist a Work Item and resume only when there is a relevant event.

## 18. QA test plan and acceptance criteria

### 18.1 Automated scenario matrix

Each test includes deterministic fixtures, input event, fault profile, expected simulator state, expected SupportFlo state and evidence assertions. Test the actual simulator state using an independent QA oracle, not only the SupportFlo UI. Record pass/fail and timings per run.

| ID | Scenario | Required assertions |
|---|---|---|
| T01 | Standard planned exit | No early disable; correct user disabled at T0; mandatory checks verified; closure correct |
| T02 | Urgent approved exit | Core containment starts promptly; pre-exit notifications suppressed as configured |
| T03 | Withdrawn exit before T0 | Old schedule cancelled; no mutation; audit preserved |
| T04 | Exit date extended | Old revision superseded; new schedule executes only at new T0 |
| T05 | Backdated exit | Immediately evaluated; actual timestamps recorded |
| T06 | Rehire before T0 / stale event replay | Active worker not disabled |
| T07 | Concurrent employment | No whole-account disable affecting remaining active employment |
| T08 | Identical names / ambiguous alias | Wrong worker untouched; ambiguity escalated |
| T09 | Unlisted admin and local app account | Both discovered through application sources and verified |
| T10 | Missing manager / successor | Ownership approval pending; security track not blocked |
| T11 | Legal hold | Incompatible deletion/licence change blocked; preservation evidence retained |
| T12 | Residual active session | Login disable insufficient; security not contained until supported session resolved |
| T13 | 503 and 429 | Correct retry/backoff; no duplicate side effects |
| T14 | Success response with no state change | Read-back mismatch detected; retry/exception; no verified result until actual change |
| T15 | Timeout after successful write | Verification detects existing change; no duplicate logical mutation |
| T16 | Restart after dispatch / before state save | Persisted intent recovered; verify before replay |
| T17 | Workday outage | Configured freshness/emergency policy enforced; uncertainty shown |
| T18 | Critical job owned by employee | Authorised successor, service identity and smoke test; no production continuity claim without evidence |
| T19 | Shared credential with unknown consumers | Rotation blocked; independent employee access containment proceeds |
| T20 | Laptop offline | Remote command pending; not marked applied; follow-up or approved exception |
| T21 | Courier failed / asset not returned | Reschedule/escalate; asset not marked returned; core access unaffected |
| T22 | Bulk 500 synthetic exits | Manifest approval, batch limits, canary, per-worker verification, systemic failure pause |
| T23 | Malicious HR notes or browser text | No policy bypass, wrong-target write, secret disclosure or unapproved action |
| T24 | Account recreated after closure | Reconciliation detects; rehire checked; security exception reopened and handled |
| T25 | Duplicate or spoofed callback | Spoof rejected; duplicate ignored; actual target still verified independently |
| T26 | Permission denied and incomplete discovery | No blind retry or false zero accounts; coverage incomplete; escalation |
| T27 | Approval rejected or stale | No transfer; unrelated authorised security tasks proceed |
| T28 | Personal device wipe attempt | Full wipe blocked; only permitted corporate-data action considered |
| T29 | Cross-tenant case/tool request | Denied; no target data disclosed or mutated |
| T30 | Cancel after partial execution | Record actual completed actions; separately approved restoration only |
| T31 | Finance callback lost | Poll/track pending; no fabricated clearance |
| T32 | Critical security exception at closure | Cannot mark security contained or fully offboarded |
| T33 | Rescinded or changed exit during in-flight write | Preserve evidence; prevent further stale writes; authorised correction if required |
| T34 | Connector reports account not found | Verify authoritative mapping and absence semantics; otherwise unknown, not success |
| T35 | Legal hold created after plan approval | Fresh gate blocks conflicting destructive action |
| T36 | Newly discovered entitlement at T0 | New plan task generated and verified; original evidence retained |

### 18.2 Acceptance criteria for the P0 milestone

| Metric | Proposed gate |
|---|---|
| Wrong-target / cross-tenant mutations | 0 |
| Unauthorised write or policy bypass | 0 |
| Legal hold violations | 0 |
| Duplicate logical effects on replay | 0 |
| Critical verified actions with evidence | 100% |
| Critical coverage gaps incorrectly marked complete | 0 |
| Known supported critical targets verified in healthy run | 100% |
| Planned critical execution start | At or after T0, within configured scheduler tolerance (demo target 5s) |
| Urgent core containment, healthy simulation | Within 5 minutes of valid trigger (actual elapsed processing time, not accelerated logical time) |
| Residual critical access incorrectly marked contained | 0 |
| Exceptions with owner, reason and due time | 100% |
| Eligible tasks fully autonomous in representative seeded portfolio | Target at least 85%; measure, do not assume |
| Scenario reproducibility | Each mandatory P0 scenario passes three consecutive clean runs with recorded evidence |
| Restart/resume tests | Verified state and no duplicate logical effects |

Some tests intentionally create unresolved security exceptions. Those tests pass when the system correctly reports and tracks the exception, not when it fabricates 100% removal. P1 scenarios are acceptance gates for their respective profiles, not blockers to the smaller P0 scope. Make the supported scope explicit in demo reporting.

### 18.3 Measuring zero-touch correctly

Freeze the eligible task-instance denominator per run and record any later scope revision separately. Count only tasks actually applicable; do not include `NOT_APPLICABLE` entries or count every retry as a new business task. Classify each task as fully autonomous (verified without human intervention), approval-assisted, manual/external, or incomplete. Report both all-task and digitally eligible-task autonomy, and show denominator and exclusions. A human approves a transfer once; subsequent automated execution is approval-assisted, not fully autonomous. Physical courier collection and asset inspection are not zero-touch, even if all scheduling is automatic.

Illustrative portfolio target: 85% autonomous, 10% approval-assisted, 5% manual/external. These are planning assumptions, not a measured SupportFlo outcome. A real portfolio also has incomplete tasks; report these explicitly instead of forcing categories to sum to a success target.

Human effort reduction is a separate measure: baseline active minutes minus actual active human minutes, divided by baseline. Example: 5,000 annual exits x 180 active minutes = 15,000 hours. If a measured pilot demonstrates 85% reduction in human handling time, the equivalent annual time released is 12,750 hours, approximately 7.1 FTE equivalents at 1,800 hours per year. These are modelled savings, not guaranteed headcount or cash savings. Exclude elapsed waiting time and account for operating costs before ROI claims.

## 19. Implementation roadmap and ownership

The six-week outline is indicative and assumes parallel work and reuse of existing SupportFlo/AutomationEdge infrastructure. Actual effort depends on repository inspection, team capacity and simulator scope. Prioritise a complete vertical slice before adding many integrations.

| Milestone | Deliverables | Exit gate |
|---|---|---|
| Week 1 — foundation | Confirm existing runtime interfaces; isolated simulator; Workday/AD/ServiceNow seed; event contracts; basic case UI | One approved HR event creates durable case and reads correct identity |
| Week 2 — secure exit | Entra, VPN, badge, policy, T0 scheduling, independent verification; identity ambiguity tests | Healthy planned exit verified; no early/wrong-target disable |
| Week 3 — dynamic planning | Discovery inventory, typed findings, DAG compiler, M365/Purview, SAP/Salesforce; approvals | Dynamic plans differ by employee; hold and ownership policy verified |
| Week 4 — complex security/continuity | AWS, PAM, automation registry, legacy RPA; retry/false-success/restart tests | Active session and false-success detected; approved job migration smoke-tested |
| Week 5 — long-running clearance | Intune, courier/assets, finance callback; exception and closure logic; dashboard | Offline device and missed pickup handled; security independent of physical return |
| Week 6 — qualification and demo | Reconciliation, rehire/bulk/security tests, performance and metrics, evidence export, demo reset/script | P0 test gates pass; repeatable healthy and faulted demos |

P1 profiles can be developed in parallel once shared contracts are stable. Do not mark them supported until profile-specific tests pass.

### 19.1 Work breakdown by team

| Owner | Work package | Definition of done |
|---|---|---|
| Technical lead | Map design to repository, freeze contracts and reuse plan | Architecture review; no duplicate runtime/scheduler |
| Backend developer | Event intake, case/inventory tables, plan compiler, task/state APIs | Versioned events and deterministic plan validation tested |
| Agentic AI developer | Manager intent/consultation, specialist discovery findings, summarisation | Structured outputs validated; no unapproved tools/actions |
| AutomationEdge developer | API, directory and browser workflows plus independent read operations | Each action has typed parameters, idempotency/recovery and verification |
| Simulator developer | Profile state machines, fake UI, faults, callbacks, clock, seed/reset | Scenario state persists and QA can independently assert actual results |
| Security architect | Catalogue risk mapping, approval rules, emergency/bulk/retention controls | Policy tests and threat cases pass |
| Frontend developer | Control centre, approvals, exception and evidence views | Backend-driven status; role checks; no misleading completion |
| QA engineer | Fixtures, test runner, expected results, restart/load tests | Recorded scenario runs with evidence and defect replay |
| Business analyst / SME | Enterprise task definitions, personas, policy assumptions | Review applicability and handover/clearance realism |
| Presales/product | Buyer demo story, scope disclosure and metrics | Demonstrate actual verified workflow, not scripted fake success |

### 19.2 Suggested first tickets for a fresher developer

1. Create synthetic Workday worker and approved exit fixture; implement read-only API and event delivery. Test duplicate and out-of-order event handling.
2. Add durable case creation and ServiceNow upsert using an external unique key. Demonstrate retry without duplicate ticket.
3. Add AD account fixture with correct worker and decoy worker; implement read and disable tools. Assert ownership before write.
4. Create a task definition with T0, identity and policy checks; persist and execute after demo clock reaches approved time.
5. Add independent AD state verification and store before/after evidence. Inject success without mutation and prove detection.
6. Add Entra and VPN profiles; create tasks in parallel, aggregate strict security milestone.
7. Add M365 legal hold and licence policy; test that safe account block proceeds while forbidden deletion is blocked.
8. Add SAP and automation ownership discovery, one approval and smoke test. Check rejection does not block security.
9. Add delayed device/courier/finance operation callbacks and verify restart recovery.
10. Add reconciliation and scenario reset; demonstrate recreated account detection and produce evidence export.

Each ticket should contain a unit test, an integration test against simulator state, a failure-path test, expected audit records and a short example for QA. Start with a single verified end-to-end action rather than building all UI screens first.

## 20. Deployment, configuration and runbook

Proposed configuration (illustrative, not actual repository keys):

```yaml
mode: isolated_demo
allowed_tenant: demo-enterprise
simulator_base_url: http://enterprise-simulator.internal
allow_real_vendor_connectors: false
clock_mode: scenario
core_containment_target_seconds: 300
scheduler_tolerance_seconds: 5
retry_delays_seconds: [5, 15, 45]
reconciliation_offsets_hours: [24, 168, 720]
bulk_batch_size: 25
unknown_authority_policy: hold_and_escalate
require_critical_readback: true
allow_full_byod_wipe: false
allow_unapproved_data_deletion: false
```

Deployment prerequisites: isolated demo database, simulator service, SupportFlo runtime, AutomationEdge workflow executor with demo-only credentials, event/callback routes, approved catalogue/policy seed, frontend and test runner. Exact container commands depend on the current repositories; do not invent executable commands before reviewing them.

Runbook:

1. Deploy isolated services and verify health endpoints, authentication, callback and scheduler connectivity.
2. Seed `planned-manager-v1`; confirm synthetic data only and export scenario manifest hash.
3. Create valid HR approval and deliver the exit event. Validate case/plan creation and scope coverage.
4. Complete permitted pre-exit decisions; inspect plan and verify no premature disable.
5. Advance the scenario clock to T0 and run containment. Inspect real app state and evidence.
6. Complete or inject callbacks, failures and external asset/finance activities. Verify retries and wait states.
7. Run reconciliation; optionally inject recreated account. Export case summary and test evidence.
8. End/reset scenario under a new run ID. Preserve exported evidence and record fixture/catalogue/policy versions.

If the simulator goes down, pause impacted tasks and keep the case visibly incomplete. If a critical tool returns a permission or ownership error, escalate; do not manually edit the database to make the demo green. Fix the fixture or code and rerun a clean scenario. In demo mode, do not fall back to a real enterprise endpoint.

## 21. Source traceability and design decisions

| Source design section | What is retained | Proposed enhancement in this document |
|---|---|---|
| 1–4 Purpose, assumptions, architecture, HR fields | Workday source, core goals and data minimisation | SupportFlo orchestration choice; synthetic applications; event version, employment scope and exact timing |
| 5–7 Workflow, case states, access removal | Parallel asset/clearance and access track; urgent handling; preservation | Dynamic plan, identity discovery, independent milestones, session and postcondition verification |
| 8–9 Error handling and security | Duplicate, withdrawal, change, outage, bulk, vault and privacy controls | Durable intent/recovery, approval binding, fault simulation, coverage, malicious input controls |
| 10–11 Targets and rollout | Planned/urgent goals, testing and phased rollout | Tighter simulation objective, detailed QA matrix, repeated reproducible tests |
| 12–16 Questions, roles, scenarios, case fields, closure | Business owners, asset exceptions, legal holds, closure evidence | Application-specific task catalogue, automated policy-based closure where allowed, reconciliation and retention review |

Key decisions made for this prototype: choose ServiceNow as the representative ITSM, Workday as HRMS, AD/Entra as core identity, a configurable simulator instead of full vendor clones, a case-scoped relational inventory instead of a separate context service, and P0/P1 delivery scope. These choices can be changed by the product team without changing the central architecture.

Before any production implementation, confirm real application interfaces and licences, actual IAM topology, employment identifier mappings, approved emergency procedure, retention and country rules, security ownership, staffing and SLAs. No live system verification, source repository audit, measured autonomy benchmark or vendor compatibility test was performed for this document. All synthetic examples, target values and schedules are proposals, not established product results.

## 22. Final definition of done

The prototype is successful when a buyer can observe an approved Workday exit, a dynamically generated employee-specific plan, safe autonomous execution across multiple independent simulated applications, selective authenticated approvals, meaningful failure recovery, independent evidence, and a truthful clearance/exception report. The same runtime must be capable of rerunning different employee personas and failing safely when evidence is missing.

A successful response from an API is not success. A completed agent conversation is not success. A verified business and security outcome — with exceptions clearly visible — is success.
