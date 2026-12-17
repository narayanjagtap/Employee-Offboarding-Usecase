"""AE-only execution (ORCH_EXECUTION_ENGINE=ae): the orchestrator executes nothing, the Control Centre is read-only,
cases are registered by AE and HITL decisions arrive from AE (read from ServiceNow approvals)."""
from __future__ import annotations

import os
import time

os.environ["ORCH_NO_APP"] = "1"
os.environ.setdefault("ORCH_SMTP_ENABLED", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings, set_settings  # noqa: E402
from app.engine import Engine  # noqa: E402
from app.store import Store  # noqa: E402

TOKEN = "t" * 40
H = {"Authorization": "Bearer " + TOKEN}


class NoSystems:
    """Any platform access by the orchestrator in AE-only mode is a bug."""
    def __init__(self, *_a, **_k):
        raise AssertionError("the orchestrator touched a platform in AE-only mode")


class FakeAE:
    calls: list = []

    def __init__(self, *_a, **_k):
        pass

    def execute(self, name, params):
        FakeAE.calls.append((name, params["P_Run_Mode"], params["P_Current_Step"]))
        return f"req-{len(FakeAE.calls)}"


@pytest.fixture
def ae():
    s = Settings()
    s.smtp_enabled, s.default_executor, s.api_token, s.execution_engine = False, "ae_staged", TOKEN, "ae"
    set_settings(s)
    FakeAE.calls = []
    store = Store(":memory:")
    eng = Engine(store, systems_factory=NoSystems, ae_factory=FakeAE, workers=2)
    from app.main import create_app
    client = TestClient(create_app(store, eng, start_background=False))
    yield store, eng, client
    eng.stop()


def wait_for(pred, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return
        time.sleep(0.02)
    raise AssertionError("condition not reached")


def test_control_centre_is_read_only(ae):
    store, eng, client = ae
    c = store.create_case("OFF-1-AAAA", "EMP-1", "Test", "exit-1", "ae_staged", {"Employee_ID": "EMP-1"})
    t = store.create_hitl(c["case_id"], 1, "Review", "HR", "r@x", {}, "W1_S2_KT_Initiation")
    blocked = [("post", "/api/cases", {"employee_id": "EMP-1"}), ("post", "/api/intake/scan", {}),
               ("post", f"/api/cases/{c['case_id']}/recheck", None), ("post", f"/api/cases/{c['case_id']}/stages/W2_S6_Close/run", None),
               ("post", f"/api/hitl/{t['task_id']}/decision", {"decision": "APPROVED"}), ("get", "/api/workday/requests", None),
               ("post", "/api/scenario/reset", {}), ("post", "/api/scenario/servicenow/setup", None),
               ("post", f"/api/scenario/cases/{c['case_id']}/kt/approve", None), ("post", "/api/scenario/devices/returned", {}),
               ("post", "/api/scenario/payroll/EMP-1/approve-clearance", None), ("post", "/api/scenario/intune/D1/online", None),
               ("post", "/api/scenario/cyberark/unknown-consumer/on", None), ("get", "/api/scenario/servicenow/status", None)]
    for method, path, body in blocked:
        r = getattr(client, method)(path, json=body) if body is not None else getattr(client, method)(path)
        assert r.status_code == 403, (path, r.status_code)
        assert r.json()["monitoring_only"] is True
    assert store.hitl(t["task_id"])["status"] == "PENDING"
    m = client.get("/api/meta").json()
    assert m["monitoring_only"] is True and m["executors"] == ["ae_staged", "ae_e2e"]
    assert client.get("/api/cases").status_code == 200 and client.get("/api/hitl").status_code == 200


def test_python_executor_is_refused(ae):
    store, eng, _ = ae
    c = store.create_case("OFF-2-AAAA", "EMP-2", "Test", "exit-2", "python", {"Employee_ID": "EMP-2"})
    eng.run_stage(c["case_id"], "W1_S1_Intake_Ticket", wait=True)
    assert store.case(c["case_id"])["status"] == "ATTENTION"
    assert any(e["step"] == "Execution refused" for e in store.events(c["case_id"]))


def test_ae_registers_case_and_stage_mode_triggers_only_ae(ae):
    store, eng, client = ae
    body = {"employee_id": "EMP-3", "exit_id": "exit-3", "employee_name": "Rahul", "executor": "ae_staged",
            "context": {"Manager_Email": "m@x"}}
    c = client.post("/v1/cases", headers=H, json=body).json()
    assert client.post("/v1/cases", headers=H, json=body).json()["case_id"] == c["case_id"]  # idempotent per exit
    assert store.case(c["case_id"])["context"]["Manager_Email"] == "m@x"
    run = client.post(f"/v1/cases/{c['case_id']}/stage-runs", headers=H, json={"stage": "W1_S1_Intake_Ticket"}).json()
    client.post(f"/v1/stage-runs/{run['run_id']}/result", headers=H, json={"outcome": "HITL_1", "hitl": {"payload": {}}})
    # C1: containment is triggered at T0 - in AE (never executed by the orchestrator)
    wait_for(lambda: ("Offboarding_E2E_Orchestrator", "STAGE", "W2_S1_Security_Containment") in FakeAE.calls)
    # HITL #1 lives in ServiceNow: AE attaches the approval reference, then reports the decision it read there
    t = client.post(f"/v1/cases/{c['case_id']}/hitl", headers=H, json={
        "checkpoint": 1, "approver": "sfdemo.hr.partner",
        "external_ref": {"system": "ServiceNow", "task_number": "SCTASK0010001", "approval_sys_id": "abc"}}).json()
    assert t["external_ref"]["task_number"] == "SCTASK0010001"
    assert client.get(f"/v1/hitl/{t['task_id']}", headers=H).json()["external_ref"]["approval_sys_id"] == "abc"
    d = client.post(f"/v1/hitl/{t['task_id']}/decision", headers=H, json={"decision": "APPROVED", "by": "sfdemo.hr.partner"}).json()
    assert d["status"] == "APPROVED"
    wait_for(lambda: ("Offboarding_E2E_Orchestrator", "STAGE", "W1_S2_KT_Initiation") in FakeAE.calls)
    ev = [e for e in store.events(c["case_id"]) if e["hitl_stage"] == "HITL_1" and e["status"] == "APPROVED"]
    assert ev and ev[0]["workflow"] == "ServiceNow approval (via AE)"


def test_pam_stages_go_to_ae_not_python(ae):
    store, eng, client = ae
    c = client.post("/v1/cases", headers=H, json={"employee_id": "EMP-4", "exit_id": "exit-4", "executor": "ae_staged"}).json()
    run = client.post(f"/v1/cases/{c['case_id']}/stage-runs", headers=H, json={"stage": "W2_S1_Security_Containment"}).json()
    client.post(f"/v1/stage-runs/{run['run_id']}/result", headers=H, json={"outcome": "NEXT"})
    wait_for(lambda: ("Offboarding_E2E_Orchestrator", "STAGE", "W2_S1b_PAM_Credentials") in FakeAE.calls)
    wait_for(lambda: ("Offboarding_E2E_Orchestrator", "STAGE", "W2_S4_Identity_Final") in FakeAE.calls)


def test_intune_callback_is_recorded_not_verified(ae):
    store, eng, client = ae
    c = store.create_case("OFF-5-AAAA", "EMP-5", "Test", "exit-5", "ae_staged",
                          {"Intune_Ops": {"op-1": {"device": "LAPTOP", "action": "remoteLock", "status": "PENDING"}}})
    r = client.post("/api/callbacks/intune", json={"operation_id": "op-1", "state": "COMPLETED"}).json()
    assert r == {"accepted": True, "case_id": c["case_id"], "verified": False}
    assert store.case(c["case_id"])["context"]["Intune_Ops"]["op-1"]["status"] == "PENDING"  # only AE's read changes it


def test_stage_hitl_check_asks_ae_to_read_servicenow(ae):
    """STAGE mode: the orchestrator never reads ServiceNow; it asks AE (P_Current_Step=HITL_CHECK) to read each pending
    approval that AE opened, at most once per interval, and only for AE-staged cases."""
    store, eng, client = ae
    seen = []

    class RecordingAE(FakeAE):
        def execute(self, name, params):
            seen.append(params)
            return "req-x"

    eng.ae_factory = RecordingAE
    c = store.create_case("SF-T1", "EMP-7", "Test User", "exit-7", "ae_staged", {"Ticket_Number": "RITM1"})
    t = store.create_hitl(c["case_id"], 3, "Inspect", "IT Asset Admin", "it@x", {}, None)
    assert eng.poll_hitl_in_ae(now=1000.0) == []  # no ServiceNow approval yet -> nothing to read
    store.set_hitl_external(t["task_id"], {"system": "ServiceNow", "task_sys_id": "abc", "task_number": "SCTASK1"})
    assert eng.poll_hitl_in_ae(now=1001.0) == [t["task_id"]]
    p = seen[-1]
    assert (p["P_Run_Mode"], p["P_Current_Step"], p["P_Checkpoint"]) == ("STAGE", "HITL_CHECK", "3")
    assert (p["P_HITL_Task_ID"], p["P_HITL_SN_Task"], p["P_HITL_SN_Task_No"]) == (t["task_id"], "abc", "SCTASK1")
    assert eng.poll_hitl_in_ae(now=1010.0) == []  # throttled (default 60 s)
    assert eng.poll_hitl_in_ae(now=1062.0) == [t["task_id"]]
    store.create_case("SF-T2", "EMP-8", "E2E User", "exit-8", "ae_e2e", {})
    t2 = store.create_hitl("SF-T2", 1, "Review", "HR", "hr@x", {}, None)
    store.set_hitl_external(t2["task_id"], {"task_sys_id": "def"})
    assert t2["task_id"] not in eng.poll_hitl_in_ae(now=2000.0)  # E2E waits in place inside its own AE run
    eng.decide(t["task_id"], "APPROVED", "it.asset", "ok", source="ae")
    assert eng.poll_hitl_in_ae(now=3000.0) == []  # decided -> no more reads
