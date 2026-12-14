# External API Interface Boundary Decision — Microsoft Entra ID Simulator (`DEC-01` Rebaseline)

> **Rebaseline Authority (`Phase 4.3`)**: Per project-lead direction for **`DEC-01`** ([ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md)) and [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) Sections `11.1`, `14.1–14.5`, **SupportFlo canonical simulator APIs (`/v1/apps/{app}/...`) are the primary external simulator interface**.  
> **Previous Graph-First Recommendation Superseded**: Prior Phase 4 drafts proposing a Graph-compatible (`graph.microsoft.com/v1.0`) primary surface are superseded. Microsoft Graph remains the **original-platform behavior reference** only.

---

## 1. Selected Interface Direction (`DEC-01` Applied)

1. **Primary Simulator Interface = SupportFlo Canonical Simulator APIs (`/v1/apps/{app}/...`)**:
   - Exposes tenant-bound SupportFlo canonical operations (`accounts`, `entitlements`, `sessions`, `disable`, `revoke-sessions`, `resources`, `transfer`, plus `PROVISIONAL` extensions for Entra MFA / PIM / audit where §14.3 lacks dedicated routes).
   - Required external target is **equivalent Entra offboarding business behavior** (per SupportFlo `L103`, `L876`, `L933`), **not** Microsoft Graph REST wire-compatibility.
2. **Original Microsoft Graph (`v1.0` & Excluded `beta`) = Behavior Reference Only**:
   - Microsoft Graph endpoint semantics, permission constraints, propagation delays, non-CAE `60–90`m token residuals, B2B home-tenant session limits, PIM request rules, and MFA deletion rules govern what the simulator state machine must enforce internally and what exceptions/limitations it must report honestly.
   - Graph endpoints (`/v1.0/users`, `/roleManagement/...`, etc.) are **not** automatically exposed as the primary simulator interface.
3. **Graph Compatibility Adapter = Out of Initial Scope**:
   - No Graph-compatible wire facade or translator is part of initial simulator scope. Any future Graph adapter requires a separate formal scope approval.
4. **Isolated Simulator Authentication (Open for Phase 5)**:
   - Simulator authentication is strictly isolated from real Microsoft production Entra identity (`https://login.microsoftonline.com`) and from Graph resource tokens.
   - All runtime requests are tenant-bound (`§14.3 L847`), while admin/QA seeding, clock, and fault-injection routes (`§14.5–14.6`) live behind a strictly separate admin/QA boundary inaccessible to runtime agents.
   - **Open Phase 5 Technical Decision**: Exact simulator OAuth / token issuance request and response mechanism remains open for Phase 5 design — mock OAuth request/response schemas are **not** invented here.

---

## 2. Boundary Comparison: Canonical Simulator vs. Original Microsoft Graph Reference

| Boundary Dimension | SupportFlo Canonical Simulator Interface (**PRIMARY — `DEC-01` Selected**) | Original Microsoft Graph Reference (`Tech Reference Only — Out of Wire Scope`) | Rebaseline Engineering Consequence |
|---|---|---|---|
| **Caller -> Destination** | SupportFlo / AutomationEdge adapter (`Integration A`) -> SupportFlo Canonical Simulator (`{sim_base}/v1/apps/{app}/...`, plus `/v1/operations/{operation_id}`). | Real enterprise AutomationEdge / app -> `https://graph.microsoft.com/v1.0/...` (not called in simulator initial scope). | Workflows and simulator acceptance tests target canonical routes cleanly; Graph specs define behavioral truth behind them. |
| **Authentication Authority & Host Separation** | **Isolated Simulator Authentication** (`§14.3` tenant-bound); exact OAuth/auth mechanism deferred to Phase 5 (`DEC-01`). Admin fault/clock isolated (`§14.5–14.6`). | Real Entra separates **Microsoft identity authority** (`https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token`, `aud` = MS Graph `00000003-0000-0000-c000-000000000000`, `roles`/`scp`, `RS256` JWKS, proprietary Graph tokens clients must not validate) from `graph.microsoft.com/v1.0`. | Never conflate simulator auth with production Microsoft Entra ID; do not invent mock OAuth payloads before Phase 5 approval. |
| **Contract Ownership & Payload Style** | SupportFlo §11.1–11.2 (`execution_id`, `operation_id`, `ACCEPTED`/`COMPLETED`/`POLICY_BLOCKED`/`UNKNOWN_OUTCOME`) & §14.3 canonical REST. Missing canonical schemas (PIM/MFA/deleted/audit) flagged **PROVISIONAL**. | Microsoft OData v4 JSON (`@odata.context`, `@odata.nextLink`, `ConsistencyLevel: eventual`, fixed GUID method IDs, `unifiedRole*ScheduleRequest`). | Unmapped Entra capabilities (e.g., MFA delete factors, active vs eligible PIM removal) get dedicated or tool-reused canonical routes marked **PROVISIONAL** until Phase 5 sign-off. |
| **Graph Adapter Scope** | Explicit **NOT in initial scope** unless separately approved. | Standard Graph REST paths (`/v1.0/...`). | Zero dual-router maintenance in initial build; avoids hiding semantic mismatches inside a fake wire shim. |
| **Live Compatibility Status** | Logical contract defined from `SF-REQ` + `MSFT-DOC` behavior reference; live AutomationEdge execution **deferred to integration stage (`DEC-05`)**. | Documented public REST specs (`MSFT-DOC`; `ACT-10` `adminRemove` `scheduleInfo` & final `status` `PARTIALLY VERIFIED` per `DEC-06`). | Release readiness requires integration-stage AE execution evidence on canonical routes by the approved `DEC-05` deadline. |

---

## 3. Semantic Boundaries Preserved Under Canonical Rebaseline (`DEC-06`)

Because the canonical interface is primary (`DEC-01`) while Microsoft Entra behavior remains the fidelity oracle (`DEC-06`), the canonical simulator MUST enforce these platform realities without fabricating unsupported states:

| SupportFlo Canonical Operation | Microsoft Entra Platform Reality (`Tech Reference`) | Mandatory Canonical Simulator Rule (`DEC-02`, `DEC-06`) |
|---|---|---|
| `GET /v1/apps/{app}/accounts/{account_id}/sessions` (`§14.3 L856`) | Microsoft Graph `v1.0` exposes **no individual live session enumeration** and has **no Graph `/sessions` endpoint**. `revokeSignInSessions` only resets **`signInSessionsValidFromDateTime`** globally. | Canonical `GET .../sessions` must report individual live Entra sessions honestly as **`unknown`** (*"unknown if not observable"*, `L856`) alongside the `signInSessionsValidFromDateTime` cutoff watermark — **never fabricate fake session rows or create a Graph `/sessions` endpoint**. |
| `POST /v1/apps/{app}/accounts/{account_id}/disable` vs `.../revoke-sessions` (`§14.3 L857–858`, `L876`) | `PATCH accountEnabled=false` does not revoke sessions; `revokeSignInSessions` takes minutes to propagate, leaves **non-CAE access tokens active (`60–90`m)**, and **cannot revoke B2B external guest sessions** (home-tenant controlled). | Keep disable and revoke-sessions strictly separate; model delayed propagation fixture (`§14.4 L876`); record non-CAE & B2B home-tenant session limits transparently in canonical result/evidence. |
| Canonical MFA Operations (**Provisional** — absent from `§14.3`) | Method-specific endpoints (`phoneMethods` fixed GUIDs, `mobile` vs `alternateMobile` dependency, **default Azure MFA phone deletion refused**); `v1.0` hides default MFA flag & Hardware OATH (`GAP-06`). | Must **not** collapse into one blind generic delete; preserve factor-type restrictions and return honest refusal / documented **`exception`** / `POLICY_BLOCKED` on default Azure MFA phone (`DEC-02`) — never fabricate success. |
| Canonical PIM Directory Roles (**Limited P0 — `DEC-03`**) | Standing `roleAssignments` vs active `roleAssignmentScheduleRequests` (`ACT-10` `PARTIALLY VERIFIED` `scheduleInfo`) vs eligible `roleEligibilityScheduleRequests` (`ACT-11` optional `scheduleInfo` -> `Revoked`). | Separate standing, active PIM, and eligible PIM grants; keep PIM for Groups / full P2 emulation excluded (`DEC-03`), and preserve `ACT-10` partial-verification flag until resolved (`DEC-06`). |

---

## 4. Boundary Governance Status (`DEC-01`)

> **Current Status**: **`DIRECTION SELECTED (`DEC-01`) — OPEN TECHNICAL DETAILS REMAIN FOR PHASE 5`**
> - **Selected**: SupportFlo canonical simulator APIs are primary; isolated simulator auth; Microsoft Graph is behavior reference only; Graph compatibility adapter excluded from initial scope.
> - **Open before coding**: Exact Phase 5 isolated OAuth/auth mechanism, `{app}` slug norm (`entra` vs `entra_id`), approved JSON schemas for provisional canonical PIM/MFA/deleted/audit routes, and formal closure of `DEC-02`–`DEC-06` ([ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md)).
