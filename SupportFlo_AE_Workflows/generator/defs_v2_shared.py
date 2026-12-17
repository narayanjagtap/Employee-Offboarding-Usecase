"""v2 shared workflows (AE-only execution, 16 Dec 2026): case registration, ServiceNow HITL approvals, async polling,
stage retry. JS bodies use <<name>> placeholders (T()) instead of f-strings to keep the braces readable."""
from __future__ import annotations

from defs_shared import p_
from flow import Flow
from lib import c_delay, c_filter, c_loopstart, c_sn_insert, c_sn_update, c_spsv, c_swr, c_try, c_wexec


def T(_text: str, **kw) -> str:
    for k, v in kw.items():
        _text = _text.replace(f"<<{k}>>", v)
    assert "<<" not in _text or "<<<" in _text, "unfilled placeholder: " + _text[_text.index("<<"):_text.index("<<") + 30]
    return _text


# ---------------------------------------------------------------------------------------------------- case registration
def register_case():
    f = Flow("WF_Register_Case", "Step 1 intake: discovers the approved Workday exit and registers the case for monitoring",
             "About: Runs first in every AE run. When no case id was passed (a run started from AutomationEdge),\n"
             "reads the approved exit from Workday (the given employee, or the first pending exit) and registers\n"
             "the case with the SupportFlo monitor. The monitor never reads Workday itself.\n\n"
             "Params: employee id (optional in E2E), run mode, Workday URL and token (main process).\n\n"
             "Output: global SF_Case_ID (and SF_Employee_ID). Complete when registered or already known.\n\n"
             "Errors: protected steps; no approved exit or a failed call ends Failure.", None, None)
    f.mjsv("MJSV_Prep_Registration", '''
var f_has_case = (CID()!=="") ? "Y" : "N";
var f_url_wd = base("P_Workday_URL")+"/v1/workday/offboarding-requests?status=pending"+(p("P_Employee_ID")!=="" ? "&employee_id="+enc(p("P_Employee_ID")) : "");''',
           ["f_has_case", "f_url_wd"])
    f.filter("FR_Case_Given", "f_has_case", "Y", 0, 2)
    col = f.w.col(0)
    f.branch(0)
    f.mjsv("MJSV_Case_Given", 'var f_note_given = "Case "+CID()+" given by the caller";', ["f_note_given"])
    f.end_branch()
    f.split_from, f.split_col = "FR_Case_Given", col
    f.branch(2)
    r = f.arc("ARC_Workday_Pending_Exits", "GET", "f_url_wd", "sim")
    f.mjsv("MJSV_Prep_Case", T('''
if(!ok(<<r>>_status)) fail("Step 1 - Discover approved exit (Workday)", <<r>>_status, <<r>>_body);
var rows = pj(<<r>>_body).data||[], w = null;
for(var i=0;i<rows.length;i++){ if(S(rows[i].offboarding_status)!="COMPLETED"){ w = rows[i]; break; } }
if(!w) throw "No approved, open Workday exit"+(p("P_Employee_ID")!=="" ? " for "+p("P_Employee_ID") : "")+". Approve the exit in Workday first.";
var f_url_reg = ORCH+"/v1/cases";
var f_body_reg = js({employee_id:w.employee_id, exit_id:w.exit_id, employee_name:w.employee_name,
  executor:(p("P_Run_Mode")=="E2E") ? "ae_e2e" : "ae_staged",
  context:{Exit_ID:w.exit_id, Employee_ID:w.employee_id, Employment_ID:w.employment_id, Employee_Name:w.employee_name, Department:w.department, Designation:w.designation, Last_Working_Day:w.last_working_day,
           Exit_Status:w.exit_status, Approval_Ref:w.approval_ref}});
var f_wd_emp = S(w.employee_id), f_wd_detail = w.employee_name+" | exit "+w.exit_id+" ("+w.exit_status+")";''', r=r),
           ["f_url_reg", "f_body_reg", "f_wd_emp", "f_wd_detail"])
    r = f.arc("ARC_Register_Case", "POST", "f_url_reg", "orch", body_field="f_body_reg")
    f.mjsv("MJSV_Case_Registered", T('''
if(!ok(<<r>>_status)) fail("Register case with the monitor", <<r>>_status, <<r>>_body);
var c = pj(<<r>>_body);
var f_case_new = S(c.case_id);
var f_evt_reg = js({case_id:f_case_new, Workflow_Name:"Workflow 1 - Intake, Ticket & KT", stage:"W1_S1_Intake_Ticket",
  Step_Name:"Step 1 - Discover approved exit", System:"Workday", Status:"SUCCESS", detail:f_wd_detail, Employee_ID:f_wd_emp,
  data:{executor:"ae", case_status:S(c.status)}});''', r=r), ["f_case_new", "f_evt_reg"])
    f.log("ARC_Log_Registered", "f_evt_reg")
    f.spsv("SPSV_Case_ID", [("f_case_new", "SF_Case_ID"), ("f_wd_emp", "SF_Employee_ID")])
    f.end_branch()
    return f.finish()


# ---------------------------------------------------------------------------------------------------- HITL (ServiceNow)
HITL_REQ_NOTE = ("About: Opens the HITL checkpoint as a ServiceNow approval. Gets (or creates) the review task in the\n"
                 "SupportFlo monitor for the evidence, then creates - only if it does not exist yet - a catalog task\n"
                 "'SupportFlo HITL #n - <title>' under the offboarding RITM and a sysapproval_approver record for the\n"
                 "approver configured for that checkpoint. The approver decides in ServiceNow (My Approvals); the\n"
                 "monitor only shows the status and a link. Then waits for the decision (WF_HITL_Wait).\n\n"
                 "Params: checkpoint number (or taken from the stage outcome HITL_n); approver user names; poll limits.\n\n"
                 "Output: SF_HITL_Decision = APPROVED | REJECTED | TIMEOUT. Complete when a decision or the limit is reached.\n\n"
                 "Errors: protected steps; a missing ticket or approver, or a failed call, ends Failure.")


def hitl_request():
    f = Flow("WF_HITL_Request", "Creates the HITL checkpoint approval in ServiceNow (sc_task + approval) and waits for the decision",
             HITL_REQ_NOTE, None, None, params=[p_("P_Checkpoint", "HITL checkpoint (1-5)", "Empty = from the stage outcome"),
                                 p_("P_HITL_Max_Polls", "HITL maximum polls", "Reads before the wait ends as TIMEOUT (1 = one read, STAGE mode)", default="2880")])
    f.mjsv("MJSV_Prep_HITL", '''
var n = parseInt(p("P_Checkpoint")||g("Outcome").replace("HITL_",""),10);
if(!(n>=1 && n<=5)) throw "HITL request: unknown checkpoint ("+p("P_Checkpoint")+" / "+g("Outcome")+")";
var f_n = String(n);
var f_ritm = g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID");
if(f_ritm==="") throw "HITL #"+n+": the case has no ServiceNow ticket yet";
var f_url_task = ORCH+"/v1/cases/"+CID()+"/hitl";
var f_approver = p("P_HITL_Approver_"+n);
if(f_approver==="") throw "HITL #"+n+": no approver configured (P_HITL_Approver_"+n+")";
var f_body_task = js({checkpoint:n, approver:f_approver});
var f_url_snt = SN+"/api/now/table/sc_task?sysparm_query="+enc("request_item="+f_ritm+"^short_descriptionSTARTSWITHSupportFlo HITL #"+n+" ")+"&sysparm_fields=sys_id,number&sysparm_limit=1";
var f_url_user = SN+"/api/now/table/sys_user?sysparm_query="+enc("user_name="+f_approver)+"&sysparm_fields=sys_id,name&sysparm_limit=1";''',
           ["f_n", "f_ritm", "f_url_task", "f_approver", "f_body_task", "f_url_snt", "f_url_user"])
    r = f.arc("ARC_Get_Review_Task", "POST", "f_url_task", "orch", body_field="f_body_task")
    f.mjsv("MJSV_Check_Review_Task", T('''
if(!ok(<<r>>_status)) fail("HITL #"+f_n+" - review task", <<r>>_status, <<r>>_body);
var t = pj(<<r>>_body), pl = t.payload||{}, lines = [];
var f_task_id = S(t.task_id), f_title = S(t.title), f_role = S(t.role);
for(var k in pl){ var v = pl[k]; lines.push(k.replace(/_/g," ")+": "+((v!==null && typeof v==="object") ? js(v).substring(0,600) : S(v))); }
var f_short = "SupportFlo HITL #"+f_n+" - "+f_title+" ("+(g("Employee_Name")||EMP)+")";
var f_desc = "SupportFlo offboarding case "+CID()+" - "+(g("Employee_Name")||"")+" ("+EMP+"), ticket "+(g("Ticket_Number")||p("P_Ticket_Number"))+".\\n"
  +"Reviewer role: "+f_role+". Approve or reject the approval on this task (My Approvals).\\n\\nEvidence:\\n"+lines.join("\\n");''', r=r),
           ["f_task_id", "f_title", "f_role", "f_short", "f_desc"])
    r = f.arc("ARC_SN_Find_HITL_Task", "GET", "f_url_snt", "sn")
    f.mjsv("MJSV_Check_HITL_Task", T('''
if(!ok(<<r>>_status)) fail("HITL #"+f_n+" - find ServiceNow task", <<r>>_status, <<r>>_body);
var res = pj(<<r>>_body).result||[];
var f_snt_exists = res.length ? "Y" : "N";
var f_snt_sys = res.length ? S(res[0].sys_id) : "", f_snt_no = res.length ? S(res[0].number) : "";
var f_url_appr = SN+"/api/now/table/sysapproval_approver?sysparm_query="+enc("sysapproval="+f_snt_sys+"^ORDERBYDESCsys_created_on")+"&sysparm_fields=sys_id,state&sysparm_limit=1";''', r=r),
           ["f_snt_exists", "f_snt_sys", "f_snt_no", "f_url_appr"])
    f.filter("FR_Task_Exists", "f_snt_exists", "Y", 0, 3)
    col = f.w.col(0)

    def tail(sfx: str, task_sys: str, task_no: str, appr: str) -> None:
        f.mjsv(f"MJSV_Prep_External_{sfx}", T('''
var f_ts_<<s>> = S(<<ts>>), f_tn_<<s>> = S(<<tn>>), f_ap_<<s>> = S(<<ap>>);
var f_body_ext_<<s>> = js({checkpoint:parseInt(f_n,10), approver:f_approver, external_ref:{system:"ServiceNow", task_number:f_tn_<<s>>,
  task_sys_id:f_ts_<<s>>, approval_sys_id:f_ap_<<s>>, approver:f_approver, url:SN+"/nav_to.do?uri=sc_task.do?sys_id="+f_ts_<<s>>}});
var f_evt_wait_<<s>> = evt("HITL #"+f_n+" - "+f_title, "ServiceNow", "WAITING",
  "Approval on "+f_tn_<<s>>+" assigned to "+f_approver+" ("+f_role+"); decided in ServiceNow My Approvals", null, "HITL_"+f_n);''',
                 s=sfx, ts=task_sys, tn=task_no, ap=appr), [f"f_ts_{sfx}", f"f_tn_{sfx}", f"f_ap_{sfx}", f"f_body_ext_{sfx}", f"f_evt_wait_{sfx}"])
        f.arc(f"ARC_Report_External_{sfx}", "POST", "f_url_task", "orch", body_field=f"f_body_ext_{sfx}")
        f.log(f"ARC_Log_Waiting_{sfx}", f"f_evt_wait_{sfx}")
        f._put(f"WE_Wait_Decision_{sfx}", "WorkflowExecutor", c_wexec("WF_HITL_Wait.psw", [
            ("P_Task_ID", "f_task_id", None), ("P_SN_Task", f"f_ts_{sfx}", None), ("P_SN_Task_No", f"f_tn_{sfx}", None),
            ("P_N", "f_n", None), ("P_HITL_Max_Polls", None, "${P_HITL_Max_Polls}")], "__NEXT__"))
        f.end_branch()

    # existing task (re-run / retry): reuse it and its latest approval
    f.branch(0)
    r = f.arc("ARC_SN_Existing_Approval", "GET", "f_url_appr", "sn")
    f.mjsv("MJSV_Check_Existing_Approval", T('''
var a = ok(<<r>>_status) ? (pj(<<r>>_body).result||[]) : [];
if(!a.length) throw "HITL #"+f_n+": task "+f_snt_no+" has no approval record";
var f_appr_old = S(a[0].sys_id);''', r=r), ["f_appr_old"])
    tail("Existing", "f_snt_sys", "f_snt_no", "f_appr_old")
    # new task + approval
    f.split_from, f.split_col = "FR_Task_Exists", col
    f.branch(3)
    r = f.arc("ARC_SN_Find_Approver", "GET", "f_url_user", "sn")
    f.mjsv("MJSV_Prep_Task", T('''
var u = ok(<<r>>_status) ? (pj(<<r>>_body).result||[]) : [];
if(!u.length) throw "HITL #"+f_n+": ServiceNow user "+f_approver+" not found. Run scripts\\\\demo_data.ps1 sn-setup.";
var f_appr_user = S(u[0].sys_id);''', r=r), ["f_appr_user"])
    f.put("SN_Insert_HITL_Task", "ServiceNow_InsertRecord", c_sn_insert("sc_task", [
        ("request_item", "f_ritm"), ("short_description", "f_short"), ("description", "f_desc")], "f_nt"))
    f.mjsv("MJSV_Prep_Approval", '''
if(S(f_nt_sys_id)==="") throw "HITL #"+f_n+": ServiceNow returned no sc_task sys_id ("+S(f_nt_result)+")";
var f_src = "sc_task", f_appr_state = "requested";
var f_appr_comment = "SupportFlo HITL #"+f_n+" ("+f_role+"): "+f_title+". Approve to continue the offboarding; reject to stop it.";''',
           ["f_src", "f_appr_state", "f_appr_comment"])
    f.put("SN_Insert_HITL_Approval", "ServiceNow_InsertRecord", c_sn_insert("sysapproval_approver", [
        ("sysapproval", "f_nt_sys_id"), ("source_table", "f_src"), ("approver", "f_appr_user"), ("state", "f_appr_state"),
        ("comments", "f_appr_comment")], "f_na"))
    f.mjsv("MJSV_Check_Approval", '''
if(S(f_na_sys_id)==="") throw "HITL #"+f_n+": ServiceNow returned no approval sys_id ("+S(f_na_result)+")";
var f_evt_created = evt("HITL #"+f_n+" - approval created", "ServiceNow", "SUCCESS", S(f_nt_number)+" for "+f_approver, null, "HITL_"+f_n);''',
           ["f_evt_created"])
    f.log("ARC_Log_Approval_Created", "f_evt_created")
    tail("Created", "f_nt_sys_id", "f_nt_number", "f_na_sys_id")
    return f.finish()


def hitl_wait():
    """No Try/Catch around the poll loop (the loop needs its row); a failure ends the workflow with an error."""
    f = Flow("WF_HITL_Wait", "Polls the ServiceNow approval of one HITL checkpoint and reports the decision to the monitor",
             "About: Polls the approval on the HITL catalog task until the approver approves or rejects it in\n"
             "ServiceNow, or the wait limit is reached. Closes the task (Closed Complete / Incomplete) and reports\n"
             "the decision to the SupportFlo monitor, which shows it and - in STAGE mode - starts the next stage.\n\n"
             "Params: monitor task id, ServiceNow task sys_id and number, checkpoint; poll interval and limit.\n\n"
             "Output: SF_HITL_Decision = APPROVED | REJECTED | TIMEOUT. Complete when a decision or the limit is reached.\n\n"
             "Errors: a failed call ends the workflow with an error; the caller reports the failure.",
             None, None, params=[p_("P_Task_ID", "Monitor task id"), p_("P_SN_Task", "ServiceNow sc_task sys_id"),
                                 p_("P_SN_Task_No", "ServiceNow task number"), p_("P_N", "Checkpoint"),
                                 p_("P_HITL_Max_Polls", "HITL maximum polls", "Reads before the wait ends as TIMEOUT (1 = one read, STAGE mode)", default="2880")], region=False)
    f.mjsv("MJSV_Prep_Poll", '''
var f_url_poll = SN+"/api/now/table/sysapproval_approver?sysparm_query="+enc("sysapproval="+p("P_SN_Task")+"^ORDERBYDESCsys_created_on")+"&sysparm_fields=sys_id,state,comments,sys_updated_by&sysparm_limit=1";
var f_poll_n = "0";''', ["f_url_poll", "f_poll_n"])
    loop = "PS_Poll_SN_Approval"
    f.put("LS_Poll_Approval", "LoopStart", c_loopstart(loop, "Delay_Poll", "SWR_Complete", "f_loop"))
    f.put("Delay_Poll", "Delay", c_delay("${P_HITL_Poll_Seconds}"))
    r = f.arc("ARC_SN_Get_Approval", "GET", "f_url_poll", "sn")
    f.mjsv("MJSV_Evaluate_Approval", T('''
var a = ok(<<r>>_status) ? ((pj(<<r>>_body).result||[])[0]||{}) : {};
var st = S(a.state);
var n = parseInt(S(f_poll_n)||"0",10)+1, max = parseInt(p("P_HITL_Max_Polls")||"2880",10);
var f_poll_n = String(n);
var f_decision = (st=="approved") ? "APPROVED" : (st=="rejected") ? "REJECTED" : (n>=max ? "TIMEOUT" : "PENDING");
var f_more = (f_decision=="PENDING") ? "Y" : "N";
var f_by = S(a.sys_updated_by)||"ServiceNow approver";''', r=r), ["f_poll_n!", "f_decision", "f_more", "f_by"])
    f._put("FR_Keep_Polling", "FilterRows", c_filter("f_more", "Y", "LC_Poll_Approval", "MJSV_Decision"))
    f.split_from, f.split_col = "FR_Keep_Polling", f.w.col(0)
    f.branch(1)
    f._put("LC_Poll_Approval", "LoopContinue", f"<loopName>{loop}</loopName>")
    f.branch(2)
    f.mjsv("MJSV_Decision", '''
var d = S(f_decision), n = p("P_N");
var f_snt = p("P_SN_Task");
var f_decided = (d=="APPROVED"||d=="REJECTED") ? "Y" : "N";
var f_close = (d=="APPROVED") ? "3" : "4";
var f_close_note = "[SupportFlo] HITL #"+n+" "+d.toLowerCase()+" by "+f_by+" in ServiceNow; AutomationEdge continues accordingly.";
var f_url_dec = ORCH+"/v1/hitl/"+p("P_Task_ID")+"/decision";
var f_body_dec = js({decision:d, by:f_by, comment:"ServiceNow approval on "+p("P_SN_Task_No")});
var f_quiet = (d=="TIMEOUT" && parseInt(p("P_HITL_Max_Polls")||"2880",10)<=1) ? "Y" : "N";
var f_evt_dec = evt("HITL #"+n+" decision (ServiceNow)", "ServiceNow", d, (f_decided=="Y") ? p("P_SN_Task_No")+" "+d.toLowerCase()+" by "+f_by
  : "No decision within the wait limit", null, "HITL_"+n);''', ["f_snt", "f_decided", "f_close", "f_close_note", "f_url_dec", "f_body_dec", "f_quiet", "f_evt_dec"])
    f._put("FR_Decided", "FilterRows", c_filter("f_decided", "Y", "SN_Close_HITL_Task", "FR_Quiet_Timeout"))
    f.split_from, f.split_col = "FR_Decided", f.w.col(2)
    f.branch(2)
    f.put("SN_Close_HITL_Task", "ServiceNow_UpdateRecord",
          c_sn_update("sc_task", "sys_id", "f_snt", [("state", "f_close"), ("work_notes", "f_close_note")]))
    r = f.arc("ARC_Report_Decision", "POST", "f_url_dec", "orch", body_field="f_body_dec")
    f.mjsv("MJSV_Check_Reported", T('if(!ok(<<r>>_status)) fail("Report HITL decision", <<r>>_status, <<r>>_body);\nvar f_reported = "Y";', r=r),
           ["f_reported"])
    f.log("ARC_Log_Decision", "f_evt_dec")
    f.spsv("SPSV_Decision", [("f_decision", "SF_HITL_Decision")])
    f._put("LB_Decided", "LoopBreak", f"<loopName>{loop}</loopName>")
    f.last = None
    f.branch(4)
    f._put("FR_Quiet_Timeout", "FilterRows", c_filter("f_quiet", "Y", "SPSV_Timeout_Quiet", "ARC_Log_Timeout"))
    f.split_from, f.split_col = "FR_Quiet_Timeout", f.w.col(4)
    f.branch(4)
    f.spsv("SPSV_Timeout_Quiet", [("f_decision", "SF_HITL_Decision")])
    f._put("LB_Timeout_Quiet", "LoopBreak", f"<loopName>{loop}</loopName>")
    f.branch(6)
    f.log("ARC_Log_Timeout", "f_evt_dec")
    f.spsv("SPSV_Timeout", [("f_decision", "SF_HITL_Decision")])
    f._put("LB_Timeout", "LoopBreak", f"<loopName>{loop}</loopName>")
    f.last = None
    f.w.add("SWR_Complete", "SetWorkflowResult", c_swr("true", "Complete", "Decision received"), 0)
    f.w.hop("LS_Poll_Approval", "SWR_Complete")
    return f.w


# ---------------------------------------------------------------------------------------------------- async poll
def wait_async():
    f = Flow("WF_Wait_Async_Operation", "Polls one asynchronous operation until it leaves its pending state (Purview, CyberArk CPM)",
             "About: Generic poll-until-done used for asynchronous platform work: Purview preservation operations\n"
             "(state ACCEPTED/RUNNING -> COMPLETED) and CyberArk CPM changes (secretManagement.status inProcess ->\n"
             "succeeded/failed). Reads the given URL every interval until the field leaves the pending values.\n\n"
             "Params: URL, JSON field path, pending-value regex, label; interval and maximum polls (main process).\n\n"
             "Output: SF_Poll_Value and SF_Poll_Status (DONE or TIMEOUT). Complete when done or at the limit.\n\n"
             "Errors: a failed read ends the workflow with an error; the caller reports the failure.",
             None, None, params=[p_("P_Poll_URL", "URL to read"), p_("P_Poll_Field", "JSON field path, e.g. state"),
                                 p_("P_Poll_Pending", "Regex of pending values"), p_("P_Poll_Label", "Label")], region=False)
    f.mjsv("MJSV_Prep_Async", 'var f_url_async = p("P_Poll_URL");\nvar f_poll_n = "0";\nvar f_has_url = (f_url_async!=="") ? "Y" : "N";\n'
           'var f_skip_status = "SKIPPED", f_skip_value = "";', ["f_url_async", "f_poll_n", "f_has_url", "f_skip_status", "f_skip_value"])
    f._put("FR_Has_URL", "FilterRows", c_filter("f_has_url", "Y", "LS_Poll_Async", "SPSV_Async_Skipped"))
    loop = "PS_Poll_Async"
    f.put("LS_Poll_Async", "LoopStart", c_loopstart(loop, "Delay_Async", "SWR_Complete", "f_loop"))
    f.put("Delay_Async", "Delay", c_delay("${P_Async_Poll_Seconds}"))
    r = f.arc("ARC_Read_Operation", "GET", "f_url_async", "sim")
    f.mjsv("MJSV_Evaluate_Async", T('''
if(!ok(<<r>>_status)) fail(p("P_Poll_Label")+" - read operation", <<r>>_status, <<r>>_body);
var o = pj(<<r>>_body), parts = p("P_Poll_Field").split("."), v = o;
for(var i=0;i<parts.length;i++){ v = (v!==null && v!==undefined) ? v[parts[i]] : null; }
var f_value = S(v);
var n = parseInt(S(f_poll_n)||"0",10)+1, max = parseInt(p("P_Async_Max_Polls")||"40",10);
var f_poll_n = String(n);
var pending = new RegExp(p("P_Poll_Pending")).test(f_value);
var f_status = pending ? (n>=max ? "TIMEOUT" : "PENDING") : "DONE";
var f_more = (f_status=="PENDING") ? "Y" : "N";''', r=r), ["f_value", "f_poll_n!", "f_status", "f_more"])
    f._put("FR_Async_Pending", "FilterRows", c_filter("f_more", "Y", "LC_Poll_Async", "SPSV_Async_Result"))
    f.split_from, f.split_col = "FR_Async_Pending", f.w.col(0)
    f.branch(1)
    f._put("LC_Poll_Async", "LoopContinue", f"<loopName>{loop}</loopName>")
    f.branch(2)
    f.spsv("SPSV_Async_Result", [("f_value", "SF_Poll_Value"), ("f_status", "SF_Poll_Status")])
    f._put("LB_Async", "LoopBreak", f"<loopName>{loop}</loopName>")
    f.last = None
    f.w.add("SWR_Complete", "SetWorkflowResult", c_swr("true", "Complete", "Operation polled"), 0)
    f.w.hop("LS_Poll_Async", "SWR_Complete")
    f.w.add("SPSV_Async_Skipped", "SetPSVariables", c_spsv([("f_skip_value", "SF_Poll_Value"), ("f_skip_status", "SF_Poll_Status")]), 4)
    f.w.hop("FR_Has_URL", "SPSV_Async_Skipped")
    f.w.hop("SPSV_Async_Skipped", "SWR_Complete")
    return f.w


def poll_exec(f: Flow, name: str, url_field: str, field: str, pending: str, label: str) -> str:
    """Per-row call of WF_Wait_Async_Operation (the row passes through; read the result back afterwards)."""
    return f._put(name, "WorkflowExecutor", c_wexec("WF_Wait_Async_Operation.psw", [
        ("P_Poll_URL", url_field, None), ("P_Poll_Field", None, field), ("P_Poll_Pending", None, pending),
        ("P_Poll_Label", None, label)], "__NEXT__"))


# ---------------------------------------------------------------------------------------------------- stage retry
def stage_retry():
    f = Flow("WF_Stage_Retry", "Waits and counts a retry of a failed stage (every platform write is idempotent)",
             "About: Used when a stage ends FAILED. Waits the retry interval, then counts the retry for this stage so\n"
             "the main process re-runs it until the maximum is reached. Re-running is safe: platform writes carry\n"
             "idempotency keys or are checked before they are made.\n\n"
             "Params: retry interval and maximum retries (main process).\n\n"
             "Output: SF_Retry_Count, SF_Retry_Stage, SF_Retry_Exhausted. Complete on success.\n\n"
             "Errors: protected steps after the wait; a failure is logged and ends Failure.", None, None, region=False)
    f.w.add("Delay_Retry", "Delay", c_delay("${P_Stage_Retry_Seconds}"), 0)
    f.w.add("Try_Main", "Try", c_try(f.pair), 0)
    f.w.chain("StartWorkflow", "Delay_Retry", "Try_Main")
    f.region, f.last = True, "Try_Main"
    f.mjsv("MJSV_Count_Retry", '''
var st = p("SF_Current_Stage");
var n = (g("Retry_Stage")==st) ? parseInt(g("Retry_Count")||"0",10)+1 : 1;
var max = parseInt(p("P_Stage_Max_Retries")||"2",10);
var f_count = String(n), f_stage_r = st;
var f_exhausted = n>max ? "Y" : "N";
var f_evt_retry = evt("Retry "+st, "AutomationEdge", f_exhausted=="Y" ? "FAILED" : "INFO",
  f_exhausted=="Y" ? "Retry limit reached ("+max+"); the stage stays FAILED" : "Retry "+n+" of "+max+" after "+p("P_Stage_Retry_Seconds")+" s (idempotent)",
  f_exhausted=="Y" ? g("Error") : null);''', ["f_count", "f_stage_r", "f_exhausted", "f_evt_retry"])
    f.log("ARC_Log_Retry", "f_evt_retry")
    f.spsv("SPSV_Retry", [("f_count", "SF_Retry_Count"), ("f_stage_r", "SF_Retry_Stage"), ("f_exhausted", "SF_Retry_Exhausted")])
    return f.finish()
