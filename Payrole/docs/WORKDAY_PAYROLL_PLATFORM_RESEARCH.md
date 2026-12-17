# Workday Payroll Platform Research (release summary)

Full research with sources: `docs/stage01/STAGE_01_WORKDAY_PAYROLL_RESEARCH.md`. This summary states what the simulator does with each finding.

## 1. What is reproduced (behaviour, with evidence)

| Workday behaviour | Evidence | Where in simulator |
|---|---|---|
| Payroll is a separate product area from HCM; termination is an HCM business process | VERIFIED (API index) | separate `terminations` (HR feed) and payroll tables |
| `Pay_Through_Date` and `Last_Day_of_Work` default to the termination date | VERIFIED (Terminate_Employee) | `references.apply_hr_event` |
| End Payroll Inputs is a Termination subprocess; ends ongoing inputs that started on/before the termination date and extend past the current period end | VERIFIED | `cases.is_eligible` |
| Default end date = later of pay-through date and last completed period end (or termination date by setting) | VERIFIED | `cases.proposed_end_date`, profile `end_date_rule` |
| Approval step unless autocomplete ("Review End Payroll Inputs by Worker") | VERIFIED | approval type `PAYROLL_INPUT_END`, profile `end_inputs_autocomplete` |
| Pay results become "Requires Re-calculation" after End Payroll Inputs completes or is rescinded | VERIFIED | `pay_results.status = REQUIRES_RECALCULATION` |
| On Demand Event (USA): On Demand Information for Termination → off-cycle calculation → Review On Demand Calculation; approve = Completed, deny = In Progress | VERIFIED | `final_pay` NATIVE_ON_DEMAND + `FINAL_PAY_RESULT` approval |
| Termination date must be within current processing period; cannot cancel before review completes; settlement still required | VERIFIED | `ON_DEMAND_PERIOD_RULE`, cancel guard, `AWAITING_SETTLEMENT` |
| Native payroll countries AUS, CAN, FRA, UK/IE, USA; others via third-party/partner payroll | VERIFIED | profiles `US-NATIVE`, `IN-PARTNER`; no profile for BR |

## 2. What is deliberately NOT reproduced
- Any Workday SOAP/REST endpoint, operation name or payload (`Submit_Payroll_Input`, `Put_Payroll_Off-cycle_Payment`, `Get_Payroll_Results`, Payroll_Interface …). They are documented as research only.
- `Settlement_Services` (banking settlement — NOT APPLICABLE).
- Tax, statutory, gross-to-net or net-pay calculation; amounts are synthetic fixtures labelled `SYNTHETIC_FIXTURE` / `SYNTHETIC_PROVIDER_FIXTURE` and `is_native_workday_calculation: false`.
- Payments, bank files, payslips.
- Country details for CAN/FRA/GBR/AUS/IE (native but not modelled).

## 3. Native vs external partner distinction
| Aspect | US-NATIVE (`NATIVE_WORKDAY`) | IN-PARTNER (`EXTERNAL_PARTNER`) |
|---|---|---|
| Input source | `WORKDAY_NATIVE` | `EXTERNAL_PROVIDER` |
| Input ending | End Payroll Inputs (proposed → reviewed → applied) | Instruction carried in the provider job; simulator does not edit partner inputs |
| Final pay | On Demand Event with result review | Partner job (ACCEPTED → PROCESSING → COMPLETED/FAILED) |
| Completion source | `WORKDAY-NATIVE-PAYROLL` (settlement run) | `SIM-PAYPARTNER-IN` |
| Independent read-back | native pay result settled with matching references | provider adapter job status + references |

## 4. Unverified items (kept out of claims)
REST payroll paths, On Demand Event API exposure, generic payroll approval chains, India partner identity/API, concurrent-employment specifics. See `OPEN_QUESTIONS_AND_ASSUMPTIONS.md`.
