"""Broad smoke across every plane: each call must return its documented status class."""


def test_health(client):
    assert client.get("/health/live").status_code == 200
    r = client.get("/health/ready")
    assert r.status_code == 200, r.text
    assert client.get("/version").json()["version"]


def test_runtime_reads(env):
    for p in ("/v1/workday/workers/EMP-10482", "/v1/workday/workers/EMP-10482/employments", "/v1/workday/events",
              "/v1/workday/workers/EMP-20001/pending-tasks", "/v1/workday/workers/EMP-10482/account", "/v1/workday/roster/changes?since=2026-01-01T00:00:00Z",
              "/v1/workday/workers/EMP-10482/direct-reports", "/v1/workday/exits/exit-2026-470?employment_id=EMPLOYMENT-80041-US", "/v1/workday/exits/exit-2026-470/versions?employment_id=EMPLOYMENT-80041-US",
              "/staffing/v7/workers?limit=5", "/staffing/v7/jobs?limit=5", "/businessProcess/v1/events", "/businessProcess/v1/eventSteps",
              "/wql/v1/data?query=SELECT%20employeeID,worker%20FROM%20allWorkers%20LIMIT%203"):
        r = env.get(p)
        assert r.status_code == 200, (p, r.status_code, r.text[:400])


def test_console_reads(env):
    env.login("hr.admin")
    for p in ("/console/v1/auth/session", "/console/v1/dashboard/summary", "/console/v1/workers", "/console/v1/terminations",
              "/console/v1/business-processes", "/console/v1/tasks?scope=all", "/console/v1/supervisory-organizations",
              "/console/v1/termination-reasons", "/console/v1/positions?vacant=true", "/console/v1/workers?search=Rahul"):
        r = env.c.get(p)
        assert r.status_code == 200, (p, r.status_code, r.text[:400])


def test_admin_reads(env):
    env.login("security.admin")
    for p in ("/console/v1/admin/oauth-clients", "/console/v1/admin/isus", "/console/v1/admin/security-groups", "/console/v1/admin/users",
              "/console/v1/admin/system/health", "/console/v1/admin/system/database", "/console/v1/workday-accounts"):
        r = env.c.get(p)
        assert r.status_code == 200, (p, r.status_code, r.text[:400])
    env.login("scenario.admin")
    for p in ("/console/v1/admin/scenarios", "/console/v1/admin/clock", "/console/v1/admin/tenant-profile", "/console/v1/admin/bp-definitions",
              "/console/v1/admin/fault-rules", "/console/v1/admin/fault-log"):
        r = env.c.get(p)
        assert r.status_code == 200, (p, r.status_code, r.text[:400])
    env.login("integration.admin")
    for p in ("/console/v1/integration-events", "/console/v1/webhook-subscriptions", "/console/v1/imports", "/console/v1/reconciliation-runs"):
        r = env.c.get(p)
        assert r.status_code == 200, (p, r.status_code, r.text[:400])
    env.login("auditor")
    r = env.c.get("/console/v1/audit-events")
    assert r.status_code == 200, r.text[:400]
    assert r.json()["chain"]["valid"] is True


def test_soap_get_workers(env):
    r = env.soap("Human_Resources", '<wd:Get_Workers_Request wd:version="v47.1"><wd:Response_Filter><wd:Count>5</wd:Count></wd:Response_Filter></wd:Get_Workers_Request>')
    assert r.status_code == 200, r.text[:1500]
    assert b"Get_Workers_Response" in r.content


def test_wsdl(env):
    r = env.c.get("/ccx/service/demo-enterprise/Staffing/v47.1?wsdl")
    assert r.status_code == 200
    from lxml import etree
    doc = etree.fromstring(r.content)
    ops = {o.get("name") for o in doc.iter("{http://schemas.xmlsoap.org/wsdl/}operation")}
    assert ops == {"Terminate_Employee", "Import_Terminate_Employee", "End_Contingent_Worker_Contract"}


def test_qa(env):
    r = env.qa("GET", "/qa/v1/oracle/workers/EMP-10482")
    assert r.status_code == 200, r.text[:400]
