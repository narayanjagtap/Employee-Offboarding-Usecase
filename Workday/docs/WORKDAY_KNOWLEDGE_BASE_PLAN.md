# Workday Simulator — Technical Knowledge Base Plan

- **Project**: Workday Simulator for SupportFlo Enterprise Employee Offboarding
- **Lifecycle Status**: Phase 0 Complete | Phase 1 Complete *(subject to `OFFICIAL_GATED` Resource Center docs `SRC-WD-046`–`051` and tenant-specific limitations)* | Official Reference Library Organized | **Phase 2 Complete with Documented Limitations — Ready for Stage 02** *(External Reference Libraries `SRC-AE-*` / `SRC-MSFT-*` Organized)* | Simulator Implementation Not Started
- **Last Updated**: 2026-12-14

---

## 1. Original Baseline Assets & Preservation Policy

Initial files present under `D:\z_OtherProjects\Z_Simulators\Workday\` prior to Phase 1 research (preserved intact):

- `Workday/md` — Pre-existing placeholder file (preserved untouched).
- `Workday/docs/source/SupportFlo_Enterprise_Offboarding_Prototype_Design.md` — Primary SupportFlo use-case specification (preserved untouched).
- `Workday/docs/Official documentation links/` — Pre-existing directory, now populated as the permanent categorized official Workday reference library (`README.md`, `WORKDAY_OFFICIAL_SOURCE_CATALOG.json`, `01_`–`09_*.md`, and `specifications/`).

---

## 2. Current Documentation & Knowledge Base Hierarchy

All governance matrices and registers sit at `Workday/docs/`, verified technical syntheses live in `Workday/docs/kb/`, and the categorized source library + archived specifications live in `Workday/docs/Official documentation links/`:

```text
Workday/
├── md                                              # Existing (untouched)
└── docs/
    ├── WORKDAY_PROJECT_BASELINE.md                 # Phase 0 baseline
    ├── WORKDAY_RESEARCH_REGISTER.md                # Canonical official source register (SRC-WD-001 to SRC-WD-074)
    ├── WORKDAY_OPEN_QUESTIONS.md                   # Open questions & blockers (WD-OQ-001 to WD-OQ-017)
    ├── WORKDAY_KNOWLEDGE_BASE_PLAN.md              # KB & documentation architecture plan (this file)
    ├── WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md  # SupportFlo requirement-to-evidence traceability matrix
    ├── WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md # Phase 2 Workday x AutomationEdge step/auth compatibility matrix
    ├── WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md # Phase 2 four-system responsibility & sequence flows
    ├── WORKDAY_PHASE2_DECISION_REGISTER.md         # Stage 02 architecture decision candidates (WD-DEC-001 to 008)
    ├── WORKDAY_PHASE2_READINESS_REPORT.md          # Phase 2 exit audit & Stage 02 readiness decision
    ├── Official documentation links/               # Permanent categorized official Workday reference library
    │   ├── README.md                               # Library navigation & Mandatory Future Verification Policy
    │   ├── WORKDAY_OFFICIAL_SOURCE_CATALOG.json    # Machine-readable catalog of all 74 official sources + specs
    │   ├── 01_Workday_Platform_and_HCM.md          # Platform fundamentals, tenants, IDs, Sup Orgs
    │   ├── 02_Worker_Lifecycle_and_Termination.md  # Lifecycle, Change Job, Termination & BP templates
    │   ├── 03_Workday_REST_API_Documentation.md    # REST catalogs, OAS3 specs, fundamentals, Workers/Person
    │   ├── 04_Workday_SOAP_API_Documentation.md    # SOAP catalogs, best practices, v47.1 WSDLs & operations
    │   ├── 05_Authentication_and_Security.md       # OAuth 2.0, ISUs, REST/SOAP security, gated Admin references
    │   ├── 06_Business_Process_and_Orchestrate.md  # BP framework, events/eventSteps REST, Orchestrate triggers
    │   ├── 07_WQL_RaaS_and_Integrations.md         # WQL, RaaS, Orchestrate outbound integrations
    │   ├── 08_API_Versioning_Errors_and_Bulk.md    # Headers, pagination, S1-S38 errors, timezones, Batch/Import
    │   ├── 09_Tenant_Configuration_and_Security.md # Extend/tenant limits, security groups & config reports
    │   └── specifications/                         # SHA-256 archived machine-readable OAS3/Swagger & v47.1 WSDLs
    │       ├── MANIFEST.md                         # Retrieval dates, source IDs, versions, SHA-256 checksums
    │       ├── rest/                               # services_oas3.json + 10 offboarding REST OAS3 specs
    │       └── soap/                               # soap_services.json, soap_versions.json & 6 v47.1 WSDLs (+embedded XSDs)
    ├── External documentation links/               # Phase 2 external libraries (strictly separated namespaces)
    │   ├── AutomationEdge/                         # SRC-AE-001 to SRC-AE-028 (README, JSON catalog, 01_-07_*.md)
    │   └── Microsoft_Entra/                        # SRC-MSFT-001 to SRC-MSFT-008 (README, JSON catalog, 01_-04_*.md)
    ├── source/
    │   └── SupportFlo_Enterprise_Offboarding_Prototype_Design.md
    └── kb/                                         # Populated Phase 1 & Phase 2 KB + Capability Matrix
        ├── 01_platform_and_hcm_architecture.md     # Categories 1, 2
        ├── 02_worker_lifecycle_and_data_model.md   # Categories 3, 6
        ├── 03_hire_change_termination_rescind.md   # Categories 4, 5
        ├── 04_workday_rest_apis.md                 # Category 7
        ├── 05_workday_soap_web_services.md         # Category 8
        ├── 06_auth_security_domains_and_bp.md      # Categories 9, 10, 11
        ├── 07_integrations_raas_and_wql.md         # Categories 12, 13
        ├── 08_versioning_errors_and_validation.md  # Categories 14, 15
        ├── 09_automationedge_and_entra_boundaries.md # Phase 2 Complete (Categories 16, 17)
        ├── 10_tenant_dependencies_and_parity.md    # Category 18 (+ cross-refs to 19, 20)
        └── WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md # Phase 1 mandatory REST/SOAP/WQL/RaaS/Orchestrate matrix
```

---

## 3. Research Categories Mapping (All 20 Required Categories)

| # | Knowledge Base Category | Target File / Location | Phase & Status | Primary Verified Official Sources |
|---|---|---|---|---|
| 1 | Workday platform fundamentals | `kb/01_platform_and_hcm_architecture.md` | Phase 1 — **Complete** | `SRC-WD-001`, `SRC-WD-004`, `SRC-WD-006`, `SRC-WD-040` |
| 2 | Workday HCM architecture | `kb/01_platform_and_hcm_architecture.md` | Phase 1 — **Complete** | `SRC-WD-005`, `SRC-WD-040`, `SRC-WD-071` |
| 3 | Worker and employee lifecycle | `kb/02_worker_lifecycle_and_data_model.md` | Phase 1 — **Complete** | `SRC-WD-005`, `SRC-WD-007` (`staffing_v7`, `common_v1`), `SRC-WD-044` |
| 4 | Hire, change job, termination and rescind/correct processes | `kb/03_hire_change_termination_rescind.md` | Phase 1 — **Complete** | `SRC-WD-005`, `SRC-WD-043`, `SRC-WD-044`, `SRC-WD-045`, `SRC-WD-054`, `SRC-WD-074` |
| 5 | Termination business process configuration | `kb/03_hire_change_termination_rescind.md` | Phase 1 — **Complete** *(tenant steps noted)* | `SRC-WD-005`, `SRC-WD-040`, `SRC-WD-044`, `SRC-WD-058` |
| 6 | Worker and employment data model | `kb/02_worker_lifecycle_and_data_model.md` | Phase 1 — **Complete** | `SRC-WD-007` (`staffing_v7`, `common_v1`), `SRC-WD-031`, `SRC-WD-037`, `SRC-WD-044` |
| 7 | Workday REST APIs | `kb/04_workday_rest_apis.md` | Phase 1 — **Complete** | `SRC-WD-003`, `SRC-WD-007` (`services_oas3.json`), `SRC-WD-011`, `SRC-WD-023`, `SRC-WD-024` |
| 8 | Workday SOAP / Web Services | `kb/05_workday_soap_web_services.md` | Phase 1 — **Complete** | `SRC-WD-006`, `SRC-WD-008`, `SRC-WD-009`, `SRC-WD-020`, `SRC-WD-044`, `SRC-WD-045`, `SRC-WD-072` |
| 9 | Authentication and authorization | `kb/06_auth_security_domains_and_bp.md` | Phase 1 — **Complete** *(gated admin docs noted)* | `SRC-WD-012`, `SRC-WD-019`, `SRC-WD-026`, `SRC-WD-027`, `SRC-WD-047`, `SRC-WD-050` |
| 10 | Security domains and security groups | `kb/06_auth_security_domains_and_bp.md` | Phase 1 — **Complete** *(gated admin docs noted)* | `SRC-WD-013`, `SRC-WD-032`, `SRC-WD-036`, `SRC-WD-046`, `SRC-WD-048`, `SRC-WD-051` |
| 11 | Business process security and approvals | `kb/06_auth_security_domains_and_bp.md` | Phase 1 — **Complete** *(gated admin docs noted)* | `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-043`, `SRC-WD-049`, `SRC-WD-055`, `SRC-WD-056` |
| 12 | Workday integrations and integration patterns | `kb/07_integrations_raas_and_wql.md` | Phase 1 — **Complete** | `SRC-WD-017`, `SRC-WD-018`, `SRC-WD-022`, `SRC-WD-038`, `SRC-WD-063`, `SRC-WD-069` |
| 13 | Reports-as-a-Service (RaaS) and WQL | `kb/07_integrations_raas_and_wql.md` | Phase 1 — **Complete** | `SRC-WD-015`, `SRC-WD-016`, `SRC-WD-021`, `SRC-WD-028`, `SRC-WD-059`, `SRC-WD-060`, `SRC-WD-061` |
| 14 | API versioning and release management | `kb/08_versioning_errors_and_validation.md` | Phase 1 — **Complete** | `SRC-WD-009`, `SRC-WD-011`, `SRC-WD-030`, `SRC-WD-044`, `SRC-WD-064` |
| 15 | Errors, validation and exception handling | `kb/08_versioning_errors_and_validation.md` | Phase 1 — **Complete** | `SRC-WD-025`, `SRC-WD-033`, `SRC-WD-039`, `SRC-WD-052`, `SRC-WD-053`, `SRC-WD-073` |
| 16 | AutomationEdge integration requirements | `kb/09_automationedge_and_entra_boundaries.md` + `WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md` | Phase 2 — **Complete** *(AE Server REST gated caveat)* | `SRC-AE-001`–`028` (`External documentation links/AutomationEdge/`) |
| 17 | Microsoft Entra ID integration boundaries | `kb/09_automationedge_and_entra_boundaries.md` + `WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md` | Phase 2 — **Complete** | `SRC-MSFT-001`–`008` (`External documentation links/Microsoft_Entra/`) |
| 18 | Tenant-specific configuration and dependencies | `kb/10_tenant_dependencies_and_parity.md` | Phase 1 Complete / Phase 2 Profile Pending | `SRC-WD-032`, `SRC-WD-040`, `SRC-WD-046`–`051`, `SRC-WD-070` |
| 19 | Official documentation source register | `WORKDAY_RESEARCH_REGISTER.md` + `Official documentation links/` | Maintained Phases 0–2 | `SRC-WD-001`–`SRC-WD-074` |
| 20 | Open questions and implementation blockers | `WORKDAY_OPEN_QUESTIONS.md` | Maintained Phases 0–2 | `WD-OQ-001`–`WD-OQ-017` |

---

## 4. Documentation Standards

1. **Evidence Tagging**: Every technical assertion in `kb/` documents must cite a Source ID (`SRC-WD-XXX`) from [WORKDAY_RESEARCH_REGISTER.md](./WORKDAY_RESEARCH_REGISTER.md) and carry an explicit verification status (`OFFICIAL_PUBLIC_VERIFIED`, `OFFICIAL_GATED`, `OFFICIAL_TENANT_SPECIFIC`, `OFFICIAL_REFERENCE_ONLY`, `SECONDARY_CONTEXT_ONLY`, `UNVERIFIED`, or `NOT_FOUND`).
2. **Three-Way Separation**: Every `kb/` document must explicitly separate:
   - **Verified Workday Platform Behavior** (proven from official Workday docs/specs).
   - **Tenant-Configurable / Environment-Dependent Behavior** (varies by tenant setup).
   - **SupportFlo Prototype / Simulator Design Requirement** (canonical demo contract from `SupportFlo_Enterprise_Offboarding_Prototype_Design.md`).
3. **Markdown-First Retrieval for `developer.workday.com`**: Always fetch `https://developer.workday.com/doc/{docId}.md` and official JSON/text specifications from `llms.txt`, rather than SPA HTML shells.
4. **No Invented Contracts**: Do not fabricate Workday URLs, WSDL operations, REST schemas, security domain names, or error codes. Record `OFFICIAL_GATED` or `NOT_FOUND` whenever documentation is inaccessible or absent.
5. **No Premature Closure**: Keep questions open in [WORKDAY_OPEN_QUESTIONS.md](./WORKDAY_OPEN_QUESTIONS.md) until directly evidenced.

---

## 5. Phase Progression & Completion Criteria

- **Phase 0 (Completed)**: Baseline established (`WORKDAY_PROJECT_BASELINE.md`), source register & verification rules created (`WORKDAY_RESEARCH_REGISTER.md`), open questions cataloged (`WORKDAY_OPEN_QUESTIONS.md`), KB structure planned (`WORKDAY_KNOWLEDGE_BASE_PLAN.md`).
- **Phase 1 & Reference Library (Completed 2026-12-14)**:
  - Inspected `services_oas3.json`, 10 offboarding OpenAPI 3 JSONs, `soap_services.json`, `soap_versions.json`, 6 production `v47.1` WSDLs/embedded XSDs, and 74 official Workday sources (`SRC-WD-001`–`074`).
  - Populated `kb/01`–`kb/08`, `kb/10`, and `kb/WORKDAY_OFFBOARDING_API_CAPABILITY_MATRIX.md`.
  - Organized permanent [`Official documentation links/`](./Official%20documentation%20links/README.md) library (`01_`–`09_*.md`, `WORKDAY_OFFICIAL_SOURCE_CATALOG.json`, `specifications/` SHA-256 archive) and created [`WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md`](./WORKDAY_FEATURE_EVIDENCE_TRACEABILITY_MATRIX.md).
- **Phase 2 (Completed with Documented Limitations 2026-12-14)**:
  - Verified local AutomationEdge `8.5.0`/`8.4.0` Process Studios, Runtime Agents (`8.5.0 Build 12`), JARs, `1,748` public `docs.automationedge.com` URLs (`SRC-AE-001`–`028`), and Microsoft Entra Workday provisioning documentation (`SRC-MSFT-001`–`008`).
  - Populated `External documentation links/AutomationEdge/` & `Microsoft_Entra/`, `kb/09_automationedge_and_entra_boundaries.md`, `WORKDAY_AUTOMATIONEDGE_COMPATIBILITY_MATRIX.md`, `WORKDAY_CROSS_SYSTEM_BOUNDARY_AND_DATA_FLOW.md`, `WORKDAY_PHASE2_DECISION_REGISTER.md`, and `WORKDAY_PHASE2_READINESS_REPORT.md`.
  - Resolved `WD-OQ-011` (`NOT_FOUND_AFTER_RESEARCH` for dedicated Workday connector; verified generic synced REST/JSON + workaround SOAP baseline) and prepared `WD-DEC-001`–`008` for **Stage 02 Design & Contract Freeze** approval.
