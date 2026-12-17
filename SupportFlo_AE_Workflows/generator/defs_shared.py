"""Shared child workflows: begin stage, report result, template email, HITL wait, re-check wait."""
from __future__ import annotations

import importlib.util
import json

from flow import Flow
from lib import Psw, c_arc, c_delay, c_loopstart, c_mjsv, c_mail, c_spsv, c_switch, c_swr, c_try, c_catch, c_filter

CTX_KEYS = ["Exit_ID", "Approval_Ref", "Source_Version", "Exit_Status", "Employee_ID", "Employment_ID", "Employee_Name",
            "Employee_Email", "Personal_Email", "Department", "Designation", "Last_Working_Day", "Effective_At",
            "Notice_Period_Completed", "Manager_ID", "Manager_Name", "Manager_Email", "HR_Name", "HR_Email", "New_Employee_ID",
            "New_Employee_Name", "New_Employee_Email", "Ticket_Number", "Ticket_Sys_ID", "Entra_Account_ID", "Entra_UPN",
            "Clearance_ID", "KT_Approval_Sys_ID", "KT_Status", "Device_Handover_Status", "Pending_Devices",
            "Final_Payment_Status", "Pending_Amount", "Payment_Transaction_ID", "Security_Summary", "Identity_Verified",
            # v2 (AE-only execution): AD, CyberArk and Intune state carried between stages
            "AD_Coverage", "AD_Accounts", "Intune_Ops", "PAM_Status", "PAM_Users", "PAM_Groups", "PAM_Access", "PAM_Problems",
            "PAM_Personal", "PAM_Shared", "PAM_Rotation_Plan", "T5_Sent", "AD_Summary"]


def p_(name, label, help_="", runtime=False, default="", secret=False, type_="String", optional=True):
    return {"name": name, "label": label, "help": help_, "runtime": runtime, "default": default, "secret": secret,
            "type": type_, "optional": optional}


def begin_stage() -> Psw:
    f = Flow("WF_Begin_Stage", "Registers the stage run with the orchestrator and loads the case context into variables",
             "About: Runs before every stage. Registers the stage run with the SupportFlo orchestrator\n"
             "(or picks up the run the orchestrator already started) and loads the case context\n"
             "(employee, ticket, manager, devices, finance) into global variables for the stage.\n\n"
             "Params: case id, orchestrator URL and token (from the main process); the stage name\n"
             "comes from the main process.\n\n"
             "Output: global variables SF_*; the stage outcome is reset to FAILED until the stage reports.\n"
             "Complete on success.\n\n"
             "Errors: every call is protected; a failure is logged to the Control Centre and ends Failure.",
             None, None)
    f.mjsv("MJSV_Prep_Register_Run", '''
var f_url_register = ORCH+"/v1/cases/"+CID()+"/stage-runs";
var f_body_register = js({stage: p("SF_Current_Stage")});''', ["f_url_register", "f_body_register"])
    r = f.arc("ARC_Register_Stage_Run", "POST", "f_url_register", "orch", body_field="f_body_register")
    f.mjsv("MJSV_Check_Register_Run", f'''
if(!ok({r}_status)) fail("Register stage run", {r}_status, {r}_body);
var f_run_id = S(pj({r}_body).run_id);
var f_url_context = ctxurl();''', ["f_run_id", "f_url_context"])
    r2 = f.arc("ARC_Get_Case_Context", "GET", "f_url_context", "orch")
    outs = [f"f_ctx_{k}" for k in CTX_KEYS]
    body = (f'if(!ok({r2}_status)) fail("Load case context", {r2}_status, {r2}_body);\nvar c = pj({r2}_body);\n' +
            "".join(f'var f_ctx_{k} = (c["{k}"]!==null && typeof c["{k}"]==="object") ? js(c["{k}"]) : S(c["{k}"]);\n' for k in CTX_KEYS) +
            'var f_outcome = "FAILED";\nvar f_error = "Stage started but did not report a result";\nvar f_result = "{}";\n'
            'var f_stage = p("SF_Current_Stage");\nvar f_failed = "N";\nvar f_case_id = CID();\nvar f_tracks = "{}";\n'
            'var f_evt_started = js({case_id:CID(),run_id:f_run_id,Workflow_Name:WFN,stage:STAGE,'
            'Step_Name:"AE stage workflow started",System:"AutomationEdge",Status:"STARTED",detail:STAGE,'
            'Employee_ID:(S(c.Employee_ID)||p("P_Employee_ID")),Ticket_Number:(S(c.Ticket_Number)||null),data:{executor:"ae"}});')
    f.mjsv("MJSV_Map_Context", body, outs + ["f_outcome", "f_error", "f_result", "f_stage", "f_failed", "f_case_id", "f_tracks",
                                             "f_evt_started"])
    f.log("ARC_Log_Stage_Started", "f_evt_started")
    f.spsv("SPSV_Load_Context", [(f"f_ctx_{k}", f"SF_{k}") for k in CTX_KEYS] +
           [("f_run_id", "SF_Run_ID"), ("f_outcome", "SF_Outcome"), ("f_error", "SF_Error"), ("f_result", "SF_Result_JSON"),
            ("f_stage", "SF_Stage"), ("f_failed", "SF_Stage_Failed"), ("f_case_id", "SF_Case_ID"), ("f_tracks", "SF_Tracks_JSON")])
    return f.finish()


def report_result() -> Psw:
    f = Flow("WF_Report_Stage_Result", "Reports the stage outcome (and any HITL evidence) to the orchestrator",
             "About: Runs after every stage. Sends the stage outcome to the SupportFlo orchestrator:\n"
             "NEXT, HITL_1-4 (with the evidence the reviewer sees), WAITING_NOTICE_PERIOD, HALTED_* or FAILED.\n"
             "The Control Centre then shows the result and, for HITL, opens the review task.\n\n"
             "Params: an optional forced outcome (the main process passes FAILED on its failure path).\n\n"
             "Output: Complete when the orchestrator accepted the result.\n\n"
             "Errors: protected call; a failure is logged and ends Failure.",
             None, None, params=[p_("P_Force_Outcome", "Force outcome", "FAILED when called from the failure path")])
    f.mjsv("MJSV_Build_Result", '''
var outcome = p("P_Force_Outcome")||g("Outcome")||"FAILED";
var result = pj(g("Result_JSON"));
var b = {outcome: outcome};
if(outcome.indexOf("HITL_")==0){ b.hitl = {payload: result}; }
else if(outcome=="FAILED"){ b.detail = {error: g("Error")||"AE stage failed"}; }
else { b.detail = result; }
var tr = pj(g("Tracks_JSON")); for(var k in tr){ b.tracks = tr; break; }
var f_url_result = ORCH+"/v1/stage-runs/"+g("Run_ID")+"/result";
var f_body_result = js(b);''', ["f_url_result", "f_body_result"])
    r = f.arc("ARC_Post_Stage_Result", "POST", "f_url_result", "orch", body_field="f_body_result")
    f.mjsv("MJSV_Check_Result", f'if(!ok({r}_status)) fail("Report stage result", {r}_status, {r}_body);\nvar f_reported = "Y";',
           ["f_reported"])
    return f.finish()


def _templates():
    spec = importlib.util.spec_from_file_location("tpl", "D:/z_OtherProjects/Z_Simulators/SupportFlo_Orchestrator/app/templates.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TEMPLATES


def send_email() -> Psw:
    T = _templates()
    f = Flow("WF_Send_Template_Email", "Sends one of the six offboarding email templates (T1-T6) over SMTP",
             "About: Holds the six offboarding email templates (T1 notice period, T2 KT initiation,\n"
             "T3 KT not approved, T4 device handover, T5 final payment, T6 completion). Reads the current\n"
             "case details, fills the template, sends it over SMTP and logs the send to the Control Centre.\n"
             "A 'send once' key stops a reminder being repeated for the same situation.\n\n"
             "Params: template id, optional send-once key and value (from the calling stage).\n\n"
             "Output: Complete when sent or deliberately skipped.\n\n"
             "Errors: protected steps; an unknown template or SMTP failure is logged and ends Failure.",
             None, None, params=[p_("P_Template_ID", "Template id"), p_("P_Once_Key", "Send-once context key"),
                                 p_("P_Once_Value", "Send-once value")])
    f.mjsv("MJSV_Prep_Context_Read", 'var f_url_ctx = ctxurl();', ["f_url_ctx"])
    r = f.arc("ARC_Get_Case_Context", "GET", "f_url_ctx", "orch")
    f.mjsv("MJSV_Prepare_Mail", f'''
if(!ok({r}_status)) fail("Load case context", {r}_status, {r}_body);
var c = pj({r}_body);
var f_tid = p("P_Template_ID");
var key = p("P_Once_Key"), val = p("P_Once_Value");
var f_send = (key!=="" && S(c[key])===val) ? "N" : "Y";
var f_from = p("P_Mail_From")||"offboarding@demo-enterprise.example";
var f_from_name = "SupportFlo Offboarding";
var f_label = "Send email "+f_tid.split("_")[0]+" ("+f_tid.substring(3).toLowerCase().replace(/_/g," ").replace(/\\b[a-z]/g,function(x){{return x.toUpperCase();}})+")";''',
           ["f_tid", "f_send", "f_from", "f_from_name", "f_label"])
    f.filter("FR_Should_Send", "f_send", "Y", 1, 2)
    fr_col = f.split_col
    # true branch: switch -> 6 template steps -> mail
    f.branch(0)
    sw_name = "SWC_Template"
    cases = [(tid, f"MJSV_{tid.split('_')[0]}_Template") for tid in T]
    f.put(sw_name, "SwitchCase", c_switch("f_tid", cases, "MJSV_Unknown_Template"))
    col = f.w.col(0)
    tsteps = []
    for i, (tid, t) in enumerate(T.items()):
        f.lane = 3 + i
        f.w.at(f.lane, col)
        f.last = sw_name
        js_body = (f'var c = pj({r}_body);\n'
                   'function V(k){ return (c[k]===undefined||c[k]===null||S(c[k])==="")?"["+k+"]":S(c[k]); }\n'
                   'function fill(t){ return t.replace(/\\[([A-Za-z_]+)\\]/g, function(m,k){ return V(k); }); }\n'
                   'function addr(keys){ var o=[]; for(var i=0;i<keys.length;i++){ if(S(c[keys[i]])!=="") o.push(S(c[keys[i]])); } return o.join(", "); }\n'
                   f'var f_to = addr({json.dumps(t["to"])});\nvar f_cc = addr({json.dumps(t["cc"])});\n'
                   f'var f_subject = fill({json.dumps(t["subject"])});\nvar f_body = fill({json.dumps(t["body"])});')
        tsteps.append(f.mjsv(f"MJSV_{tid.split('_')[0]}_Template", js_body, ["f_to", "f_cc", "f_subject", "f_body"]))
    f.lane = 3 + len(T)
    f.w.at(f.lane, col)
    f.last = sw_name
    tsteps.append(f.mjsv("MJSV_Unknown_Template", 'throw "Unknown email template "+S(f_tid);\nvar f_to="",f_cc="",f_subject="",f_body="";',
                         ["f_to", "f_cc", "f_subject", "f_body"]))
    f.lane = 0
    f.w.at(0, col + 1)
    f.last = None
    f.put("Mail_Send_Template", "Mail", c_mail("${P_SMTP_Credential.Parameter1}", "${P_SMTP_Credential.Parameter2}"))
    for t in tsteps:
        f.w.hop(t, "Mail_Send_Template")
    f.mjsv("MJSV_Mail_Sent", '''
var key = p("P_Once_Key"), o = {};
if(key!==""){ o[key] = p("P_Once_Value"); }
var f_ctx_once = js(o);
var f_ctxu_once = ctxurl();
var f_evt_mail = evt(f_label, "SMTP", "SUCCESS", "To "+f_to+(f_cc!==""?"; CC "+f_cc:""));''', ["f_ctx_once", "f_ctxu_once", "f_evt_mail"])
    f.log("ARC_Log_Mail_Sent", "f_evt_mail")
    f.patch_ctx("ARC_Patch_Send_Once", "f_ctx_once", "f_ctxu_once")
    f.end_branch()
    # false branch: already sent for this situation
    f.split_from, f.split_col = "FR_Should_Send", fr_col
    f.branch(2)
    f.mjsv("MJSV_Mail_Skipped", 'var f_evt_skip = evt(f_label, "SMTP", "SKIPPED", "Already sent for this situation ("+p("P_Once_Key")+"="+p("P_Once_Value")+")");',
           ["f_evt_skip"])
    f.log("ARC_Log_Mail_Skipped", "f_evt_skip")
    f.end_branch()
    return f.finish()


def wait_for_hitl() -> Psw:
    """No Try/Catch: the poll loop needs the task id on the row, which a Catch would drop. Failures end the workflow
    with an error, which the main process routes to its failure path."""
    f = Flow("WF_Wait_For_HITL", "Waits for the Control Centre reviewer's decision on one HITL checkpoint",
             "About: Gets the review task for one checkpoint (HITL 1-4) from the orchestrator and polls it\n"
             "until the reviewer approves or rejects it in the Control Centre, or the wait limit is reached.\n\n"
             "Params: checkpoint number (from the main process); poll interval and maximum polls.\n\n"
             "Output: the decision (APPROVED, REJECTED or TIMEOUT) in a global variable for the main process.\n"
             "Complete when a decision or the limit is reached.\n\n"
             "Errors: a failed call ends the workflow with an error; the main process reports the failure.",
             None, None, params=[p_("P_Checkpoint", "HITL checkpoint (1-4)")], region=False)
    f.mjsv("MJSV_Prep_Task", '''
var n = parseInt(p("P_Checkpoint"),10);
var f_url_task = ORCH+"/v1/cases/"+CID()+"/hitl";
var f_body_task = js({checkpoint: n});''', ["f_url_task", "f_body_task"])
    r = f.arc("ARC_Get_Or_Create_Task", "POST", "f_url_task", "orch", body_field="f_body_task")
    f.mjsv("MJSV_Check_Task", f'''
if(!ok({r}_status)) fail("Get HITL task", {r}_status, {r}_body);
var t = pj({r}_body);
var f_task_id = S(t.task_id);
var f_url_poll = ORCH+"/v1/hitl/"+f_task_id;
var f_poll_n = "0";
var f_evt_wait = evt("HITL #"+p("P_Checkpoint")+" - "+S(t.title), "Control Centre", "WAITING", "AE workflow waiting for the decision of "+S(t.role), null, "HITL_"+p("P_Checkpoint"));''',
           ["f_task_id", "f_url_poll", "f_poll_n", "f_evt_wait"])
    f.log("ARC_Log_Waiting", "f_evt_wait")
    w = f.w
    loop = "PS_Poll_HITL_Loop"
    f.put("LS_Poll_Decision", "LoopStart", c_loopstart(loop, "Delay_Poll", "SWR_Complete", "f_loop"))
    f.put("Delay_Poll", "Delay", c_delay("${P_HITL_Poll_Seconds}"))
    r2 = f.arc("ARC_Get_Decision", "GET", "f_url_poll", "orch")
    f.mjsv("MJSV_Evaluate_Decision", f'''
var st = ok({r2}_status) ? S(pj({r2}_body).status) : "PENDING";
var n = parseInt(S(f_poll_n)||"0",10)+1;
var max = parseInt(p("P_HITL_Max_Polls")||"2880",10);
var f_poll_n = String(n);
var f_decision = st;
if(st=="PENDING" && n>=max){{ f_decision = "TIMEOUT"; }}
var f_more = (f_decision=="PENDING") ? "Y" : "N";''', ["f_poll_n!", "f_decision", "f_more"])
    f._put("FR_Keep_Waiting", "FilterRows", c_filter("f_more", "Y", "LC_Poll_Decision", "MJSV_Decision_Final"))
    f.split_from, f.split_col = "FR_Keep_Waiting", f.w.col(0)
    f.branch(1)
    f._put("LC_Poll_Decision", "LoopContinue", f"<loopName>{loop}</loopName>")
    f.branch(2)
    f.mjsv("MJSV_Decision_Final", '''
var d = S(f_decision);
var f_evt_decision = evt("HITL #"+p("P_Checkpoint")+" decision seen by AE", "Control Centre", d, d=="TIMEOUT"?"No decision within the wait limit":"Workflow continues according to the decision", null, "HITL_"+p("P_Checkpoint"));''',
           ["f_evt_decision"])
    f.log("ARC_Log_Decision", "f_evt_decision")
    f.spsv("SPSV_Decision", [("f_decision", "SF_HITL_Decision")])
    f._put("LB_Poll_Decision", "LoopBreak", f"<loopName>{loop}</loopName>")
    f.last = None
    w.add("SWR_Complete", "SetWorkflowResult", c_swr("true", "Complete", "Decision received"), 0)
    w.hop("LS_Poll_Decision", "SWR_Complete")
    return w


def recheck_wait() -> Psw:
    f = Flow("WF_Recheck_Wait", "Waits before a halted stage is checked again and counts the re-checks",
             "About: Used by the end-to-end run when a stage is waiting on someone (notice period, manager\n"
             "KT approval, device return, payroll). Waits the re-check interval, then counts the attempt so\n"
             "the main process can stop after the maximum number of re-checks.\n\n"
             "Params: re-check interval (seconds) and maximum re-checks.\n\n"
             "Output: re-check count and an 'exhausted' flag in global variables. Complete on success.\n\n"
             "Errors: protected steps after the wait; a failure is logged and ends Failure.",
             None, None, region=False)
    f.w.add("Delay_Recheck", "Delay", c_delay("${P_Recheck_Seconds}"), 0)
    f.w.add("Try_Main", "Try", c_try(f.pair), 0)
    f.w.chain("StartWorkflow", "Delay_Recheck", "Try_Main")
    f.region, f.last = True, "Try_Main"
    f.mjsv("MJSV_Count_Recheck", '''
var n = parseInt(g("Recheck_Count")||"0",10)+1;
var max = parseInt(p("P_Max_Rechecks")||"480",10);
var f_count = String(n);
var f_exhausted = n>max ? "Y" : "N";
var f_evt_recheck = evt("Re-check "+p("SF_Current_Stage"), "AutomationEdge", "INFO", "Re-check "+n+" of "+max+" after "+p("P_Recheck_Seconds")+" s");''',
           ["f_count", "f_exhausted", "f_evt_recheck"])
    f.log("ARC_Log_Recheck", "f_evt_recheck")
    f.spsv("SPSV_Recheck", [("f_count", "SF_Recheck_Count"), ("f_exhausted", "SF_Recheck_Exhausted")])
    return f.finish()
