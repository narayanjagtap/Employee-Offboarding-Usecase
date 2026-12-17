# 10 — Workday Tenant Dependencies, SupportFlo Parity, and Evidence Gaps

- **Purpose**: Summarize all Workday behaviors that depend on tenant configuration, contrast verified Workday platform behavior against SupportFlo prototype requirements, and catalog documentation gaps requiring tenant or Phase 2 verification.
- **Scope**: Research categories 18, 19, 20 cross-reference and SupportFlo parity analysis.
- **Primary Sources**: `SRC-WD-005`, `SRC-WD-007`, `SRC-WD-008`, `SRC-WD-013`, `SRC-WD-016`, `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-026`, `SRC-WD-033`, `SRC-WD-037`, `SRC-WD-040`, `SRC-WD-043`, `SRC-WD-044`, plus [SupportFlo_Enterprise_Offboarding_Prototype_Design.md](../source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md).
- **Verification Status**: Synthesizes `OFFICIAL_PUBLIC_VERIFIED`, `OFFICIAL_TENANT_SPECIFIC`, and `OFFICIAL_GATED` findings from Phase 1.

---

## 1. Tenant-Specific Configuration Dependencies (`OFFICIAL_TENANT_SPECIFIC`)

The following behaviors **cannot** be determined from public Workday specifications alone and depend on tenant configuration:
1. **Termination Business Process Definition** (`SRC-WD-005`, `SRC-WD-040`):
   - Whether approvals, manager reviews, questionnaires, To-Do steps, `Manage Business Processes for Worker` / `Auto-Manage Business Processes Service`, `Assign Roles`, or `End Additional Job` subprocesses are included.
   - Whether **`Terminate User Account`** service step is added and configured to auto-disable the worker's Workday Account (and at what effective date/time).
   - Whether **`Orchestration Service`** or **`Integration`** steps are attached to fire outbound exit notifications on initiation/completion.
   - Supervisory Organization inheritance vs org-specific custom BP overrides.
2. **Status-Change Orchestrations** (`SRC-WD-018`): Whether `Cancel`, `Rescind`, `Correct`, or `Deny` on `Termination` are paired with an Orchestration Launch Configuration.
3. **Multiple Jobs & Job Overlap** (`SRC-WD-005`): Whether *Workers to have multiple jobs* and *Job Overlap* are enabled in `Edit Tenant Setup - HCM`.
4. **Termination Categories, Reasons & Notice Periods** (`SRC-WD-005`): Custom reason IDs (`Maintain Termination Categories`), country-required `Local Termination Reasons`, and notice period calculation rules.
5. **Security Groups, Domains & Policies** (`SRC-WD-013`, `SRC-WD-037`, `SRC-WD-040`):
   - Whether an API client's ISU belongs to an Unconstrained or Constrained ISSG.
   - Exact `Report/Task` (`View`/`Modify`) and `Integration` (`Get`/`Put`) permissions granted on domains (`Worker Data: Workers`, `Public Business Processes`, `Workday Query Language`, etc.).
   - Whether the `Termination` Business Process Security Policy grants Initiate, View, Cancel, Rescind, or Reassign permissions to the integration user.
6. **Custom Reports (RaaS)** (`SRC-WD-016`): Custom report names, owners, namespaces, prompts, and calculated fields exist only if authored in the tenant.

---

## 2. SupportFlo Prototype Requirements vs Verified Workday Reality

| Area | SupportFlo Prototype Design (`Design.md`) | Verified Real Workday Behavior | Parity / Architectural Gap |
|---|---|---|---|
| **API Endpoints** | Canonical demo endpoints: `GET /v1/workday/exits/{exit_id}`, `GET /v1/workday/workers/{worker_id}/employments` (§14.3) | REST (`staffing/v7`, `common/v1`, `businessProcess/v1`, `wql/v1`) + SOAP `v47.1` (`Staffing`, `Human_Resources`, `Integrations`) | Real Workday has **no** `/exits/{exit_id}` or `/employments` endpoint; `Terminate_Employee` is SOAP-only (`Staffing/v47.1`). |
| **Employment Identifier** | Separate `worker_id` (`EMP-10482`) and `employment_id` (`EMPLOYMENT-10482-IN`) (§8.1) | `Worker` (`WID` / `Employee_ID`) holds `Primary_Job` + `Additional_Jobs[]`, each identified by `Position_ID` / `Position_Reference`. | No standalone `employment_id` object in Workday; map `employment_id` ↔ `Position_ID` or synthetic job key if canonical surface is retained. |
| **Outbound Exit Event** | JSON `EXIT_APPROVED`, `EXIT_UPDATED`, `EXIT_RESCINDED`, `EMPLOYMENT_REACTIVATED`, `source_version` (§8.1) | No generic webhook API. Push requires BP `Orchestration Service` / `Integration` step (or up-to-15-min delayed BP status-change orchestration on `Rescind`/`Cancel`/`Correct`). | Simulator must decide whether outbound webhook comes from a simulated Orchestration/Integration adapter (`WD-OQ-005`). |
| **Effective Time `T0`** | Exact UTC `effective_at` + `effective_timezone` (e.g., `18:00 IST` / `12:30Z`) (§8.1, §15.1) | `Termination_Date` is `YYYY-MM-DD` (last day of employment); status flips at `00:00:01` next day in worker's timezone. SOAP datetimes use Pacific Time. | Explicit conversion/cutoff policy needed to map Workday date-only terminations vs emergency exact-instant exits to `T0` (`WD-OQ-012`). |
| **Workday Account Disable** | Focuses on downstream app accounts; non-assumption in Phase 0 | Termination does **not** auto-disable Workday login unless `Terminate User Account` step is configured or `Update_Workday_Account` is called (`SRC-WD-005`). | Simulator should model `WorkdayAccount` independently from `Worker.Active` and allow configurable BP `Terminate User Account` step. |
| **Pending HR Tasks & Approvals** | Activity `34`: Reassign HR approvals and reporting responsibilities | `GET /workers/{id}/inboxTasks` is self-only (`SRC-WD-042`), while `businessProcess/v1` `GET /events?worker=...` + `/inProgressSteps` + `POST /eventSteps/{ID}/reassign` (and SOAP `Reassign_Business_Process_Step`) handle reassignment; `Assign_Roles` handles org manager role changes. | Both REST & SOAP support step reassignment, subject to BP security policy and role eligibility. |
| **Rehire / Reactivation** | `EMPLOYMENT_REACTIVATED` event; Scenario `T06` rehire before `T0` | No `Reactivate Employment` BP; uses `Rescind_Business_Process` (for completed termination) or `Hire_Employee` (rehire with `Former_Worker` / existing pre-hire, retaining `Employee_ID`). | Simulator should implement Rescind + Rehire (`Hire_Employee`) cleanly. |

---

## 3. Official Documentation Gated / Unavailable in Public Research
The following official resources returned login redirects (`OFFICIAL_GATED`) during Phase 1:
- `SRC-WD-046`: *Administrator Guide: Setup Considerations: Configurable Security* (`hvd1584721688659.html`)
- `SRC-WD-047`: *Administrator Guide: Register API Clients for Integrations* (`dan1370797831458.html`)
- `SRC-WD-048`: *Administrator Guide: Integration Security in Workday* (`dan1370797415412.html`)
- `SRC-WD-049`: *Administrator Guide: Edit Business Process Security Policies* (`dan1370796362110.html`)
- `SRC-WD-050`: *Community: API Authentication Methods* (`api-authentication-methods.html`)
- `SRC-WD-051`: *Community: Constrained Security Support by Selected Operations* (`constrained-security-support-by-selected-operations.html`)

**Impact**: Core API protocols, schemas, and security concepts are already verified via `developer.workday.com` and `v47.1` WSDLs/OAS3 specs; however, verifying the exact constrained-security matrix per SOAP operation (`SRC-WD-051`) or exact tenant security domain names for `Terminate_Employee` requires Workday Community/tenant access.

---

## 4. Next Steps (Phase 2)
1. Inspect AutomationEdge (`ARC 6.5-R4.7` or target version) Workday connector/plugin capabilities (`WD-OQ-011`).
2. Establish Microsoft Entra ID vs Workday integration boundaries (`kb/09_automationedge_and_entra_boundaries.md`).
3. Freeze simulator API strategy (`WD-OQ-001` — native Workday SOAP/REST vs SupportFlo canonical `/v1/workday/...` vs dual-surface), `T0` mapping (`WD-OQ-012`), and tech stack/ports (`WD-OQ-017`).
