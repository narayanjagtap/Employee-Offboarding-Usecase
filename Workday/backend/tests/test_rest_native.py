"""WDT-REST: native Workday REST surfaces. Every 2xx body is validated against the archived Workday OAS schema for that path."""
import pytest

from tests import oas

STEPS = "/businessProcess/v1"


def test_staffing_workers_and_jobs(env):
    r = env.get("/staffing/v7/workers?limit=100")
    assert r.status_code == 200
    body = r.json()
    oas.validate("staffing", "/workers", body)
    assert body["total"] == 16 and len(body["data"]) == 16
    rahul = next(w for w in body["data"] if w.get("workerId") == "EMP-10482")
    one = env.get(f"/staffing/v7/workers/{rahul['id']}").json()
    oas.validate("staffing", "/workers/{ID}", one)
    jobs = env.get("/staffing/v7/jobs?limit=100").json()
    oas.validate("staffing", "/jobs", jobs)
    j = env.get(f"/staffing/v7/jobs/{jobs['data'][0]['id']}").json()
    oas.validate("staffing", "/jobs/{ID}", j)


def test_reference_id_forms(env):
    a = env.get("/staffing/v7/workers/Employee_ID=EMP-10482")
    assert a.status_code == 200, a.text
    b = env.get(f"/staffing/v7/workers/{a.json()['id']}")
    assert a.json() == b.json()
    assert env.get("/staffing/v7/workers/Employee_ID=EMP-00000").status_code == 404
    assert env.get("/staffing/v7/workers/not-a-wid").status_code in (400, 404)


def test_paging_limits(env):
    assert env.get("/staffing/v7/workers").json()["data"].__len__() == 16
    assert env.get("/staffing/v7/workers?limit=101").status_code == 400
    r = env.get("/staffing/v7/workers?limit=5&offset=5").json()
    assert len(r["data"]) == 5 and r["total"] == 16
    err = env.get("/staffing/v7/workers?limit=0").json()
    assert "error" in err and "errors" in err and "request_id" not in err  # native error shape, not the canonical superset


def test_common_workers(env):
    rahul = env.get("/staffing/v7/workers/Employee_ID=EMP-10482").json()
    w = env.get(f"/common/v1/workers/{rahul['id']}")
    assert w.status_code == 200
    oas.validate("common", "/workers/{ID}", w.json())
    dr = env.get(f"/common/v1/workers/{rahul['id']}/directReports").json()
    oas.validate("common", "/workers/{ID}/directReports", dr)
    assert dr["total"] >= 1
    org_id = w.json()["primaryJob"]["supervisoryOrganization"]["id"] if "primaryJob" in w.json() else None
    if org_id:
        o = env.get(f"/common/v1/supervisoryOrganizations/{org_id}")
        assert o.status_code == 200
        oas.validate("common", "/supervisoryOrganizations/{ID}", o.json())


def test_business_process_reads_and_approve(env):
    assert env.get(f"{STEPS}/events").json() == {"total": 0, "data": []}  # the list is per worker
    ev = env.get(f"{STEPS}/events?worker=Employee_ID=EMP-80040").json()
    oas.validate("businessProcess", "/events", ev)
    tom = ev["data"][0]
    assert "Tom Becker" in tom["descriptor"]
    one = env.get(f"{STEPS}/events/{tom['id']}").json()
    oas.validate("businessProcess", "/events/{ID}", one)
    for sub in ("inProgressSteps", "completedSteps", "remainingSteps"):
        r = env.get(f"{STEPS}/events/{tom['id']}/{sub}")
        assert r.status_code == 200, (sub, r.text)
        oas.validate("businessProcess", f"/events/{{ID}}/{sub}", r.json())
    # hr-integration has the APPROVE policy: its eventSteps list shows Tom's awaiting step
    steps = env.get(f"{STEPS}/eventSteps", "hr-integration").json()
    oas.validate("businessProcess", "/eventSteps", steps)
    step = steps["data"][0]
    oas.validate("businessProcess", "/eventSteps/{ID}", env.get(f"{STEPS}/eventSteps/{step['id']}", "hr-integration").json())
    r = env.post(f"{STEPS}/eventSteps/{step['id']}/approve", "hr-integration", json={"comment": "approved via REST"})
    assert r.status_code in (200, 201), r.text
    oas.validate("businessProcess", "/eventSteps/{ID}/approve", r.json(), "post", "201")
    # supportflo-ae has only VIEW/REASSIGN: approving is refused
    nxt = env.get(f"{STEPS}/eventSteps", "hr-integration").json()["data"]
    if nxt:
        d = env.post(f"{STEPS}/eventSteps/{nxt[0]['id']}/approve", json={"comment": "x"})
        assert d.status_code == 403


def test_bp_cancel_and_rescind(env):
    tom = env.get(f"{STEPS}/events?worker=Employee_ID=EMP-80040").json()["data"][0]
    grace = env.get(f"{STEPS}/events?worker=Employee_ID=EMP-80041").json()["data"][0]
    assert env.post(f"{STEPS}/events/{tom['id']}/cancel", json={"comment": "x"}).status_code == 403  # read-only client
    r = env.post(f"{STEPS}/events/{tom['id']}/cancel", "hr-integration", json={"comment": "withdrawn"})
    assert r.status_code in (200, 201), r.text
    oas.validate("businessProcess", "/events/{ID}/cancel", r.json(), "post", "201")
    r = env.post(f"{STEPS}/events/{grace['id']}/rescind", "hr-integration", json={"comment": "retirement withdrawn"})
    assert r.status_code in (200, 201), r.text
    oas.validate("businessProcess", "/events/{ID}/rescind", r.json(), "post", "201")
    ex = env.get("/v1/workday/exits/exit-2026-470?employment_id=EMPLOYMENT-80041-US").json()
    assert ex["status"] == "RESCINDED"
    feed = [e["event"]["event_type"] for e in env.get("/v1/workday/events?exit_id=exit-2026-470").json()["data"]]
    assert feed[-1] == "EXIT_RESCINDED"


@pytest.mark.parametrize("q,n", [
    ("SELECT employeeID, worker FROM allWorkers WHERE active = true LIMIT 50", 16),
    ("SELECT employeeID FROM allWorkers WHERE hasAdditionalJobs = true", 1),
    ("SELECT employeeID, workdayAccountState FROM allWorkers WHERE employeeID = 'EMP-80042'", 1),
])
def test_wql(env, q, n):
    r = env.get("/wql/v1/data", params={"query": q})
    assert r.status_code == 200, r.text
    oas.validate("wql", "/data", r.json())
    if n is not None:
        assert r.json()["total"] == n


def test_wql_rejects_unknown(env):
    assert env.get("/wql/v1/data", params={"query": "DROP TABLE workers"}).status_code == 400
    assert env.get("/wql/v1/data", params={"query": "SELECT ssn FROM allWorkers"}).status_code == 400


def test_constrained_isu_sees_only_finance(env):
    body = env.get("/staffing/v7/workers?limit=100", "restricted").json()
    ids = {w["workerId"] for w in body["data"]}
    # SUP-FIN members, including Kavya's additional Finance job (T07)
    assert ids == {"EMP-40001", "EMP-10483", "EMP-80041", "EMP-50010"}, ids
    assert env.get("/staffing/v7/workers/Employee_ID=EMP-10482", "restricted").status_code == 404
