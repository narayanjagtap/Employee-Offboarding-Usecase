"""SupportFlo cross-simulator persona: Rahul Mehta (EMP-10482), planned-manager-v1.

The employment is seeded ACTIVE with no termination. The orchestrator relays Workday's EXIT_APPROVED as a
TERMINATION_APPROVED HR event (using Workday's exit_id / approval_ref), then initiates clearance.
"""

WORKDAY_EXIT_ID = "exit-2026-482"
WORKDAY_APPROVAL_REF = "HR-APP-482"


def test_rahul_seeded_active_without_termination(sim):
    emp = sim.c.get("/v1/finance/employments/EMPLOYMENT-10482-IN", headers=sim.h(key=False))
    assert emp.status_code == 200, emp.text
    assert emp.json()["terminations"] == []


def test_rahul_clearance_blocked_until_hr_event_relayed(sim):
    body = {"worker_id": "EMP-10482", "employment_id": "EMPLOYMENT-10482-IN", "authority_ref": WORKDAY_APPROVAL_REF}
    r = sim.c.post("/v1/finance/clearances", json=body, headers=sim.h())
    assert r.status_code == 422, r.text  # no approved termination yet: never fabricate authority

    ev = {"event_id": "evt-10482-3", "event_type": "TERMINATION_APPROVED", "termination_ref": WORKDAY_EXIT_ID,
          "authority_ref": WORKDAY_APPROVAL_REF, "worker_id": "EMP-10482", "employment_id": "EMPLOYMENT-10482-IN",
          "version": 3, "termination_type": "Resignation", "termination_date": "2026-12-11"}
    r = sim.c.post("/v1/finance/hr-events", json=ev, headers=sim.h("workday-hr-source", key=False))
    assert r.status_code == 202, r.text

    r = sim.c.post("/v1/finance/clearances", json=body, headers=sim.h())
    assert r.status_code == 201, r.text
    case = r.json()["clearance"]
    assert case["worker_id"] == "EMP-10482"
    obligations = sim.c.get(f"/v1/finance/clearances/{case['clearance_id']}", headers=sim.h(key=False)).json()
    assert obligations["status"] not in ("COMPLETED", "CLEARED")  # nothing is auto-cleared


# ---------------- SupportFlo Demo V1: final-pay summary, portal operator, shared token ----------------

def _relay_and_initiate(sim):
    ev = {"event_id": "evt-10482-3", "event_type": "TERMINATION_APPROVED", "termination_ref": WORKDAY_EXIT_ID,
          "authority_ref": WORKDAY_APPROVAL_REF, "worker_id": "EMP-10482", "employment_id": "EMPLOYMENT-10482-IN",
          "version": 3, "termination_type": "Resignation", "termination_date": "2026-12-11"}
    assert sim.c.post("/v1/finance/hr-events", json=ev, headers=sim.h("workday-hr-source", key=False)).status_code == 202
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-10482", "employment_id": "EMPLOYMENT-10482-IN",
                                                   "authority_ref": WORKDAY_APPROVAL_REF}, headers=sim.h())
    assert r.status_code == 201, r.text
    return r.json()["clearance"]["clearance_id"]


def _summary(sim, **kw):
    r = sim.c.get("/v1/finance/workers/EMP-10482/final-pay-summary", **kw)
    assert r.status_code == 200, r.text
    return r.json()


def _portal_login(sim, reviewer):
    r = sim.c.post("/_ui/auth/login", json={"reviewer_id": reviewer, "password": "DemoPass!2026"})
    assert r.status_code == 200, r.text
    return sim.c.cookies.get("paysim_csrf")


def test_final_pay_summary_lifecycle(sim):
    s = _summary(sim, headers=sim.h(key=False))
    assert s["final_payment_status"] == "PENDING" and s["payment_stage"] == "NO_CLEARANCE_CASE"
    assert s["pending_amount"] == 6200.0 and s["currency"] == "INR" and not s["can_submit_final_pay"]
    # activity 74: salary advance ADV-10482 (15000) + card balance (8450) are recoverable; pending_amount is
    # payables only (unchanged meaning), the recovery is reported alongside
    assert s["recoverable_amount"] == 23450.0 and s["net_settlement_amount"] == -17250.0

    cid = _relay_and_initiate(sim)
    s = _summary(sim, headers=sim.h(key=False))
    assert s["clearance_id"] == cid and s["payment_stage"].startswith("CLEARANCE_") and not s["can_submit_final_pay"]

    sim.approve_all(cid)
    s = _summary(sim, headers=sim.h(key=False))
    assert s["payment_stage"] == "READY_FOR_FINAL_PAY" and s["can_submit_final_pay"]
    assert s["pending_amount"] == 6200.0  # approvals do not zero the amount owed to the employee
    assert sim.c.get("/v1/finance/workers/EMP-99999/final-pay-summary", headers=sim.h(key=False)).status_code == 404


def test_portal_operator_submits_final_pay_least_privilege(sim):
    cid = _relay_and_initiate(sim)
    sim.approve_all(cid)

    # a normal reviewer can read but cannot submit final pay
    csrf = _portal_login(sim, "REV-PAY-01")
    assert _summary(sim)["can_submit_final_pay"] is False
    r = sim.c.post(f"/v1/finance/clearances/{cid}/final-pay", json={}, headers={"Idempotency-Key": "fp-rev", "X-CSRF-Token": csrf})
    assert r.status_code == 403, r.text

    # the payroll operator can submit final pay, but cannot initiate clearances (no finance.clearance.write)
    csrf = _portal_login(sim, "REV-PAYOPS-01")
    assert _summary(sim)["can_submit_final_pay"] is True
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1003", "employment_id": "EMPLOYMENT-1003-IN",
                                                   "authority_ref": "HRAPP-1003-IN"},
                   headers={"Idempotency-Key": "op-init", "X-CSRF-Token": csrf})
    assert r.status_code == 403
    r = sim.c.post(f"/v1/finance/clearances/{cid}/final-pay", json={}, headers={"Idempotency-Key": "fp-op", "X-CSRF-Token": csrf})
    assert r.status_code == 202, r.text
    txn = r.json()["operation_id"]
    s = _summary(sim)
    assert s["payment_transaction_id"] == txn and s["final_payment_status"] == "PENDING"  # not PAID until verified
    assert s["can_submit_final_pay"] is False and s["payment_stage"].startswith("FINAL_PAY_")


def test_shared_demo_token(sim, monkeypatch):
    from app.core.config import get_settings
    shared = "sf-demo-shared-token-for-tests-0123456789"
    hdr = {"Authorization": f"Bearer {shared}"}
    assert sim.c.get("/v1/finance/workers/EMP-10482", headers=hdr).status_code == 401  # disabled by default
    monkeypatch.setattr(get_settings(), "sim_shared_demo_token", shared)
    assert sim.c.get("/v1/finance/workers/EMP-10482", headers=hdr).status_code == 200
    assert sim.c.get("/v1/finance/workers/EMP-10482",
                     headers={"Authorization": "Bearer wrong-wrong-wrong-wrong-wrong"}).status_code == 401
