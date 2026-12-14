# Microsoft Entra ID Simulator — Phase 4.3 Canonical API Rebaseline Review

> **Scope**: Document rebaselining per project-lead selected directions for **`DEC-01` through `DEC-06`**, anchored on [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](./source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md) Sections `11.1`, `11.2`, `14.3–14.5`, and Entra P0 profile (`L103`).  
> **Guardrails**: Documentation rebaseline and validation only — zero application code, database schema, endpoint implementation, technology choice, or unverified runtime/OAuth assumptions introduced.

---

## 1. Project Lead Decisions Incorporated (`DEC-01` – `DEC-06`)

All six decisions are recorded centrally in [ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md), separating lead-selected direction from open Phase 5 technical details and formal closure approvals:

- **`DEC-01` (Canonical APIs & Isolated Auth)**: Selected **SupportFlo canonical simulator APIs** (`/v1/apps/{app}/...` and `/v1/operations/{operation_id}`) as the primary external interface, with **isolated simulator authentication** separated from production Entra (`login.microsoftonline.com`). Microsoft Graph is preserved strictly as the **original-platform behavior reference**; a Graph wire compatibility adapter is out of initial scope unless separately approved; exact simulator OAuth/auth protocol remains open for **Phase 5**.
- **`DEC-02` (MFA Deletion Failure)**: Refused default Azure MFA phone deletion records an explicit documented exception (`POLICY_BLOCKED` / `PARTIAL`, `L1132`) without blocking independent safe containment or faking success.
- **`DEC-03` (Limited P0 PIM)**: Scoped solely to SupportFlo P0 directory-role behaviors (`ACT-07`–`12`) — excludes full Entra P2 emulation, PIM for Groups (`GAP-14`), and Entitlement Management (`GAP-11`); tenant licensing representation remains **open**.
- **`DEC-04` (Separate Resource Ownership)**: Entra owns Entra cloud identities, sessions, MFA factors, and directory roles; M365 owns M365 data/licensing; AD retains on-prem directory ownership; individual app simulators own native app roles without duplicated state; `ACT-19`–`22` stay `P0 CANDIDATE`.
- **`DEC-05` (Deferred AutomationEdge Testing)**: Live AutomationEdge workflow tests (`Integration A/B`) are deferred to the integration stage with installed `ARC 6.5-R4.7` / `6.6-R4.8` findings preserved, zero runtime compatibility claimed prior to execution, and formal **evidence deadline `[TBD]`** + release acceptance gate pending formal date sign-off.
- **`DEC-06` (Documented Behavior & Safe Handling)**: Documented/required behaviors only; honest `unknown`, `unsupported`, `partial`, or `exception` states (`GET .../sessions -> unknown`, never Graph `/sessions`); unverified `beta` (`ACT-23`) excluded from initial P0; `ACT-10` preserved as `PARTIALLY VERIFIED` until resolved.

---

## 2. Documents Created & Updated

| Document | Rebaseline Role & Changes |
| :--- | :--- |
| [ENTRA_DECISION_REGISTER.md](./ENTRA_DECISION_REGISTER.md) | **Created** — Central decision register for `DEC-01`–`DEC-06` (selected directions, rationale, technical implications, open questions, implementation restrictions, and closure evidence). |
| [ENTRA_INTERFACE_BOUNDARY_DECISION.md](./ENTRA_INTERFACE_BOUNDARY_DECISION.md) | **Updated** — Replaced earlier Graph-primary recommendation with `DEC-01` canonical-primary external surface, isolated auth boundary (Phase 5 open), non-wire-compatibility note, and excluded Graph adapter scope. |
| [ENTRA_API_CONTRACT.md](./ENTRA_API_CONTRACT.md) | **Rebaselined** — Structured all `18` Confirmed P0 actions (`Fields 1–30`) with SupportFlo canonical interface primary (`Fields 1–13`) and Microsoft Graph `v1.0` specifications preserved cleanly as isolated technical reference (`Fields 14–25`), flagging provisional canonical routes & missing JSON schemas explicitly; `ACT-23` (`beta`) marked excluded from initial P0. |
| [ENTRA_COMPATIBILITY_MATRIX.md](./ENTRA_COMPATIBILITY_MATRIX.md) | **Rebaselined** — Rebuilt around the required 10-column SupportFlo canonical mapping across all `25` unique operational rows (`18` P0 + `4` P0 Candidate + `1` Conditional `beta` excluded + `2` S4), explicitly disclaiming Graph wire compatibility and keeping AE execution deferred (`DEC-05`). |
| [ENTRA_ACCEPTANCE_TEST_PLAN.md](./ENTRA_ACCEPTANCE_TEST_PLAN.md) | **Rebaselined** — Preserved all `33` unique test IDs (`ENTRA-TST-01`–`33`), re-centered requests on SupportFlo canonical APIs while checking Entra business behaviors (`unknown` sessions in `TST-06`, partial `ACT-10` in `TST-09`, `DEC-02` phone exception in `TST-12`, tenant isolation in `TST-18`, excluded `beta` in `TST-33`). |
| [ENTRA_ACTION_INVENTORY.md](./ENTRA_ACTION_INVENTORY.md) | **Minimally Updated** — Added Phase 4.3 canonical rebaseline pointer cleanly without changing counts (`18` Confirmed P0, `4` Candidates, `1` Edge Case, `2` S4, `5` Not Applicable). |
| [README.md](../README.md) | **Updated** — Reflected Phase 4.3 canonical API baseline, open auth/licensing decisions, deferred live AE testing (`DEC-05`), zero code written, and added index links. |

---

## 3. External API Boundary Changes & Missing Canonical Definitions

### Key Boundary Shift (`DEC-01`)
- **Before (Phases 4–4.2)**: Primary simulator surface leaned Graph-first (`{sim_base}/v1.0/...`) with SupportFlo `/v1/apps/...` evaluated as an optional secondary adapter.
- **After (Phase 4.3 Selected Direction)**: **SupportFlo canonical routes (`/v1/apps/{app}/...` + `/v1/operations/{operation_id}`) are primary**, tested for **behavioral equivalence** with selected Entra rules rather than Microsoft Graph REST wire parity.

### Verified §14.3 / §11.1 Routes Reused vs. Missing Canonical Contract Definitions (`Provisional / Phase 5`)

| Entra P0 Area | Verified SupportFlo Base Routes / Tools (`§14.3` & `§11.1`) | Missing Canonical Specifications Marked `PROVISIONAL` (Not Invented) |
| :--- | :--- | :--- |
| Account Discovery & Verify (`ACT-01`, `02`, `06`, `16`, `17`, `04`, `05`) | `GET /v1/apps/{app}/accounts?worker_id=...`, `GET /v1/apps/{app}/accounts/{id}`, `GET .../sessions`, `POST .../disable`, `POST .../revoke-sessions`, `GET /v1/operations/{operation_id}`. | Exact `{app}` slug (`entra` vs `entra_id`); full Entra canonical JSON field names (`userType`, `onPremisesSyncEnabled`); secondary alias/guest query params; exact `GET .../sessions` `unknown` + cutoff watermark JSON shape; async vs sync `COMPLETED`/`ACCEPTED` defaults; Phase 5 isolated auth request/response schema. |
| Soft-Deleted Check (`ACT-03`) & Audit Telemetry (`ACT-25`) | `§14.1` diagram references `SIM --> AUD`; `L963` requires `24h/7d/30d` reconciliation. | Dedicated canonical routes (`/accounts?include_deleted=true` or `/deleted-accounts`; `/audit-events`; `/accounts/{id}/sign-ins`) and JSON schemas missing from `§14.3`. |
| Directory Roles & Limited P0 PIM (`ACT-07`–`12`) | `GET /v1/apps/{app}/accounts/{id}/entitlements` (`app.list_entitlements`), tool `app.remove_entitlement` (`§11.1 L583`). | Exact `entitlement_kind` discriminator (`standing`, `active_pim`, `eligible_pim`), concrete HTTP removal path (`POST .../entitlements/{eid}/remove` or PIM-specific route) & payload, plus **`DEC-06` live check/ruling for `ACT-10` `adminRemove` (`scheduleInfo` + `status`)**. |
| MFA Authentication Methods (`ACT-13`–`15`) | Requires **dedicated canonical MFA operations** (cannot collapse blindly into `app.remove_entitlement`). | Dedicated `/auth-methods` read/delete (and optional `PATCH mobile`) HTTP routes, JSON schemas, and exact default-phone refusal envelope (`DEC-02`). |

---

## 4. Remaining Approvals & Open Items Before Coding

1. **`DEC-01` (Phase 5 Open)**: Isolated simulator authentication protocol/schema, `{app}` slug norm, and approval of provisional canonical schemas (PIM/MFA/deleted/audit).
2. **`DEC-02`**: Security/policy approval of default MFA phone refusal payload & exception SLA classification (`L1132`).
3. **`DEC-03`**: Licensing representation sign-off (default P2 fixture vs configurable license-gate toggle on `signIns`/PIM).
4. **`DEC-04`**: Cross-profile ownership ruling for `ACT-19`–`22` (`P0 CANDIDATE` Cloud Groups & App Roles).
5. **`DEC-05`**: Formal approval of the integration-stage **evidence deadline (`[TBD]`)** for deferred live AutomationEdge testing.
6. **`DEC-06`**: Resolution of `ACT-10` (`roleAssignmentScheduleRequests` `adminRemove` `scheduleInfo` & final `status`) either via live Graph tenant verification or formal Phase 5 canonical specification decision.

---

## 5. Validation Summary & Phase 5 Readiness Assessment

- **Validation Results (`validate_phase4.py`)**: All structural and consistency checks verified (`18` Confirmed P0 contracts with exact `1–30` fields, `25` unique Matrix rows, `33` unique acceptance tests, `6` Decision Register entries `DEC-01`–`DEC-06`, canonical primary + Graph behavior reference separation enforced, table formatting & code fences balanced, relative internal links valid, `0` machine-specific `file:` leaks, unmodified baseline `KB`/`SupportFlo`/sibling simulator folders verified untouched).
- **Readiness for Phase 5 Architecture**: **`READY FOR PHASE 5 ARCHITECTURE DESIGN — CONDITIONAL ON RESOLVING OPEN AUTH, SCHEMA, AND LICENSING DECISIONS BEFORE CODING`**. The canonical boundary, behavioral fidelity rules, isolated scope boundaries, and explicit decision register provide a complete architectural input baseline; Phase 5 must resolve `DEC-01` isolated authentication and the missing provisional canonical PIM/MFA/deleted/audit schemas prior to application implementation.
