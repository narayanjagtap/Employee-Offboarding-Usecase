# Stage 01 — Open Questions

| ID | Question | Why it matters | Current handling | Status |
|---|---|---|---|---|
| OQ-01 | Which payroll partner serves India in the target tenant, and what is its real API? | Partner contract cannot be invented | Simulated partner adapter `SIM-PAYPARTNER-IN` behind a clearly labelled boundary | UNVERIFIED |
| OQ-02 | Is the Workday On Demand Event reachable through any web-service operation? | Determines whether AE could trigger it | Modelled as a behaviour behind the canonical `final-pay` operation; no Workday operation claimed | UNVERIFIED |
| OQ-03 | Exact Workday REST payroll resource paths | Only third-party descriptions exist | Not emulated | UNVERIFIED |
| OQ-04 | Which AutomationEdge Server and credential store will run the finance workflows? | Needed for live Phase 8B | Live integration BLOCKED | OPEN |
| OQ-05 | Will settlement completion be pushed to SupportFlo (callback) or polled by AE? | AE has no inbound listener | Both supported: signed callback endpoint plus `GET /v1/operations/{id}` and `verify` | ASSUMED |
| OQ-06 | Tenant approval chain for End Payroll Inputs (autocomplete on/off) | Workday behaviour is configurable | Approval step on by default (profile flag `end_inputs_autocomplete=false`) | ASSUMED |
| OQ-07 | Country rules for CA, FR, GB, AU, IE final pay | Native but different details | Not seeded; such employments get `PAYROLL_PROFILE_NOT_CONFIGURED` | NOT MODELLED |
| OQ-08 | Required obligation types per enterprise policy (loans, advances, assets, statutory) | Mandatory-item list is policy | Seeded examples; obligations carry a `mandatory` flag | ASSUMED |
| OQ-09 | Should the simulator run on PostgreSQL in shared environments? | Concurrency at scale | SQLite with serialised writers; code written for PostgreSQL row locks, not executed on PostgreSQL | ASSUMED |
