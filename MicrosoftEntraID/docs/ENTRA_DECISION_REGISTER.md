# Microsoft Entra ID Simulator — Central Decision Register (`DEC-01` – `DEC-06`)

> **Baseline Authority**: [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) (Sections `11.1`, `14.3`, `14.4`, `14.5`, `15`, and Entra P0 Profile `L103`).  
> **Governance Principle**: Each record below separates the **direction selected by the project lead**, **formal approvals still required**, **unresolved technical details**, **accepted implementation limitations**, and **evidence required for final closure**. Selecting a high-level direction does **not** automatically close or approve unresolved Phase 5 sub-decisions.

---

## Summary Status Overview

| Decision ID | Topic | Lead Selected Direction | Overall Governance Status | Open Sub-Decisions / Closure Blocker |
| :--- | :--- | :--- | :--- | :--- |
| **`DEC-01`** | Canonical APIs & Isolated Auth | Canonical `/v1/apps/entra/...` primary (`entra` slug per §14.2); isolated OAuth `client_credentials` (`simtok_` opaque hashed tokens recommended); Graph = behavior ref only | `PHASE 5 DESIGN PROPOSED — STAKEHOLDER RATIFICATION REQUIRED` | Approve recommended `/v1/oauth/token` opaque Bearer design, `{app}=entra` slug, and `x-provisional` canonical OpenAPI schemas |
| **`DEC-02`** | MFA Deletion Failure Handling | Refused default MFA phone logs explicit `exception_records` (`409 POLICY_BLOCKED DEFAULT_MFA_PHONE_PROTECTED` proposed); safe tasks continue | `PHASE 5 CONTRACT PROPOSED — POLICY SIGN-OFF REQUIRED` | Formal sign-off on proposed canonical `409 POLICY_BLOCKED` refusal envelope & ServiceNow exception severity/SLA |
| **`DEC-03`** | Limited P0 PIM Scope & Licensing | Directory-role PIM only (no full P2/PIM for Groups); `tenant_capability_profiles` flags recommended (`pim_directory_roles`, `sign_in_telemetry`, `audit_read`, `deleted_account_read`) | `PHASE 5 MODEL PROPOSED — STAKEHOLDER APPROVAL REQUIRED` | Ratify configurable capability flags + default-on & disabled-capability negative test fixtures |
| **`DEC-04`** | Separate Resource Ownership | Entra owns Entra identity/sessions/directory-roles/MFA only; zero sibling state duplicated in SQLite (or Postgres fallback); `ACT-19`–`22` excluded from P0 schema | `DIRECTION SELECTED — CANDIDATE OWNERSHIP RATIFICATION PENDING` | Written confirmation keeping Group (`ACT-19/20`) & AppRole (`ACT-21/22`) outside P0 initial delivery |
| **`DEC-05`** | Deferred AutomationEdge Live Testing | Live `Integration A/B` deferred to integration stage; release acceptance gate established (`Before Final Simulator Release Acceptance` milestone proposed) | `MILESTONE GATE PROPOSED — DEADLINE DATE APPROVAL PENDING` | Stakeholder sign-off on milestone deadline + post-build live `ARC 6.5-R4.7` execution logs (plus vendor specs for `Integration B`) |
| **`DEC-06`** | Documented Behavior, Safe Outcomes & `beta` Exclusion | Documented behaviors only; explicit `unknown`/`unsupported`/`partial`/`exception`; `beta` (`ACT-23`) excluded; **`ACT-10` canonical request cleanly specified (`PARTIALLY VERIFIED` preserved on Graph wire ref)** | `PHASE 5 DESIGN PROPOSED — ACT-10 DISTINCTION SIGN-OFF PENDING` | Confirm Phase 5 clean `POST .../entitlements/{eid}/remove` canonical contract for `ACT-10` without importing unverified Graph `scheduleInfo` |

- **Phase 5 Technical Recommendations Added (`Pending Approval`)**:
  - **Recommended Auth (`DEC-01`)**: `POST /v1/oauth/token` isolated Client Credentials issuing cryptographically random opaque `simtok_` Bearer tokens (`SHA-256` hashed in SQLite `oauth_access_tokens`, `ENTRA_AUTHENTICATION_SECURITY_DESIGN.md`).
  - **Recommended `{app}` Slug (`DEC-01`)**: `entra` (per SupportFlo §14.2 `profiles/entra/`) and shared operation poll at `GET /v1/operations/{operation_id}` (§14.3 `L866`).
  - **Recommended Capability Model (`DEC-03`)**: `tenant_capability_profiles` flags (`pim_directory_roles`, `sign_in_telemetry`, `audit_read`, `deleted_account_read`) with default synthetic enabled + disabled-capability `403` test fixture.
  - **Recommended `ACT-10` Distinction (`DEC-06`)**: Clean `PROJECT-CANONICAL` active-PIM removal contract (`POST /v1/apps/entra/accounts/{account_id}/entitlements/{entitlement_id}/remove` with `expected_assignment_kind="active_pim_directory_role"`), excluding undocumented Graph `scheduleInfo` from the canonical payload while preserving `PARTIALLY VERIFIED` on the Graph wire reference.
  - **Recommended `DEC-05` Milestone Gate**: Integration A (`ARC 6.5-R4.7` live canonical calls) enforced **before final simulator release acceptance** (`Integration B` contingent on vendor `/aeengine/rest/*` OpenAPI & sandbox access).

---

## Detailed Decision Records (`DEC-01` – `DEC-06`)

### `DEC-01` — Canonical Simulator APIs and Isolated Authentication
- **Selected direction (Project Lead)**:
  - **SupportFlo canonical simulator APIs** (`/v1/apps/{app}/...`, SupportFlo §14.3) are the **primary external interface** of the Entra ID simulator.
  - **Simulator authentication is isolated** from real Microsoft production authentication (`login.microsoftonline.com`).
  - Exact simulator OAuth / authentication request-response mechanism remains an explicit technical decision for **Phase 5** (do not invent mock OAuth payloads).
  - Microsoft Graph remains the **original-platform behavior reference** only; Graph-compatible endpoints are **not** exposed as the primary simulator interface, and a Graph compatibility adapter is **out of initial scope** unless separately approved.
- **Business rationale**: SupportFlo (§14.1, §14.3 `L847`) standardizes multi-application offboarding around canonical tool/simulator APIs (`iam.discover_accounts`, `iam.disable_account`, `iam.revoke_sessions`, `app.list_entitlements`, `verify.get_state`) and prohibits reproducing full vendor API clones in prototype scope (`L96`, `L847`).
- **Technical implications**:
  - Canonical endpoints from SupportFlo §14.3 (`accounts`, `entitlements`, `sessions`, `disable`, `revoke-sessions`, `resources`, `transfer`, `/operations/{operation_id}`) are primary.
  - Dedicated canonical extensions are required for PIM directory-role removals and method-specific MFA operations (marked `PROVISIONAL` until schemas are approved in Phase 5).
  - Canonical `GET /v1/apps/{app}/accounts/{account_id}/sessions` must return `unknown` for unobservable individual Entra sessions (`L856`); no Graph `/sessions` endpoint exists or may be invented.
- **Formal approvals still required**: Security & engineering lead sign-off on Phase 5 isolated authentication design; formal confirmation of `{app}` identifier convention (`entra` vs `entra_id`) and provisional PIM/MFA/audit canonical route schemas; explicit change-control approval if any future Graph wire adapter is ever requested.
- **Technical details still unresolved / Remaining questions**:
  1. Exact isolated simulator authentication protocol and token/session format (deferred to Phase 5).
  2. Exact request/response schemas for missing canonical operations (PIM active/eligible removal, method-specific MFA discovery/delete, deleted-user reconciliation query, audit/sign-in log read).
  3. Whether `{app}` path parameter uses `entra` (matching §14.2 directory `profiles/entra/`) or `entra_id` cleanly.
- **Accepted implementation limitation**: Simulator APIs are intentionally **not wire-compatible** with `graph.microsoft.com/v1.0`; equivalence is at the selected Entra business behavior and state-transition level.
- **Affected documents**: `ENTRA_INTERFACE_BOUNDARY_DECISION.md`, `ENTRA_API_CONTRACT.md`, `ENTRA_COMPATIBILITY_MATRIX.md`, `ENTRA_ACCEPTANCE_TEST_PLAN.md`, `ENTRA_ACTION_INVENTORY.md`, `README.md`.
- **Implementation restrictions**: Do not expose `graph.microsoft.com` routes automatically; do not invent unverified mock OAuth schemas; do not build a Graph adapter without separate written scope approval.
- **Evidence required for final closure**: Approved Phase 5 Architecture Auth Specification + approved OpenAPI/contract spec covering the provisional canonical PIM/MFA/audit routes.

---

### `DEC-02` — MFA Deletion Failure Handling (Default Azure MFA Phone Restriction)
- **Selected direction (Project Lead)**:
  - A refused default Azure MFA phone deletion (`phoneauthenticationmethod-delete`) creates a **documented exception** (`Activity 83` / `L1132`).
  - Other independently approved safe containment tasks (`disable`, `revoke-sessions`, direct/PIM role removal, non-default MFA factors) continue without blocking.
  - Never bypass Microsoft's documented restriction, never suppress/mask the refusal, and never falsely mark complete MFA cleanup as successful. Preserve explicit partial completion and exception state.
- **Business rationale**: SupportFlo (`L504–514`, `L966`, `L1132`) mandates that unresolved security restrictions are surfaced honestly with exception tracking rather than showing false green status, and Microsoft Learn explicitly forbids deleting a phone factor set as the user's default Azure MFA method (`GAP-06`).
- **Technical implications**: Canonical MFA delete (`ACT-14`) must accept factor types cleanly, model internal `alternateMobile`/`mobile` dependency rules (`PATCH mobile -> DELETE alternateMobile` or `DELETE alternateMobile -> DELETE mobile`), and return an explicit refusal/exception outcome when the targeted phone factor is internally flagged as default Azure MFA (while `v1.0` MFA listing cannot disclose the default flag in advance). Verification (`ACT-15`) reports `PARTIAL` with blocked factor metadata.
- **Formal approvals still required**: Product & InfoSec sign-off on exception classification wording, severity, and compensating-control criteria (`disable` + `revoke-sessions` active when default phone remains).
- **Technical details still unresolved / Remaining questions**: Exact canonical HTTP status/error code emitted on refused default-phone delete (`POLICY_BLOCKED` / `CONFLICT` / `4xx`) and exact ServiceNow exception payload mapping (`L1132`).
- **Accepted implementation limitation**: Because Microsoft Graph `v1.0` does not expose which method is the default Azure MFA factor (`GAP-06`), automated cleanup discovers the restriction upon delete refusal unless beta/portal visibility is later scoped.
- **Affected documents**: `ENTRA_API_CONTRACT.md` (`ACT-13`, `14`, `15`), `ENTRA_COMPATIBILITY_MATRIX.md`, `ENTRA_ACCEPTANCE_TEST_PLAN.md` (`ENTRA-TST-11`, `12`, `13`), `ENTRA_ACTION_INVENTORY.md`.
- **Implementation restrictions**: Strictly forbidden to return `200`/`204`/`COMPLETED` when deleting a seeded default Azure MFA phone method.
- **Evidence required for final closure**: Approved Policy Gate exception rule + automated test (`ENTRA-TST-12`) proving honest refusal and `PARTIAL` verification state.

---

### `DEC-03` — Limited P0 PIM Scope and Licensing Representation
- **Selected direction (Project Lead)**:
  - Implement **only the PIM directory-role behaviors required by the SupportFlo P0 workflow** (discovering active/activated & eligible directory role schedules, removing active/eligible directory role grants, verifying empty state).
  - Do **not** build a complete Microsoft Entra ID P2 emulator, PIM for Groups (`GAP-14`), Access Reviews, Lifecycle Workflows, or Entitlement Management (`GAP-11`).
  - Keep **tenant licensing representation** (e.g., Entra ID P1/P2 gate on `signIns` and PIM eligibility) as an **explicit open decision**.
- **Business rationale**: SupportFlo `L96` (*"Do not build complete replicas of these products. Implement only the state and operations needed for offboarding"*) and Flagship Scenario `L933` (Rahul Mehta *privileged eligibility*).
- **Technical implications**: Canonical entitlement APIs differentiate standing directory roles (`ACT-07`/`09`), active/JIT-activated PIM roles (`ACT-07`/`10`), and eligible PIM roles (`ACT-08`/`11`) without emulating PIM approval workflows, MFA activation prompts, role settings policies, or group-based PIM.
- **Formal approvals still required**: Architecture & QA sign-off on whether the simulator defaults all Entra profiles to implicit P2-capable test fixtures OR exposes an explicit license-tier toggle for negative unlicensed `signIns`/`PIM` (`PERMISSION_DENIED` / `403`) testing.
- **Technical details still unresolved / Remaining questions**: Explicit licensing-flag representation in canonical tenant seed config (`P1/P2 enabled` vs configurable fault/license setting) and how canonical telemetry exposes `signIns` CA policy visibility (`Policy.Read.*` equivalent).
- **Accepted implementation limitation**: PIM for Groups (`GAP-14`), PIM activation/approval flows, and broader Identity Governance (`GAP-11`) are excluded from initial P0 simulator behavior.
- **Affected documents**: `ENTRA_API_CONTRACT.md` (`ACT-07`–`12`, `ACT-25`, §3.5), `ENTRA_COMPATIBILITY_MATRIX.md`, `ENTRA_ACCEPTANCE_TEST_PLAN.md` (`ENTRA-TST-08`–`10`, `17`, `29`), `ENTRA_DECISION_REGISTER.md`.
- **Implementation restrictions**: Do not implement PIM for Groups endpoints, approval-workflow state machines, or full Entra P2 license calculation logic.
- **Evidence required for final closure**: Signed-off licensing representation decision in Phase 5 architecture spec + passing `ENTRA-TST-08`–`10` and `ENTRA-TST-17` tests.

---

### `DEC-04` — Separate Resource Ownership Across Simulators
- **Selected direction (Project Lead)**:
  - **Entra** owns Entra cloud directory identity (`Member`, `Guest`), sign-in state, supported sessions, directory MFA factors, and **directory-role** capabilities.
  - **Microsoft 365** owns mailboxes, OneDrive, Teams, SharePoint, M365 group collaboration data, and M365 licensing.
  - **Individual application simulators** (SAP, Salesforce, AWS, etc.) own their native application roles and permissions.
  - **Active Directory** retains its on-premises directory (`AD` users, OUs, on-prem groups, `userAccountControl`) responsibility.
  - Cross-profile references must **not** create duplicated authoritative state; Cloud Group operations (`ACT-19`/`20`) and Enterprise App Role operations (`ACT-21`/`22`) remain separately classified as `P0 CANDIDATE` where ownership is unconfirmed.
- **Business rationale**: SupportFlo §4 (`L102–128` *"keep their records and interface permissions separate"*) and cross-profile decoupling across AD, Entra, M365, Purview, Intune, and SaaS simulators.
- **Technical implications**: Entra exposes only reference/link attributes where needed (e.g., `onPremisesSyncEnabled`, guest `userType`) and must NOT maintain authoritative copies of M365 mailboxes, Purview legal holds, Intune device state, AD attributes, or native SaaS entitlements. Sync resurrection / hybrid interactions are modeled cleanly via explicit fixture/sync events without storing AD's state machine inside Entra.
- **Formal approvals still required**: Cross-profile ownership sign-off confirming whether `ACT-19`/`20` (cloud-only security groups) and `ACT-21`/`22` (Entra enterprise-app assignment links) move into confirmed Entra P0, move to M365/AD/SaaS profiles, or stay deferred to P1.
- **Technical details still unresolved / Remaining questions**: Exact event/reference boundary between AD disable (`L102`) and Entra sync re-enable test fixture (`L876`, `L963`), and final disposition of `ACT-19`–`ACT-22`.
- **Accepted implementation limitation**: Entra simulator does not execute AD, M365, Purview, Intune, or native SaaS mutations; candidate operations `ACT-19`–`22` cannot be implemented as Confirmed P0 until ownership is explicitly ratified.
- **Affected documents**: `ENTRA_API_CONTRACT.md` (§1.3, §3), `ENTRA_COMPATIBILITY_MATRIX.md` (§3), `ENTRA_ACCEPTANCE_TEST_PLAN.md` (`ENTRA-TST-31`, `32`), `ENTRA_ACTION_INVENTORY.md`.
- **Implementation restrictions**: Never auto-promote `ACT-19`–`22` to Confirmed P0; never duplicate authoritative M365, Purview, AD, or SaaS state inside the Entra profile schema.
- **Evidence required for final closure**: Written cross-profile ownership matrix sign-off before coding candidate group/app-role mutations.

---

### `DEC-05` — Deferred AutomationEdge Live Workflow Integration Testing
- **Selected direction (Project Lead)**:
  - **Defer** live AutomationEdge workflow integration testing (`Integration A`: AE `Advanced REST Client` -> Entra Simulator; `Integration B`: SupportFlo -> AE Engine REST API `/aeengine/rest/*`) until the integration stage.
  - Do **not** represent deferred testing as completed and do **not** claim live AE compatibility without actual workflow execution evidence.
  - Record an explicit **evidence deadline** and **release acceptance gate**, preserving verified installed-environment findings (`Process Studio 8.4.0/8.5.0`, `Runtime Agents 8.5.0 b12`, `ARC 6.5-R4.7` / `6.6-R4.8`, absent `Office365`/`AD`/`Azure` plugins on Runtime Agents).
- **Business rationale**: Live AE server connectivity (`Integration B`, `GAP-01`, `GAP-17`) and live `ARC 6.5-R4.7` step execution (`Part C`) were unavailable during environment discovery (`ENTRA_AUTOMATIONEDGE_ENVIRONMENT_EVIDENCE.md`).
- **Technical implications**: Logical AE HTTP mappings in `ENTRA_COMPATIBILITY_MATRIX.md` are constrained to `ARC 6.5-R4.7`-verified runtime features (`fixed retryDelayMs`, manual `Retry-After` inspection, explicit `# -> %23` RFC 3986 encoding, no cross-step OAuth cache assumption) against canonical simulator endpoints, pending integration-stage proof.
- **Formal approvals still required**: Delivery lead / QA approval of the exact integration-stage **evidence deadline** (`[TBD — requires formal date approval; DO NOT INVENT A DATE]`) and release gate enforcement rule.
- **Technical details still unresolved / Remaining questions**:
  1. Target calendar milestone / **Evidence Deadline**: `[TBD — awaiting formal schedule approval]`.
  2. Vendor Engine REST (`/aeengine/rest/*`) schemas & non-prod AE Server access (`GAP-01`, `GAP-17`) for `Integration B`.
  3. Exact runtime behavior of `ARC 6.5-R4.7` variable binding, headers, and error routing against the canonical Entra simulator.
- **Accepted implementation limitation**: Phase 4/5 Entra simulator design proceeds against canonical HTTP semantics (`SF-REQ`), while zero AE workflow artifacts can be certified `VERIFIED (ENV)` before integration testing completes.
- **Affected documents**: `ENTRA_COMPATIBILITY_MATRIX.md`, `ENTRA_API_CONTRACT.md`, `ENTRA_ACCEPTANCE_TEST_PLAN.md`, `README.md`.
- **Implementation restrictions**: Zero claims of runtime AutomationEdge compatibility prior to executed workflow run artifacts; release gate blocks final integration sign-off until `Integration A` (& `Integration B` if in release scope) passes.
- **Evidence required for final closure**: Executed non-prod AE workflow logs (`Integration A` canonical calls + retries + verification loops; plus Engine REST logs if `Integration B` in scope) meeting the approved evidence deadline `[TBD]`.

---

### `DEC-06` — Documented Behaviors Only, Explicit Safe Outcomes, `beta` Exclusion & `ACT-10` Partial Status
- **Selected direction (Project Lead)**:
  - Implement **documented and required behaviors only**; preserve Microsoft Entra API limitations honestly.
  - Return explicit **`unsupported`**, **`unknown`**, **`partial`**, or **`exception`** outcomes where appropriate (e.g., canonical `GET .../sessions` returns `unknown` for unobservable individual Entra sessions; default MFA phone returns `POLICY_BLOCKED`/exception; unconfirmed capabilities fail safely).
  - Never fabricate successful results for unsupported operations.
  - Keep unverified **`beta` behavior** (`ACT-23` Hybrid SOA `/beta/users/{id}/onPremisesSyncBehavior`, `GAP-02`) **out of initial P0 scope**.
  - Preserve **`ACT-10` (`roleAssignmentScheduleRequests` `adminRemove`) as `PARTIALLY VERIFIED`** until its `scheduleInfo` (`Required` per Microsoft Learn table with no `adminRemove` example) and exact response `status` are resolved.
- **Business rationale**: SupportFlo `L856` (*"unknown if not observable"*), `L966` (*"Unresolved critical security actions are never marked green"*), `L1132`, and strict Phase 4.1/4.2 evidence integrity findings.
- **Technical implications**:
  - Canonical `ACT-05`/`06` never pretend individual live Entra sessions are enumerable or selectively killable; B2B external guest sessions remain out of resource-tenant revocation control.
  - Initial P0 implementation excludes `ACT-23` (`beta`), `GAP-16` (`externalAuthenticationMethod` / `qrCodePinAuthenticationMethod` DELETE specs absent from register), and unverified Graph extensions.
  - `ACT-10` canonical wrapper preserves explicit open verification tracking (`PARTIALLY VERIFIED`) until either live Graph `v1.0` tenant trace resolves `roleAssignmentScheduleRequests` `adminRemove` payload/status OR Phase 5 formally rules on the canonical simulator rule for active PIM removal.
- **Formal approvals still required**: Phase 5 technical sign-off resolving `ACT-10` canonical contract semantics, approving exact canonical status keywords (`unknown`, `unsupported`, `partial`, `exception`) matching SupportFlo §11.2 (`UNKNOWN_OUTCOME`, `POLICY_BLOCKED`, etc.), and confirming exclusion list (`beta`, `GAP-16`).
- **Technical details still unresolved / Remaining questions**:
  1. Live non-prod Graph `v1.0` check (or authoritative vendor confirmation) on `POST /roleManagement/directory/roleAssignmentScheduleRequests` (`adminRemove` `scheduleInfo` requirement & final `status` string).
  2. Confirmation of `phoneauthenticationmethod-delete` and `group-delete-owners` HTTP refusal status/payload conventions if needed beyond SupportFlo `POLICY_BLOCKED`/`EXCEPTION`.
- **Accepted implementation limitation**: Unobservable sessions (`unknown`), non-CAE `60–90` min token residuals, B2B home-tenant session limits, and propagation delays are surfaced explicitly as platform constraints rather than hidden.
- **Affected documents**: `ENTRA_API_CONTRACT.md` (`ACT-05`, `06`, `10`, `14`, `17`, §3), `ENTRA_COMPATIBILITY_MATRIX.md`, `ENTRA_ACCEPTANCE_TEST_PLAN.md` (`ENTRA-TST-06`, `09`, `12`, `33`), `ENTRA_INTERFACE_BOUNDARY_DECISION.md`.
- **Implementation restrictions**: Never fabricate `200`/`204`/`COMPLETED` for unverified/blocked actions; do not include `beta` endpoints (`ACT-23`) in initial P0 delivery.
- **Evidence required for final closure**: Live Graph tenant verification or signed Phase 5 canonical ruling for `ACT-10` + verified acceptance tests covering `unknown`, `partial`, `unsupported`, and `exception` outputs.
