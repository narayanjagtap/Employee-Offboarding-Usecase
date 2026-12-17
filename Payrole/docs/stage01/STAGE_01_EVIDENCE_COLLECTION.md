# Stage 01 — Evidence Collection Register

Every compatibility claim in this project points to one of the evidence items below.

| ID | Evidence | Type | Location / source | Status |
|---|---|---|---|---|
| EV-01 | Workday public SOAP API reference (55 services, v47.1) | Official web page | `community.workday.com/.../productionapi/index.html` | VERIFIED |
| EV-02 | `Terminate_Employee` operation (`Pay_Through_Date` defaults to termination date) | Official web page | `productionapi/Staffing/v47.1/Terminate_Employee.html` | VERIFIED |
| EV-03 | End Payroll Inputs setup (eligibility, default end date, approval, Requires Re-calculation) | Official admin guide | doc.workday.com `/admin-guide/en-us/payroll/payroll-input/uah1611879494337.html` | VERIFIED |
| EV-04 | On Demand payments for termination (USA): review approve/deny, current-period rule, no cancel before review | Official admin guide | doc.workday.com "Concept: Decentralized Processing for On-Demand Payments (USA)" | VERIFIED |
| EV-05 | Native payroll countries (AUS, CAN, FRA, UK/IE, USA); others via connectors/partners | Official admin guide + product page | doc.workday.com "Payroll Global Deployment"; workday.com payroll overview | VERIFIED |
| EV-06 | Payroll / Payroll_Interface / Compensation operation lists | Official API reference | `productionapi/Payroll`, `Payroll_Interface`, `Compensation` | VERIFIED |
| EV-07 | `Settlement_Services` is banking settlement | Official API reference | `productionapi/Settlement_Services/v47.1` | VERIFIED (NOT APPLICABLE to scope) |
| EV-08 | Workday REST payroll resources | Third-party only | Ballerina / CData pages | PARTIALLY VERIFIED; exact paths UNVERIFIED |
| EV-09 | SupportFlo specification §11.2 (result envelope), §12.3 (callback contract), §14.3 (canonical simulator APIs, no vendor contract reproduction), finance tool `finance.initiate_clearance` | Project specification | SupportFlo spec (workspace) | VERIFIED |
| EV-10 | Process Studio 8.5.0 install, ARC plugin present, no Workday plugin | Local inspection | `D:\Applications\Process-Studio-NARAYAN_JAGTAP\process-studio` | VERIFIED |
| EV-11 | No AE Server, agents stopped | Local inspection | `D:\Applications\Agent`, sibling evidence re-checked | VERIFIED |
| EV-12 | Pan headless runner disabled | Command output | `STAGE_01_AUTOMATIONEDGE_RESEARCH.md` §3 | VERIFIED |
| EV-13 | Simulator automated tests: 53/53 passed | Test run | `docs/evidence/pytest_run.txt` | VERIFIED |
| EV-14 | Newman E2E against Docker container: 49 requests, 89/89 assertions passed | Test run | `docs/evidence/newman_run_1.txt` | VERIFIED |
| EV-15 | Container restart keeps state (and issued token) | Test run | `docs/evidence/docker_restart_persistence.txt` | VERIFIED |
| EV-16 | 12-screen UI exercised in headless Edge, all screens and case tabs render | Browser run + screenshots | `docs/evidence/ui_browser_check.txt`, `docs/evidence/ui/*.png` | VERIFIED |
| EV-17 | ARC workflow validator-clean (0 errors, 0 warnings); its requests accepted by the simulator | Validator + replay | `automationedge/Payroll_Clearance_Sim_Integration/` | VERIFIED (configuration); live run BLOCKED |
| EV-18 | Alembic schema equals ORM models (26 tables, empty autogenerate diff) | Command output | `docs/TESTING_AND_VERIFICATION_REPORT.md` §6 | VERIFIED |

Evidence files contain no secrets: tokens are never printed, and the Newman output shows the dev placeholder secrets only as environment variable names.
