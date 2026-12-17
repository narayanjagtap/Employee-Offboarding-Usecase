"""WDT-AE: AutomationEdge-compatibility through GENERIC HTTP only (what AE's REST/SOAP/HTTP activities do): a raw form POST for the token,
raw JSON GETs with a bearer header, a raw text/xml SOAP envelope built by string templating, plain status-code branching and
retry on 429/503 with Retry-After. No Workday SDK and no AE plugin. This is NOT a live AutomationEdge run."""
import base64
import uuid

from tests.conftest import SECRET


def _token(c, client_id="supportflo-ae"):
    basic = base64.b64encode(f"{client_id}:{SECRET['client']}".encode()).decode()
    r = c.post("/auth/v1/token", content="grant_type=client_credentials",
               headers={"Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Basic {basic}"})
    assert r.status_code == 200
    j = r.json()
    assert set(j) >= {"access_token", "token_type", "expires_in"} and j["token_type"] == "Bearer"
    return j["access_token"]


def test_ae_rest_poll_pattern(env):
    """AE bot: token -> poll events feed with a cursor -> fetch each exit -> branch on status."""
    c = env.c
    tok = _token(c)
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/json"}
    cursor, seen = 0, []
    while True:
        r = c.get(f"/v1/workday/events?after_sequence={cursor}&limit=2", headers=h)
        assert r.status_code == 200
        page = r.json()
        for item in page["data"]:
            ev = item["event"]
            if not ev["event_type"].startswith(("EXIT_", "CONTRACT_END", "EMERGENCY_EXIT")):
                seen.append((ev["event_type"], None))  # e.g. EMPLOYMENT_REACTIVATED carries the NEW employment_id
                continue
            ex = c.get(f"/v1/workday/exits/{ev['exit_id']}?employment_id={ev['employment_id']}", headers=h)
            assert ex.status_code == 200
            seen.append((ev["event_type"], ex.json()["status"]))
        cursor = page["next_after_sequence"]
        if not page["has_more"]:
            break
    assert ("EXIT_APPROVED", "EFFECTIVE") in seen or ("EXIT_APPROVED", "APPROVED") in seen
    # re-polling from the last cursor returns nothing new (at-least-once consumers dedupe on event_id)
    assert c.get(f"/v1/workday/events?after_sequence={cursor}", headers=h).json()["data"] == []


def test_ae_soap_string_template(env):
    """AE SOAP activity: a hand-written envelope, Content-Type text/xml, no SOAPAction; branch on HTTP 200 vs 500 + faultstring."""
    template = ('<?xml version="1.0" encoding="UTF-8"?>'
                '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:bsvc="urn:com.workday/bsvc">'
                '<soapenv:Header><wsse:Security soapenv:mustUnderstand="1" '
                'xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"><wsse:UsernameToken>'
                '<wsse:Username>{user}</wsse:Username><wsse:Password>{pw}</wsse:Password></wsse:UsernameToken></wsse:Security></soapenv:Header>'
                '<soapenv:Body><bsvc:Get_Workday_Account_Request bsvc:version="v47.1"><bsvc:Request_References><bsvc:Workday_Account_Reference>'
                '<bsvc:ID bsvc:type="Employee_ID">{emp}</bsvc:ID></bsvc:Workday_Account_Reference></bsvc:Request_References>'
                '</bsvc:Get_Workday_Account_Request></soapenv:Body></soapenv:Envelope>')
    url = "/ccx/service/demo-enterprise/Human_Resources/v47.1"
    ok = env.c.post(url, content=template.format(user="ISU_SupportFlo_AE@demo-enterprise", pw=SECRET["isu"], emp="EMP-10482"),
                    headers={"Content-Type": "text/xml;charset=UTF-8"})
    assert ok.status_code == 200 and b"<wd:User_Name>rahul.mehta</wd:User_Name>" in ok.content
    bad = env.c.post(url, content=template.format(user="ISU_SupportFlo_AE@demo-enterprise", pw=SECRET["isu"], emp="EMP-00000"),
                     headers={"Content-Type": "text/xml;charset=UTF-8"})
    assert bad.status_code == 500 and b"<faultstring>" in bad.content
    # a missing tenant suffix is the documented Workday fault text
    r = env.c.post(url, content=template.format(user="ISU_SupportFlo_AE", pw=SECRET["isu"], emp="EMP-10482"),
                   headers={"Content-Type": "text/xml"})
    assert r.status_code == 500 and b"Customer id was not specified" in r.content


def test_ae_retry_on_throttle(env):
    """Rate-limit responses carry Retry-After; an AE retry loop can honour it."""
    env.login("scenario.admin")
    r = env.cpost("/console/v1/admin/fault-rules", {"surface": "CANONICAL", "operation": "hr.get_worker", "mode": "HTTP_429",
                                                    "occurrence": 1, "target_match": {}})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {_token(env.c)}"}
    first = env.c.get("/v1/workday/workers/EMP-10482", headers=h)
    assert first.status_code == 429 and first.headers.get("Retry-After") and first.json()["result_code"] == "RETRYABLE_ERROR"
    second = env.c.get("/v1/workday/workers/EMP-10482", headers=h)
    assert second.status_code == 200


def test_ae_reassign_with_idempotency(env):
    h = {"Authorization": f"Bearer {_token(env.c)}", "Content-Type": "application/json"}
    tasks = env.c.get("/v1/workday/workers/EMP-30001/pending-tasks", headers=h).json()["data"]
    tid = tasks[0]["task_id"]
    key = str(uuid.uuid4())
    body = '{"from_worker_id":"EMP-30001","to_worker_id":"EMP-30002","reason":"AE automated cover"}'
    a = env.c.post(f"/v1/workday/tasks/{tid}/reassign", content=body, headers={**h, "Idempotency-Key": key})
    b = env.c.post(f"/v1/workday/tasks/{tid}/reassign", content=body, headers={**h, "Idempotency-Key": key})
    assert a.status_code == b.status_code == 200 and a.json() == b.json() and b.headers["Idempotent-Replayed"] == "true"
