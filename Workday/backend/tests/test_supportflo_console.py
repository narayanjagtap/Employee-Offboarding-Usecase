"""Console read-only view of the SupportFlo offboarding data (GET /console/v1/terminations/{exit_id}/supportflo-offboarding)."""
from tests.test_supportflo_demo import EMP, EXIT, _approve_rahul_exit, _put_status

PATH = f"/console/v1/terminations/{EXIT}/supportflo-offboarding"


def test_console_supportflo_view_matches_runtime_and_tracks_status(env):
    _approve_rahul_exit(env)  # leaves hr.partner signed in
    v = env.c.get(PATH)
    assert v.status_code == 200, v.text
    v = v.json()
    runtime = next(d for d in env.get("/v1/workday/offboarding-requests").json()["data"] if d["exit_id"] == EXIT)
    for k, val in runtime.items():
        if k != "observed_at":
            assert v[k] == val, k  # same view builder as the SupportFlo runtime endpoint
    assert v["is_offboarding_request"] is True and v["offboarding_status"] == "PENDING"
    assert v["offboarding_note"] is None and v["history"] == []
    assert v["manager_name"] and v["new_employee_id"] == "EMP-20002" and v["personal_email"] == "rahul.mehta@personal.example"

    assert _put_status(env, {"status": "IN_PROGRESS", "employment_id": EMP, "ticket_number": "RITM0010003",
                             "note": "Offboarding started"}).status_code == 200
    assert env.qa("POST", "/qa/v1/clock/advance", json={"duration": "P3D"}).status_code == 200
    assert _put_status(env, {"status": "COMPLETED", "employment_id": EMP, "note": "All steps done"}).status_code == 200

    v = env.c.get(PATH).json()
    assert v["offboarding_status"] == "COMPLETED" and v["offboarding_ticket_number"] == "RITM0010003"
    assert v["offboarding_note"] == "All steps done" and v["offboarding_status_updated_at"] and v["offboarding_updated_by"]
    assert v["notice_period_completed"] is True and v["exit_status"] == "EFFECTIVE"
    assert [(h["from_status"], h["to_status"]) for h in v["history"]] == [("PENDING", "IN_PROGRESS"), ("IN_PROGRESS", "COMPLETED")]
    assert v["history"][-1]["ticket_number"] == "RITM0010003"

    row = next(r for r in env.c.get("/console/v1/terminations").json()["data"] if r["exit_id"] == EXIT)
    assert row["supportflo_offboarding_status"] == "COMPLETED"


def test_console_supportflo_view_before_approval(env):
    env.login("hr.partner")
    rahul = env.c.get("/console/v1/workers?search=EMP-10482").json()["data"][0]
    r = env.cpost("/console/v1/terminations", {"worker_wid": rahul["wid"], "termination_date": "2026-12-11",
                                               "primary_reason": "TERM_VOLUNTARY_RESIGNATION", "comment": "planned"})
    assert r.status_code == 201, r.text
    v = env.c.get(PATH).json()
    assert v["exit_status"] == "PENDING_APPROVAL" and v["is_offboarding_request"] is False and v["history"] == []
    row = next(r for r in env.c.get("/console/v1/terminations").json()["data"] if r["exit_id"] == EXIT)
    assert row["supportflo_offboarding_status"] is None


def test_console_supportflo_view_auth_roles_and_tenant(env):
    _approve_rahul_exit(env)
    env.c.cookies.clear()
    r = env.c.get(PATH)
    assert r.status_code == 401
    env.login("viewer")
    r = env.c.get(PATH)
    assert r.status_code == 403 and r.json()["code"] == "SIM-ROLE-REQUIRED"
    env.login("hr.partner")
    assert env.c.get(PATH, headers={"X-WDSim-Tenant": "not-my-tenant"}).status_code == 403
    assert env.c.get("/console/v1/terminations/exit-does-not-exist/supportflo-offboarding").status_code == 404
    # a runtime SupportFlo bearer token is not a console session
    env.c.cookies.clear()
    assert env.get(PATH).status_code == 401
