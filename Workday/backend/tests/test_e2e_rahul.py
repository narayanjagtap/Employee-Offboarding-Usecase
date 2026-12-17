"""WDT-E2E-01: Rahul Mehta (EMP-10482) planned resignation, end to end across every plane.
HR initiates in the console -> manager and HR approve -> SupportFlo (supportflo-ae client) reads the canonical exit, event feed, pending
tasks, account and direct reports, reassigns, transfers the manager role -> clock passes the effective instant -> exit EFFECTIVE,
Workday account EXPIRED (tenant profile SET_EXPIRATION), SOAP Get_Workers shows the worker terminated. Workday never disables Entra."""
from lxml import etree

WD = "{urn:com.workday/bsvc}"
EMP = "EMPLOYMENT-10482-IN"


def _exit(env, exit_id, client="supportflo-ae"):
    r = env.get(f"/v1/workday/exits/{exit_id}?employment_id={EMP}", client)
    assert r.status_code == 200, r.text
    return r.json()


def test_rahul_end_to_end(env):
    # 1. HR Partner initiates in the console (HR_PARTNER role)
    env.login("hr.partner")
    rahul = env.c.get("/console/v1/workers?search=EMP-10482").json()["data"][0]
    assert rahul["worker_id"] == "EMP-10482" and rahul["active"] is True
    r = env.cpost("/console/v1/terminations", {
        "worker_wid": rahul["wid"], "termination_date": "2026-12-11", "last_day_of_work": "2026-12-11",
        "exact_effective_at": "2026-12-11T12:30:00Z", "primary_reason": "TERM_VOLUNTARY_RESIGNATION", "comment": "planned resignation"})
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["exit_id"] == "exit-2026-482" and t["approval_ref"] == "HR-APP-482"
    assert t["bp_status"] == "IN_PROGRESS" and t["status"] == "PENDING_APPROVAL"

    # 2. SupportFlo sees a pending exit and no approval event yet (a request alone is not a completed termination)
    ex = _exit(env, "exit-2026-482")
    assert ex["status"] == "PENDING_APPROVAL" and ex["employment_checks"]["employment_status"] == "ACTIVE"
    assert ex["exit_reason"] is None, "exit_reason requires supportflo.sensitive.read"
    assert _exit(env, "exit-2026-482", "hr-integration")["exit_reason"]["code"] == "TERM_VOLUNTARY_RESIGNATION"
    feed = env.get("/v1/workday/events?exit_id=exit-2026-482").json()
    assert feed["data"] == []

    # 3. Manager approval is pending with Anita (EMP-20001); SupportFlo reassigns it to Priya (EMP-20002) and back is idempotent
    tasks = env.get("/v1/workday/workers/EMP-20001/pending-tasks").json()["data"]
    task = next(x for x in tasks if x["subject_worker_id"] == "EMP-10482")
    assert task["step_name"] == "Manager Approval" and task["reassignable"] is True
    body = {"from_worker_id": "EMP-20001", "to_worker_id": "EMP-20002", "reason": "Anita on leave"}
    r1 = env.post(f"/v1/workday/tasks/{task['task_id']}/reassign", idem="reassign-1", json=body)
    assert r1.status_code == 200 and r1.json()["result_code"] == "COMPLETED" and r1.json()["assignees"] == ["EMP-20002"], r1.text
    r2 = env.post(f"/v1/workday/tasks/{task['task_id']}/reassign", idem="reassign-1", json=body)
    assert r2.headers.get("Idempotent-Replayed") == "true" and r2.json() == r1.json()
    r3 = env.post(f"/v1/workday/tasks/{task['task_id']}/reassign", idem="reassign-2", json=body)
    assert r3.json()["result_code"] == "ALREADY_IN_DESIRED_STATE"

    # 4. Approvals: Priya is not a console user, so HR Admin acts for the manager step; HR Partner approves and completes the to-do
    env.login("manager.anita")
    assert env.cpost(f"/console/v1/tasks/{task['task_id']}/approve", {"comment": "x"}).status_code == 403  # no longer the assignee
    env.login("hr.admin")
    assert env.cpost(f"/console/v1/tasks/{task['task_id']}/approve", {"comment": "approved for manager"}).status_code == 200
    env.login("hr.partner")
    for expected in ("HR Partner Approval", "HR Partner: Confirm Final Settlement"):
        mine = env.c.get("/console/v1/tasks").json()["data"]
        step = next(s for s in mine if s["event"]["subject_worker_id"] == "EMP-10482")
        assert step["name"] == expected
        r = env.cpost(f"/console/v1/tasks/{step['step_wid']}/approve", {"comment": "ok"})
        assert r.status_code == 200, r.text
    assert r.json()["status"] == "SUCCESSFULLY_COMPLETED"

    # 5. Canonical exit APPROVED with the exact instant; native next-day rule kept separately (never midnight UTC)
    ex = _exit(env, "exit-2026-482")
    assert ex["status"] == "APPROVED" and ex["effective_basis"] == "EXACT_APPROVED_INSTANT"
    assert ex["effective_at"] == "2026-12-11T12:30:00Z"
    assert ex["native_effective_at"] == "2026-12-11T18:30:01Z"  # 00:00:01 on 12 Dec in Asia/Kolkata
    assert ex["effective_timezone"] == "Asia/Kolkata" and ex["employment_checks"]["employment_status"] == "PENDING_END"
    assert ex["authority"]["bp_status"] == "SUCCESSFULLY_COMPLETED" and ex["manager_id"] == "EMP-20001"

    # 6. Event feed: exactly one EXIT_APPROVED for this exit
    feed = env.get("/v1/workday/events?exit_id=exit-2026-482").json()["data"]
    assert [e["event"]["event_type"] for e in feed] == ["EXIT_APPROVED"]
    ev = feed[0]["event"]
    assert ev["exit_id"] == "exit-2026-482" and ev["employment_id"] == EMP and ev["source_version"] == ex["source_version"]

    # 7. Workday account: expiration set to the effective instant, still ENABLED before it (SET_EXPIRATION profile)
    acc = env.get("/v1/workday/workers/EMP-10482/account").json()
    assert acc["state"] == "ENABLED" and acc["account_disabled"] is False
    assert acc["account_expires_at"].startswith("2026-12-11T12:30:00")

    # 8. Manager role transfer of Rahul's supervisory org to Priya
    dr = env.get("/v1/workday/workers/EMP-10482/direct-reports").json()
    assert {o["id"] for o in dr["manages_organizations"]} == {"SUP-ITOPS"} and dr["data"]
    tr = env.post("/v1/workday/workers/EMP-10482/manager-role-transfers", idem="mrt-1", json={
        "organization_ids": ["SUP-ITOPS"], "successor_worker_id": "EMP-20002", "effective_date": "2026-12-11", "reason": "exit-2026-482"})
    assert tr.status_code == 200 and tr.json()["result_code"] == "COMPLETED", tr.text
    assert env.get("/v1/workday/workers/EMP-10482/direct-reports").json()["manages_organizations"] == []

    # 9. SOAP before the effective instant: still active, no Terminated flag
    soap = env.soap("Human_Resources", '<wd:Get_Workers_Request wd:version="v47.1"><wd:Request_References>'
                    '<wd:Worker_Reference><wd:ID wd:type="Employee_ID">EMP-10482</wd:ID></wd:Worker_Reference></wd:Request_References>'
                    '</wd:Get_Workers_Request>')
    assert soap.status_code == 200, soap.text
    doc = etree.fromstring(soap.content)
    assert doc.findtext(f".//{WD}Worker_Status_Data/{WD}Active") == "1"

    # 10. Clock passes the effective instant (QA plane) -> EFFECTIVE, account EXPIRED, SOAP terminated
    r = env.qa("POST", "/qa/v1/clock/advance", json={"duration": "P3D"})
    assert r.status_code == 200, r.text
    ex = _exit(env, "exit-2026-482")
    assert ex["status"] == "EFFECTIVE" and ex["employment_checks"]["employment_status"] == "ENDED"
    assert env.get("/v1/workday/workers/EMP-10482/account").json()["state"] == "EXPIRED"
    doc = etree.fromstring(env.soap("Human_Resources", '<wd:Get_Workers_Request wd:version="v47.1"><wd:Request_References>'
                                    '<wd:Worker_Reference><wd:ID wd:type="Employee_ID">EMP-10482</wd:ID></wd:Worker_Reference>'
                                    '</wd:Request_References></wd:Get_Workers_Request>').content)
    assert doc.findtext(f".//{WD}Worker_Status_Data/{WD}Active") == "0"
    assert doc.findtext(f".//{WD}Worker_Status_Data/{WD}Terminated") == "1"
    assert doc.findtext(f".//{WD}Worker_Status_Data/{WD}Termination_Date") == "2026-12-11"

    # 11. Oracle agrees and the audit chain verifies
    o = env.qa("GET", "/qa/v1/oracle/workers/EMP-10482").json()
    assert o["computed_active"] is False and o["account"]["state"] == "EXPIRED"
    env.login("auditor")
    assert env.c.get("/console/v1/audit-events?limit=5").json()["chain"]["valid"] is True


def test_same_name_disambiguation(env):
    """Two synthetic workers are both named Rahul Mehta: the canonical exit requires employment_id and rejects a mismatch."""
    r = env.get("/v1/workday/exits/exit-2026-470?employment_id=EMPLOYMENT-10482-IN")
    assert r.status_code == 409 and r.json()["code"] == "SIM-EMPLOYMENT-MISMATCH"
    w1 = env.get("/v1/workday/workers/EMP-10482").json()
    w2 = env.get("/v1/workday/workers/EMP-10483").json()
    assert w1["display_name"] == w2["display_name"] and w1["work_email"] != w2["work_email"]
