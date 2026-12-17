"""Deterministic synthetic seed data and the 15 demonstration scenarios.

All people, IDs and amounts are fictional. Dates are derived from SIM DEMO_BASE_DATE (default 2026-12-11)
so no business rule depends on a hard-coded date or country.
"""

import calendar
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.security import hash_secret
from app.models import (AccessToken, ApiClient, ApprovalDecision, ApprovalRequest, CallbackEvent, ClearanceCase,
                        Employment, FaultRule, FinancialObligation, HrEvent, IdempotencyRecord, InputEndRequest,
                        ObligationAdjustment, OutboundWebhookAttempt, OutboundWebhookEvent, PayResult, PayrollInput,
                        PayrollProfile, ProcessingRequest, ProviderJob, RejectedCallback, Reviewer, SimState, Tenant,
                        Termination, VerificationRecord, Worker)
from app.services.auth import upsert_client
from app.services.common import audit, dumps, new_id

PARTNER_IN = "SIM-PAYPARTNER-IN"
NATIVE_SRC = "WORKDAY-NATIVE-PAYROLL"

SCENARIOS = [
    {"id": "S01", "title": "Normal employee exit (IN, external partner)", "worker_id": "EMP-1001",
     "employment_id": "EMPLOYMENT-1001-IN", "faults": []},
    {"id": "S02", "title": "Payroll inputs need review (US native End Payroll Inputs)", "worker_id": "EMP-1002",
     "employment_id": "EMPLOYMENT-1002-US", "faults": []},
    {"id": "S03", "title": "Outstanding financial dues (advance + expense)", "worker_id": "EMP-1003",
     "employment_id": "EMPLOYMENT-1003-IN", "faults": []},
    {"id": "S04", "title": "Final-pay approval pending (On Demand result under review)", "worker_id": "EMP-1004",
     "employment_id": "EMPLOYMENT-1004-US", "faults": []},
    {"id": "S05", "title": "Approval rejected", "worker_id": "EMP-1005", "employment_id": "EMPLOYMENT-1005-US", "faults": []},
    {"id": "S06", "title": "External payroll partner pending (no callback)", "worker_id": "EMP-1006",
     "employment_id": "EMPLOYMENT-1006-IN", "faults": []},
    {"id": "S07", "title": "Successful external completion", "worker_id": "EMP-1007",
     "employment_id": "EMPLOYMENT-1007-IN", "faults": []},
    {"id": "S08", "title": "Duplicate callback", "worker_id": "EMP-1007", "employment_id": "EMPLOYMENT-1007-IN", "faults": []},
    {"id": "S09", "title": "Invalid callback", "worker_id": "EMP-1006", "employment_id": "EMPLOYMENT-1006-IN", "faults": []},
    {"id": "S10", "title": "Termination changed before processing completes", "worker_id": "EMP-1010",
     "employment_id": "EMPLOYMENT-1010-US", "faults": []},
    {"id": "S11", "title": "Termination rescinded", "worker_id": "EMP-1011", "employment_id": "EMPLOYMENT-1011-IN", "faults": []},
    {"id": "S12", "title": "Unsupported payroll country / capability", "worker_id": "EMP-1012",
     "employment_id": "EMPLOYMENT-1012-BR", "faults": []},
    {"id": "S13", "title": "Multiple employments (scope to correct employment)", "worker_id": "EMP-1013",
     "employment_id": "EMPLOYMENT-1013-IN", "faults": []},
    {"id": "S14", "title": "External processing failure (timeout after accept, then reconcile)", "worker_id": "EMP-1014",
     "employment_id": "EMPLOYMENT-1014-IN",
     "faults": [{"operation": "provider.submit", "match_ref": "EMPLOYMENT-1014-IN", "mode": "TIMEOUT_AFTER_ACCEPT", "remaining": 1}]},
    {"id": "S15", "title": "Complete clearance report after independent verification", "worker_id": "EMP-1001",
     "employment_id": "EMPLOYMENT-1001-IN", "faults": []},
]


def base_date() -> date:
    return date.fromisoformat(get_settings().demo_base_date)


def periods(d: date) -> tuple[date, date, date]:
    start = d.replace(day=1)
    end = d.replace(day=calendar.monthrange(d.year, d.month)[1])
    return start, end, start - timedelta(days=1)


def _profiles(tenant_id: str) -> list[PayrollProfile]:
    return [
        PayrollProfile(id=new_id("PP"), tenant_id=tenant_id, code="US-NATIVE", country="US",
                       payroll_model="NATIVE_WORKDAY", provider_code=None, native_end_inputs=True,
                       end_inputs_autocomplete=False, end_date_rule="LATER_OF_PAY_THROUGH_AND_LAST_COMPLETED_PERIOD",
                       final_pay_modes="NATIVE_ON_DEMAND",
                       required_approvals="PAYROLL_CLEARANCE,FINANCE_CLEARANCE,HR_CLEARANCE",
                       final_pay_review_role="PAYROLL_REVIEWER",
                       notes="Workday Payroll (USA). End Payroll Inputs + On Demand Event termination subprocesses.",
                       evidence="VERIFIED: doc.workday.com End Payroll Inputs setup; Decentralized On-Demand Payments (USA)"),
        PayrollProfile(id=new_id("PP"), tenant_id=tenant_id, code="IN-PARTNER", country="IN",
                       payroll_model="EXTERNAL_PARTNER", provider_code=PARTNER_IN, native_end_inputs=False,
                       end_inputs_autocomplete=False, end_date_rule="LATER_OF_PAY_THROUGH_AND_LAST_COMPLETED_PERIOD",
                       final_pay_modes="EXTERNAL_PROVIDER",
                       required_approvals="PAYROLL_CLEARANCE,FINANCE_CLEARANCE,HR_CLEARANCE",
                       final_pay_review_role="PAYROLL_REVIEWER",
                       notes="India is not native Workday Payroll; payroll inputs and final settlement are held and "
                             "processed by a third-party partner (simulated adapter). Statutory items are references only.",
                       evidence="VERIFIED: Workday native payroll countries = AUS, CAN, FRA, UK/IE, US; partner UNVERIFIED"),
    ]


def _worker_fixtures(d: date) -> list[dict]:
    def term(days: int, ptd_days: int | None = None) -> dict:
        td = d + timedelta(days=days)
        return {"termination_date": td, "pay_through_date": d + timedelta(days=ptd_days) if ptd_days is not None else td}

    ext_inputs = [("ONGOING", "Special Allowance (synthetic)", "EARNING", 12000),
                  ("ONGOING", "Employee Loan EMI (synthetic)", "DEDUCTION", 3500),
                  ("ONE_TIME", "Leave Encashment reference (synthetic)", "EARNING", 18000)]
    us_inputs = [("ONGOING", "Car Allowance (synthetic)", "EARNING", 450),
                 ("ONGOING", "Retirement Contribution Deduction (synthetic)", "DEDUCTION", 300)]
    statutory = {"type": "STATUTORY_REFERENCE", "direction": "REFERENCE_ONLY",
                 "description": "Provident fund / statutory clearance reference (no calculation)", "amount": None}
    return [
        {"w": "EMP-1001", "name": "Asha Verma (synthetic)", "dept": "IT", "mgr": "MGR-1001",
         "emps": [{"e": "EMPLOYMENT-1001-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(5), "type": "Resignation",
                   "ext": ext_inputs, "obs": [statutory]}]},
        {"w": "EMP-1002", "name": "Daniel Brooks (synthetic)", "dept": "Finance", "mgr": "MGR-2001",
         "emps": [{"e": "EMPLOYMENT-1002-US", "c": "US", "p": "US-NATIVE", "cur": "USD", "t": term(7), "type": "Resignation",
                   "native": us_inputs + [("ONGOING", "Mobile Allowance ending mid-period (synthetic)", "EARNING", 50, -1),
                                           ("ONE_TIME", "Spot Award (synthetic)", "EARNING", 500)],
                   "results": True, "fp": {"gross": 6200.00, "net": 4710.50}}]},
        {"w": "EMP-1003", "name": "Ravi Kulkarni (synthetic)", "dept": "Sales", "mgr": "MGR-1003",
         "emps": [{"e": "EMPLOYMENT-1003-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(6), "type": "Resignation",
                   "ext": ext_inputs[:1], "obs": [
                       {"type": "ADVANCE", "direction": "RECOVERABLE_FROM_EMPLOYEE", "description": "Salary advance (synthetic)", "amount": 25000},
                       {"type": "EXPENSE_CLAIM", "direction": "PAYABLE_TO_EMPLOYEE", "description": "Travel expense claim (synthetic)", "amount": 4200},
                       statutory]}]},
        {"w": "EMP-1004", "name": "Megan Lee (synthetic)", "dept": "Operations", "mgr": "MGR-2004",
         "emps": [{"e": "EMPLOYMENT-1004-US", "c": "US", "p": "US-NATIVE", "cur": "USD", "t": term(9), "type": "Resignation",
                   "native": us_inputs[:1], "fp": {"gross": 5100.00, "net": 3890.25}}]},
        {"w": "EMP-1005", "name": "Carlos Diaz (synthetic)", "dept": "IT", "mgr": "MGR-2005",
         "emps": [{"e": "EMPLOYMENT-1005-US", "c": "US", "p": "US-NATIVE", "cur": "USD", "t": term(8), "type": "Involuntary",
                   "native": us_inputs[1:], "fp": {"gross": 4800.00, "net": 3600.00},
                   "obs": [{"type": "CORPORATE_CARD", "direction": "RECOVERABLE_FROM_EMPLOYEE",
                            "description": "Unreconciled corporate card balance (synthetic)", "amount": 320}]}]},
        {"w": "EMP-1006", "name": "Neha Iyer (synthetic)", "dept": "HR", "mgr": "MGR-1006",
         "emps": [{"e": "EMPLOYMENT-1006-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(4), "type": "Resignation",
                   "ext": ext_inputs[:2]}]},
        {"w": "EMP-1007", "name": "Vikram Shah (synthetic)", "dept": "IT", "mgr": "MGR-1007",
         "emps": [{"e": "EMPLOYMENT-1007-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(3), "type": "Resignation",
                   "ext": ext_inputs[:2]}]},
        {"w": "EMP-1009", "name": "Grace Kim (synthetic)", "dept": "Legal", "mgr": "MGR-2009",
         "emps": [{"e": "EMPLOYMENT-1009-US", "c": "US", "p": "US-NATIVE", "cur": "USD", "t": term(35), "type": "Retirement",
                   "native": [], "fp": {"gross": 3000.00, "net": 2300.00}}]},
        {"w": "EMP-1010", "name": "Tom Walsh (synthetic)", "dept": "Engineering", "mgr": "MGR-2010",
         "emps": [{"e": "EMPLOYMENT-1010-US", "c": "US", "p": "US-NATIVE", "cur": "USD", "t": term(10), "type": "Resignation",
                   "native": us_inputs, "fp": {"gross": 5500.00, "net": 4100.00}}]},
        {"w": "EMP-1011", "name": "Priya Nair (synthetic)", "dept": "Marketing", "mgr": "MGR-1011",
         "emps": [{"e": "EMPLOYMENT-1011-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(12), "type": "Resignation",
                   "ext": ext_inputs[:1]}]},
        {"w": "EMP-1012", "name": "Lucas Souza (synthetic)", "dept": "Sales", "mgr": "MGR-3012",
         "emps": [{"e": "EMPLOYMENT-1012-BR", "c": "BR", "p": None, "cur": "BRL", "t": term(5), "type": "Resignation"}]},
        {"w": "EMP-1013", "name": "Arjun Mehta (synthetic)", "dept": "Consulting", "mgr": "MGR-1013",
         "emps": [{"e": "EMPLOYMENT-1013-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(6), "type": "Resignation",
                   "ext": ext_inputs[:1], "obs": [{"type": "ADVANCE", "direction": "RECOVERABLE_FROM_EMPLOYEE",
                                                   "description": "IN relocation advance (synthetic)", "amount": 10000}]},
                  {"e": "EMPLOYMENT-1013-US", "c": "US", "p": "US-NATIVE", "cur": "USD", "t": None,
                   "native": us_inputs[:1], "obs": [{"type": "EXPENSE_CLAIM", "direction": "PAYABLE_TO_EMPLOYEE",
                                                     "description": "US active-employment expense (synthetic)", "amount": 75}]}]},
        {"w": "EMP-1014", "name": "Kavya Rao (synthetic)", "dept": "Support", "mgr": "MGR-1014",
         "emps": [{"e": "EMPLOYMENT-1014-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": term(5), "type": "Resignation",
                   "ext": ext_inputs[:2]}]},
        # SupportFlo cross-simulator persona (planned-manager-v1). Employment stays ACTIVE with no termination:
        # the orchestrator relays Workday's real EXIT_APPROVED event via POST /v1/finance/hr-events, so the
        # termination_ref / authority_ref match the Workday exit_id / approval_ref.
        {"w": "EMP-10482", "name": "Rahul Mehta (synthetic)", "dept": "IT Operations", "mgr": "EMP-20001",
         "emps": [{"e": "EMPLOYMENT-10482-IN", "c": "IN", "p": "IN-PARTNER", "cur": "INR", "t": None,
                   "ext": ext_inputs, "obs": [
                       statutory,
                       {"type": "CORPORATE_CARD", "direction": "RECOVERABLE_FROM_EMPLOYEE",
                        "description": "Unreconciled corporate card balance (synthetic)", "amount": 8450},
                       {"type": "EXPENSE_CLAIM", "direction": "PAYABLE_TO_EMPLOYEE",
                        "description": "Pending travel expense claim (synthetic)", "amount": 6200},
                       # Activity 74 (reconcile loans / advances): salary advance recovered from the full-and-final
                       # settlement. Recovery is a payroll deduction reference; no money moves in the simulator.
                       {"type": "ADVANCE", "direction": "RECOVERABLE_FROM_EMPLOYEE", "ref": "ADV-10482",
                        "description": "Salary advance - recover from final settlement (synthetic)",
                        "amount": 15000}]}]},
    ]


def wipe(db: Session) -> None:
    for model in (OutboundWebhookAttempt, OutboundWebhookEvent, CallbackEvent, RejectedCallback, VerificationRecord, ApprovalDecision, InputEndRequest,
                  ProcessingRequest, ApprovalRequest, ObligationAdjustment, FinancialObligation, ClearanceCase,
                  ProviderJob, PayResult, PayrollInput, HrEvent, Termination, Employment, Worker, PayrollProfile,
                  Reviewer, IdempotencyRecord, FaultRule, AccessToken, ApiClient, SimState):
        db.execute(delete(model))
    db.execute(delete(Tenant))  # audit_events are intentionally preserved as evidence
    clock.set_offset(0)


def seed(db: Session) -> dict:
    cfg = get_settings()
    d = base_date()
    p_start, p_end, last_done = periods(d)
    demo = Tenant(id="TEN-DEMO", slug=cfg.default_tenant_slug, name="Demo Enterprise (synthetic)")
    other = Tenant(id="TEN-OTHER", slug="other-enterprise", name="Other Enterprise (synthetic, isolation tests)")
    db.add_all([demo, other])
    db.flush()
    rt = {"finance.clearance.read", "finance.clearance.write", "finance.approvals.read", "finance.reports.read"}
    upsert_client(db, demo.id, "ae-finance-runtime", cfg.client_secret_ae_runtime, "AutomationEdge finance workflows", rt)
    upsert_client(db, demo.id, "finance-approval-channel", cfg.client_secret_approval_channel,
                  "Authenticated approval channel (Teams/portal)", {"finance.clearance.read", "finance.approvals.read",
                                                                   "finance.approvals.decide", "finance.obligations.write"})
    upsert_client(db, demo.id, "workday-hr-source", cfg.client_secret_hr_source, "Workday HR termination feed (simulated)",
                  {"finance.hr_events.write", "finance.clearance.read"})
    upsert_client(db, demo.id, "payroll-partner-in", cfg.client_secret_partner_in, "Simulated India payroll partner",
                  {"finance.callbacks.write"}, source_code=PARTNER_IN)
    upsert_client(db, demo.id, "workday-native-payroll", cfg.client_secret_native_payroll,
                  "Simulated Workday payroll settlement process", {"finance.callbacks.write"}, source_code=NATIVE_SRC)
    upsert_client(db, other.id, "other-tenant-runtime", cfg.client_secret_other_tenant, "Other tenant runtime", rt)
    pw = hash_secret(cfg.ui_demo_password)
    for rid, name, roles, wref in (("REV-PAY-01", "Payroll Reviewer (synthetic)", "PAYROLL_REVIEWER", None),
                                   ("REV-FIN-01", "Finance Approver (synthetic)", "FINANCE_APPROVER", None),
                                   ("REV-HR-01", "HR Approver (synthetic)", "HR_APPROVER", None),
                                   ("REV-SELF-1001", "Asha Verma as reviewer (synthetic)", "FINANCE_APPROVER,PAYROLL_REVIEWER", "EMP-1001"),
                                   ("SIM-ADMIN", "Simulator Administrator", "SIM_ADMIN", None),
                                   ("REV-PAYOPS-01", "Payroll Operator (synthetic, SupportFlo demo)", "PAYROLL_OPERATOR", None)):
        db.add(Reviewer(id=new_id("RV"), tenant_id=demo.id, reviewer_id=rid, display_name=name, roles=roles,
                        worker_ref=wref, ui_password_hash=pw))
    db.add(Reviewer(id=new_id("RV"), tenant_id=other.id, reviewer_id="REV-FIN-X", display_name="Other tenant approver",
                    roles="FINANCE_APPROVER,PAYROLL_REVIEWER,HR_APPROVER", ui_password_hash=pw))
    for tid in (demo.id, other.id):
        db.add_all(_profiles(tid))
    db.flush()
    counts = {"workers": 0, "employments": 0, "inputs": 0, "obligations": 0}
    for tenant in (demo, other):
        fixtures = _worker_fixtures(d) if tenant is demo else [f for f in _worker_fixtures(d) if f["w"] == "EMP-1001"]
        for fx in fixtures:
            w = Worker(id=new_id("WK"), tenant_id=tenant.id, worker_id=fx["w"], display_name=fx["name"],
                       department=fx["dept"], manager_ref=fx["mgr"])
            db.add(w)
            db.flush()
            counts["workers"] += 1
            for ef in fx["emps"]:
                emp = Employment(id=new_id("EM"), tenant_id=tenant.id, worker_pk=w.id, employment_id=ef["e"],
                                 country=ef["c"], payroll_profile_code=ef["p"],
                                 status="TERMINATION_PENDING" if ef["t"] else "ACTIVE", pay_group=f"{ef['c']}-MONTHLY",
                                 currency=ef["cur"], current_period_start=p_start, current_period_end=p_end,
                                 last_completed_period_end=last_done, synthetic_final_pay_json=dumps(ef.get("fp", {})))
                db.add(emp)
                db.flush()
                counts["employments"] += 1
                if ef["t"]:
                    n = ef["e"].split("-")[1]
                    db.add(Termination(id=new_id("TRM"), tenant_id=tenant.id, employment_pk=emp.id,
                                       termination_ref=f"TERM-{n}-{ef['c']}", authority_ref=f"HRAPP-{n}-{ef['c']}",
                                       version=1, status="APPROVED", termination_type=ef["type"],
                                       termination_date=ef["t"]["termination_date"],
                                       last_day_of_work=ef["t"]["termination_date"],
                                       pay_through_date=ef["t"]["pay_through_date"], updated_at=clock.now()))
                for i, spec in enumerate(ef.get("native", []) + ef.get("ext", [])):
                    src = "WORKDAY_NATIVE" if spec in ef.get("native", []) else "EXTERNAL_PROVIDER"
                    end = (p_start + timedelta(days=13)) if len(spec) > 4 else None
                    db.add(PayrollInput(id=new_id("PI"), tenant_id=tenant.id, employment_pk=emp.id,
                                        input_ref=f"PIN-{ef['e'].split('-', 1)[1]}-{i + 1:02d}", source=src,
                                        input_type=spec[0], pay_component=spec[1], category=spec[2], amount=spec[3],
                                        currency=ef["cur"], amount_basis="SYNTHETIC",
                                        start_date=date(d.year - 1, 1, 1) if spec[0] == "ONGOING" else p_start,
                                        end_date=end if spec[0] == "ONGOING" else p_start + timedelta(days=5)))
                    counts["inputs"] += 1
                if ef.get("results"):
                    for ps, pe, st in ((last_done.replace(day=1), last_done, "COMPLETED"), (p_start, p_end, "COMPLETED")):
                        db.add(PayResult(id=new_id("PR"), tenant_id=tenant.id, employment_pk=emp.id,
                                         result_ref=f"REG-{ef['e'].split('-')[1]}-{pe.strftime('%Y%m')}",
                                         result_type="REGULAR", period_start=ps, period_end=pe, status=st,
                                         gross_amount=6000, net_amount=4500, currency=ef["cur"],
                                         settlement_status="SETTLED" if pe == last_done else "NOT_SETTLED",
                                         settlement_reference=f"STL-REG-{pe.strftime('%Y%m')}" if pe == last_done else None))
                for j, ob in enumerate(ef.get("obs", [])):
                    db.add(FinancialObligation(id=new_id("OB"), tenant_id=tenant.id, employment_pk=emp.id,
                                               obligation_ref=ob.get("ref") or f"OBL-{ef['e'].split('-', 1)[1]}-{j + 1:02d}",
                                               obligation_type=ob["type"], direction=ob["direction"],
                                               description=ob["description"], amount=ob["amount"],
                                               currency=ef["cur"] if ob["amount"] is not None else None,
                                               amount_basis="SYNTHETIC", mandatory=True, status="OPEN",
                                               source="finance-ledger-fixture"))
                    counts["obligations"] += 1
    db.add(SimState(key="seed", value=dumps({"base_date": d.isoformat(), "version": "payroll-sim-v1"})))
    db.flush()
    return counts


def load_scenario(db: Session, scenario_id: str | None) -> dict:
    wipe(db)
    counts = seed(db)
    sc = next((s for s in SCENARIOS if s["id"] == scenario_id), None) if scenario_id else None
    if scenario_id and sc is None:
        raise ValueError(f"Unknown scenario {scenario_id}")
    if sc:
        for f in sc["faults"]:
            db.add(FaultRule(id=new_id("FLT"), tenant_id="TEN-DEMO", operation=f["operation"], match_ref=f["match_ref"],
                             mode=f["mode"], remaining=f["remaining"]))
    db.add(SimState(key="scenario", value=scenario_id or "BASELINE"))
    audit(db, tenant_id="TEN-DEMO", actor="sim-admin", actor_type="ADMIN", action="admin.scenario_loaded",
          detail={"scenario": scenario_id or "BASELINE", "counts": counts})
    return {"scenario": sc or {"id": "BASELINE"}, "seeded": counts}


def ensure_seeded(db: Session) -> bool:
    if db.execute(select(Tenant)).first() is None:
        load_scenario(db, None)
        return True
    return False
