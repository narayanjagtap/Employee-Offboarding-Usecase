# Open Questions and Assumptions

## 1. Open questions (carried from Stage 01, updated)
| ID | Question | Impact | Status |
|---|---|---|---|
| OQ-01 | Real India payroll partner and its API | partner adapter is simulated | UNVERIFIED |
| OQ-02 | Is the On Demand Event callable via a Workday web service? | AE could not trigger native final pay directly | UNVERIFIED |
| OQ-03 | Workday REST payroll paths | not emulated | UNVERIFIED |
| OQ-04 | AE Server / agent / credential store for live runs | live integration **BLOCKED** | OPEN |
| OQ-05 | Completion pushed (callback to SupportFlo) vs polled by AE | both supported | ASSUMED |
| OQ-06 | Tenant End Payroll Inputs autocomplete setting | approval on by default | ASSUMED |
| OQ-07 | CAN/FRA/GBR/AUS/IE rules | not modelled | NOT MODELLED |
| OQ-08 | Enterprise list of mandatory obligations | seeded examples | ASSUMED |
| OQ-09 | PostgreSQL for shared environments | not executed on PostgreSQL | ASSUMED |

## 2. Assumptions
| ID | Assumption | Evidence status |
|---|---|---|
| AS-01 | Canonical `/v1/finance/...` API is acceptable to SupportFlo (spec §14.3) | VERIFIED (spec) |
| AS-02 | Three clearance approvals (payroll, finance, HR) are required for both profiles | ASSUMED (enterprise policy) |
| AS-03 | Finance approval requires mandatory obligations resolved first | ASSUMED (policy) |
| AS-04 | A payroll reviewer reviews the On Demand calculation | PARTIALLY VERIFIED (Workday step exists; role assignment tenant-specific) |
| AS-05 | A completion source is a client bound to one source code with its own HMAC key | ASSUMED (SupportFlo §12.3 security) |
| AS-06 | Synthetic final-pay amounts come from fixtures, never calculated | NOT APPLICABLE to Workday; simulator decision |
| AS-07 | Default end-date rule = later of pay-through and last completed period | VERIFIED (EV-03) |
| AS-08 | Partner inputs end when the partner processes the final pay (job carries `inputs_to_stop`) | ASSUMED |
| AS-09 | SQLite with serialised writers is sufficient for simulator load | ASSUMED (tested with 8 concurrent writers) |

## 3. Limitations
- Live AutomationEdge execution not performed (BLOCKED).
- Only US-native and IN-partner profiles; no tax/statutory logic; no payment, payslip or bank output.
- Admin `advance` stands in for the real payroll settlement run and partner processing.
- UI is an admin/testing console, not a product UI; it does not imitate Workday screens.
