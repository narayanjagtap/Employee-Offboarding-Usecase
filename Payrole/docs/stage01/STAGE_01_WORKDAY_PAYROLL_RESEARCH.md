# Stage 01 — Phase 1: Original Workday Payroll Platform Research

Research date: 2026-12-14. Method: fetched public official Workday sources (Workday Community public SOAP API reference `productionapi`, `doc.workday.com` admin guide pages that are publicly readable, `developer.workday.com`, `workday.com` product pages). The Workday SOAP service catalogue archived in the sibling `Workday/docs/Official documentation links/specifications/soap/soap_services.json` (v40.1) was used as a cross-check.

Evidence labels: **VERIFIED** (read on an official fetched page), **PARTIALLY VERIFIED** (search snippet / secondary source), **UNVERIFIED** (could not be confirmed), **NOT APPLICABLE**.

`PAPI/` = `https://community.workday.com/sites/default/files/file-hosting/productionapi/`

---

## 1. Workday HCM, Payroll and payroll partners (A)

| Finding | Evidence | Source |
|---|---|---|
| Workday HCM owns worker, employment (position/job) and termination business processes; payroll is a separate product area (`Payroll` web service). | VERIFIED | `PAPI/index.html` (55 services at v47.1, incl. Staffing, Human_Resources, Compensation, Payroll, Payroll_AUS/CAN/FRA/GBR, Payroll_Interface, Settlement_Services) |
| Native Workday Payroll: "Workday provides payroll software for Australia, Canada, France, the UK, and the U.S."; a table on the same page also lists Ireland. Other countries: "you can use Workday third-party payroll connectors". | VERIFIED | doc.workday.com admin guide "Setup Considerations: Payroll Global Deployment" (`/admin-guide/en-us/payroll/payroll-considerations/dwn1595352231356.html`) |
| Workday marketing (India site) lists native payroll for AUS, CAN, FRA, UK & Ireland, US; 60+ countries via "Workday Payroll provided by Strada"; 180+ via partners. India is not named as native. | VERIFIED | `workday.com/en-in/products/payroll/overview.html` |
| **India is NOT native Workday Payroll**; India payroll is performed by a third-party/partner payroll provider integrated via connectors. The specific partner is tenant-dependent. | VERIFIED (by omission) / partner UNVERIFIED | as above |
| Third-party payroll integrations: Payroll Interface (PI, built on `Get_Payees`, top-of-stack) and Payroll Effective Change Interface (PECI, effective-stack, recommended). | VERIFIED | doc.workday.com education "Overview of Third-Party Payroll" (Global Payroll Connect course) |
| Product naming "Cloud Connect for Third-Party Payroll" / "Global Payroll Connect" / "Global Payroll Platform" varies across pages. | PARTIALLY VERIFIED | workday.com datasheets/blog snippets |

**Consequence for the simulator:** the payroll model is a per-country *profile*. `NATIVE_WORKDAY` profiles (e.g. US) may expose native-payroll behaviours; `EXTERNAL_PARTNER` profiles (e.g. IN) route payroll processing to an external provider adapter, and the simulator never claims Workday calculated those results.

## 2. Termination-related payroll functionality (B, E)

### 2.1 Terminate_Employee (Staffing) — payroll-relevant fields — VERIFIED
`PAPI/Staffing/v47.1/Terminate_Employee.html`: `Terminate_Employee_Data` → `Employee_Reference` [1..1], `Termination_Date` [1..1], `Terminate_Event_Data` → `Last_Day_of_Work` [0..1] (defaults to termination date), `Primary_Reason_Reference` [1..1], **`Pay_Through_Date` [0..1] (defaults to termination date)**, `Regrettable_Reference`, `Close_Position`, `Resignation_Date`, `Notification_Date`, … Response returns `Event_Reference`. No `Get_Terminations` operation exists.

### 2.2 End Payroll Inputs business process — VERIFIED
doc.workday.com "Steps: Set Up End Payroll Inputs for Terminated Workers" (`/admin-guide/en-us/payroll/payroll-input/uah1611879494337.html`):
- Added as a **subprocess of the Termination business process**.
- **Eligibility:** ends only payroll inputs that **extend past the current period end** and **started on or before the termination date**.
- **Default end date:** "Later of the pay through date and the end date of the worker's last completed period"; can be configured to use the termination date instead.
- **Approval:** an approval step applies unless "Enable Autocomplete" is set. Securable action steps include **Review End Payroll Inputs by Worker**, View All, Approve, Cancel, Deny.
- **Effect:** after completion **or rescind**, affected pay results are set to **"Requires Re-calculation"**.
- If no eligible inputs exist the process is skipped (PARTIALLY VERIFIED, search snippet).
- What "Review End Payroll Inputs by Worker" displays beyond being a securable step: UNVERIFIED.

### 2.3 On Demand Event / final pay (USA, decentralized) — VERIFIED (USA only)
doc.workday.com "Concept: Decentralized Processing for On-Demand Payments (USA)":
- The **On Demand Event** is configured as a subprocess of Termination so HR partners/managers can generate final payments.
- Steps: **On Demand Information for Termination** → off-cycle pay calculation runs → **Review On Demand Calculation**: *Approve* → pay result status **Completed** (payslip printable); *Deny* → result stays **In Progress** with a comment for payroll.
- Rules: **Termination Date must fall within the current processing period**; the payment **cannot be cancelled until the Review step is complete**; **payroll still has to do settlement**.

### 2.4 Pay for terminated workers — VERIFIED
doc.workday.com "Setup Considerations: Pay for Terminated Workers": pay-through dates after period end allowed for CAN, FRA, USA; for the US, business processes can be added to Termination to "Process final pay"; on-demand replacement payment can pay immediately for FRA, GBR, USA; run categories must include terminated workers (AUS, CAN, FRA, GBR, USA); suggested input end date is set in Edit Tenant Setup – Payroll; AUS maps termination reasons to ATO cessation types.

### 2.5 Behaviours that could NOT be verified (not implemented as Workday claims)
- Approval chain of a generic "Payroll Input" business process — UNVERIFIED.
- Whether On Demand Event is exposed through any web-service operation — UNVERIFIED.
- Termination subprocess ordering in general — UNVERIFIED (only End Payroll Inputs and On Demand Event placements confirmed).
- Concurrent-employment payroll handling specifics — UNVERIFIED (simulator enforces employment scoping as a SupportFlo rule, §15.4 of the spec).

## 3. Country-specific behaviour (C)

| Country | Native Workday Payroll | Termination final-pay path supported in simulator | Evidence |
|---|---|---|---|
| US | Yes | End Payroll Inputs + On Demand Event (`NATIVE_ON_DEMAND`) | VERIFIED |
| CA, FR, GB, AU, IE | Yes | Not seeded (country details differ; not modelled) | VERIFIED native; details NOT MODELLED |
| IN | **No** | External partner provider (`EXTERNAL_PROVIDER`) via adapter; no native End Payroll Inputs on partner-held inputs | VERIFIED (not native); partner UNVERIFIED |
| Other (e.g. BR) | No | No profile configured → capability unavailable (explicit error) | Simulator decision |

US On-Demand behaviour is **never** applied to IN or other countries (business rule 8).

## 4. Workday integration interfaces (D)

### 4.1 SOAP `Payroll` service (v45.0 operation list; v47.1 detail pages) — VERIFIED
| Operation | Purpose |
|---|---|
| `Submit_Payroll_Input` | Add/update Payroll Input data from external systems (`Ongoing_Input`, `Start_Date` [1..1], `End_Date` [0..1], `Earning_Reference`/`Deduction_Reference`, `Amount`, `Worker_Reference`, …) |
| `Get_Submit_Payroll_Inputs` | Retrieve Payroll Input data (no operation named `Get_Payroll_Inputs`) |
| `Import_Payroll_Input` | Bulk add/update |
| `Get_Payroll_Results` | Payroll results for workers/companies/pay calculations in a date range |
| `Get_Payroll_Payslips` | Payslips for an outsourced payment group generated by a settlement run |
| `Put_Payroll_Off-cycle_Payment` | Add/update off-cycle payments; `Result_Type_Reference` ManualPayment / **OnDemandPayment**; `On_Demand_Payment_Data`; no explicit "final pay" flag |
| `Get_Payroll_Off-cycle_Payments` | Returns manual and on-demand off-cycle payments |
| `Put_Run_Pay_Calculation` / `Get_Run_Pay_Calculation` | Initiate / read pay calculation background process |

No dedicated "end payroll input" web-service operation was found (ending via `End_Date` update is an inference — UNVERIFIED).

### 4.2 SOAP `Payroll_Interface` (v47.1) — VERIFIED
`Get_Payees`, `Get_External_Pay_Groups`/`Put_External_Pay_Group`, `Get/Put/Import_External_Payroll_Input`, `Get/Put_External_Payroll_Earning(s)`, `Get/Put_External_Payroll_Deduction(s)`, `Import_External_Payroll_Results`, `Put_External_Payroll_Actuals`, `Import_External_Payroll_Document`.

### 4.3 SOAP `Settlement_Services` (v47.1) — VERIFIED NOT APPLICABLE
Banking/financial settlement (`Submit_Settlement_Run`, `Get_Payments`, `Submit_Payment_Return`, …). **It is not employee final settlement** and is deliberately not modelled.

### 4.4 `Compensation` — `Request_One-Time_Payment` — VERIFIED
Requests a one-time payment via the Request One-Time Payment business process (`Employee_Reference`, `Effective_Date`, `One-Time_Payment_Sub_Data` with plan, `Amount`/`Percent`, `Scheduled_Payment_Date`). Simulator represents approved one-time items as `ONE_TIME` payroll inputs / references only.

### 4.5 REST — UNVERIFIED
The official REST directory is JavaScript-rendered and could not be read. Third-party sources (Ballerina `workday.payroll`, CData) describe a payroll REST v2 with `payrollInputs`, `payGroups`, `jobs` — PARTIALLY VERIFIED; exact paths UNVERIFIED. No public pay-results REST resource confirmed.

### 4.6 Authentication — VERIFIED
- SOAP: WS-Security UsernameToken (Integration System User), Authentication Service, or pre-emptive HTTP Basic (Workday Studio web service tester docs).
- REST: OAuth 2.0 client credentials via a registered API Client mapped to an ISU (`developer.workday.com/doc/vle1524593542839.md`).

## 5. Compatibility conclusion

No Workday-native payroll **wire protocol** is used by any AutomationEdge workflow in this workspace (see `STAGE_01_AUTOMATIONEDGE_RESEARCH.md`), and the SupportFlo specification (§14.3) explicitly requires canonical simulation APIs that "do not reproduce Workday … vendor API contracts". Therefore:

1. The simulator exposes a **SIMULATOR_SPECIFIC canonical REST API** (`/v1/finance/...`), labelled as such everywhere.
2. Workday-native **behaviours** above (End Payroll Inputs eligibility, default end date, approval, Requires Re-calculation, On Demand Event review approve/deny, current-period rule, no cancel before review, native-country restriction) are reproduced in the domain logic and cited per rule.
3. No Workday SOAP/REST endpoint is emulated, and no exact Workday API compatibility is claimed.
