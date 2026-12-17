"""Engine, HITL, gating (design-safe C1/C4), AE callback API and templates - no external systems needed."""
from __future__ import annotations

import os
import time

os.environ["ORCH_NO_APP"] = "1"
os.environ.setdefault("ORCH_SMTP_ENABLED", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import stages, templates  # noqa: E402
from app.config import Settings, set_settings  # noqa: E402
from app.engine import Engine  # noqa: E402
from app.store import Store  # noqa: E402

ROW = {"exit_id": "exit-1", "employee_id": "EMP-1", "employee_name": "Test Person", "exit_status": "EFFECTIVE",
       "offboarding_status": "PENDING"}


class FakeSystems:
    def __init__(self, *_a, **_k):
        self.s = Settings()
        self.sn = None

    def workday_requests(self, status="pending", employee_id=None):
        return [ROW]


def scripted(outcomes: dict[str, list[str]], calls: list[str]):
    """Replace every stage implementation with one that returns the next scripted outcome."""
    def make(stage):
        def impl(x):
            calls.append(stage)
            seq = outcomes.get(stage, ["NEXT"])
            out = seq.pop(0) if len(seq) > 1 else seq[0]
            if out.startswith("HITL_"):
                return x.hitl(int(out[-1]), {"stage": stage})
            return {"outcome": out}
        return impl
    return {k: make(k) for k in stages.STAGES}


@pytest.fixture
def env(monkeypatch):
    s = Settings()
    s.smtp_enabled, s.default_executor, s.api_token = False, "python", "t" * 40
    set_settings(s)
    store = Store(":memory:")
    eng = Engine(store, systems_factory=FakeSystems, workers=2)
    calls: list[str] = []
    yield store, eng, calls, monkeypatch
    eng.stop()


def settle(store, case_id, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if not any(r["status"] == "RUNNING" for r in store.runs(case_id)):
            time.sleep(0.05)
            if not any(r["status"] == "RUNNING" for r in store.runs(case_id)):
                return
        time.sleep(0.02)
    raise AssertionError("stages did not settle")


def pending(store, case_id, n):
    return next(t for t in store.hitl_list("PENDING", case_id) if t["checkpoint"] == n)


def test_design_safe_flow_end_to_end(env):
    store, eng, calls, mp = env
    mp.setattr("app.engine.IMPL", scripted({
        "W1_S1_Intake_Ticket": ["HITL_1"], "W1_S2_KT_Initiation": ["HITL_2"], "W2_S3_Device_Handover": ["HITL_3"],
        "W2_S4_Identity_Final": ["HITL_4"]}, calls))
    c = eng.start_case("EMP-1")
    cid = c["case_id"]
    settle(store, cid)
    # C1: containment ran right after the ticket, before any HITL approval; identity final follows containment
    assert calls[:2] == ["W1_S1_Intake_Ticket", "W2_S1_Security_Containment"]
    assert "W2_S4_Identity_Final" in calls[2:4]  # started in parallel with W2_S1b: thread order varies
    assert {t["checkpoint"] for t in store.hitl_list("PENDING", cid)} == {1, 4}
    eng.decide(pending(store, cid, 1)["task_id"], "APPROVED", "hr", "ok")
    settle(store, cid)
    eng.decide(pending(store, cid, 2)["task_id"], "APPROVED", "hr", None)
    settle(store, cid)
    assert "W2_S3_Device_Handover" in calls and "W2_S5_Settlement" not in calls
    eng.decide(pending(store, cid, 4)["task_id"], "APPROVED", "payroll", None)
    settle(store, cid)
    assert "W2_S5_Settlement" not in calls  # C4: settlement waits for device inspection (HITL 3) too
    eng.decide(pending(store, cid, 3)["task_id"], "APPROVED", "asset", None)
    settle(store, cid)
    assert calls[-2:] == ["W2_S5_Settlement", "W2_S6_Close"]
    assert store.case(cid)["status"] == "CLOSED"
    # each stage exactly once, never re-run; 8c (rotation) only runs after HITL #5, which this script never raises
    assert len(calls) == len(set(calls)) == 10 and "W2_S1b_PAM_Credentials" in calls and "W2_S1c_PAM_Rotate" not in calls


def test_halt_recheck_and_never_rerun_completed(env):
    store, eng, calls, mp = env
    mp.setattr("app.engine.IMPL", scripted({"W1_S1_Intake_Ticket": ["HITL_1"], "W1_S2_KT_Initiation": ["HITL_2"],
                                            "W2_S2_KT_Check": ["HALTED_KT", "NEXT"], "W2_S3_Device_Handover": ["HALTED_DEVICE"],
                                            "W2_S4_Identity_Final": ["HITL_4"]}, calls))
    cid = eng.start_case("EMP-1")["case_id"]
    settle(store, cid)
    eng.decide(pending(store, cid, 1)["task_id"], "APPROVED", "hr", None); settle(store, cid)
    eng.decide(pending(store, cid, 2)["task_id"], "APPROVED", "hr", None); settle(store, cid)
    assert calls.count("W2_S2_KT_Check") == 1 and "W2_S3_Device_Handover" not in calls
    assert store.case(cid)["tracks"]["continuity"] == "HALTED_KT_NOT_APPROVED"
    assert eng.recheck(cid) == ["W2_S2_KT_Check"]
    settle(store, cid)
    assert calls.count("W2_S2_KT_Check") == 2 and calls.count("W2_S3_Device_Handover") == 1
    assert store.case(cid)["tracks"]["devices"] == "PENDING_HANDOVER"
    assert eng.run_stage(cid, "W1_S1_Intake_Ticket") is None  # completed stages are never re-run


def test_notice_period_waits_and_rejection(env):
    store, eng, calls, mp = env
    mp.setattr("app.engine.IMPL", scripted({"W1_S1_Intake_Ticket": ["WAITING_NOTICE_PERIOD", "HITL_1"]}, calls))
    cid = eng.start_case("EMP-1")["case_id"]
    settle(store, cid)
    assert store.case(cid)["status"] == "WAITING_NOTICE_PERIOD" and calls == ["W1_S1_Intake_Ticket"]  # C2: kept, not dropped
    assert eng.recheck(cid) == ["W1_S1_Intake_Ticket"]
    settle(store, cid)
    t = eng.decide(pending(store, cid, 1)["task_id"], "REJECTED", "hr", "wrong department")
    settle(store, cid)
    assert t["status"] == "REJECTED" and "W1_S2_KT_Initiation" not in calls
    assert store.case(cid)["tracks"]["continuity"] == "REJECTED_AT_HITL_1"


def test_stage_failure_marks_attention_and_retry(env):
    store, eng, calls, mp = env
    impls = scripted({"W1_S1_Intake_Ticket": ["HITL_1"]}, calls)

    def boom(x):
        calls.append("boom")
        raise stages.StageFailed("Entra 503 after retries")
    impls["W2_S1_Security_Containment"] = boom
    mp.setattr("app.engine.IMPL", impls)
    cid = eng.start_case("EMP-1")["case_id"]
    settle(store, cid)
    assert store.case(cid)["status"] in ("ATTENTION", "AWAITING_REVIEW")
    assert any(r["stage"] == "W2_S1_Security_Containment" and r["status"] == "FAILED" for r in store.runs(cid))
    impls["W2_S1_Security_Containment"] = scripted({}, calls)["W2_S1_Security_Containment"]
    assert "W2_S1_Security_Containment" in eng.recheck(cid)
    settle(store, cid)
    assert store.stage_done(cid, "W2_S1_Security_Containment")


def test_ae_callback_api(env):
    store, eng, calls, mp = env
    from app.main import create_app
    mp.setattr("app.engine.IMPL", scripted({}, calls))
    client = TestClient(create_app(store, eng, start_background=False))
    c = store.create_case("OFF-1-AAAA", "EMP-1", "Test", "exit-1", "ae_e2e", {"Employee_ID": "EMP-1"})
    h = {"Authorization": "Bearer " + "t" * 40}
    assert client.post("/v1/events", json={"case_id": c["case_id"], "Step_Name": "x"}).status_code == 401
    assert client.post("/v1/events", json={"case_id": c["case_id"], "Step_Name": "x"}, headers={"Authorization": "Bearer wrong"}).status_code == 401
    r = client.post("/v1/events", headers=h, json={"Case_ID": c["case_id"], "Workflow_Name": "Workflow 1", "Employee_ID": "EMP-1",
                                                   "Ticket_Number": "INC0010001", "Step_Name": "Step 1", "HITL_Stage": None,
                                                   "Status": "Success", "Error_Details": None})
    assert r.status_code == 200 and r.json()["status"] == "SUCCESS"
    run = client.post(f"/v1/cases/{c['case_id']}/stage-runs", headers=h, json={"stage": "W1_S1_Intake_Ticket"}).json()
    t = client.post(f"/v1/cases/{c['case_id']}/hitl", headers=h, json={"checkpoint": 1, "payload": {"ticket": "INC1"}}).json()
    assert client.get(f"/v1/hitl/{t['task_id']}", headers=h).json()["status"] == "PENDING"
    assert client.post(f"/api/hitl/{t['task_id']}/decision", json={"decision": "APPROVED", "by": "hr"}).status_code == 200
    assert client.get(f"/v1/hitl/{t['task_id']}", headers=h).json()["status"] == "APPROVED"
    assert calls == []  # e2e mode: the orchestrator does not launch stages itself
    r = client.post(f"/v1/stage-runs/{run['run_id']}/result", headers=h, json={"outcome": "HITL_1", "hitl": {"payload": {}}})
    assert r.json()["status"] == "COMPLETED"
    assert client.post(f"/v1/stage-runs/{run['run_id']}/result", headers=h, json={"outcome": "FAILED"}).json()["status"] == "COMPLETED"
    ctx = client.patch(f"/v1/cases/{c['case_id']}/context", headers=h, json={"Ticket_Number": "INC1", "Ticket_Sys_ID": "abc"}).json()
    assert ctx["Ticket_Number"] == "INC1" and store.case(c["case_id"])["ticket_sys_id"] == "abc"
    d = client.get(f"/api/cases/{c['case_id']}").json()
    assert len(d["events"]) >= 2 and d["hitl"][0]["status"] == "APPROVED"


def test_templates_render_all_placeholders():
    values = {k: f"<{k}>" for k in ("Employee_Name", "Employee_ID", "Employee_Email", "HR_Email", "Manager_Email", "Manager_Name",
                                     "New_Employee_Email", "New_Employee_Name", "Ticket_Number", "Last_Working_Day",
                                     "Personal_Email", "Pending_Amount", "Payment_Transaction_ID", "Pending_Devices")}
    for tid in templates.TEMPLATES:
        m = templates.render(tid, values)
        assert "[" not in m["subject"] and "[" not in m["body"], tid
        assert m["to"] and all(a.startswith("<") for a in m["to"] + m["cc"])
    t4 = templates.render("T4_DEVICE_HANDOVER_PENDING", values)
    assert t4["to"] == ["<Personal_Email>"] and t4["cc"] == ["<Manager_Email>", "<HR_Email>"]


def test_ae_mail_without_headers_links_by_subject(env):
    store, *_ = env
    from app import mailer
    c = store.create_case("OFF-2-BBBB", "EMP-2", "Test", "exit-2", "ae_staged", {})
    store.update_case(c["case_id"], ticket_number="RITM0012345")
    values = {"Employee_Name": "Test", "Employee_ID": "EMP-2", "Ticket_Number": "RITM0012345", "Personal_Email": "p@x",
              "HR_Email": "h@x", "Manager_Email": "m@x", "Employee_Email": "e@x", "New_Employee_Email": "n@x"}
    for tid in templates.TEMPLATES:
        m = templates.render(tid, values)
        assert mailer.infer_template(m["subject"]) == tid
        assert mailer.link_case(store, m["subject"], m["body"]) == c["case_id"], tid
    assert mailer.link_case(store, "unrelated", "") is None


def test_ae_launch_uses_one_workflow_and_run_mode(env):
    store, eng, calls, mp = env
    sent = []

    class FakeAE:
        def execute(self, name, params):
            sent.append((name, params))
            return "req-1"
    eng.ae_factory = FakeAE
    c = store.create_case("OFF-3-CCCC", "EMP-3", "Test", "exit-3", "ae_staged", {})
    eng.run_stage(c["case_id"], "W2_S2_KT_Check", wait=True)
    c2 = store.create_case("OFF-4-DDDD", "EMP-4", "Test", "exit-4", "ae_e2e", {})
    eng._launch_e2e(c2)
    assert [n for n, _ in sent] == ["Offboarding_E2E_Orchestrator"] * 2
    assert sent[0][1]["P_Run_Mode"] == "STAGE" and sent[0][1]["P_Current_Step"] == "W2_S2_KT_Check"
    assert sent[1][1]["P_Run_Mode"] == "E2E"


def _to_settlement(store, eng, cid):
    for n in (1, 2, 4, 3):
        eng.decide(pending(store, cid, n)["task_id"], "APPROVED", "r", None)
        settle(store, cid)


def test_hitl5_approval_runs_rotation_and_releases_held_closure(env):
    store, eng, calls, mp = env
    mp.setattr("app.engine.IMPL", scripted({
        "W1_S1_Intake_Ticket": ["HITL_1"], "W1_S2_KT_Initiation": ["HITL_2"], "W2_S3_Device_Handover": ["HITL_3"],
        "W2_S4_Identity_Final": ["HITL_4"], "W2_S1b_PAM_Credentials": ["HITL_5"],
        "W2_S6_Close": ["HALTED_PAM_ROTATION", "NEXT"]}, calls))
    cid = eng.start_case("EMP-1")["case_id"]
    settle(store, cid)
    assert any(t["checkpoint"] == 5 for t in store.hitl_list("PENDING", cid))
    _to_settlement(store, eng, cid)
    assert store.case(cid)["status"] != "CLOSED"  # closure held: shared credential not rotated yet
    assert store.case(cid)["tracks"]["closure"] == "WAITING_PAM_ROTATION"
    eng.decide(pending(store, cid, 5)["task_id"], "APPROVED", "pam.owner", None)
    settle(store, cid)
    assert "W2_S1c_PAM_Rotate" in calls
    assert calls.count("W2_S6_Close") == 2 and store.case(cid)["status"] == "CLOSED"


def test_hitl5_rejection_is_an_exception_not_a_failure(env):
    store, eng, calls, mp = env
    mp.setattr("app.engine.IMPL", scripted({
        "W1_S1_Intake_Ticket": ["HITL_1"], "W1_S2_KT_Initiation": ["HITL_2"], "W2_S3_Device_Handover": ["HITL_3"],
        "W2_S4_Identity_Final": ["HITL_4"], "W2_S1b_PAM_Credentials": ["HITL_5"],
        "W2_S6_Close": ["HALTED_PAM_ROTATION", "NEXT"]}, calls))
    cid = eng.start_case("EMP-1")["case_id"]
    settle(store, cid)
    _to_settlement(store, eng, cid)
    eng.decide(pending(store, cid, 5)["task_id"], "REJECTED", "pam.owner", "consumer owner unavailable")
    settle(store, cid)
    c = store.case(cid)
    assert "W2_S1c_PAM_Rotate" not in calls
    assert c["tracks"]["pam"] == "ROTATION_DECLINED_EXCEPTION" and c["context"]["PAM_Status"] == "DECLINED"
    assert c["status"] == "CLOSED"
