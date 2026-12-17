"""WDT-SOAP: every implemented v47.1 operation. Requests are XSD-valid; every response Body (and fault detail) is validated against the
archived v47.1 schema AND the appinfo ID-type enumerations (XSD alone does not check @wd:type)."""
import pytest
from lxml import etree

from app.soap import schema
from tests.conftest import drain

WD = "urn:com.workday/bsvc"
W = f"{{{WD}}}"
SOAP = "{http://schemas.xmlsoap.org/soap/envelope/}"
V = 'wd:version="v47.1"'


def body_el(resp):
    doc = etree.fromstring(resp.content)
    body = doc.find(f"{SOAP}Body")
    kids = [c for c in body if isinstance(c.tag, str)]
    return kids[0] if kids else None


def assert_valid(service: str, el):
    svc = schema.service(service)
    errs = svc.validate(el)
    assert errs == [], errs[:5]
    assert svc.id_type_violations(el) == []


def ok(resp, service: str):
    assert resp.status_code == 200, resp.text[:2000]
    el = body_el(resp)
    assert_valid(service, el)
    return el


def fault(resp, code: str | None = None):
    assert resp.status_code == 500, resp.text[:1500]
    f = body_el(resp)
    assert f.tag == f"{SOAP}Fault"
    detail = f.find("detail")
    if detail is not None and len(detail):
        d = detail[0]
        assert d.tag in (f"{W}Validation_Fault", f"{W}Processing_Fault")
        svc = schema.service("Human_Resources")
        assert svc.validate(d) == [], svc.validate(d)
    if code:
        assert code in resp.text, resp.text[:1500]
    return f


def emp(n):
    return f'<wd:ID wd:type="Employee_ID">{n}</wd:ID>'


def terminate(env, worker="EMP-80042", date="2026-12-31", reason="TERM_VOLUNTARY_RESIGNATION", auto=False, headers=None):
    params = f'<wd:Business_Process_Parameters><wd:Auto_Complete>{"true" if auto else "false"}</wd:Auto_Complete><wd:Run_Now>true</wd:Run_Now></wd:Business_Process_Parameters>'
    body = (f'<wd:Terminate_Employee_Request {V}>{params}<wd:Terminate_Employee_Data>'
            f'<wd:Employee_Reference>{emp(worker)}</wd:Employee_Reference><wd:Termination_Date>{date}</wd:Termination_Date>'
            f'<wd:Terminate_Event_Data><wd:Last_Day_of_Work>{date}</wd:Last_Day_of_Work>'
            f'<wd:Primary_Reason_Reference><wd:ID wd:type="Termination_Subcategory_ID">{reason}</wd:ID></wd:Primary_Reason_Reference>'
            f'</wd:Terminate_Event_Data></wd:Terminate_Employee_Data></wd:Terminate_Employee_Request>')
    return env.soap("Staffing", body, headers=headers)


def event_detail(env, wid):
    return env.soap("Integrations", f'<wd:Get_Event_Details_Request {V}><wd:Request_References><wd:Event_Reference>'
                    f'<wd:ID wd:type="WID">{wid}</wd:ID></wd:Event_Reference></wd:Request_References></wd:Get_Event_Details_Request>')


def bp_action(env, op, wid, data_el, comment="ok"):
    return env.soap("Integrations", f'<wd:{op}_Request {V}><wd:Event_Reference><wd:ID wd:type="WID">{wid}</wd:ID></wd:Event_Reference>'
                    f'<wd:{data_el}><wd:Comment>{comment}</wd:Comment></wd:{data_el}></wd:{op}_Request>')


# ------------------------------------------------------------------ Human_Resources
def test_get_workers_all_groups(env):
    el = ok(env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}><wd:Response_Filter><wd:Page>1</wd:Page><wd:Count>50</wd:Count>'
                     '</wd:Response_Filter><wd:Response_Group><wd:Include_Reference>true</wd:Include_Reference>'
                     '<wd:Include_Personal_Information>true</wd:Include_Personal_Information>'
                     '<wd:Include_Additional_Jobs>true</wd:Include_Additional_Jobs>'
                     '<wd:Include_Employment_Information>true</wd:Include_Employment_Information>'
                     '<wd:Include_Organizations>true</wd:Include_Organizations>'
                     '<wd:Include_Transaction_Log_Data>true</wd:Include_Transaction_Log_Data>'
                     '<wd:Include_User_Account>true</wd:Include_User_Account></wd:Response_Group></wd:Get_Workers_Request>'), "Human_Resources")
    assert el.tag == f"{W}Get_Workers_Response"
    assert el.findtext(f"{W}Response_Results/{W}Total_Results") == "16"
    omar = next(w for w in el.iter(f"{W}Worker") if w.findtext(f"{W}Worker_Data/{W}Worker_ID") == "EMP-60020")
    assert omar.findtext(f".//{W}Worker_Status_Data/{W}Rehire") == "1"
    assert omar.findtext(f".//{W}Worker_Status_Data/{W}Active") == "1"


def test_get_workers_references_and_paging(env):
    el = ok(env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}><wd:Request_References wd:Skip_Non_Existing_Instances="true">'
                     f'<wd:Worker_Reference>{emp("EMP-80041")}</wd:Worker_Reference>'
                     f'<wd:Worker_Reference>{emp("EMP-99999")}</wd:Worker_Reference></wd:Request_References></wd:Get_Workers_Request>'),
            "Human_Resources")
    assert el.findtext(f"{W}Response_Results/{W}Total_Results") == "1"
    # Grace: approved future-dated termination is not yet effective
    assert el.findtext(f".//{W}Worker_Status_Data/{W}Active") == "1"
    r = env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}><wd:Request_References>'
                 f'<wd:Worker_Reference>{emp("EMP-99999")}</wd:Worker_Reference></wd:Request_References></wd:Get_Workers_Request>')
    fault(r, "SIM-VAL-INVALID-ID")
    el = ok(env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}><wd:Response_Filter><wd:Page>2</wd:Page><wd:Count>5</wd:Count>'
                     '</wd:Response_Filter></wd:Get_Workers_Request>'), "Human_Resources")
    assert el.findtext(f"{W}Response_Results/{W}Total_Pages") == "4"
    assert el.findtext(f"{W}Response_Results/{W}Page_Results") == "5"


def test_get_workers_wrong_id_type_rejected(env):
    r = env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}><wd:Request_References><wd:Worker_Reference>'
                 '<wd:ID wd:type="Position_ID">EMP-10482</wd:ID></wd:Worker_Reference></wd:Request_References></wd:Get_Workers_Request>')
    fault(r, "SIM-SOAP-ID-TYPE")


def test_account_get_and_update_empty_output(env):
    get = (f'<wd:Get_Workday_Account_Request {V}><wd:Request_References><wd:Workday_Account_Reference>'
           '<wd:ID wd:type="WorkdayUserName">priya.nair</wd:ID></wd:Workday_Account_Reference></wd:Request_References>'
           '</wd:Get_Workday_Account_Request>')
    el = ok(env.soap("Human_Resources", get), "Human_Resources")
    assert el.findtext(f".//{W}Workday_Account_for_Worker_Data/{W}User_Name") == "priya.nair"
    assert el.findtext(f".//{W}Account_Disabled") == "0"
    upd = (f'<wd:Workday_Account_for_Worker_Update {V}><wd:Worker_Reference><wd:Employee_Reference><wd:Integration_ID_Reference>'
           '<wd:ID wd:System_ID="WD-EMPLID">EMP-20002</wd:ID></wd:Integration_ID_Reference></wd:Employee_Reference></wd:Worker_Reference>'
           '<wd:Workday_Account_for_Worker_Data><wd:User_Name>priya.nair</wd:User_Name><wd:Account_Disabled>true</wd:Account_Disabled>'
           '</wd:Workday_Account_for_Worker_Data></wd:Workday_Account_for_Worker_Update>')
    r = env.soap("Human_Resources", upd)
    assert r.status_code == 200, r.text
    assert body_el(r) is None, "Update_Workday_Account has an empty output message"
    assert env.soap("Human_Resources", get).content.count(b"<wd:Account_Disabled>1</wd:Account_Disabled>") == 1
    bad = upd.replace("<wd:Account_Disabled>true</wd:Account_Disabled>", "<wd:Password>Synthetic-Not-A-Real-1</wd:Password>")
    fault(env.soap("Human_Resources", bad), "SIM-SOAP-FIELD-UNSUPPORTED")


# ------------------------------------------------------------------ Staffing + Integrations BP lifecycle
def _event_wid(el):
    return next(i.text for i in el.iter(f"{W}ID") if i.get(f"{W}type") == "WID")


def test_terminate_approve_to_completion(env):
    el = ok(terminate(env), "Staffing")
    assert el.tag == f"{W}Terminate_Employee_Event_Response"
    wid = _event_wid(el)
    d = ok(event_detail(env, wid), "Integrations")
    assert d.findtext(f".//{W}Event_State_Reference/{W}ID") is not None
    assert d.find(f".//{W}Awaiting_Task_Data") is not None and d.find(f".//{W}Remaining_Process_Data") is not None
    for _ in range(3):
        ok(bp_action(env, "Approve_Business_Process", wid, "Approve_Business_Process_Data"), "Integrations")
    d = ok(event_detail(env, wid), "Integrations")
    assert "Successfully Completed" in etree.tostring(d.find(f".//{W}Event_State_Reference")).decode()
    assert d.find(f".//{W}Awaiting_Task_Data") is None
    # nothing left to approve
    fault(bp_action(env, "Approve_Business_Process", wid, "Approve_Business_Process_Data"), "SIM-BP-STEP-NOT-AWAITING")
    # rescind the completed termination
    ok(bp_action(env, "Rescind_Business_Process", wid, "Rescind_Business_Process_Data"), "Integrations")
    assert b"Rescinded" in event_detail(env, wid).content


def test_send_back_deny_cancel_reassign(env):
    wid = _event_wid(ok(terminate(env), "Staffing"))
    ok(bp_action(env, "Approve_Business_Process", wid, "Approve_Business_Process_Data"), "Integrations")
    r = env.soap("Integrations", f'<wd:Send_Back_Business_Process_Request {V}><wd:Event_Reference><wd:ID wd:type="WID">{wid}</wd:ID>'
                 '</wd:Event_Reference><wd:Send_Back_Business_Process_Data><wd:Business_Process_Step_ID>a</wd:Business_Process_Step_ID>'
                 '<wd:Comment>please re-check</wd:Comment></wd:Send_Back_Business_Process_Data></wd:Send_Back_Business_Process_Request>')
    ok(r, "Integrations")
    d = ok(event_detail(env, wid), "Integrations")
    task_wid = d.find(f".//{W}Awaiting_Task_Data/{W}Task_Reference/{W}ID").text
    r = env.soap("Integrations", f'<wd:Reassign_Business_Process_Step_Request {V}><wd:Event_Record_Reference>'
                 f'<wd:ID wd:type="WID">{task_wid}</wd:ID></wd:Event_Record_Reference><wd:Reassign_Business_Process_Step_Data>'
                 f'<wd:Reassign_To_Reference>{emp("EMP-20002")}</wd:Reassign_To_Reference><wd:Reason>cover</wd:Reason>'
                 '</wd:Reassign_Business_Process_Step_Data></wd:Reassign_Business_Process_Step_Request>')
    ok(r, "Integrations")
    assert b"EMP-20002" in env.get("/v1/workday/workers/EMP-20002/pending-tasks").content
    ok(bp_action(env, "Deny_Business_Process", wid, "Deny_Business_Process_Data"), "Integrations")
    assert b"Denied" in event_detail(env, wid).content
    # a second termination is allowed after the denial, then canceled
    wid2 = _event_wid(ok(terminate(env), "Staffing"))
    ok(bp_action(env, "Cancel_Business_Process", wid2, "Cancel_Business_Process_Data"), "Integrations")
    assert b"Canceled" in event_detail(env, wid2).content


def test_terminate_validations(env):
    fault(terminate(env, worker="EMP-80041"), "SIM-VAL-PENDING-TERMINATION")       # Grace already has an approved exit
    fault(terminate(env, reason="TERM_LEGACY_INACTIVE"), "SIM-VAL-INVALID-REASON")
    fault(terminate(env, reason="TERM_CONTRACT_END_COMPLETED"), "SIM-VAL-REASON-NOT-APPLICABLE")
    fault(terminate(env, date="2020-01-01"), "SIM-VAL-DATE-BEFORE-HIRE")
    fault(terminate(env, worker="CW-70030"), "SIM-VAL-INVALID-ID")                 # allowed ID type, but no such employee


def test_validate_only_persists_nothing(env):
    r = terminate(env, headers={"X-Validate-Only": "1"})
    el = ok(r, "Staffing")
    assert el.find(f"{W}Event_Reference") is None
    assert env.get("/v1/workday/workers/EMP-80042/employments").json()["data"][0]["status"] == "ACTIVE"
    ok(terminate(env), "Staffing")  # the real call still works: nothing was left behind


def test_auto_complete_and_contract_end(env):
    el = ok(terminate(env, auto=True), "Staffing")
    assert b"Successfully Completed" in event_detail(env, _event_wid(el)).content
    body = (f'<wd:End_Contingent_Worker_Contract_Request {V}><wd:End_Contingent_Worker_Contract_Data>'
            '<wd:Contingent_Worker_Reference><wd:ID wd:type="Contingent_Worker_ID">CW-70030</wd:ID></wd:Contingent_Worker_Reference>'
            '<wd:Contract_End_Date>2026-12-20</wd:Contract_End_Date><wd:End_Contract_Event_Data>'
            '<wd:Primary_Reason_Reference><wd:ID wd:type="Termination_Subcategory_ID">TERM_CONTRACT_END_COMPLETED</wd:ID>'
            '</wd:Primary_Reason_Reference></wd:End_Contract_Event_Data></wd:End_Contingent_Worker_Contract_Data>'
            '</wd:End_Contingent_Worker_Contract_Request>')
    el = ok(env.soap("Staffing", body), "Staffing")
    assert el.tag == f"{W}End_Contingent_Worker_Contract_Response" and el.find(f"{W}Event_Reference") is not None


def test_import_terminate_employee(env):
    def hv(n, reason="TERM_INVOLUNTARY_REDUNDANCY"):
        return (f'<wd:Terminate_Employee_Information_HV><wd:Business_Process_Parameters><wd:Auto_Complete>true</wd:Auto_Complete>'
                f'</wd:Business_Process_Parameters><wd:Terminate_Employee_Data><wd:Employee_Reference>{emp(n)}</wd:Employee_Reference>'
                f'<wd:Termination_Date>2026-12-31</wd:Termination_Date><wd:Terminate_Event_Data><wd:Primary_Reason_Reference>'
                f'<wd:ID wd:type="Termination_Subcategory_ID">{reason}</wd:ID></wd:Primary_Reason_Reference></wd:Terminate_Event_Data>'
                '</wd:Terminate_Employee_Data></wd:Terminate_Employee_Information_HV>')
    el = ok(env.soap("Staffing", f'<wd:Import_Terminate_Employee_Request {V}>{hv("EMP-80042")}{hv("EMP-80043")}'
                     f'{hv("EMP-80041")}</wd:Import_Terminate_Employee_Request>'), "Staffing")
    assert el.tag == f"{W}Put_Import_Process_Response"
    bpid = next(i.text for i in el.iter(f"{W}ID") if i.get(f"{W}type") == "Background_Process_Instance_ID")
    ref = f'<wd:ID wd:type="Background_Process_Instance_ID">{bpid}</wd:ID>'
    q = env.soap("Integrations", f'<wd:Get_Import_Processes_Request {V}><wd:Request_References><wd:Import_Process_Reference>{ref}'
                 '</wd:Import_Process_Reference></wd:Request_References></wd:Get_Import_Processes_Request>')
    assert b"Queued" in q.content  # accepted is not completed
    drain()
    q = env.soap("Integrations", f'<wd:Get_Import_Processes_Request {V}><wd:Request_References><wd:Import_Process_Reference>{ref}'
                 '</wd:Import_Process_Reference></wd:Request_References></wd:Get_Import_Processes_Request>')
    el = ok(q, "Integrations")
    assert el.findtext(f".//{W}Percent_Complete") == "100"
    assert "Completed_with_Errors" in etree.tostring(el).decode()
    m = env.soap("Integrations", f'<wd:Get_Import_Process_Messages_Request {V}><wd:Request_Criteria><wd:Import_Process_Reference>{ref}'
                 '</wd:Import_Process_Reference></wd:Request_Criteria></wd:Get_Import_Process_Messages_Request>')
    el = ok(m, "Integrations")
    assert "SIM-VAL-PENDING-TERMINATION" in etree.tostring(el).decode()


# ------------------------------------------------------------------ envelope, auth, faults
def test_auth_failures(env):
    r = env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}/>', password="wrong-synthetic")
    fault(r)
    r = env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}/>', user="ISU_SupportFlo_AE")
    assert r.status_code == 200  # read-only ISU may Get
    fault(terminate_as(env, "ISU_SupportFlo_AE"), "SIM-DOMAIN-DENIED")


def terminate_as(env, user):
    body = (f'<wd:Terminate_Employee_Request {V}><wd:Terminate_Employee_Data><wd:Employee_Reference>{emp("EMP-80042")}</wd:Employee_Reference>'
            '<wd:Termination_Date>2026-12-31</wd:Termination_Date><wd:Terminate_Event_Data><wd:Primary_Reason_Reference>'
            '<wd:ID wd:type="Termination_Subcategory_ID">TERM_VOLUNTARY_RESIGNATION</wd:ID></wd:Primary_Reason_Reference>'
            '</wd:Terminate_Event_Data></wd:Terminate_Employee_Data></wd:Terminate_Employee_Request>')
    return env.soap("Staffing", body, user=user)


@pytest.mark.parametrize("payload,code", [
    (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>', None),
    (b'<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope"><soap12:Body/></soap12:Envelope>', "SIM-SOAP-VERSION-UNSUPPORTED"),
    (b'not xml', None),
])
def test_malformed_envelopes(env, payload, code):
    r = env.c.post("/ccx/service/demo-enterprise/Human_Resources/v47.1", content=payload, headers={"Content-Type": "text/xml"})
    assert r.status_code == 500 and b"Fault" in r.content
    assert b"root:" not in r.content
    if code:
        assert code.encode() in r.content


def test_schema_and_version_faults(env):
    fault(env.soap("Human_Resources", '<wd:Get_Workers_Request wd:version="v40.0"/>'), "SIM-SOAP-VERSION-UNSUPPORTED")
    fault(env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}><wd:Bogus/></wd:Get_Workers_Request>'), "SIM-SOAP-SCHEMA")
    fault(env.soap("Human_Resources", f'<wd:Hire_Employee_Request {V}/>'), "SIM-SOAP-OPERATION-UNSUPPORTED")
    r = env.c.post("/ccx/service/demo-enterprise/Payroll/v47.1", content=b"<x/>", headers={"Content-Type": "text/xml"})
    assert r.status_code == 500 and b"SIM-SOAP-SERVICE-UNSUPPORTED" in r.content
    r = env.c.post("/ccx/service/demo-enterprise/Human_Resources/v47.1", content=b"<x/>",
                   headers={"Content-Type": "application/soap+xml"})
    assert r.status_code == 500 and b"SIM-SOAP-VERSION-UNSUPPORTED" in r.content


def test_no_soapaction_required(env):
    r = env.soap("Human_Resources", f'<wd:Get_Workers_Request {V}/>', headers={"SOAPAction": '"anything"'})
    assert r.status_code == 200
