"""Idempotency, state transitions, persistence across restart, concurrency and failure handling."""

import threading

import pytest

from tests.conftest import Sim, make_client


# ---------------------------------------------------------------- idempotency
def test_initiation_idempotent_and_dedup(sim):
    r1 = sim.initiate(1001, "IN", key="init-1001")
    r2 = sim.initiate(1001, "IN", key="init-1001")
    assert r1.status_code == r2.status_code == 201
    assert r2.headers.get("Idempotent-Replay") == "true"
    assert r1.json()["clearance"]["clearance_id"] == r2.json()["clearance"]["clearance_id"]
    r3 = sim.initiate(1001, "IN", key="init-1001-other-key")
    assert r3.status_code == 200 and r3.json()["status"] == "ALREADY_IN_DESIRED_STATE"
    assert r3.json()["clearance"]["clearance_id"] == r1.json()["clearance"]["clearance_id"]
    r4 = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1003", "employment_id": "EMPLOYMENT-1003-IN",
                                                    "authority_ref": "HRAPP-1003-IN"}, headers=sim.h(key="init-1001"))
    assert r4.status_code == 409 and r4.json()["message_code"] == "IDEMPOTENCY_KEY_REUSED"
    assert sim.c.get("/v1/finance/clearances", headers=sim.h(key=False)).json()["total"] == 1
    r5 = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1003", "employment_id": "EMPLOYMENT-1003-IN",
                                                    "authority_ref": "HRAPP-1003-IN"}, headers=sim.h(key=False))
    assert r5.status_code == 400 and r5.json()["message_code"] == "IDEMPOTENCY_KEY_REQUIRED"


def test_repeated_writes_have_single_effect(sim):
    cid = sim.initiate(1002, "US").json()["clearance"]["clearance_id"]
    h = sim.h(key="submit-1")
    a = sim.c.post(f"/v1/finance/clearances/{cid}/payroll-input-end-requests/submit", headers=h)
    b = sim.c.post(f"/v1/finance/clearances/{cid}/payroll-input-end-requests/submit", headers=sim.h(key="submit-2"))
    assert a.status_code == 202 and b.status_code == 200 and b.json()["status"] == "ALREADY_IN_DESIRED_STATE"
    ap = a.json()["approval"]["approval_id"]
    assert sim.decide(ap, "APPROVE", "REV-PAY-01", key="d-1").status_code == 200
    again = sim.decide(ap, "APPROVE", "REV-PAY-01", key="d-2")
    assert again.status_code == 200 and again.json()["status"] == "ALREADY_IN_DESIRED_STATE"
    hist = sim.c.get(f"/v1/finance/approvals/{ap}", headers=sim.h(key=False)).json()["history"]
    assert len(hist) == 1
    sim.approve_all(cid)
    f1 = sim.final_pay(cid)
    f2 = sim.final_pay(cid)
    assert f1.status_code == 202 and f2.status_code == 200 and f2.json()["status"] == "ALREADY_IN_DESIRED_STATE"
    assert f1.json()["operation_id"] == f2.json()["operation_id"]
    hist = sim.c.get(f"/v1/finance/clearances/{cid}/final-pay", headers=sim.h(key=False)).json()["history"]
    assert len(hist) == 1


# ---------------------------------------------------------------- state machine
def test_transition_table_rules():
    from app.services import cases as C
    assert (C.APPROVED, C.AW_EXTERNAL) in C.ALLOWED_TRANSITIONS
    assert (C.AW_SETTLEMENT, C.COMPLETED) in C.ALLOWED_TRANSITIONS
    forbidden = [(C.INITIATED, C.COMPLETED), (C.AW_PAYROLL, C.PROCESSING), (C.AW_EXTERNAL, C.COMPLETED),
                 (C.REJECTED, C.COMPLETED), (C.COMPLETED, C.INITIATED), (C.CANCELLED, C.APPROVED),
                 (C.FAILED, C.COMPLETED), (C.PROCESSING, C.COMPLETED), (C.COMPLETED, C.CANCELLED)]
    for edge in forbidden:
        assert edge not in C.ALLOWED_TRANSITIONS, edge
        with pytest.raises(Exception):
            C.assert_transition(*edge)
    # only verification reaches COMPLETED
    assert {a for a, b in C.ALLOWED_TRANSITIONS if b == C.COMPLETED} == {C.AW_SETTLEMENT}
    for s in C.ALL_STATES - C.TERMINAL:
        assert (s, C.CANCELLED) in C.ALLOWED_TRANSITIONS


def test_invalid_operation_transitions_rejected(sim):
    cid = sim.initiate(1004, "US").json()["clearance"]["clearance_id"]
    r = sim.final_pay(cid)
    assert r.status_code == 409 and r.json()["message_code"] == "INVALID_STATE_TRANSITION"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/final-pay/retry", headers=sim.h())
    assert r.status_code == 409 and r.json()["message_code"] == "RETRY_NOT_APPLICABLE"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/cancel", json={"reason": "not rescinded"}, headers=sim.h())
    assert r.status_code == 409 and r.json()["message_code"] == "CANCEL_REQUIRES_RESCINDED_TERMINATION"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/revalidate", json={"termination_version": 1}, headers=sim.h())
    assert r.status_code == 409
    assert sim.verify(cid).json()["verification"]["outcome"] == "FAIL"
    assert sim.case(cid)["status"] == "AWAITING_PAYROLL_REVIEW"
    # native completion callback before result review is invalid
    sim.approve_all(cid)
    op = sim.final_pay(cid).json()["operation_id"]
    cb = {"event_id": "n1", "tenant_id": "demo-enterprise", "operation_id": op, "clearance_id": cid,
          "worker_id": "EMP-1004", "employment_id": "EMPLOYMENT-1004-US", "state": "COMPLETED", "event_version": 1,
          "occurred_at": "2026-12-14T00:00:00Z", "result_reference": "x", "settlement_reference": "y"}
    r = sim.callback(cb, source="workday-native-payroll")
    assert r.status_code == 409 and r.json()["message_code"] == "CALLBACK_STATE_TRANSITION_INVALID"


def test_final_pay_result_denied_stays_in_progress(sim):
    cid = sim.initiate(1004, "US").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    sim.final_pay(cid)
    review = sim.approval_of(cid, "FINAL_PAY_RESULT")["approval_id"]
    r = sim.decide(review, "REJECT", "REV-PAY-01", comment="Hours missing in final period")
    assert r.status_code == 200
    c = sim.case(cid)
    assert c["status"] == "REJECTED" and c["processing"]["pay_result"]["status"] == "IN_PROGRESS"
    r = sim.c.post(f"/v1/finance/approvals/{review}/resubmit", json={"comment": "Payroll corrected hours"}, headers=sim.h())
    assert r.status_code == 200 and sim.case(cid)["status"] == "PROCESSING"


def test_manual_hold_and_resume(sim):
    cid = sim.initiate(1003, "IN").json()["clearance"]["clearance_id"]
    r = sim.c.post(f"/v1/finance/clearances/{cid}/hold", json={"reason": "Audit query"}, headers=sim.h())
    assert r.json()["clearance"]["status"] == "ON_HOLD"
    fin = sim.approval_of(cid, "FINANCE_CLEARANCE")["approval_id"]
    r = sim.decide(fin, "APPROVE", "REV-FIN-01")
    assert r.status_code == 409 and r.json()["message_code"] == "CASE_ON_HOLD"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/resume", headers=sim.h())
    assert r.json()["clearance"]["status"] == "AWAITING_PAYROLL_REVIEW"  # payroll sign-off still pending


def test_new_mandatory_obligation_reopens_finance_approval(sim):
    cid = sim.initiate(1006, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    r = sim.c.post(f"/v1/finance/clearances/{cid}/obligations",
                   json={"obligation_type": "LOAN", "direction": "RECOVERABLE_FROM_EMPLOYEE",
                         "description": "Late-discovered loan (synthetic)", "amount": "1500.00",
                         "amount_basis": "EXTERNALLY_SUPPLIED"}, headers=sim.h("finance-approval-channel"))
    assert r.status_code == 201
    c = sim.case(cid)
    assert c["status"] == "AWAITING_FINANCE_APPROVAL" and c["obligations"]["mandatory_unresolved"] == 1
    assert sim.final_pay(cid).status_code == 409


# ---------------------------------------------------------------- failures
def test_failure_inputs(sim):
    assert sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-9999", "employment_id": "EMPLOYMENT-1001-IN",
                                                      "authority_ref": "HRAPP-1001-IN"}, headers=sim.h()).status_code == 404
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-NOPE",
                                                   "authority_ref": "HRAPP-1001-IN"}, headers=sim.h())
    assert r.status_code == 404 and r.json()["message_code"] == "EMPLOYMENT_NOT_FOUND"
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN"},
                   headers=sim.h())
    assert r.status_code == 400 and r.json()["message_code"] == "INVALID_REQUEST_PAYLOAD"
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN",
                                                   "authority_ref": "HRAPP-WRONG"}, headers=sim.h())
    assert r.status_code == 422 and r.json()["message_code"] == "TERMINATION_AUTHORITY_INVALID"
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN",
                                                   "authority_ref": "HRAPP-1001-IN", "unexpected": 1}, headers=sim.h())
    assert r.status_code == 400
    assert sim.c.get("/v1/finance/clearances/FCL-NOPE", headers=sim.h(key=False)).status_code == 404


def test_ineligible_input_and_end_date_validation(sim):
    cid = sim.initiate(1002, "US").json()["clearance"]["clearance_id"]
    items = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()["items"]
    req = next(i for i in items if i["end_request"])["end_request"]["request_id"]
    r = sim.c.patch(f"/v1/finance/clearances/{cid}/payroll-input-end-requests/{req}",
                    json={"proposed_end_date": "2020-01-01", "reason": "typo"}, headers=sim.h())
    assert r.status_code == 422 and r.json()["message_code"] == "END_DATE_BEFORE_START"
    ext_cid = sim.initiate(1006, "IN").json()["clearance"]["clearance_id"]
    ext_req = next(i for i in sim.c.get(f"/v1/finance/clearances/{ext_cid}/payroll-inputs",
                                         headers=sim.h(key=False)).json()["items"] if i["end_request"])["end_request"]["request_id"]
    r = sim.c.patch(f"/v1/finance/clearances/{ext_cid}/payroll-input-end-requests/{ext_req}",
                    json={"proposed_end_date": "2026-12-20", "reason": "x"}, headers=sim.h())
    assert r.status_code == 422 and r.json()["message_code"] == "EXTERNAL_INPUT_NOT_EDITABLE"
    r = sim.c.post(f"/v1/finance/clearances/{ext_cid}/payroll-input-end-requests/submit", headers=sim.h())
    assert r.status_code == 409 and r.json()["message_code"] == "NOTHING_TO_SUBMIT"


def test_failed_discovery_is_not_zero_results(sim):
    sim.c.post("/_admin/faults", json={"operation": "provider.list_inputs", "mode": "UNAVAILABLE",
                                       "match_ref": "EMPLOYMENT-1007-IN"}, headers=sim.ADMIN)
    cid = sim.initiate(1007, "IN").json()["clearance"]["clearance_id"]
    c = sim.case(cid)
    assert c["discovery_status"] == "FAILED" and c["status"] == "INITIATED"
    assert c["discovery"]["coverage"] == "INCOMPLETE" and "RETRY_DISCOVERY" in c["next_actions"]
    lst = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()
    assert lst["items"] == [] and "NOT evidence" in lst["note"]
    r = sim.decide(sim.approval_of(cid, "PAYROLL_CLEARANCE")["approval_id"] if sim.approvals(cid) else "APR-NONE",
                   "APPROVE", "REV-PAY-01")
    assert r.status_code in (404, 409)
    r = sim.c.post(f"/v1/finance/clearances/{cid}/discovery", headers=sim.h())
    assert r.status_code == 200 and r.json()["message_code"] == "DISCOVERY_COMPLETED"
    assert sim.case(cid)["status"] == "AWAITING_PAYROLL_REVIEW"


def test_provider_status_unavailable_is_unknown_not_success(sim):
    cid = sim.initiate(1007, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    sim.final_pay(cid)
    sim.complete_external(cid)
    sim.c.post("/_admin/faults", json={"operation": "provider.get_status", "mode": "UNAVAILABLE"}, headers=sim.ADMIN)
    r = sim.verify(cid)
    assert r.json()["verification"]["outcome"] == "UNKNOWN" and r.json()["status"] == "UNKNOWN_OUTCOME"
    assert sim.case(cid)["status"] == "AWAITING_SETTLEMENT_COMPLETION"
    assert sim.verify(cid).json()["verification"]["outcome"] == "PASS"


def test_spoofed_completion_without_provider_truth_fails_verification(sim):
    cid = sim.initiate(1006, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    proc = sim.final_pay(cid).json()["processing"]
    cb = {"event_id": "spoof-1", "tenant_id": "demo-enterprise", "operation_id": proc["operation_id"],
          "clearance_id": cid, "worker_id": "EMP-1006", "employment_id": "EMPLOYMENT-1006-IN",
          "external_reference": proc["external_reference"], "state": "COMPLETED", "event_version": 1,
          "occurred_at": "2026-12-14T00:00:00Z", "result_reference": "PRV-RES-FAKE", "settlement_reference": "PRV-STL-FAKE"}
    assert sim.callback(cb).status_code == 202  # authenticated source, but its claim is not trusted blindly
    v = sim.verify(cid).json()["verification"]
    rb = next(c for c in v["checks"] if c["check"] == "independent_settlement_readback")
    assert v["outcome"] == "FAIL" and rb["result"] == "FAIL"
    assert sim.case(cid)["status"] == "AWAITING_SETTLEMENT_COMPLETION"


def test_out_of_order_callback_ignored(sim):
    cid = sim.initiate(1007, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    op, cb = None, None
    op = sim.final_pay(cid).json()["operation_id"]
    done = sim.advance(op, "COMPLETED")["suggested_callback"]
    done["event_version"] = 3
    assert sim.callback(done).status_code == 202
    late = dict(done, event_id="late-processing", state="PROCESSING", event_version=2)
    r = sim.callback(late)
    assert r.status_code == 200 and r.json()["message_code"] == "STALE_EVENT_IGNORED"
    assert sim.case(cid)["processing"]["status"] == "COMPLETION_REPORTED"


# ---------------------------------------------------------------- persistence
def test_state_survives_restart(db_path):
    with make_client(db_path) as c1:
        s = Sim(c1)
        cid = s.initiate(1007, "IN").json()["clearance"]["clearance_id"]
        s.approve_all(cid)
        op = s.final_pay(cid).json()["operation_id"]
        before = s.case(cid)
        audit_n = len(s.c.get(f"/v1/finance/clearances/{cid}/audit", headers=s.h(key=False)).json()["items"])
        tok = s.token("ae-finance-runtime")
    from app.core.database import dispose_engine
    dispose_engine()
    with make_client(db_path) as c2:  # brand-new app instance, same database
        s2 = Sim(c2)
        s2._tok["ae-finance-runtime"] = tok  # tokens persist too
        after = s2.case(cid)
        assert after["status"] == before["status"] == "AWAITING_EXTERNAL_PAYROLL_RESULT"
        assert after["approvals"] == before["approvals"]
        assert after["processing"]["operation_id"] == op
        assert len(s2.c.get(f"/v1/finance/clearances/{cid}/audit", headers=s2.h(key=False)).json()["items"]) >= audit_n
        items = s2.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=s2.h(key=False)).json()["items"]
        assert any(i["end_request"] for i in items)
        s2.complete_external(cid)
        assert s2.verify(cid).json()["verification"]["outcome"] == "PASS"


# ---------------------------------------------------------------- concurrency
def _parallel(n, fn):
    out, errs = [], []

    def run(i):
        try:
            out.append(fn(i))
        except Exception as exc:  # pragma: no cover
            errs.append(exc)
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs, errs
    return out


def test_concurrent_initiation_creates_one_case(sim):
    tok = sim.token("ae-finance-runtime")
    body = {"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN", "authority_ref": "HRAPP-1001-IN"}
    res = _parallel(8, lambda i: sim.c.post("/v1/finance/clearances", json=body,
                                            headers={"Authorization": f"Bearer {tok}", "Idempotency-Key": f"conc-{i}"}))
    codes = sorted(r.status_code for r in res)
    assert codes.count(201) == 1 and codes.count(200) == 7, codes
    assert len({r.json()["clearance"]["clearance_id"] for r in res}) == 1
    assert sim.c.get("/v1/finance/clearances", headers=sim.h(key=False)).json()["total"] == 1


def test_concurrent_conflicting_decisions_one_winner(sim):
    cid = sim.initiate(1003, "IN").json()["clearance"]["clearance_id"]
    sim.resolve_all_obligations(cid)
    fin = sim.approval_of(cid, "FINANCE_CLEARANCE")["approval_id"]
    tok = sim.token("finance-approval-channel")

    def go(i):
        body = {"decision": "APPROVE" if i % 2 == 0 else "REJECT", "reviewer_id": "REV-FIN-01", "comment": "c"}
        return sim.c.post(f"/v1/finance/approvals/{fin}/decision", json=body,
                          headers={"Authorization": f"Bearer {tok}", "Idempotency-Key": f"dec-{i}"})
    res = _parallel(6, go)
    final = sim.c.get(f"/v1/finance/approvals/{fin}", headers=sim.h(key=False)).json()
    assert len(final["history"]) == 1
    winners = [r for r in res if r.status_code == 200 and r.json()["status"] == "COMPLETED"]
    assert len(winners) == 1


def test_concurrent_duplicate_callbacks_single_effect(sim):
    cid = sim.initiate(1007, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    op = sim.final_pay(cid).json()["operation_id"]
    cb = sim.advance(op, "COMPLETED")["suggested_callback"]
    sim.token("payroll-partner-in")
    res = _parallel(6, lambda i: sim.callback(cb))
    assert sorted(r.status_code for r in res).count(202) == 1
    cbs = sim.c.get(f"/v1/finance/clearances/{cid}/callbacks", headers=sim.h(key=False)).json()["items"]
    assert len(cbs) == 1


def test_database_failure_reports_unknown_outcome(sim, monkeypatch):
    from app.services import cases as C

    def boom(*a, **k):
        raise RuntimeError("disk I/O error (injected)")
    monkeypatch.setattr(C, "run_discovery", boom)
    sim.c._transport.raise_server_exceptions = False
    r = sim.initiate(1001, "IN")
    assert r.status_code == 500 and r.json()["status"] == "RETRYABLE_ERROR"
    assert "read state before retrying" in r.json()["detail"]
    monkeypatch.undo()
    assert sim.c.get("/v1/finance/clearances", headers=sim.h(key=False)).json()["total"] == 0  # rolled back


def test_on_demand_cannot_be_cancelled_before_review_completes(sim):
    """Workday rule (EV-04): an On Demand payment cannot be cancelled until its review step is complete."""
    cid = sim.initiate(1004, "US").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    assert sim.final_pay(cid).status_code == 202
    body = {"event_id": "hr-1004-rescind-2", "event_type": "TERMINATION_RESCINDED", "termination_ref": "TERM-1004-US",
            "worker_id": "EMP-1004", "employment_id": "EMPLOYMENT-1004-US", "version": 2}
    assert sim.c.post("/v1/finance/hr-events", json=body, headers=sim.h("workday-hr-source", key=False)).status_code == 202
    c = sim.case(cid)
    assert c["status"] == "ON_HOLD" and c["hold_reason"] == "TERMINATION_RESCINDED_IN_FLIGHT"
    assert any("CANNOT_BE_CANCELLED_UNTIL_REVIEW_COMPLETES" in a for a in c["residual_actions"])
    r = sim.c.post(f"/v1/finance/clearances/{cid}/cancel", json={"reason": "rescinded"}, headers=sim.h())
    assert r.status_code == 409 and r.json()["message_code"] == "IN_FLIGHT_OUTCOME_UNKNOWN"
    assert sim.case(cid)["status"] == "ON_HOLD"
