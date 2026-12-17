"""The 15 required demonstration scenarios, end-to-end through the public HTTP API."""


def _external_to_completion(sim, n):
    r = sim.initiate(n, "IN")
    assert r.status_code == 201, r.text
    cid = r.json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    r = sim.final_pay(cid)
    assert r.status_code == 202 and r.json()["status"] == "ACCEPTED", r.text
    assert sim.case(cid)["status"] == "AWAITING_EXTERNAL_PAYROLL_RESULT"
    return cid


def test_s01_normal_exit_external_partner(sim):
    cid = _external_to_completion(sim, 1001)
    c = sim.case(cid)
    assert c["payroll_model"] == "EXTERNAL_PARTNER" and c["processing"]["mode"] == "EXTERNAL_PROVIDER"
    assert c["processing"]["is_native_workday_calculation"] is False
    op, cb = sim.complete_external(cid)
    assert sim.case(cid)["status"] == "AWAITING_SETTLEMENT_COMPLETION"  # callback alone does not complete
    r = sim.verify(cid)
    assert r.status_code == 200 and r.json()["verification"]["outcome"] == "PASS", r.text
    c = sim.case(cid)
    assert c["status"] == "COMPLETED" and c["finance_state"] == "CLEARED"
    assert c["settlement_reference"] == cb["settlement_reference"]
    inputs = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()["items"]
    ext = [i for i in inputs if i["end_request"]]
    assert ext and all(i["end_request"]["status"] == "EXTERNAL_CONFIRMED" for i in ext)
    one_time = [i for i in inputs if i["input_type"] == "ONE_TIME"]
    assert one_time and one_time[0]["end_request"] is None


def test_s02_payroll_inputs_need_review_native(sim):
    r = sim.initiate(1002, "US")
    cid = r.json()["clearance"]["clearance_id"]
    items = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()["items"]
    eligible = [i for i in items if i["end_request"]]
    ineligible = {i["pay_component"]: i["not_ended_reason"] for i in items if not i["end_request"]}
    assert len(eligible) == 2 and all(i["end_request"]["status"] == "PROPOSED" for i in eligible)
    assert any("current period end" in v for v in ineligible.values())  # mid-period-ending input excluded
    assert any("One-time" in v for v in ineligible.values())
    # default end date = later of pay-through and last completed period end (= pay-through here)
    c = sim.case(cid)
    assert eligible[0]["end_request"]["proposed_end_date"] == c["pay_through_date"]
    # approval of clearance blocked until inputs ended
    r = sim.decide(sim.approval_of(cid, "PAYROLL_CLEARANCE")["approval_id"], "APPROVE", "REV-PAY-01")
    assert r.status_code == 409 and r.json()["message_code"] == "APPROVAL_PRECONDITION_UNMET"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/payroll-input-end-requests/submit", headers=sim.h())
    assert r.status_code == 202
    appr = r.json()["approval"]
    assert appr["approval_type"] == "PAYROLL_INPUT_END" and "Review End Payroll Inputs by Worker" in appr["workday_step"]
    assert sim.decide(appr["approval_id"], "APPROVE", "REV-PAY-01").status_code == 200
    items = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()["items"]
    for i in [i for i in items if i["end_request"]]:
        assert i["status"] == "ENDED" and i["end_date"] == i["end_request"]["proposed_end_date"]
    # Workday: completed End Payroll Inputs -> pay results Requires Re-calculation
    from app.core.database import unit_of_work
    from app.models import PayResult
    with unit_of_work() as db:
        statuses = {r.result_ref: r.status for r in db.query(PayResult).all() if r.result_ref.startswith("REG-1002")}
    assert "REQUIRES_RECALCULATION" in statuses.values()


def test_s03_outstanding_financial_dues(sim):
    cid = sim.initiate(1003, "IN").json()["clearance"]["clearance_id"]
    obs = sim.c.get(f"/v1/finance/clearances/{cid}/obligations", headers=sim.h(key=False)).json()["items"]
    assert {o["obligation_type"] for o in obs} == {"ADVANCE", "EXPENSE_CLAIM", "STATUTORY_REFERENCE"}
    assert all(o["amount_basis"] == "SYNTHETIC" for o in obs if o["amount"] is not None)
    fin = sim.approval_of(cid, "FINANCE_CLEARANCE")["approval_id"]
    r = sim.decide(fin, "APPROVE", "REV-FIN-01")
    assert r.status_code == 409 and r.json()["message_code"] == "OUTSTANDING_OBLIGATIONS"
    assert len(r.json()["outstanding_obligations"]) == 3
    adv = next(o for o in obs if o["obligation_type"] == "ADVANCE")["obligation_ref"]
    r = sim.c.post(f"/v1/finance/obligations/{adv}/assign", json={"reviewer_id": "REV-FIN-01"},
                   headers=sim.h("finance-approval-channel"))
    assert r.json()["obligation"]["status"] == "UNDER_REVIEW"
    r = sim.c.post(f"/v1/finance/obligations/{adv}/adjust", json={"reviewer_id": "REV-FIN-01", "new_amount": "20000.00",
                                                               "reason": "Partial recovery confirmed by ledger"},
                   headers=sim.h("finance-approval-channel"))
    assert r.json()["obligation"]["amount"] == 20000.0 and r.json()["obligation"]["amount_basis"] == "EXTERNALLY_SUPPLIED"
    report = sim.c.get("/v1/finance/reports/outstanding-obligations", headers=sim.h(key=False)).json()
    assert any(o["obligation_ref"] == adv for o in report["obligations"])
    sim.resolve_all_obligations(cid)
    assert sim.decide(fin, "APPROVE", "REV-FIN-01").status_code == 200


def test_s04_final_pay_approval_pending_native(sim):
    cid = sim.initiate(1004, "US").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    r = sim.final_pay(cid)
    assert r.status_code == 202 and r.json()["message_code"] == "ON_DEMAND_RESULT_AWAITING_REVIEW"
    proc = r.json()["processing"]
    assert proc["pay_result"]["status"] == "IN_PROGRESS" and proc["pay_result"]["amount_basis"] == "SYNTHETIC_FIXTURE"
    c = sim.case(cid)
    assert c["status"] == "PROCESSING"
    review = sim.approval_of(cid, "FINAL_PAY_RESULT")
    assert "Review On Demand Calculation" in review["workday_step"]
    # Native settlement cannot be recorded before the review completes
    r = sim.c.post(f"/_admin/processing/{proc['operation_id']}/advance", json={"state": "COMPLETED"}, headers=sim.ADMIN)
    assert r.status_code == 409
    report = sim.c.get("/v1/finance/reports/pending-approvals", headers=sim.h(key=False)).json()
    assert any(a["approval_type"] == "FINAL_PAY_RESULT" for a in report["approvals"])
    # complete the native path end-to-end
    assert sim.decide(review["approval_id"], "APPROVE", "REV-PAY-01").status_code == 200
    assert sim.case(cid)["status"] == "AWAITING_SETTLEMENT_COMPLETION"
    cb = sim.advance(proc["operation_id"], "COMPLETED")["suggested_callback"]
    assert sim.callback(cb, source="workday-native-payroll").status_code == 202
    assert sim.verify(cid).json()["verification"]["outcome"] == "PASS"
    assert sim.case(cid)["status"] == "COMPLETED"


def test_s05_approval_rejected_case_unresolved(sim):
    cid = sim.initiate(1005, "US").json()["clearance"]["clearance_id"]
    sim.resolve_all_obligations(cid)
    fin = sim.approval_of(cid, "FINANCE_CLEARANCE")["approval_id"]
    r = sim.decide(fin, "REJECT", "REV-FIN-01")
    assert r.status_code == 400 and r.json()["message_code"] == "COMMENT_REQUIRED"
    r = sim.decide(fin, "REJECT", "REV-FIN-01", comment="Card statement not reconciled")
    assert r.status_code == 200 and r.json()["approval"]["status"] == "REJECTED"
    c = sim.case(cid)
    assert c["status"] == "REJECTED" and c["finance_state"] == "EXCEPTION"
    # rejection cannot be flipped to approval and blocks processing
    r = sim.decide(fin, "APPROVE", "REV-FIN-01")
    assert r.status_code == 409 and r.json()["message_code"] == "APPROVAL_ALREADY_DECIDED"
    assert sim.final_pay(cid).status_code == 409
    rep = sim.c.get(f"/v1/finance/clearances/{cid}/report", headers=sim.h(key=False)).json()
    assert rep["overall_clearance_status"] == "EXCEPTION" and rep["final_report"] is False
    assert any("FINANCE_CLEARANCE:REJECTED" in u for u in rep["unresolved_items"])
    # correction + resubmission restores the flow
    r = sim.c.post(f"/v1/finance/approvals/{fin}/resubmit", json={"comment": "Statement reconciled"}, headers=sim.h())
    assert r.status_code == 200 and r.json()["approval"]["revision"] == 2
    assert sim.decide(fin, "APPROVE", "REV-FIN-01").status_code == 200
    hist = sim.c.get(f"/v1/finance/approvals/{fin}", headers=sim.h(key=False)).json()["history"]
    assert [h["decision"] for h in hist] == ["REJECT", "RESUBMIT", "APPROVE"]


def test_s06_external_pending_no_callback(sim):
    cid = _external_to_completion(sim, 1006)
    op = sim.case(cid)["processing"]["operation_id"]
    r = sim.c.get(f"/v1/operations/{op}", headers=sim.h(key=False))
    assert r.json()["status"] == "ACCEPTED" and r.json()["verified"] is False
    v = sim.verify(cid).json()["verification"]
    assert v["outcome"] == "FAIL"
    assert next(c for c in v["checks"] if c["check"] == "completion_reported")["result"] == "FAIL"
    assert sim.case(cid)["status"] == "AWAITING_EXTERNAL_PAYROLL_RESULT"
    # provider truth already complete but no callback: still not completed (no fabricated clearance)
    sim.advance(op, "COMPLETED")
    assert sim.verify(cid).json()["verification"]["outcome"] == "FAIL"
    assert sim.case(cid)["status"] != "COMPLETED"


def test_s07_successful_external_completion_and_s08_duplicate(sim):
    cid = _external_to_completion(sim, 1007)
    op, cb = sim.complete_external(cid)
    r = sim.callback(cb)  # S08 duplicate
    assert r.status_code == 200 and r.json()["message_code"] == "DUPLICATE_IGNORED"
    cbs = sim.c.get(f"/v1/finance/clearances/{cid}/callbacks", headers=sim.h(key=False)).json()["items"]
    assert len(cbs) == 1 and cbs[0]["outcome"] == "APPLIED"
    audit = sim.c.get(f"/v1/finance/clearances/{cid}/audit", headers=sim.h(key=False)).json()["items"]
    assert sum(1 for a in audit if a["action"] == "callback.applied") == 1
    assert sim.verify(cid).json()["verification"]["outcome"] == "PASS"
    r = sim.callback(cb)  # duplicate after completion: still no side effect
    assert r.status_code == 200 and sim.case(cid)["status"] == "COMPLETED"
    changed = dict(cb, settlement_reference="STL-FORGED")
    r = sim.callback(changed)
    assert r.status_code == 409 and r.json()["message_code"] == "EVENT_ID_REUSED"


def test_s09_invalid_callbacks_rejected(sim):
    cid = _external_to_completion(sim, 1006)
    op = sim.case(cid)["processing"]["operation_id"]
    good = sim.advance(op, "COMPLETED")["suggested_callback"]
    r = sim.callback(dict(good, event_id="e1", clearance_id="FCL-DOESNOTEXIST"))
    assert r.status_code == 409 and r.json()["message_code"] == "CALLBACK_REFERENCE_MISMATCH"
    r = sim.callback(dict(good, event_id="e2", operation_id="FPO-UNKNOWN"))
    assert r.status_code == 404
    r = sim.callback(dict(good, event_id="e3", employment_id="EMPLOYMENT-1013-IN"))
    assert r.status_code == 409
    r = sim.callback(dict(good, event_id="e4"), sig="sha256=" + "0" * 64)
    assert r.status_code == 401 and r.json()["message_code"] == "INVALID_SIGNATURE"
    r = sim.callback(dict(good, event_id="e5"), ts="1000")
    assert r.status_code == 401 and r.json()["message_code"] == "SIGNATURE_EXPIRED"
    r = sim.callback(dict(good, event_id="e6"), source="workday-native-payroll")  # wrong source for operation
    assert r.status_code == 403 and r.json()["message_code"] == "SOURCE_NOT_AUTHORISED_FOR_OPERATION"
    r = sim.callback(dict(good, event_id="e7", tenant_id="other-enterprise"))
    assert r.status_code == 403
    r = sim.callback(dict(good, event_id="e8", state="COMPLETED", settlement_reference=None))
    assert r.status_code == 400
    assert sim.case(cid)["status"] == "AWAITING_EXTERNAL_PAYROLL_RESULT"
    rej = sim.c.get("/_admin/rejected-callbacks", headers=sim.ADMIN).json()["items"]
    assert {r["reason_code"] for r in rej} >= {"CALLBACK_REFERENCE_MISMATCH", "INVALID_SIGNATURE", "SIGNATURE_EXPIRED",
                                               "SOURCE_NOT_AUTHORISED_FOR_OPERATION", "TENANT_MISMATCH"}


def _hr(sim, n, c, etype, version, **dates):
    body = {"event_id": f"hr-{n}-{etype}-{version}", "event_type": etype, "termination_ref": f"TERM-{n}-{c}",
            "worker_id": f"EMP-{n}", "employment_id": f"EMPLOYMENT-{n}-{c}", "version": version, **dates}
    return sim.c.post("/v1/finance/hr-events", json=body, headers=sim.h("workday-hr-source", key=False))


def test_s10_termination_changed(sim):
    cid = sim.initiate(1010, "US").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    c0 = sim.case(cid)
    new_date = c0["termination_date"][:8] + "28"
    r = _hr(sim, 1010, "US", "TERMINATION_CHANGED", 2, termination_date=new_date)
    assert r.status_code == 202 and cid in r.json()["affected_clearances"]
    c = sim.case(cid)
    assert c["status"] == "ON_HOLD" and c["hold_reason"] == "TERMINATION_CHANGED" and c["revalidation_required"]
    # stale work cannot proceed
    assert sim.final_pay(cid).status_code in (409, 422)
    r = sim.initiate(1010, "US", termination_version=1)
    assert r.status_code == 409 and r.json()["message_code"] == "STALE_TERMINATION_VERSION"
    # stale event ignored
    assert _hr(sim, 1010, "US", "TERMINATION_CHANGED", 1, termination_date=new_date).json()["message_code"] == "STALE_EVENT_IGNORED"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/revalidate", json={"termination_version": 1}, headers=sim.h())
    assert r.status_code == 409
    r = sim.c.post(f"/v1/finance/clearances/{cid}/revalidate", json={"termination_version": 2}, headers=sim.h())
    assert r.status_code == 200, r.text
    c = sim.case(cid)
    assert c["termination_version"] == 2 and c["status"] == "AWAITING_PAYROLL_REVIEW"
    items = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()["items"]
    corr = [i for i in items if i["end_request"]]
    assert corr and all(i["end_request"]["proposed_end_date"] == new_date for i in corr)
    sim.approve_all(cid)
    assert sim.final_pay(cid).status_code == 202


def test_s11_termination_rescinded(sim):
    cid = sim.initiate(1011, "IN").json()["clearance"]["clearance_id"]
    r = _hr(sim, 1011, "IN", "TERMINATION_RESCINDED", 2)
    assert r.status_code == 202
    c = sim.case(cid)
    assert c["status"] == "CANCELLED" and c["cancel_reason"] == "TERMINATION_RESCINDED"
    assert all(a["status"] == "SUPERSEDED" for a in sim.approvals(cid, "ALL"))
    r = sim.initiate(1011, "IN")
    assert r.status_code == 409  # rescinded termination cannot start clearance


def test_s11b_rescind_while_external_in_flight(sim):
    cid = _external_to_completion(sim, 1014)
    r = _hr(sim, 1014, "IN", "TERMINATION_RESCINDED", 2)
    c = sim.case(cid)
    assert c["status"] == "ON_HOLD" and c["hold_reason"] == "TERMINATION_RESCINDED_IN_FLIGHT"
    assert any(a.startswith("PROVIDER_CANCEL_REQUESTED") for a in c["residual_actions"])
    op = c["processing"]["operation_id"]
    cb = {"event_id": "cancel-1", "tenant_id": "demo-enterprise", "operation_id": op, "clearance_id": cid,
          "worker_id": "EMP-1014", "employment_id": "EMPLOYMENT-1014-IN", "state": "CANCELLED", "event_version": 1,
          "occurred_at": "2026-12-14T10:00:00Z", "external_reference": c["processing"]["external_reference"]}
    assert sim.callback(cb).status_code == 202
    assert sim.case(cid)["status"] == "CANCELLED"


def test_s12_unsupported_country_and_capability(sim):
    r = sim.initiate(1012, "BR")
    assert r.status_code == 422 and r.json()["message_code"] == "PAYROLL_PROFILE_NOT_CONFIGURED"
    cid = sim.initiate(1006, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    r = sim.final_pay(cid, requested_mode="NATIVE_ON_DEMAND")
    assert r.status_code == 422 and r.json()["message_code"] == "CAPABILITY_UNAVAILABLE"
    assert r.json()["available_modes"] == ["EXTERNAL_PROVIDER"]
    assert sim.case(cid)["processing"] is None and sim.case(cid)["status"] == "APPROVED"
    # US On Demand rule: termination date outside current processing period
    cid9 = sim.initiate(1009, "US").json()["clearance"]["clearance_id"]
    sim.approve_all(cid9)
    r = sim.final_pay(cid9)
    assert r.status_code == 422 and r.json()["message_code"] == "ON_DEMAND_PERIOD_RULE"


def test_s13_multiple_employments_scoped(sim):
    w = sim.c.get("/v1/finance/workers/EMP-1013", headers=sim.h(key=False)).json()
    assert len(w["employments"]) == 2
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1013", "employment_id": "EMPLOYMENT-1001-IN",
                                                   "authority_ref": "HRAPP-1001-IN"}, headers=sim.h())
    assert r.status_code == 422 and r.json()["message_code"] == "EMPLOYMENT_WORKER_MISMATCH"
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1013", "employment_id": "EMPLOYMENT-1013-US",
                                                   "authority_ref": "HRAPP-1013-IN"}, headers=sim.h())
    assert r.status_code == 422 and r.json()["message_code"] == "TERMINATION_AUTHORITY_INVALID"
    cid = sim.initiate(1013, "IN").json()["clearance"]["clearance_id"]
    obs = sim.c.get(f"/v1/finance/clearances/{cid}/obligations", headers=sim.h(key=False)).json()["items"]
    assert [o["description"] for o in obs] == ["IN relocation advance (synthetic)"]
    inputs = sim.c.get(f"/v1/finance/clearances/{cid}/payroll-inputs", headers=sim.h(key=False)).json()["items"]
    assert inputs and all(i["input_ref"].startswith("PIN-1013-IN") for i in inputs)
    cid_done = _complete_flow(sim, cid)
    us = sim.c.get("/v1/finance/employments/EMPLOYMENT-1013-US", headers=sim.h(key=False)).json()
    assert us["status"] == "ACTIVE"
    us_inp = sim.c.get("/v1/finance/payroll-inputs/PIN-1013-US-01", headers=sim.h(key=False)).json()
    assert us_inp["status"] == "ACTIVE" and us_inp["end_date"] is None


def _complete_flow(sim, cid):
    sim.approve_all(cid)
    assert sim.final_pay(cid).status_code == 202
    sim.complete_external(cid)
    assert sim.verify(cid).json()["verification"]["outcome"] == "PASS"
    return cid


def test_s14_external_failure_timeout_then_reconcile(sim):
    sim.c.post("/_admin/scenarios/S14/load", headers=sim.ADMIN)
    cid = sim.initiate(1014, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    r = sim.final_pay(cid)
    assert r.status_code == 504 and r.json()["status"] == "UNKNOWN_OUTCOME", r.text
    c = sim.case(cid)
    assert c["status"] == "FAILED" and "RETRY_FINAL_PAY" in c["next_actions"]
    r = sim.c.post(f"/v1/finance/clearances/{cid}/final-pay/retry", headers=sim.h())
    assert r.status_code == 202 and r.json()["message_code"] == "RECONCILED_EXISTING_PROVIDER_JOB"
    truth = sim.c.get(f"/_qa/clearances/{cid}/truth",
                      headers={"X-QA-Key": "dev_payroll_qa_oracle_key_change_me_min_32_chars_02"}).json()
    assert truth["provider_job_count"] == 1  # no duplicate provider job
    assert sim.case(cid)["status"] == "AWAITING_EXTERNAL_PAYROLL_RESULT"
    # provider-side failure is reported and remains recoverable
    op = sim.case(cid)["processing"]["operation_id"]
    out = sim.advance(op, "FAILED", deliver=True)
    assert out["delivered"]["http_status"] == 202
    assert sim.case(cid)["status"] == "FAILED"
    assert sim.verify(cid).json()["verification"]["outcome"] == "FAIL"


def test_s14b_provider_reject_and_503_then_retry(sim):
    cid = sim.initiate(1006, "IN").json()["clearance"]["clearance_id"]
    sim.approve_all(cid)
    sim.c.post("/_admin/faults", json={"operation": "provider.submit", "mode": "HTTP_503", "match_ref": "EMPLOYMENT-1006-IN"},
               headers=sim.ADMIN)
    r = sim.final_pay(cid)
    assert r.status_code == 503 and r.json()["status"] == "RETRYABLE_ERROR"
    assert sim.case(cid)["status"] == "FAILED"
    r = sim.c.post(f"/v1/finance/clearances/{cid}/final-pay/retry", headers=sim.h())
    assert r.status_code == 202 and r.json()["processing"]["attempt"] == 2
    fd = sim.c.get("/v1/finance/reports/failed-delayed", headers=sim.h(key=False)).json()
    assert all(x["clearance_id"] != cid for x in fd["clearances"])


def test_s15_complete_clearance_report_only_after_verification(sim):
    cid = _external_to_completion(sim, 1001)
    rep = sim.c.get(f"/v1/finance/clearances/{cid}/report", headers=sim.h(key=False)).json()
    assert rep["final_report"] is False and rep["overall_clearance_status"] != "CLEARED"
    sim.complete_external(cid)
    rep = sim.c.get(f"/v1/finance/clearances/{cid}/report", headers=sim.h(key=False)).json()
    assert rep["final_report"] is False  # callback received but not yet verified
    assert sim.verify(cid).json()["verification"]["outcome"] == "PASS"
    rep = sim.c.get(f"/v1/finance/clearances/{cid}/report", headers=sim.h(key=False)).json()
    assert rep["overall_clearance_status"] == "CLEARED" and rep["final_report"] is True
    assert rep["payroll_approval_status"] == "APPROVED" and rep["finance_approval_status"] == "APPROVED"
    assert rep["external_processing_status"] == "VERIFIED" and rep["settlement_reference"]
    assert rep["unresolved_items"] == []
    assert rep["verification_evidence"]["outcome"] == "PASS"
    assert {c["check"] for c in rep["verification_evidence"]["checks"]} >= {
        "independent_settlement_readback", "mandatory_obligations_resolved", "required_approvals_approved"}
    assert "No payroll is calculated" in rep["data_notice"]
