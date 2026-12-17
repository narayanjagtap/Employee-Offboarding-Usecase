# Workday Simulator — API Surface and Compatibility Decision

- **Stage**: Stage 02 — Blueprint
- **Last Updated**: 2026-12-14
- **Decision ID**: `WD-DEC-001` (refines the Phase 2 recommendation)
- **Status**: **`PROPOSED_ENGINEERING_DECISION_PENDING_REVIEW`** — no stakeholder approval has been given. The user reviews this before the contract freeze.
- **Inputs**: [`WORKDAY_COMPLETE_ACTION_INVENTORY.md`](./WORKDAY_COMPLETE_ACTION_INVENTORY.md), [`kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`](./kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md), [`WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md`](./WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md), SupportFlo design §1.2, §8.1, §11.1, §14.3.

---

## 1. Recommendation (one paragraph)

Build **Option C — Dual API Surface over one domain engine**, with a deliberately **narrow** native subset. Ship the **SupportFlo canonical facade** (`/v1/workday/*`, labelled `SIMULATOR_SPECIFIC`) as the primary integration path for SupportFlo and AutomationEdge, and a **native Workday compatibility subset** limited to the offboarding operations already evidenced in the archived specs: REST `staffing/v7` (4 operations), `common/v1` (3), `businessProcess/v1` (13), `wql/v1` (2, restricted grammar), and SOAP WWS `v47.1` (12 operations across `Staffing`, `Human_Resources`, `Integrations`). Both surfaces are thin adapters that call the **same service layer and the same PostgreSQL database**; neither holds state of its own. The simulator never claims to be a Workday replacement.

---

## 2. What each option must satisfy

| Requirement | Source | Weight |
|---|---|---|
| SupportFlo calls `hr.get_exit(exit_id, employment_id)` and needs version, state, approval, effective time | SF §11.1 | Must |
| SupportFlo expects canonical paths `GET /v1/workday/exits/{exit_id}`, `GET /v1/workday/workers/{worker_id}/employments` and states they are **not** vendor APIs | SF §1.2, §14.3 | Must |
| SupportFlo exit event contract (§8.1 JSON, six event types, `source_version`) | SF §8.1 | Must |
| AutomationEdge can reliably call it with what is installed on the Agents today | Phase 2 `SRC-AE-002`, `SRC-AE-016` | Must |
| Workday's own API facts must not be misrepresented (termination is SOAP-only; correction is UI-only; submission ≠ completion) | Phase 1 `WD-OQ-004`, `WD-OQ-006` | Must |
| Ability to test Workday-style integrations (e.g. a workflow that calls `Terminate_Employee` or `businessProcess/v1`) without a tenant | Phase 2 `WD-DEC-001` | Should |
| Delivery speed and maintainability for a small team | Stage 02 brief | Should |

## 3. Option comparison

| Criterion | **A — Canonical only** | **B — Native only** | **C — Dual surface (recommended)** |
|---|---|---|---|
| SupportFlo §8.1 / §11.1 / §14.3 fit | Exact | Poor: no native exit resource, no `employment_id`, no event feed; SupportFlo would need its own adapter | Exact (canonical) |
| AutomationEdge on current Agents (`Advanced REST Client 6.5-R4.7` + JSON steps, `SRC-AE-016`) | Easy: JSON REST, Bearer | REST easy; SOAP needs raw XML templates and XML parsing that the Agents lack today (`XML 6.1-R4.7` not synced, `SRC-AE-002`) | Easy path available (canonical); native path testable when wanted |
| Fidelity to Workday protocols | None | High within subset | High within subset |
| Risk of misrepresenting Workday | Low, if labelled | Medium: temptation to add non-existent REST termination | Low: canonical clearly labelled; native subset is spec-derived |
| Engineering size (relative) | 1.0 | ~2.2 (SOAP envelope, WS-Security, XSD types, faults) | ~2.6 (≈ B + thin canonical adapters) |
| Testing burden | JSON schema tests | OpenAPI + XSD validation + fault fixtures | Both, but shared service tests cover business rules once |
| Long-term maintainability | Good | Moderate (WSDL version churn, `v47.1` pin) | Good if the "adapters only" rule holds |
| Entra native connector testing (Model C drift, optional) | Not possible | `Get_Workers` available | `Get_Workers` available |
| Two sources of truth risk | n/a | n/a | **Eliminated** by design rule §5 |

### Why not A
Option A is enough for the SupportFlo demo, but it would make the simulator useless for checking any workflow written against real Workday shapes, and Phase 2 explicitly kept that need open (`WD-DEC-001`). It also hides the most important Workday lesson the demo should keep visible: `Terminate_Employee` returns an event reference, not a terminated worker.

### Why not B
Option B forces SupportFlo to invent its own Workday adapter for exit versioning, `employment_id` and event delivery — exactly the concepts real Workday does not have. It would also push AutomationEdge onto raw SOAP immediately, which the current Agents can do only with script-based XML parsing (`SRC-AE-002`, `SRC-AE-016`).

### Why C, kept narrow
C gives SupportFlo its contract and keeps an honest native path, at the cost of roughly 20 % more adapter code than B. The cost is controlled by three rules: (1) the native subset contains **only** operations in the action inventory; (2) adapters contain **no business logic**; (3) one shared test suite covers business rules at the service layer.

---

## 4. Final surface (proposed)

### 4.1 Canonical facade — `SIMULATOR_SPECIFIC`

| API ID | Method + path | SupportFlo use |
|---|---|---|
| `API-CAN-01` | `GET /v1/workday/exits/{exit_id}?employment_id=` | `hr.get_exit`; Act. 02, 04, 06, 51 |
| `API-CAN-02` | `GET /v1/workday/exits/{exit_id}/versions` | Audit / stale-event checks |
| `API-CAN-03` | `GET /v1/workday/workers/{worker_id}` | Act. 02 |
| `API-CAN-04` | `GET /v1/workday/workers/{worker_id}/employments` | Act. 06 (SF §14.3) |
| `API-CAN-05` | `GET /v1/workday/events?after_sequence=` | Act. 01 polling; outage recovery |
| `API-CAN-06` | `GET /v1/workday/workers/{worker_id}/pending-tasks` | Act. 34 discovery |
| `API-CAN-07` | `POST /v1/workday/tasks/{task_id}/reassign` | Act. 34 |
| `API-CAN-08` | `GET /v1/workday/workers/{worker_id}/account` | Workday account read-back |
| `API-CAN-09` | `GET /v1/workday/roster/changes?since=` | Act. 88–90 |
| `API-CAN-10` | `GET /v1/workday/workers/{worker_id}/direct-reports` | Act. 34 (reporting responsibilities) |
| `API-CAN-11` | `POST /v1/workday/workers/{worker_id}/manager-role-transfers` | Act. 34 (org manager role to successor) |
| `API-CAN-WH-01` | outbound `POST {subscriber_url}` | Act. 01 push (SF §8.1 payload) |

The canonical surface is **read-mostly**. The only runtime mutations are Activity 34 reassignments (`API-CAN-07`, `API-CAN-11`). SupportFlo never creates, approves, corrects or rescinds a Workday exit through the canonical API — those are HR actions in Workday (simulator console) or native Workday operations. This keeps "Workday owns HR authority" true (cross-system boundary §1).

### 4.2 Native REST subset — `NATIVE_WORKDAY` (spec-derived)

| Service (spec) | Operations | Source |
|---|---|---|
| `staffing/v7` (`staffing_v7_20261128_oas3.json`) | `GET /workers`, `GET /workers/{ID}`, `GET /jobs`, `GET /jobs/{ID}` | `SRC-WD-007` |
| `common/v1` (`common_v1_swagger.json`) | `GET /workers/{ID}`, `GET /workers/{ID}/directReports`, `GET /supervisoryOrganizations/{ID}` | `SRC-WD-007`, `SRC-WD-041` |
| `businessProcess/v1` (`businessProcess_v1_20261128_oas3.json`) | `GET /events`, `GET /events/{ID}`, `GET /events/{ID}/inProgressSteps`, `/completedSteps`, `/remainingSteps`, `POST /events/{ID}/cancel`, `POST /events/{ID}/rescind`, `GET /eventSteps`, `GET /eventSteps/{ID}`, `POST /eventSteps/{ID}/reassign`, `/approve`, `/deny`, `/sendBack` | `SRC-WD-007`, `SRC-WD-043` |
| `wql/v1` (`wql_v1_20261128_oas3.json`) | `GET /data`, `POST /data` — **restricted grammar**, one simulator data source (`allWorkers`) with a documented field list | `SRC-WD-015`, `SRC-WD-028` |

Base path follows the spec `servers` value `https://<tenantHostname>/{service}/{version}`; the tenant is taken from the bearer token. No `/ccx/api/...` alias is offered because it is not in the archived evidence.

### 4.3 Native SOAP subset — WWS `v47.1`

| Service | Operations | Endpoint |
|---|---|---|
| `Staffing` | `Terminate_Employee`, `Import_Terminate_Employee`, `End_Contingent_Worker_Contract` | `POST /ccx/service/{tenant}/Staffing/v47.1` |
| `Human_Resources` | `Get_Workers`, `Get_Workday_Account`, `Update_Workday_Account` | `POST /ccx/service/{tenant}/Human_Resources/v47.1` |
| `Integrations` | `Get_Event_Detail`, `Cancel_Business_Process`, `Rescind_Business_Process`, `Reassign_Business_Process_Step`, `Get_Import_Processes`, `Get_Import_Process_Messages` | `POST /ccx/service/{tenant}/Integrations/v47.1` |

Endpoint pattern from `SRC-WD-030`. `GET ...?wsdl` serves a **subset WSDL** generated from the archived `v47.1` WSDL containing only implemented operations and their type closure (generated at build time; never hand-edited). Any other operation name returns `SOAP-ENV:Client.validationError` with a simulator message `SIM-SOAP-UNSUPPORTED-OPERATION`.

### 4.4 Explicit non-native statements (must appear in README, OpenAPI `info.description` and UI footer)

1. There is **no** native Workday REST operation to terminate, correct a termination date, rehire, or disable a Workday account. The simulator does not add one to the native surface.
2. `employment_id`, `exit_id`, `source_version`, the canonical event feed and webhook are SupportFlo prototype concepts.
3. WQL support is a restricted subset; field names of the simulator data source are simulator-defined.
4. Native subset coverage is limited to the listed operations and to the fields in the data model; omitted Workday fields are absent from responses, not null-faked.

---

## 5. Single-source-of-truth rule (design constraint)

```text
 Native REST adapter ─┐
 Native SOAP adapter ─┼─▶ Application services (terminations, bp, workers, accounts, events, imports)
 Canonical adapter  ──┤        │
 Console adapter    ──┘        ▼
                          Repositories ─▶ PostgreSQL (one schema)
```

- Adapters translate protocol ↔ service DTOs, map errors, and enforce protocol-level auth. They do **not** query the database directly and do **not** decide state transitions.
- Every mutation goes through one service method (e.g. `TerminationService.initiate`) regardless of surface. A termination started by SOAP, by the console or by a bulk import is the same row and the same BP event.
- Canonical representations are **projections** computed from the same rows (e.g. `exit.status` is derived from BP status + effective time), never stored copies that could drift.
- Enforced by an architecture test (import-linter contract): `adapters.*` may import `services.*` and `schemas.*`, never `repositories.*` or `models.*`.

## 6. Authentication differences per surface

| Surface | Mechanism | Notes |
|---|---|---|
| Canonical REST | OAuth 2.0 client credentials bearer token (`API-AUTH-01`) with canonical scopes | Same token service as native REST; different permission set |
| Native REST | Same bearer token; Workday-style domain permissions (`View`/`Modify`) + BP policy | `SRC-WD-013` |
| Native SOAP | WS-Security `UsernameToken` (`{isu}@{tenant}`, PasswordText) **or** bearer token in `Authorization` | `SRC-WD-025`, `SRC-WD-026`; SOAP uses `Get`/`Put` integration permissions |
| Outbound webhook | HMAC-SHA256 signature per subscription | Simulator-defined |
| Console | Session cookie + CSRF | Never usable on runtime endpoints |
| QA | Separate API key, disabled by default | Never usable on runtime endpoints |

The token endpoint accepts Workday's `Authorization: ID <base64(client_id:client_secret)>` (`SRC-WD-026`) and, behind profile flag `oauth.accept_basic_client_auth` (default **true**), also `Basic` — because the AutomationEdge ARC built-in OAuth2 mode emits `Basic` (`SRC-AE-017`). This accommodation is labelled `SIMULATOR_SPECIFIC`.

## 7. AutomationEdge compatibility statement

- **Designed for** generic HTTP clients: every runtime call is plain HTTP with documented headers and bodies, reproducible with curl, Postman or AE `Advanced REST Client`.
- **Not claimed**: live AutomationEdge execution against the simulator, tenant-side plugin assignment, or that every SOAP operation works in AE without XML parsing support. These are verified only in Stage 03+ testing against the actual environment (test strategy §8).
- **Recommended AE path**: canonical JSON + bearer token; native REST second; SOAP only for SOAP-specific compatibility tests.

## 8. Consequences

| Consequence | Handling |
|---|---|
| Larger contract | Narrow subset; contract + OpenAPI generated tests |
| SOAP XML handling | `lxml` with hardened parser (`defusedxml` rules: no DTD, no entities, no network) |
| WSDL version pin | `v47.1` only; requests with another version in the path → `Client.validationError` (fidelity with "invalid version" faults, `SRC-WD-025`) |
| Native field coverage gaps | Documented per response in the contract; tests assert no invented fields |

## 9. Review checklist for the user

- [ ] Accept dual surface with the listed native subset, or trim (e.g. drop WQL or SOAP Import) before freeze.
- [ ] Accept that canonical runtime API is read-mostly and HR actions happen in the console / native ops.
- [ ] Accept the `Basic` client-auth accommodation flag defaulting to on.
