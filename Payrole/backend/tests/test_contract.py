"""Contract checks: OpenAPI inventory, §11.2 envelope shape, correlation IDs, reports, admin catalogue."""

EXPECTED_OPERATIONS = {
    "issueToken", "getWorker", "getEmployment", "listPayrollProfiles", "postHrEvent", "initiateClearance",
    "listClearances", "getClearance", "rerunDiscovery", "revalidateClearance", "holdClearance", "resumeClearance",
    "cancelClearance", "listClearancePayrollInputs", "getPayrollInput", "submitInputEndRequests",
    "correctInputEndRequest", "listObligations", "createObligation", "getObligation", "assignObligation",
    "adjustObligation", "resolveObligation", "listApprovals", "getApproval", "decideApproval", "resubmitApproval",
    "initiateFinalPay", "retryFinalPay", "getFinalPay", "getOperation", "receiveSettlementCallback", "listCallbacks",
    "verifyClearance", "getClearanceReport", "getClearanceAudit", "getReport",
}


def test_openapi_inventory_and_labelling(sim):
    spec = sim.c.get("/openapi.json").json()
    ops = {op["operationId"] for path in spec["paths"].values() for op in path.values() if "operationId" in op}
    assert EXPECTED_OPERATIONS <= ops, EXPECTED_OPERATIONS - ops
    assert "SIMULATOR_SPECIFIC" in spec["info"]["description"]
    assert "no payment is ever executed" in spec["info"]["description"]


def test_error_envelope_shape_and_correlation(sim):
    r = sim.c.get("/v1/finance/clearances/FCL-NONE", headers={**sim.h(key=False), "X-Correlation-Id": "corr-123"})
    body = r.json()
    assert r.status_code == 404 and r.headers["X-Correlation-Id"] == "corr-123"
    for k in ("operation_id", "status", "request_id", "observed_at", "message_code", "detail"):
        assert k in body
    assert body["request_id"] == "corr-123" and body["status"] == "NOT_FOUND"
    r = sim.c.post("/v1/finance/clearances", content=b"{not json", headers={**sim.h(), "Content-Type": "application/json"})
    assert r.status_code == 400 and r.json()["message_code"] == "INVALID_REQUEST_PAYLOAD"
    r = sim.c.delete("/v1/finance/clearances", headers=sim.h(key=False))
    assert r.status_code == 405 and "message_code" in r.json()


def test_write_envelope_shape(sim):
    r = sim.initiate(1001, "IN", execution_id="exec-1")
    b = r.json()
    for k in ("execution_id", "operation_id", "status", "request_id", "observed_at", "message_code", "clearance"):
        assert k in b
    assert b["execution_id"] == "exec-1" and b["status"] == "COMPLETED"
    c = b["clearance"]
    for k in ("clearance_id", "worker_id", "employment_id", "termination_ref", "status", "finance_state",
              "hr_finance_track", "next_actions", "data_notice"):
        assert k in c
    assert c["finance_state"] == "PENDING_APPROVAL" and c["hr_finance_track"] == "PENDING"


def test_pagination_and_filters(sim):
    for n, cc in ((1001, "IN"), (1003, "IN"), (1006, "IN")):
        sim.initiate(n, cc)
    r = sim.c.get("/v1/finance/clearances?page=1&page_size=2", headers=sim.h(key=False)).json()
    assert r["total"] == 3 and len(r["items"]) == 2
    r = sim.c.get("/v1/finance/clearances?worker_id=EMP-1003", headers=sim.h(key=False)).json()
    assert r["total"] == 1 and r["items"][0]["worker_id"] == "EMP-1003"
    r = sim.c.get("/v1/finance/approvals?role=FINANCE_APPROVER", headers=sim.h(key=False)).json()
    assert r["total"] == 3 and all(a["required_role"] == "FINANCE_APPROVER" for a in r["items"])
    assert sim.c.get("/v1/finance/clearances?page_size=1000", headers=sim.h(key=False)).status_code == 400


def test_reports_available(sim):
    sim.initiate(1001, "IN")
    for name in ("settlement-status", "pending-approvals", "outstanding-obligations", "failed-delayed"):
        r = sim.c.get(f"/v1/finance/reports/{name}", headers=sim.h(key=False))
        assert r.status_code == 200 and r.json()["report_type"]
    assert sim.c.get("/v1/finance/reports/nope", headers=sim.h(key=False)).status_code == 404


def test_reference_reads(sim):
    w = sim.c.get("/v1/finance/workers/EMP-1001", headers=sim.h(key=False)).json()
    assert w["is_synthetic"] and w["employments"][0]["terminations"][0]["status"] == "APPROVED"
    e = sim.c.get("/v1/finance/employments/EMPLOYMENT-1002-US", headers=sim.h(key=False)).json()
    assert e["payroll_profile_detail"]["payroll_model"] == "NATIVE_WORKDAY"
    profiles = sim.c.get("/v1/finance/payroll-profiles", headers=sim.h(key=False)).json()["items"]
    assert {p["code"] for p in profiles} == {"IN-PARTNER", "US-NATIVE"}
    assert next(p for p in profiles if p["code"] == "IN-PARTNER")["final_pay_modes"] == ["EXTERNAL_PROVIDER"]


def test_hr_event_new_termination_and_duplicate(sim):
    body = {"event_id": "hr-new-1", "event_type": "TERMINATION_APPROVED", "termination_ref": "TERM-1013-US",
            "authority_ref": "HRAPP-1013-US", "worker_id": "EMP-1013", "employment_id": "EMPLOYMENT-1013-US",
            "version": 1, "termination_type": "Resignation", "termination_date": "2026-12-22"}
    h = sim.h("workday-hr-source", key=False)
    r = sim.c.post("/v1/finance/hr-events", json=body, headers=h)
    assert r.status_code == 202, r.text
    r = sim.c.post("/v1/finance/hr-events", json=body, headers=h)
    assert r.status_code == 200 and r.json()["message_code"] == "DUPLICATE_IGNORED"
    emp = sim.c.get("/v1/finance/employments/EMPLOYMENT-1013-US", headers=sim.h(key=False)).json()
    t = emp["terminations"][0]
    assert t["pay_through_date"] == "2026-12-22" and t["last_day_of_work"] == "2026-12-22"  # Workday defaults
    r = sim.initiate(1013, "US")
    assert r.status_code == 201 and r.json()["clearance"]["payroll_model"] == "NATIVE_WORKDAY"


def test_admin_scenario_catalogue_and_clock(sim):
    sc = sim.c.get("/_admin/scenarios", headers=sim.ADMIN).json()
    assert [s["id"] for s in sc["items"]] == [f"S{i:02d}" for i in range(1, 16)]
    r = sim.c.post("/_admin/clock", json={"advance_seconds": 86400 * 2}, headers=sim.ADMIN).json()
    assert r["offset_seconds"] == 172800
    sim.c.post("/_admin/clock", json={"reset": True}, headers=sim.ADMIN)
    assert sim.c.post("/_admin/scenarios/S99/load", headers=sim.ADMIN).status_code == 404


def test_health_ready_and_ui_served(sim):
    assert sim.c.get("/health").json()["status"] == "ok"
    assert sim.c.get("/ready").json()["status"] == "ready"
    r = sim.c.get("/ui/")
    assert r.status_code == 200 and "<html" in r.text.lower()
