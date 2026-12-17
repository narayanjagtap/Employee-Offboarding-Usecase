"""SupportFlo Demo V1 additive surface: shared demo token, offboarding-requests view, offboarding-status update."""
from app.core.config import get_settings

EMP = "EMPLOYMENT-10482-IN"
EXIT = "exit-2026-482"


def _approve_rahul_exit(env):
    env.login("hr.partner")
    rahul = env.c.get("/console/v1/workers?search=EMP-10482").json()["data"][0]
    r = env.cpost("/console/v1/terminations", {
        "worker_wid": rahul["wid"], "termination_date": "2026-12-11", "last_day_of_work": "2026-12-11",
        "exact_effective_at": "2026-12-11T12:30:00Z", "primary_reason": "TERM_VOLUNTARY_RESIGNATION", "comment": "planned"})
    assert r.status_code == 201, r.text
    env.login("manager.anita")
    task = next(t for t in env.c.get("/console/v1/tasks").json()["data"] if t["event"]["subject_worker_id"] == "EMP-10482")
    assert env.cpost(f"/console/v1/tasks/{task['step_wid']}/approve", {"comment": "ok"}).status_code == 200
    env.login("hr.partner")
    for _ in range(2):
        step = next(s for s in env.c.get("/console/v1/tasks").json()["data"] if s["event"]["subject_worker_id"] == "EMP-10482")
        assert env.cpost(f"/console/v1/tasks/{step['step_wid']}/approve", {"comment": "ok"}).status_code == 200


def _put_status(env, body, token=None):
    tok = token or env.token()
    return env.c.put(f"/v1/workday/exits/{EXIT}/offboarding-status", json=body, headers={"Authorization": f"Bearer {tok}"})


def test_offboarding_requests_and_status(env):
    assert all(d["exit_id"] != EXIT for d in env.get("/v1/workday/offboarding-requests").json()["data"])  # not approved yet
    _approve_rahul_exit(env)

    data = env.get("/v1/workday/offboarding-requests").json()["data"]
    req = next(d for d in data if d["exit_id"] == EXIT)
    assert req["employee_id"] == "EMP-10482" and req["employment_id"] == EMP and req["approval_ref"] == "HR-APP-482"
    assert req["exit_status"] == "APPROVED" and req["notice_period_completed"] is False
    assert req["manager_id"] == "EMP-20001" and req["manager_email"]
    assert req["new_employee_id"] == "EMP-20002" and req["new_employee_name"].startswith("Priya")
    assert req["personal_email"] == "rahul.mehta@personal.example" and req["hr_email"]
    assert req["offboarding_status"] == "PENDING" and req["last_working_day"] == "2026-12-11"
    assert all(d["employee_id"] != "EMP-10483" for d in data)  # decoy has no exit

    # Guards: wrong employment, completion before effective, bad enum
    assert _put_status(env, {"status": "IN_PROGRESS", "employment_id": "EMPLOYMENT-10483-GB"}).status_code == 409
    assert _put_status(env, {"status": "COMPLETED", "employment_id": EMP}).status_code == 409
    assert _put_status(env, {"status": "DONE", "employment_id": EMP}).status_code in (400, 422)

    r = _put_status(env, {"status": "IN_PROGRESS", "employment_id": EMP, "ticket_number": "RITM0010001"})
    assert r.status_code == 200 and r.json()["result_code"] == "COMPLETED", r.text
    assert _put_status(env, {"status": "IN_PROGRESS", "employment_id": EMP}).json()["result_code"] == "ALREADY_IN_DESIRED_STATE"

    # Clock passes the effective instant -> notice period complete -> offboarding can be completed
    assert env.qa("POST", "/qa/v1/clock/advance", json={"duration": "P3D"}).status_code == 200
    req = next(d for d in env.get("/v1/workday/offboarding-requests").json()["data"] if d["exit_id"] == EXIT)
    assert req["notice_period_completed"] is True and req["offboarding_status"] == "IN_PROGRESS"
    assert req["offboarding_ticket_number"] == "RITM0010001"
    assert _put_status(env, {"status": "COMPLETED", "employment_id": EMP}).status_code == 200
    assert all(d["exit_id"] != EXIT for d in env.get("/v1/workday/offboarding-requests").json()["data"])
    done = env.get("/v1/workday/offboarding-requests?status=all").json()["data"]
    assert next(d for d in done if d["exit_id"] == EXIT)["offboarding_status"] == "COMPLETED"
    # the exit itself is untouched by the SupportFlo status
    ex = env.get(f"/v1/workday/exits/{EXIT}?employment_id={EMP}").json()
    assert ex["status"] == "EFFECTIVE"


def test_offboarding_status_needs_write_scope(env):
    _approve_rahul_exit(env)
    tok = env.token("supportflo-ae", "supportflo.exits.read")
    r = _put_status(env, {"status": "IN_PROGRESS", "employment_id": EMP}, token=tok)
    assert r.status_code == 403


def test_shared_demo_token(env, monkeypatch):
    shared = "sf-demo-shared-token-for-tests-0123456789"
    hdr = {"Authorization": f"Bearer {shared}"}
    assert env.c.get("/v1/workday/workers/EMP-10482", headers=hdr).status_code == 401  # disabled by default
    monkeypatch.setattr(get_settings(), "shared_demo_token", shared)
    r = env.c.get("/v1/workday/workers/EMP-10482", headers=hdr)
    assert r.status_code == 200 and r.json()["worker_id"] == "EMP-10482", r.text
    assert env.c.get("/v1/workday/workers/EMP-10482", headers={"Authorization": "Bearer wrong-token-value"}).status_code == 401
    # same permissions as the supportflo-ae client: no sensitive scope, so exit_reason stays hidden
    _approve_rahul_exit(env)
    ex = env.c.get(f"/v1/workday/exits/{EXIT}?employment_id={EMP}", headers=hdr).json()
    assert ex["exit_reason"] is None
    monkeypatch.setattr(get_settings(), "mode", "production-like")
    assert env.c.get("/v1/workday/workers/EMP-10482", headers=hdr).status_code == 401
