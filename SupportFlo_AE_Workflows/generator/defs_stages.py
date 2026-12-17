"""The nine stage workflows (W2_S1 = a runner over nine containment sub-workflows). Logic mirrors app/stages.py."""
from __future__ import annotations

from flow import WF1, WF2, Flow
from lib import c_json_input, c_mgb, c_sn_insert, c_sn_update, c_sort, c_switch


def note(stage_title: str, does: str, outputs: str, extra: str = "") -> str:
    return (f"About: {stage_title}.\n{does}\n\n"
            "Params: case, employee, exit and ticket ids come from the main process; system URLs, tokens and\n"
            "credentials are configuration parameters of the main process.\n\n"
            f"Output: {outputs}\nEvery step is logged to the Control Centre. Complete when the stage ran;\n"
            "the business outcome is handed to the main process in a global variable.\n\n"
            "Errors: all steps run inside one protected block; any failure is logged with the failing step and\n"
            "ends Failure, which the main process reports to the orchestrator." + (f"\n\n{extra}" if extra else ""))


def sn_note_steps(f: Flow, label: str, note_js: str, event_detail_js: str | None = None) -> None:
    """Script (prepare note + event) -> ServiceNow: Update Record (work_notes) -> log."""
    f.mjsv(f"MJSV_Prep_Note_{label}", f'''
var f_note_{label} = "[SupportFlo] "+({note_js});
var f_ts_{label} = g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID");
var f_evt_note_{label} = evt("ServiceNow work note", "ServiceNow", "SUCCESS", ({event_detail_js or note_js}).substring(0,160));''',
           [f"f_note_{label}", f"f_ts_{label}", f"f_evt_note_{label}"])
    f.put(f"SN_Work_Note_{label}", "ServiceNow_UpdateRecord",
          c_sn_update("${P_SN_Ticket_Table}", "sys_id", f"f_ts_{label}", [("work_notes", f"f_note_{label}")]))
    f.log(f"ARC_Log_Note_{label}", f"f_evt_note_{label}")


# ====================================================================== Workflow 1
def w1_s1() -> object:
    st = "W1_S1_Intake_Ticket"
    f = Flow("WF_W1_S1_Intake_Ticket", "Steps 1-3: approved Workday exit, notice-period filter, ServiceNow offboarding ticket",
             note("Workflow 1, Steps 1-3 (Intake, notice filter and ticket)",
                  "Fetches the approved exit from Workday, applies the notice-period filter (sends T1 and waits for\n"
                  "re-evaluation if it is not complete), checks for an open ticket and otherwise creates the\n"
                  "ServiceNow request and offboarding RITM, then marks Workday IN_PROGRESS.",
                  "outcome HITL_1 (ticket review) or WAITING_NOTICE_PERIOD."), WF1, st)
    f.mjsv("MJSV_Prep_Workday_Request",
           'var f_url_wd = base("P_Workday_URL")+"/v1/workday/offboarding-requests?status=all&employee_id="+enc(EMP);\nvar f_exit_want = p("P_Exit_ID")||g("Exit_ID");',
           ["f_url_wd", "f_exit_want"])
    r = f.arc("ARC_Get_Workday_Request", "GET", "f_url_wd", "sim")
    f.mjsv("MJSV_Check_Workday_Request", f'''
if(!ok({r}_status)) fail("Workday offboarding request lookup", {r}_status, {r}_body);
var rows = pj({r}_body).data||[], w = null;
for(var i=0;i<rows.length;i++){{ if(S(rows[i].exit_id)==f_exit_want || f_exit_want==="") w = rows[i]; }}
if(!w) throw "Workday exit "+f_exit_want+" is not approved or not found";
var ctx = {{Exit_ID:w.exit_id, Approval_Ref:w.approval_ref, Source_Version:w.source_version, Exit_Status:w.exit_status,
  Employee_ID:w.employee_id, Employment_ID:w.employment_id, Employee_Name:w.employee_name, Employee_Email:w.employee_email,
  Personal_Email:w.personal_email, Department:w.department, Designation:w.designation, Last_Working_Day:w.last_working_day,
  Effective_At:w.effective_at, Notice_Period_Completed:w.notice_period_completed, Manager_ID:w.manager_id,
  Manager_Name:w.manager_name, Manager_Email:w.manager_email, HR_Name:w.hr_name, HR_Email:w.hr_email,
  New_Employee_ID:w.new_employee_id, New_Employee_Name:w.new_employee_name, New_Employee_Email:w.new_employee_email}};
var f_ctx_wd = js(ctx);
var f_ctxu_wd = ctxurl();
var f_notice = (S(w.notice_period_completed)=="true") ? "Y" : "N";
var f_emp_name = S(w.employee_name), f_emp_email = S(w.employee_email), f_exit = S(w.exit_id), f_employment = S(w.employment_id);
var f_ticket_desc = "";
var keys = ["Employee_ID","Employee_Name","Department","Designation","Last_Working_Day","Manager_Name","Manager_Email",
  "New_Employee_Name","New_Employee_Email","Personal_Email","Exit_ID","Approval_Ref"];
for(var k=0;k<keys.length;k++){{ f_ticket_desc += keys[k]+": "+S(ctx[keys[k]])+"\\n"; }}
var f_employee_json = js({{Employee_ID:w.employee_id, Employee_Name:w.employee_name, Department:w.department,
  Last_Working_Day:w.last_working_day, Manager_Email:w.manager_email, New_Employee_Email:w.new_employee_email,
  Personal_Email:w.personal_email}});
var f_evt_s1 = evt("Step 1 - Fetch offboarding request", "Workday", "SUCCESS",
  w.employee_name+" | exit "+w.exit_status+" | last day "+w.last_working_day);
var f_evt_s2 = (f_notice=="Y") ? evt("Step 2 - Notice period filter", "Workday", "SUCCESS", "Notice period completed (exit effective)")
  : evt("Step 2 - Notice period filter", "Workday", "HALTED", "Notice period not complete (exit "+w.exit_status+"); record will be re-evaluated (decision C2)");''',
           ["f_ctx_wd", "f_ctxu_wd", "f_notice", "f_emp_name", "f_emp_email", "f_exit", "f_employment", "f_ticket_desc",
            "f_employee_json", "f_evt_s1", "f_evt_s2"])
    f.log("ARC_Log_Step_1", "f_evt_s1")
    f.patch_ctx("ARC_Patch_Workday_Context", "f_ctx_wd", "f_ctxu_wd")
    f.log("ARC_Log_Step_2", "f_evt_s2")
    f.filter("FR_Notice_Completed", "f_notice", "Y", 1, 2)
    split_col = f.w.col(0)
    # ---- true: duplicate check / create ticket
    f.branch(0)
    f.mjsv("MJSV_Prep_Duplicate_Check", '''
var f_url_dup = SN+"/api/now/table/"+p("P_SN_Ticket_Table")+"?sysparm_query="+enc("correlation_id="+CID()+"^active=true")+"&sysparm_fields=sys_id,number,state&sysparm_limit=1";''',
           ["f_url_dup"])
    r = f.arc("ARC_SN_Duplicate_Check", "GET", "f_url_dup", "sn")
    f.mjsv("MJSV_Check_Duplicate", f'''
if(!ok({r}_status)) fail("Step 3a - Duplicate ticket check", {r}_status, {r}_body);
var res = pj({r}_body).result||[];
var f_exists = res.length ? "Y" : "N";
var f_tn = res.length ? S(res[0].number) : "", f_ts = res.length ? S(res[0].sys_id) : "";
var f_url_caller = SN+"/api/now/table/sys_user?sysparm_query="+enc("email="+f_emp_email)+"&sysparm_fields=sys_id,name&sysparm_limit=1";
var f_evt_3a = evt("Step 3a - Duplicate ticket check", "ServiceNow", "SUCCESS", res.length ? "Existing open ticket "+f_tn : "No open ticket");''',
           ["f_exists", "f_tn", "f_ts", "f_url_caller", "f_evt_3a"])
    f.log("ARC_Log_Step_3a", "f_evt_3a")
    f.filter("FR_Ticket_Exists", "f_exists", "Y", 0, 3)
    inner_col = f.w.col(0)

    def tail(sfx: str) -> None:
        f.mjsv(f"MJSV_Prep_Workday_Status_{sfx}", '''
var f_url_wds = base("P_Workday_URL")+"/v1/workday/exits/"+enc(f_exit)+"/offboarding-status";
var f_body_wds = js({employment_id:f_employment, status:"IN_PROGRESS", ticket_number:f_tn, note:"Ticket created"});
var f_idem_wds = CID()+"-wd-in-progress";''', ["f_url_wds", "f_body_wds", "f_idem_wds"])
        r3 = f.arc(f"ARC_Workday_In_Progress_{sfx}", "PUT", "f_url_wds", "sim", body_field="f_body_wds", idem_field="f_idem_wds")
        r4 = f.arc(f"ARC_Workday_Status_Readback_{sfx}", "GET", "f_url_wd", "sim")
        f.mjsv(f"MJSV_Ticket_Ready_{sfx}", f'''
var rb = ok({r4}_status) ? (pj({r4}_body).data||[]) : [], wst = "";
for(var i=0;i<rb.length;i++){{ if(S(rb[i].exit_id)==f_exit) wst = S(rb[i].offboarding_status); }}
var f_evt_wds = ok({r3}_status) ? evt("Update Workday offboarding status", "Workday", (wst=="IN_PROGRESS") ? "SUCCESS" : "PARTIAL",
    "IN_PROGRESS (read-back: "+(wst||"not found")+")")
  : evt("Update Workday offboarding status", "Workday", "FAILED", "", "HTTP "+code({r3}_status)+" "+S({r3}_body).substring(0,200));
var f_ctx_ticket = js({{Ticket_Number:f_tn, Ticket_Sys_ID:f_ts}});
var f_ctxu_ticket = ctxurl();
var f_evt_h1 = evt("HITL #1 - Post-ticket creation review", "ServiceNow", "INFO", "Approval to be requested in ServiceNow for HR / IT Coordinator", null, "HITL_1");
var f_outcome = "HITL_1";
var f_result = js({{ticket_number:f_tn, ticket_sys_id:f_ts, ticket_url:SN+"/nav_to.do?uri="+p("P_SN_Ticket_Table")+".do?sys_id="+f_ts,
  employee:pj(f_employee_json)}});
var f_err = "";''', ["f_evt_wds", "f_ctx_ticket", "f_ctxu_ticket", "f_evt_h1", "f_outcome", "f_result", "f_err"])
        f.log(f"ARC_Log_Workday_Status_{sfx}", "f_evt_wds")
        f.patch_ctx(f"ARC_Patch_Ticket_{sfx}", "f_ctx_ticket", "f_ctxu_ticket")
        f.log(f"ARC_Log_HITL_1_{sfx}", "f_evt_h1")
        f.spsv(f"SPSV_Outcome_HITL_1_{sfx}", [("f_outcome", "SF_Outcome"), ("f_result", "SF_Result_JSON"), ("f_err", "SF_Error")])
        f.end_branch()

    f.split_from, f.split_col = "FR_Ticket_Exists", inner_col
    f.branch(0)
    tail("Existing")
    f.split_from, f.split_col = "FR_Ticket_Exists", inner_col
    f.branch(3)
    r = f.arc("ARC_SN_Find_Caller", "GET", "f_url_caller", "sn")
    f.mjsv("MJSV_Prep_Request", f'''
var u = ok({r}_status) ? (pj({r}_body).result||[]) : [];
var f_req_for = u.length ? S(u[0].sys_id) : "";
var f_short = "Employee offboarding - "+f_emp_name+" ("+EMP+")";
var f_corr = CID();
var f_corr_disp = "SF-DEMO";
var f_url_cat = SN+"/api/now/table/sc_cat_item?sysparm_query="+enc("name=Employee Offboarding (SupportFlo Demo)")+"&sysparm_fields=sys_id&sysparm_limit=1";''',
           ["f_req_for", "f_short", "f_corr", "f_corr_disp", "f_url_cat"])
    f.put("SN_Insert_Request", "ServiceNow_InsertRecord", c_sn_insert("sc_request", [
        ("short_description", "f_short"), ("description", "f_ticket_desc"), ("correlation_id", "f_corr"),
        ("correlation_display", "f_corr_disp"), ("requested_for", "f_req_for")], "f_req"))
    r = f.arc("ARC_SN_Find_Catalog_Item", "GET", "f_url_cat", "sn")
    f.mjsv("MJSV_Prep_RITM", f'''
var ci = ok({r}_status) ? (pj({r}_body).result||[]) : [];
var f_cat = ci.length ? S(ci[0].sys_id) : "";
var f_ritm_state = "1";
var f_ritm_note = "[SupportFlo] Offboarding ticket created by SupportFlo Demo V1 (Workflow 1, Step 3).";''',
           ["f_cat", "f_ritm_state", "f_ritm_note"])
    f.put("SN_Insert_RITM", "ServiceNow_InsertRecord", c_sn_insert("sc_req_item", [
        ("short_description", "f_short"), ("description", "f_ticket_desc"), ("correlation_id", "f_corr"),
        ("correlation_display", "f_corr_disp"), ("request", "f_req_sys_id"), ("state", "f_ritm_state"),
        ("work_notes", "f_ritm_note"), ("requested_for", "f_req_for"), ("cat_item", "f_cat")], "f_ritm"))
    f.mjsv("MJSV_Ticket_Created", '''
if(S(f_ritm_sys_id)=="") throw "Step 3b - Create offboarding ticket: ServiceNow returned no sys_id ("+S(f_ritm_result)+")";
var f_tn = S(f_ritm_number), f_ts = S(f_ritm_sys_id);
var f_evt_3b = evt("Step 3b - Create offboarding ticket", "ServiceNow", "SUCCESS", "Created "+f_tn+" (sc_req_item under "+S(f_req_number)+")");''',
           ["f_tn!", "f_ts!", "f_evt_3b"])
    f.log("ARC_Log_Step_3b", "f_evt_3b")
    tail("Created")
    # ---- false: notice period not complete
    f.split_from, f.split_col = "FR_Notice_Completed", split_col
    f.branch(5)
    f.email("WE_Send_T1", "T1_NOTICE_PERIOD_INCOMPLETE", "T1_Sent", "true")
    f.outcome("Waiting", '"WAITING_NOTICE_PERIOD"')
    return f.finish()


def w1_s2() -> object:
    st = "W1_S2_KT_Initiation"
    f = Flow("WF_W1_S2_KT_Initiation", "Steps 4-5: ticket details, KT initiation email (T2) and work note",
             note("Workflow 1, Steps 4-5 (Ticket details and KT initiation)",
                  "Reads the offboarding ticket from ServiceNow, sends the KT initiation email (T2) to the\n"
                  "employee and the successor, and records it as a work note on the ticket.",
                  "outcome HITL_2 (KT sessions scheduled / acknowledged)."), WF1, st)
    f.mjsv("MJSV_Prep_Ticket",
           'var f_url_t = SN+"/api/now/table/"+p("P_SN_Ticket_Table")+"/"+(g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID"))+"?sysparm_fields=number,state,sys_id";',
           ["f_url_t"])
    r = f.arc("ARC_SN_Get_Ticket", "GET", "f_url_t", "sn")
    f.mjsv("MJSV_Check_Ticket", f'''
if(!ok({r}_status)) fail("Step 4 - Fetch ticket details", {r}_status, {r}_body);
var t = pj({r}_body).result||{{}};
var f_evt_s4 = evt("Step 4 - Fetch ticket details", "ServiceNow", "SUCCESS", S(t.number)+" (state "+S(t.state)+")");''', ["f_evt_s4"])
    f.log("ARC_Log_Step_4", "f_evt_s4")
    f.email("WE_Send_T2", "T2_KT_INITIATION")
    sn_note_steps(f, "KT", '"KT initiation email (Template 2) sent to "+g("Employee_Email")+", "+g("New_Employee_Email")+"; CC "+g("HR_Email")+", "+g("Manager_Email")+"."')
    f.mjsv("MJSV_HITL_2", '''
var f_evt_h2 = evt("HITL #2 - KT sessions scheduled / acknowledged", "ServiceNow", "INFO", "Approval to be requested in ServiceNow for HR / Coordinator", null, "HITL_2");
var f_outcome = "HITL_2";
var f_result = js({ticket_number:g("Ticket_Number"), employee:g("Employee_Name"), new_employee:g("New_Employee_Name"), last_working_day:g("Last_Working_Day")});
var f_err = "";''', ["f_evt_h2", "f_outcome", "f_result", "f_err"])
    f.log("ARC_Log_HITL_2", "f_evt_h2")
    f.spsv("SPSV_Outcome_HITL_2", [("f_outcome", "SF_Outcome"), ("f_result", "SF_Result_JSON"), ("f_err", "SF_Error")])
    return f.finish()


def w1_s3() -> object:
    st = "W1_S3_KT_Approval_Request"
    f = Flow("WF_W1_S3_KT_Approval_Request", "Step 6: manager KT approval request on the ticket; ticket awaiting KT approval",
             note("Workflow 1, Step 6 (Manager KT approval request)",
                  "Creates the manager's approval record on the offboarding RITM (or reuses an existing one) and\n"
                  "sets the ticket to 'Awaiting KT Approval'. Workflow 1 is then complete.",
                  "outcome NEXT."), WF1, st)
    f.mjsv("MJSV_Prep_Approval_Lookup", '''
var f_ts = g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID");
var f_url_appr = SN+"/api/now/table/sysapproval_approver?sysparm_query="+enc("sysapproval="+f_ts)+"&sysparm_fields=sys_id,state&sysparm_limit=1";
var f_url_mgr = SN+"/api/now/table/sys_user?sysparm_query="+enc("email="+g("Manager_Email"))+"&sysparm_fields=sys_id,name&sysparm_limit=1";''',
           ["f_ts", "f_url_appr", "f_url_mgr"])
    r = f.arc("ARC_SN_Existing_Approval", "GET", "f_url_appr", "sn")
    f.mjsv("MJSV_Check_Existing_Approval", f'''
if(!ok({r}_status)) fail("Step 6 - Approval lookup", {r}_status, {r}_body);
var a = pj({r}_body).result||[];
var f_exists = a.length ? "Y" : "N";
var f_appr = a.length ? S(a[0].sys_id) : "";
var f_evt_existing = evt("Step 6 - Create manager KT approval", "ServiceNow", "SUCCESS", a.length ? "Approval already exists (state "+S(a[0].state)+")" : "");''',
           ["f_exists", "f_appr", "f_evt_existing"])
    f.filter("FR_Approval_Exists", "f_exists", "Y", 0, 2)
    col = f.w.col(0)

    def tail(sfx: str) -> None:
        f.mjsv(f"MJSV_Prep_Ticket_State_{sfx}", '''
var f_state2 = "2", f_approval = "requested";
var f_wn = "[SupportFlo] State: Awaiting KT Approval. Workflow 1 complete; handed over to Workflow 2.";
var f_ctx_appr = js({KT_Approval_Sys_ID:f_appr, Ticket_Label:"Awaiting KT Approval"});
var f_ctxu_appr = ctxurl();
var f_evt_state = evt("Set ticket state - Awaiting KT Approval", "ServiceNow", "SUCCESS", "state 2, approval requested");''',
               ["f_state2", "f_approval", "f_wn", "f_ctx_appr", "f_ctxu_appr", "f_evt_state"])
        f.put(f"SN_Set_Awaiting_KT_{sfx}", "ServiceNow_UpdateRecord", c_sn_update(
            "${P_SN_Ticket_Table}", "sys_id", "f_ts", [("state", "f_state2"), ("approval", "f_approval"), ("work_notes", "f_wn")]))
        f.log(f"ARC_Log_Ticket_State_{sfx}", "f_evt_state")
        f.patch_ctx(f"ARC_Patch_Approval_{sfx}", "f_ctx_appr", "f_ctxu_appr")
        f.outcome(f"Next_{sfx}", '"NEXT"')

    f.branch(0)
    f.log("ARC_Log_Existing_Approval", "f_evt_existing")
    tail("Existing")
    f.split_from, f.split_col = "FR_Approval_Exists", col
    f.branch(2)
    r = f.arc("ARC_SN_Find_Manager", "GET", "f_url_mgr", "sn")
    f.mjsv("MJSV_Prep_Approval", f'''
var u = ok({r}_status) ? (pj({r}_body).result||[]) : [];
if(!u.length) throw "Step 6 - Create manager KT approval: no ServiceNow user with email "+g("Manager_Email")+". Run the ServiceNow demo setup.";
var f_mgr = S(u[0].sys_id), f_mgr_name = S(u[0].name);
var f_src_table = p("P_SN_Ticket_Table"), f_appr_state = "requested";
var f_appr_comment = "Please approve Knowledge Transfer completion for "+g("Employee_Name")+" to "+g("New_Employee_Name")+".";''',
           ["f_mgr", "f_mgr_name", "f_src_table", "f_appr_state", "f_appr_comment"])
    f.put("SN_Insert_Approval", "ServiceNow_InsertRecord", c_sn_insert("sysapproval_approver", [
        ("source_table", "f_src_table"), ("sysapproval", "f_ts"), ("approver", "f_mgr"), ("state", "f_appr_state"),
        ("comments", "f_appr_comment")], "f_new_appr"))
    f.mjsv("MJSV_Approval_Created", '''
var f_appr = S(f_new_appr_sys_id);
var f_evt_s6 = evt("Step 6 - Create manager KT approval", "ServiceNow", "SUCCESS", "Approval "+f_appr.substring(0,8)+"... requested from "+f_mgr_name);''',
           ["f_appr!", "f_evt_s6"])
    f.log("ARC_Log_Step_6", "f_evt_s6")
    tail("Created")
    return f.finish()


# ====================================================================== Workflow 2 - containment sub-workflows
def _account_lookup(f: Flow) -> str:
    f.mjsv("MJSV_Prep_Account",
           'var f_k = "1";\nvar f_url_acc = base("P_Entra_URL")+"/v1/apps/entra/accounts?worker_id="+enc(EMP);', ["f_k", "f_url_acc"])
    return f.arc("ARC_Entra_Resolve_Account", "GET", "f_url_acc", "sim")


def s1a() -> object:
    f = Flow("WF_W2_C01_Entra_Sign_In_Block", "Step 8 (Entra): resolve the account, revoke sessions, block sign-in",
             note("Workflow 2, Step 8 - Entra ID sign-in containment",
                  "Resolves the employee's Entra account, revokes all sign-in sessions and blocks sign-in\n"
                  "(accountEnabled=false), with idempotency keys so a re-run is safe.",
                  "account id saved to the case."), WF2, "W2_S1_Security_Containment")
    r = _account_lookup(f)
    f.mjsv("MJSV_Check_Account", f'''
if(!ok({r}_status)) fail("Entra - Resolve account", {r}_status, {r}_body);
var it = (pj({r}_body).items||[])[0];
if(!it) throw "Entra - Resolve account: no Entra account for "+EMP;
var f_aid = S(it.account_id), f_upn = S(it.user_principal_name);
var b = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid;
var f_url_revoke = b+"/revoke-sessions", f_url_disable = b+"/disable";
var f_body_revoke = js(mix(env("revoke-sessions"), {{expected_owner:f_upn, expected_worker_id:EMP}}));
var f_body_disable = js(mix(env("disable"), {{expected_owner:f_upn, expected_worker_id:EMP, exit_authority_ref:(g("Approval_Ref")||g("Exit_ID"))}}));
var f_ctx_acc = js({{Entra_Account_ID:f_aid, Entra_UPN:f_upn}});
var f_ctxu_acc = ctxurl();
var f_evt_acc = evt("Entra - Resolve account", "Entra ID", "SUCCESS", f_upn);''',
           ["f_aid", "f_upn", "f_url_revoke", "f_url_disable", "f_body_revoke", "f_body_disable", "f_ctx_acc", "f_ctxu_acc", "f_evt_acc"])
    f.log("ARC_Log_Account", "f_evt_acc")
    f.patch_ctx("ARC_Patch_Account", "f_ctx_acc", "f_ctxu_acc")
    r = f.arc("ARC_Entra_Revoke_Sessions", "POST", "f_url_revoke", "sim", body_field="f_body_revoke")
    f.mjsv("MJSV_Check_Revoke", f'''
if(!ok({r}_status)) fail("Entra - Revoke sign-in sessions", {r}_status, {r}_body);
var f_evt_rev = evt("Entra - Revoke sign-in sessions", "Entra ID", "SUCCESS", S(pj({r}_body).status));''', ["f_evt_rev"])
    f.log("ARC_Log_Revoke", "f_evt_rev")
    r = f.arc("ARC_Entra_Block_Sign_In", "POST", "f_url_disable", "sim", body_field="f_body_disable")
    f.mjsv("MJSV_Check_Block", f'''
if(!ok({r}_status)) fail("Entra - Block sign-in (accountEnabled=false)", {r}_status, {r}_body);
var f_evt_blk = evt("Entra - Block sign-in (accountEnabled=false)", "Entra ID", "SUCCESS", S(pj({r}_body).status));''', ["f_evt_blk"])
    f.log("ARC_Log_Block", "f_evt_blk")
    f.spsv("SPSV_Entra_Account", [("f_aid", "SF_Entra_Account_ID"), ("f_upn", "SF_Entra_UPN")])
    return f.finish()


def _list_section(f: Flow, *, list_name: str, list_url_js: str, check_label: str, ji: str, ji_fields: list, prep: str,
                  prep_js: str, prep_outs: list, call: str, method: str, url_field: str, body_field: str | None, idem: str | None,
                  result: str, result_js_fn, result_outs: list, mgb: str | None, aggs: list | None, final: str | None,
                  final_js: str | None, final_outs: list | None, final_evt: str | None, final_ctx: tuple | None,
                  sort_field: str | None = None, per_row_evt: str | None = None) -> None:
    f.mjsv(f"MJSV_Prep_{list_name}", f"var f_url_list = {list_url_js};", ["f_url_list"])
    r = f.arc(f"ARC_{list_name}", "GET", "f_url_list", "sim")
    f.mjsv(f"MJSV_Check_{list_name}", f'if(!ok({r}_status)) fail("{check_label}", {r}_status, {r}_body);\nvar f_list_ok = "Y";',
           ["f_list_ok"])
    f.put(ji, "JsonInput", c_json_input(f"{r}_body", ji_fields))
    if sort_field:
        f.mjsv("MJSV_Rank_Items", prep_js.split("//RANK")[0] if "//RANK" in prep_js else 'var f_rank = "1";', ["f_rank"])
        f.put("SRT_Secondary_First", "SortRows", c_sort(sort_field))
    f.mjsv(prep, prep_js.split("//RANK")[-1], prep_outs)
    rc = f.arc(call, method, url_field, "sim", body_field=body_field, idem_field=idem)
    f.mjsv(result, result_js_fn(rc), result_outs)
    if per_row_evt:
        f.log(f"ARC_Log_{call[4:]}", per_row_evt)
    if mgb:
        f.put(mgb, "MemoryGroupBy", c_mgb("f_k", aggs))
        f.mjsv(final, final_js, final_outs)
        f.log(f"ARC_Log_{final[5:]}", final_evt)
        if final_ctx:
            f.patch_ctx(f"ARC_Patch_{final[5:]}", final_ctx[0], final_ctx[1])


def s1b() -> object:
    f = Flow("WF_W2_C02_Entra_Roles", "Step 8 (Entra): remove directory roles and PIM assignments",
             note("Workflow 2, Step 8 - Entra ID roles and PIM assignments",
                  "Lists the account's active and eligible role assignments and removes each one. Assignments the\n"
                  "directory will not remove (for example a group-inherited role) are recorded as blocked.",
                  "removed / blocked role lists saved to the case."), WF2, "W2_S1_Security_Containment")
    r = _account_lookup(f)
    f.mjsv("MJSV_Check_Account", f'''
if(!ok({r}_status)) fail("Entra - Resolve account", {r}_status, {r}_body);
var it = (pj({r}_body).items||[])[0];
if(!it) throw "Entra - Resolve account: no Entra account for "+EMP;
var f_aid = S(it.account_id);''', ["f_aid"])
    sel = "$.items[?(@.status == 'Active' || @.status == 'Eligible')]"
    _list_section(
        f, list_name="List_Entitlements", list_url_js='base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/entitlements"',
        check_label="Entra - List entitlements", ji="JI_Active_Entitlements",
        ji_fields=[("f_ent_id", sel + ".entitlement_id"), ("f_ent_name", sel + ".role_display_name"), ("f_ent_kind", sel + ".assignment_kind")],
        prep="MJSV_Prep_Remove_Role", prep_js='''
var id = S(f_ent_id);
var f_url_rm = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/entitlements/"+(id||"none")+"/remove";
var f_body_rm = js(mix(env("ent-"+id.substring(0,18)), {expected_assignment_kind:f_ent_kind, justification:EMP+" offboarding"}));''',
        prep_outs=["f_url_rm", "f_body_rm"], call="ARC_Entra_Remove_Role", method="POST", url_field="f_url_rm",
        body_field="f_body_rm", idem=None, result="MJSV_Role_Result",
        result_js_fn=lambda rc: f'''
var name = S(f_ent_name)||S(f_ent_id), b = pj({rc}_body);
var f_removed = null, f_blocked = null;
if(S(f_ent_id)!==""){{ if(ok({rc}_status)) f_removed = name; else f_blocked = name+" ("+S(b.message_code||b.result_code||b.error_code||b.reason_code||code({rc}_status))+")"; }}''',
        result_outs=["f_removed", "f_blocked"], mgb="MGB_Role_Summary",
        aggs=[("f_removed_all", "f_removed", "CONCAT_COMMA"), ("f_blocked_all", "f_blocked", "CONCAT_COMMA")],
        final="MJSV_Roles_Event", final_js='''
var rm = split(f_removed_all), bl = split(f_blocked_all);
var f_evt_roles = evt("Entra - Remove directory roles & PIM assignments", "Entra ID", bl.length ? "PARTIAL" : "SUCCESS",
  "Removed "+rm.length+": "+rm.join(", ")+(bl.length ? " | Not removed: "+bl.join(", ") : ""));
var f_ctx_roles = js({Entra_Roles_Removed:rm.join(", "), Entra_Roles_Blocked:bl.join(", ")});
var f_ctxu_roles = ctxurl();''', final_outs=["f_evt_roles", "f_ctx_roles", "f_ctxu_roles"], final_evt="f_evt_roles",
        final_ctx=("f_ctx_roles", "f_ctxu_roles"))
    return f.finish()


def s1c() -> object:
    f = Flow("WF_W2_C03_Entra_MFA", "Step 8 (Entra): remove MFA methods (secondary factors first)",
             note("Workflow 2, Step 8 - Entra ID MFA methods",
                  "Lists the account's authentication methods (except the password) and removes them, secondary\n"
                  "phone first. Methods kept by policy (for example the default MFA phone) are recorded.",
                  "removed / kept method lists saved to the case."), WF2, "W2_S1_Security_Containment")
    r = _account_lookup(f)
    f.mjsv("MJSV_Check_Account", f'''
if(!ok({r}_status)) fail("Entra - Resolve account", {r}_status, {r}_body);
var it = (pj({r}_body).items||[])[0];
if(!it) throw "Entra - Resolve account: no Entra account for "+EMP;
var f_aid = S(it.account_id);''', ["f_aid"])
    sel = "$.items[?(@.method_type != 'password')]"
    _list_section(
        f, list_name="List_Auth_Methods", list_url_js='base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/auth-methods"',
        check_label="Entra - List MFA methods", ji="JI_MFA_Methods",
        ji_fields=[("f_m_id", sel + ".method_id"), ("f_m_type", sel + ".method_type"), ("f_m_phone", sel + ".phone_type")],
        prep="MJSV_Prep_Remove_Method",
        prep_js='var f_rank = (S(f_m_phone)=="alternateMobile") ? "0" : "1";//RANK\n'
                'var id = S(f_m_id);\nvar f_url_mrm = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/auth-methods/"+(id||"none")+"/remove";\n'
                'var f_body_mrm = js(mix(env("mfa-"+id.substring(0,20)), {method_type:f_m_type}));',
        prep_outs=["f_url_mrm", "f_body_mrm"], call="ARC_Entra_Remove_Method", method="POST", url_field="f_url_mrm",
        body_field="f_body_mrm", idem=None, result="MJSV_Method_Result",
        result_js_fn=lambda rc: f'''
var b = pj({rc}_body), f_m_removed = null, f_m_blocked = null;
if(S(f_m_id)!==""){{ if(ok({rc}_status)) f_m_removed = S(f_m_type); else f_m_blocked = S(f_m_type)+" ("+S(b.message_code||b.result_code||b.error_code||b.reason_code||code({rc}_status))+")"; }}''',
        result_outs=["f_m_removed", "f_m_blocked"], mgb="MGB_MFA_Summary",
        aggs=[("f_mrm_all", "f_m_removed", "CONCAT_COMMA"), ("f_mbl_all", "f_m_blocked", "CONCAT_COMMA")],
        final="MJSV_MFA_Event", final_js='''
var rm = split(f_mrm_all), bl = split(f_mbl_all);
var f_evt_mfa = evt("Entra - Revoke MFA methods", "Entra ID", bl.length ? "PARTIAL" : "SUCCESS",
  "Removed "+rm.length+(bl.length ? " | Kept by policy: "+bl.join(", ") : ""));
var f_ctx_mfa = js({Entra_MFA_Removed:rm.join(", "), Entra_MFA_Blocked:bl.join(", ")});
var f_ctxu_mfa = ctxurl();''', final_outs=["f_evt_mfa", "f_ctx_mfa", "f_ctxu_mfa"], final_evt="f_evt_mfa",
        final_ctx=("f_ctx_mfa", "f_ctxu_mfa"), sort_field="f_rank")
    return f.finish()


def s1d() -> object:
    f = Flow("WF_W2_C07_Purview_Preservation_OLD", "Step 8 (Purview): legal holds and preservation of mailbox and OneDrive",
             note("Workflow 2, Step 8 - Purview legal holds and preservation",
                  "Checks the employee's legal holds, then applies the retention / preservation policy to the\n"
                  "mailbox and OneDrive before anything is removed.",
                  "legal holds saved to the case; one event per preserved resource."), WF2, "W2_S1_Security_Containment")
    f.mjsv("MJSV_Prep_Holds", 'var f_k = "1";\nvar f_url_holds = base("P_M365_URL")+"/v1/purview/workers/"+enc(EMP)+"/holds";',
           ["f_k", "f_url_holds"])
    r = f.arc("ARC_Purview_Holds", "GET", "f_url_holds", "sim")
    f.mjsv("MJSV_Check_Holds", f'''
if(!ok({r}_status)) fail("Purview - Check legal holds", {r}_status, {r}_body);
var h = pj({r}_body), ids = [];
for(var i=0;i<(h.holds||[]).length;i++){{ ids.push(S(h.holds[i].hold_id)); }}
var f_evt_holds = evt("Purview - Check legal holds", "Purview", "SUCCESS", (h.has_active_hold===true) ? "Active hold: "+ids.join(", ") : "No active hold");
var f_ctx_holds = js({{Purview_Holds:ids.join(", ")}});
var f_ctxu_holds = ctxurl();''', ["f_evt_holds", "f_ctx_holds", "f_ctxu_holds"])
    f.log("ARC_Log_Holds", "f_evt_holds")
    f.patch_ctx("ARC_Patch_Holds", "f_ctx_holds", "f_ctxu_holds")
    sel = "$.resources[?(@.kind == 'MAILBOX' || @.kind == 'ONEDRIVE')]"
    _list_section(
        f, list_name="M365_Footprint", list_url_js='base("P_M365_URL")+"/v1/m365/workers/"+enc(EMP)+"/footprint"',
        check_label="M365 - Read footprint", ji="JI_Preserve_Resources",
        ji_fields=[("f_res_id", sel + ".resource_id"), ("f_res_kind", sel + ".kind")],
        prep="MJSV_Prep_Preserve", prep_js='''
var f_url_pres = base("P_M365_URL")+"/v1/m365/resources/"+(S(f_res_id)||"none")+"/preserve";
var f_body_pres = js({expected_worker_id:EMP, policy_ref:"RET-OFFBOARDING-7Y", execution_id:g("Run_ID")});
var f_idem_pres = CID()+"-pres-"+S(f_res_id);''', prep_outs=["f_url_pres", "f_body_pres", "f_idem_pres"],
        call="ARC_Purview_Preserve", method="POST", url_field="f_url_pres", body_field="f_body_pres", idem="f_idem_pres",
        result="MJSV_Preserve_Result", result_js_fn=lambda rc: f'''
if(S(f_res_id)!=="" && !ok({rc}_status)) fail("Purview - Apply retention / preserve "+S(f_res_kind).toLowerCase(), {rc}_status, {rc}_body);
var b = pj({rc}_body);
var f_evt_pres = (S(f_res_id)==="") ? evt("Purview - Apply retention", "Purview", "SKIPPED", "No mailbox or OneDrive in the footprint")
  : evt("Purview - Apply retention / preserve "+S(f_res_kind).toLowerCase(), "Purview", "SUCCESS", S(b.result_code)+" op "+S(b.operation_id));''',
        result_outs=["f_evt_pres"], mgb=None, aggs=None, final=None, final_js=None, final_outs=None, final_evt=None,
        final_ctx=None, per_row_evt="f_evt_pres")
    return f.finish()


def s1e() -> object:
    f = Flow("WF_W2_C08_M365_Delegation", "Step 8 (M365): remove mailbox delegation, hand OneDrive / Teams / SharePoint to the manager",
             note("Workflow 2, Step 8 - Microsoft 365 delegation and handover",
                  "Removes mailbox delegates and forwarding, and transfers OneDrive, Teams, SharePoint and Microsoft 365\n"
                  "group ownership to the manager. These steps are logged but do not stop the stage if one item fails.",
                  "one event per mailbox / resource."), WF2, "W2_S1_Security_Containment")
    sel = "$.resources[?(@.kind == 'MAILBOX' || @.kind == 'ONEDRIVE' || @.kind == 'TEAM' || @.kind == 'SHAREPOINT_SITE' || @.kind == 'M365_GROUP')]"
    _list_section(
        f, list_name="M365_Footprint", list_url_js='base("P_M365_URL")+"/v1/m365/workers/"+enc(EMP)+"/footprint"',
        check_label="M365 - Read footprint", ji="JI_Delegation_Resources",
        ji_fields=[("f_res_id", sel + ".resource_id"), ("f_res_kind", sel + ".kind"), ("f_res_owner", sel + ".worker_id")],
        prep="MJSV_Prep_Delegation", prep_js='''
var mb = (S(f_res_kind)=="MAILBOX"), m = base("P_M365_URL"), id = (S(f_res_owner)==EMP) ? (S(f_res_id)||"none") : "none";
var f_url_dlg = mb ? m+"/v1/m365/mailboxes/"+id+"/remove-delegation" : m+"/v1/m365/resources/"+id+"/transfer";
var f_body_dlg = mb ? js({expected_worker_id:EMP})
  : js({expected_worker_id:EMP, successor_worker_id:g("Manager_ID"), approval_ref:(g("Approval_Ref")||g("Exit_ID"))});
var f_idem_dlg = CID()+(mb ? "-deleg-" : "-xfer-")+S(f_res_id);
var f_dlg_label = mb ? "M365 - Remove mailbox delegates & forwarding" : "M365 - Delegate "+S(f_res_kind).replace(/_/g," ").toLowerCase()+" to manager";''',
        prep_outs=["f_url_dlg", "f_body_dlg", "f_idem_dlg", "f_dlg_label"], call="ARC_M365_Delegate_Or_Transfer", method="POST",
        url_field="f_url_dlg", body_field="f_body_dlg", idem="f_idem_dlg", result="MJSV_Delegation_Result",
        result_js_fn=lambda rc: f'''
var b = pj({rc}_body);
var f_evt_dlg = (S(f_res_id)==="") ? evt("M365 - Delegation", "M365", "SKIPPED", "No resources to hand over")
  : (S(f_res_owner)!=EMP) ? evt(f_dlg_label, "M365", "SKIPPED", S(f_res_id)+" belongs to "+S(f_res_owner)+" (co-owned): not the leaver's to hand over")
  : ok({rc}_status) ? evt(f_dlg_label, "M365", "SUCCESS", S(b.result_code)+(S(f_res_kind)=="MAILBOX" ? "" : " -> "+g("Manager_Name")))
  : evt(f_dlg_label, "M365", "FAILED", "", "HTTP "+code({rc}_status)+" "+S(b.message_code||b.result_code||""));''',
        result_outs=["f_evt_dlg"], mgb=None, aggs=None, final=None, final_js=None, final_outs=None, final_evt=None,
        final_ctx=None, per_row_evt="f_evt_dlg")
    return f.finish()


def s1f() -> object:
    f = Flow("WF_W2_C10_M365_Licences", "Step 8 (M365/Purview): verify preservation, reclaim licences (retained under legal hold)",
             note("Workflow 2, Step 8 - Preservation check and licence reclaim",
                  "Reads back the preservation state, then reclaims each assigned licence. A licence the service\n"
                  "refuses to reclaim because of a legal hold is recorded as RETAINED (decision C3).",
                  "reclaimed / retained licence lists saved to the case."), WF2, "W2_S1_Security_Containment")
    f.mjsv("MJSV_Prep_Preservation",
           'var f_k = "1";\nvar f_url_pv = base("P_M365_URL")+"/v1/purview/workers/"+enc(EMP)+"/preservation";', ["f_k", "f_url_pv"])
    r = f.arc("ARC_Purview_Verify", "GET", "f_url_pv", "sim")
    f.mjsv("MJSV_Check_Preservation", f'''
if(!ok({r}_status)) fail("Purview - Verify preservation (read-back)", {r}_status, {r}_body);
var v = pj({r}_body), parts = [];
for(var i=0;i<(v.resources||[]).length;i++){{ parts.push(S(v.resources[i].resource_id)+"="+S(v.resources[i].preservation_state)); }}
var f_evt_pv = evt("Purview - Verify preservation (read-back)", "Purview", (v.all_verified===true) ? "SUCCESS" : "PARTIAL", parts.join(", "));
var f_ctx_pv = js({{Purview_All_Verified:(v.all_verified===true)}});
var f_ctxu_pv = ctxurl();''', ["f_evt_pv", "f_ctx_pv", "f_ctxu_pv"])
    f.log("ARC_Log_Preservation", "f_evt_pv")
    f.patch_ctx("ARC_Patch_Preservation", "f_ctx_pv", "f_ctxu_pv")
    sel = "$.licenses[?(@.state == 'ASSIGNED')]"
    _list_section(
        f, list_name="M365_Licences", list_url_js='base("P_M365_URL")+"/v1/m365/workers/"+enc(EMP)+"/licenses"',
        check_label="M365 - List licences", ji="JI_Assigned_Licences",
        ji_fields=[("f_lic_id", sel + ".assignment_id"), ("f_lic_sku", sel + ".sku")],
        prep="MJSV_Prep_Reclaim", prep_js='''
var f_url_lic = base("P_M365_URL")+"/v1/m365/licenses/"+(S(f_lic_id)||"none")+"/reclaim";
var f_body_lic = js({expected_worker_id:EMP});
var f_idem_lic = CID()+"-lic-"+S(f_lic_id);''', prep_outs=["f_url_lic", "f_body_lic", "f_idem_lic"],
        call="ARC_M365_Reclaim_Licence", method="POST", url_field="f_url_lic", body_field="f_body_lic", idem="f_idem_lic",
        result="MJSV_Reclaim_Result", result_js_fn=lambda rc: f'''
var b = pj({rc}_body), sku = S(f_lic_sku)||S(f_lic_id), f_reclaimed = null, f_retained = null;
if(S(f_lic_id)!==""){{ if(ok({rc}_status)) f_reclaimed = sku; else f_retained = sku+" ("+S(b.reason||b.message_code||b.result_code||code({rc}_status))+")"; }}''',
        result_outs=["f_reclaimed", "f_retained"], mgb="MGB_Licence_Summary",
        aggs=[("f_rec_all", "f_reclaimed", "CONCAT_COMMA"), ("f_ret_all", "f_retained", "CONCAT_COMMA")],
        final="MJSV_Licence_Event", final_js='''
var rc = split(f_rec_all), rt = split(f_ret_all);
var f_evt_lic = evt("M365 - Reclaim licences", "M365", rt.length ? "RETAINED" : "SUCCESS",
  (rc.length ? "Reclaimed: "+rc.join(", ")+". " : "")+(rt.length ? "Retained by policy (decision C3): "+rt.join(", ") : ""));
var f_ctx_lic = js({Licences_Reclaimed:rc.join(", "), Licences_Retained:rt.join(", ")});
var f_ctxu_lic = ctxurl();''', final_outs=["f_evt_lic", "f_ctx_lic", "f_ctxu_lic"], final_evt="f_evt_lic",
        final_ctx=("f_ctx_lic", "f_ctxu_lic"))
    return f.finish()


def s1g() -> object:
    f = Flow("WF_W2_C11_Intune_Devices_OLD", "Step 8 (Intune): lock corporate devices, retire BYOD (never wipe)",
             note("Workflow 2, Step 8 - Intune device actions",
                  "Lists the employee's managed devices: corporate devices get a remote lock, personal (BYOD)\n"
                  "devices a selective retire - never a full wipe. A command queued for an offline device is\n"
                  "logged as PENDING.",
                  "device states saved to the case; one event per device."), WF2, "W2_S1_Security_Containment")
    sel = "$.value[*]"
    _list_section(
        f, list_name="Intune_Devices",
        list_url_js='base("P_Intune_URL")+"/v1.0/users/usr-"+EMP.split("-").pop()+"/managedDevices"',
        check_label="Intune - List managed devices", ji="JI_Managed_Devices",
        ji_fields=[("f_dev_id", sel + ".id"), ("f_dev_name", sel + ".deviceName"), ("f_dev_owner", sel + ".managedDeviceOwnerType")],
        prep="MJSV_Prep_Command", prep_js='''
var f_action = (S(f_dev_owner)=="company") ? "remoteLock" : "retire";
var f_url_cmd = base("P_Intune_URL")+"/v1/intune/devices/"+(S(f_dev_id)||"none")+"/commands";
var f_body_cmd = js({command:f_action});''', prep_outs=["f_action", "f_url_cmd", "f_body_cmd"],
        call="ARC_Intune_Command", method="POST", url_field="f_url_cmd", body_field="f_body_cmd", idem=None,
        result="MJSV_Command_Result", result_js_fn=lambda rc: f'''
var b = pj({rc}_body), st = ok({rc}_status) ? S(b.status) : "FAILED";
var f_dev_state = (S(f_dev_id)==="") ? null : S(f_dev_name)+": "+st;
var f_evt_cmd = (S(f_dev_id)==="") ? evt("Intune - Device actions", "Intune", "SKIPPED", "No managed devices")
  : (st=="FAILED") ? evt("Intune - "+f_action+" "+S(f_dev_name), "Intune", "FAILED", "", "HTTP "+code({rc}_status)+" "+S({rc}_body).substring(0,200))
  : evt("Intune - "+f_action+" "+S(f_dev_name), "Intune", (st=="PENDING") ? "PENDING" : "SUCCESS", st+" - "+S(b.message).substring(0,140));''',
        result_outs=["f_dev_state", "f_evt_cmd"], mgb="MGB_Device_Summary",
        aggs=[("f_dev_all", "f_dev_state", "CONCAT_COMMA")], final="MJSV_Device_Context", final_js='''
var f_ctx_dev = js({Intune_Summary:S(f_dev_all)});
var f_ctxu_dev = ctxurl();
var f_evt_dev = evt("Intune - Device actions summary", "Intune", "INFO", S(f_dev_all)||"No managed devices");''',
        final_outs=["f_ctx_dev", "f_ctxu_dev", "f_evt_dev"], final_evt="f_evt_dev", final_ctx=("f_ctx_dev", "f_ctxu_dev"),
        per_row_evt="f_evt_cmd")
    return f.finish()


def s1h() -> object:
    f = Flow("WF_W2_C16_Finance_Clearance", "Step 8 (Payroll): relay the approved exit and open the finance clearance",
             note("Workflow 2, Step 8 - Finance clearance (starts at T0)",
                  "Relays the approved Workday exit to Payroll as the HR source system, then opens the finance\n"
                  "clearance for the employee. Both calls are idempotent; failures are logged, not fatal.",
                  "clearance id saved to the case."), WF2, "W2_S1_Security_Containment")
    f.mjsv("MJSV_Prep_Token", 'var f_url_tok = base("P_Payroll_URL")+"/v1/oauth/token";', ["f_url_tok"])
    r = f.arc("ARC_Payroll_HR_Source_Token", "POST", "f_url_tok", "payroll_client", urlencode=[("grant_type", "client_credentials")])
    f.mjsv("MJSV_Prep_HR_Event", f'''
if(!ok({r}_status)) fail("Payroll - HR source token", {r}_status, "");
var f_auth = "Bearer "+S(pj({r}_body).access_token);
var f_url_hre = base("P_Payroll_URL")+"/v1/finance/hr-events";
var f_body_hre = js({{event_id:"evt-"+g("Exit_ID")+"-v"+(parseInt(g("Source_Version"),10)||1), event_type:"TERMINATION_APPROVED",
  termination_ref:g("Exit_ID"), authority_ref:(g("Approval_Ref")||g("Exit_ID")), worker_id:EMP, employment_id:g("Employment_ID"),
  version:(parseInt(g("Source_Version"),10)||1), termination_type:"Resignation", termination_date:g("Last_Working_Day").substring(0,10)}});''',
           ["f_auth", "f_url_hre", "f_body_hre"])
    r = f.arc("ARC_Payroll_HR_Event", "POST", "f_url_hre", "none", body_field="f_body_hre", auth_field="f_auth")
    f.mjsv("MJSV_Check_HR_Event", f'''
var c = code({r}_status), b = pj({r}_body);
var f_evt_hre = (c==200||c==202||c==409) ? evt("Payroll - Relay approved exit (HR event)", "Payroll", "SUCCESS", S(b.message_code))
  : evt("Payroll - Relay approved exit (HR event)", "Payroll", "FAILED", "", "HTTP "+c+" "+S(b.message_code||""));
var f_url_clr = base("P_Payroll_URL")+"/v1/finance/clearances";
var f_body_clr = js({{worker_id:EMP, employment_id:g("Employment_ID"), authority_ref:(g("Approval_Ref")||g("Exit_ID")), supportflo_case_id:CID()}});
var f_idem_clr = CID()+"-clearance";''', ["f_evt_hre", "f_url_clr", "f_body_clr", "f_idem_clr"])
    f.log("ARC_Log_HR_Event", "f_evt_hre")
    r = f.arc("ARC_Payroll_Open_Clearance", "POST", "f_url_clr", "sim", body_field="f_body_clr", idem_field="f_idem_clr")
    f.mjsv("MJSV_Check_Clearance", f'''
var b = pj({r}_body), cl = b.clearance||{{}};
var f_evt_clr = ok({r}_status) ? evt("Payroll - Open finance clearance", "Payroll", "SUCCESS", S(cl.clearance_id)+" "+S(cl.status))
  : evt("Payroll - Open finance clearance", "Payroll", "FAILED", "", "HTTP "+code({r}_status)+" "+S(b.message_code||""));
var f_ctx_clr = js(ok({r}_status) ? {{Clearance_ID:S(cl.clearance_id)}} : {{}});
var f_ctxu_clr = ctxurl();''', ["f_evt_clr", "f_ctx_clr", "f_ctxu_clr"])
    f.log("ARC_Log_Clearance", "f_evt_clr")
    f.patch_ctx("ARC_Patch_Clearance", "f_ctx_clr", "f_ctxu_clr")
    return f.finish()


def s1i() -> object:
    f = Flow("WF_W2_C17_Containment_Summary", "Step 8 summary: security summary for the reviewers and the ticket work note",
             note("Workflow 2, Step 8 - Containment summary",
                  "Reads the case, builds the security summary the HITL reviewers see (Entra, M365, Purview,\n"
                  "Intune, CyberArk, finance) and writes the 'access revocation complete' work note on the ticket.",
                  "Security_Summary saved to the case; outcome NEXT for the stage."), WF2, "W2_S1_Security_Containment")
    f.mjsv("MJSV_Prep_Context", 'var f_url_c = ctxurl();', ["f_url_c"])
    r = f.arc("ARC_Get_Case_Context", "GET", "f_url_c", "orch")
    f.mjsv("MJSV_Build_Summary", f'''
if(g("Stage_Failed")=="Y") throw "A containment step failed earlier in this stage: "+g("Error");
if(!ok({r}_status)) fail("Load case context", {r}_status, {r}_body);
var c = pj({r}_body);
var intune = {{}}, parts = split(c.Intune_Summary);
for(var i=0;i<parts.length;i++){{ var kv = parts[i].split(": "); intune[kv[0]] = kv.length>1 ? kv[1] : ""; }}
var pu = c.PAM_Users||[], pm = c.PAM_Memberships_Removed||[], pp = c.PAM_Personal||[], ps = c.PAM_Shared||[], pn = [], sn = [];
for(var a=0;a<pp.length;a++) pn.push(pp[a].userName); for(var b=0;b<ps.length;b++) sn.push(ps[b].name);
var s = {{entra:{{revoke_sessions:"COMPLETED", disable:"COMPLETED", entitlements_removed:split(c.Entra_Roles_Removed),
  entitlements_blocked:split(c.Entra_Roles_Blocked), mfa_removed:split(c.Entra_MFA_Removed), mfa_blocked:split(c.Entra_MFA_Blocked),
  groups_removed:split(c.Entra_Groups_Removed), groups_blocked:split(c.Entra_Groups_Blocked), apps_removed:split(c.Entra_Apps_Removed),
  apps_blocked:split(c.Entra_Apps_Blocked), guest_sponsors_moved:split(c.Entra_Guests_Moved)}},
  m365:{{licences_reclaimed:split(c.Licences_Reclaimed), licences_retained:split(c.Licences_Retained), meetings_cancelled:S(c.Meetings_Cancelled)}},
  purview:{{holds:split(c.Purview_Holds), all_verified:c.Purview_All_Verified}}, intune:intune, intune_operations:(c.Intune_Ops||{{}}),
  cyberark:{{status:S(c.PAM_Status), users:pu, sessions_terminated:(c.PAM_Sessions_Terminated||0), memberships_removed:pm,
    inherited:(c.PAM_Inherited||[]), personal_rotation:pn, shared_exposed:sn, problems:(c.PAM_Problems||[])}},
  finance:{{clearance_id:S(c.Clearance_ID)||null}}}};
var ip = []; for(var k in intune){{ ip.push(k+"="+intune[k]); }}
var pst = S(c.PAM_Status), pam = (pst=="NOT_CONFIGURED") ? "CyberArk: not configured. " : (pst=="CONTAINMENT_NOT_VERIFIED") ? "CyberArk: containment NOT verified (see timeline). "
  : (!pu.length) ? "CyberArk: no vault user for this worker. "
  : "CyberArk: vault user(s) "+pu.join(", ")+" disabled, "+(c.PAM_Sessions_Terminated||0)+" PSM session(s) terminated, "+pm.length
    +" safe membership(s) removed; personal credential rotation: "+(pn.join(", ")||"none")+"; shared credential(s) for review: "+(sn.join(", ")||"none")+". ";
var f_ctx_sum = js({{Security_Summary:s}});
var f_ctxu_sum = ctxurl();
var f_note_sum = "[SupportFlo] Access revocation complete (Step 8). Entra: sessions revoked, sign-in blocked, "
  +s.entra.entitlements_removed.length+" directory roles removed, "+s.entra.mfa_removed.length+" MFA methods removed, "
  +s.entra.groups_removed.length+" groups and "+s.entra.apps_removed.length+" SSO app assignments removed, "
  +s.entra.guest_sponsors_moved.length+" guest sponsorship(s) moved. Meetings cancelled: "+(S(c.Meetings_Cancelled)||"none")+". "
  +"Licences reclaimed: "+(s.m365.licences_reclaimed.join(", ")||"none")+"; retained: "+(s.m365.licences_retained.join(", ")||"none")+". "
  +"Purview holds: "+(s.purview.holds.join(", ")||"none")+". Intune: "+ip.join(", ")+". "+pam+"Corporate email is now inactive; further mail goes to the personal address.";
var f_ts_sum = S(c.Ticket_Sys_ID)||g("Ticket_Sys_ID");
var f_evt_sum = evt("ServiceNow work note", "ServiceNow", "SUCCESS", f_note_sum.substring(13,173));
var f_outcome = "NEXT", f_result = js(s), f_err = "";''',
           ["f_ctx_sum", "f_ctxu_sum", "f_note_sum", "f_ts_sum", "f_evt_sum", "f_outcome", "f_result", "f_err"])
    f.patch_ctx("ARC_Patch_Security_Summary", "f_ctx_sum", "f_ctxu_sum")
    f.put("SN_Work_Note_Containment", "ServiceNow_UpdateRecord",
          c_sn_update("${P_SN_Ticket_Table}", "sys_id", "f_ts_sum", [("work_notes", "f_note_sum")]))
    f.log("ARC_Log_Containment_Note", "f_evt_sum")
    f.spsv("SPSV_Outcome_Next", [("f_outcome", "SF_Outcome"), ("f_result", "SF_Result_JSON"), ("f_err", "SF_Error")])
    return f.finish()


SUBS = [("WE_C01_Entra_Sign_In_Block", "WF_W2_C01_Entra_Sign_In_Block.psw"), ("WE_C02_Entra_Roles", "WF_W2_C02_Entra_Roles.psw"),
        ("WE_C03_Entra_MFA", "WF_W2_C03_Entra_MFA.psw"), ("WE_C04_Entra_Groups", "WF_W2_C04_Entra_Groups.psw"),
        ("WE_C05_Entra_App_Assignments", "WF_W2_C05_Entra_App_Assignments.psw"),
        ("WE_C06_Entra_Guest_Sponsors", "WF_W2_C06_Entra_Guest_Sponsors.psw"),
        ("WE_C07_Purview_Preservation", "WF_W2_C07_Purview_Preservation.psw"), ("WE_C08_M365_Delegation", "WF_W2_C08_M365_Delegation.psw"),
        ("WE_C09_M365_Meetings", "WF_W2_C09_M365_Meetings.psw"), ("WE_C10_M365_Licences", "WF_W2_C10_M365_Licences.psw"),
        ("WE_C11_Intune_Devices", "WF_W2_C11_Intune_Devices.psw"), ("WE_C12_CyberArk_Vault_Users", "WF_W2_C12_CyberArk_Vault_Users.psw"),
        ("WE_C13_CyberArk_Sessions", "WF_W2_C13_CyberArk_Sessions.psw"), ("WE_C14_CyberArk_Safe_Access", "WF_W2_C14_CyberArk_Safe_Access.psw"),
        ("WE_C15_CyberArk_Credentials", "WF_W2_C15_CyberArk_Credentials.psw"),
        ("WE_C16_Finance_Clearance", "WF_W2_C16_Finance_Clearance.psw"), ("WE_C17_Containment_Summary", "WF_W2_C17_Containment_Summary.psw")]


def w2_s1() -> object:
    f = Flow("WF_W2_S1_Security_Containment", "Step 8: security containment at T0 (Entra, M365, Purview, Intune, CyberArk, Payroll)",
             note("Workflow 2, Step 8 (Security containment)",
                  "Runs the 17 containment workflows C01-C17 in order: Entra sign-in block, roles, MFA, groups, SSO\n"
                  "apps, guest sponsors; Purview preservation; M365 delegation, meetings, licences; Intune devices;\n"
                  "CyberArk vault users, sessions, safe access, credentials; finance clearance; summary. Runs at T0\n"
                  "after ticket review - it never waits for KT or HITL (decision C1).",
                  "outcome NEXT; the security summary is stored on the case."), WF2, "W2_S1_Security_Containment")
    for name, file in SUBS:
        f.wexec(name, file)
    return f.finish()


# ====================================================================== Workflow 2 - remaining stages
def w2_s2() -> object:
    f = Flow("WF_W2_S2_KT_Check", "Step 7: manager KT approval check; T3 reminder and halt when not approved",
             note("Workflow 2, Step 7 (KT approval check)",
                  "Reads the manager's approval on the ticket. Approved: work note and continue. Otherwise:\n"
                  "T3 reminder (once per approval state), work note and halt - re-checked automatically.\n"
                  "Security containment is not affected (decision C1).",
                  "outcome NEXT or HALTED_KT."), WF2, "W2_S2_KT_Check")
    f.mjsv("MJSV_Prep_Approval", '''
var f_url_ap = SN+"/api/now/table/sysapproval_approver?sysparm_query="+enc("sysapproval="+(g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID")))+"&sysparm_fields=sys_id,state,approver,comments&sysparm_limit=5";''',
           ["f_url_ap"])
    r = f.arc("ARC_SN_Get_KT_Approval", "GET", "f_url_ap", "sn")
    f.mjsv("MJSV_Check_KT_Approval", f'''
if(!ok({r}_status)) fail("Step 7 - Fetch manager KT approval", {r}_status, {r}_body);
var a = pj({r}_body).result||[], states = [], approved = false, rejected = false;
for(var i=0;i<a.length;i++){{ var s = S(a[i].state); states.push(s); if(s=="approved") approved = true; if(s=="rejected") rejected = true; }}
var f_approved = approved ? "Y" : "N";
var f_kt_state = rejected ? "rejected" : "requested";
var f_evt_s7 = evt("Step 7 - Fetch manager KT approval", "ServiceNow", "SUCCESS", states.join(", ")||"none");
var f_ctx_kt = js({{KT_Status: approved ? "APPROVED" : f_kt_state.toUpperCase()}});
var f_ctxu_kt = ctxurl();''', ["f_approved", "f_kt_state", "f_evt_s7", "f_ctx_kt", "f_ctxu_kt"])
    f.log("ARC_Log_Step_7", "f_evt_s7")
    f.patch_ctx("ARC_Patch_KT_Status", "f_ctx_kt", "f_ctxu_kt")
    f.filter("FR_KT_Approved", "f_approved", "Y", 0, 2)
    col = f.w.col(0)
    f.branch(0)
    sn_note_steps(f, "Approved", '"KT Approved by Manager."')
    f.outcome("Next", '"NEXT"')
    f.split_from, f.split_col = "FR_KT_Approved", col
    f.branch(2)
    f.email("WE_Send_T3", "T3_KT_NOT_APPROVED", "T3_Sent_For", once_value_field="f_kt_state")
    sn_note_steps(f, "Halted", '"Halted - KT Not Approved (approval state: "+f_kt_state+"). Re-checked automatically."')
    f.mjsv("MJSV_KT_Gate", '''
var f_evt_gate = evt("KT gate", "ServiceNow", "HALTED", "Manager approval is '"+f_kt_state+"'. Continuity halted; security containment is not affected (C1).");''',
           ["f_evt_gate"])
    f.log("ARC_Log_KT_Gate", "f_evt_gate")
    f.outcome("Halted", '"HALTED_KT"')
    return f.finish()


def w2_s3() -> object:
    f = Flow("WF_W2_S3_Device_Handover", "Step 9: device handover check (ServiceNow assets + Intune); T4 when devices are pending",
             note("Workflow 2, Step 9 (Device handover check)",
                  "Reads the employee's assets in ServiceNow and cross-checks Intune. All returned: work note and\n"
                  "device inspection review. Otherwise: T4 to the personal email (once per pending set), work\n"
                  "note and halt - re-checked automatically.",
                  "outcome HITL_3 or HALTED_DEVICE."), WF2, "W2_S3_Device_Handover")
    f.mjsv("MJSV_Prep_Assets", '''
var tag = "SFD-"+EMP.split("-").pop();
var f_url_as = SN+"/api/now/table/alm_hardware?sysparm_query="+enc("asset_tagSTARTSWITH"+tag)+"&sysparm_fields=sys_id,asset_tag,display_name,comments,install_status,substatus,serial_number&sysparm_limit=20";
var f_url_dev = base("P_Intune_URL")+"/v1.0/users/usr-"+EMP.split("-").pop()+"/managedDevices";''', ["f_url_as", "f_url_dev"])
    r = f.arc("ARC_SN_Assigned_Assets", "GET", "f_url_as", "sn")
    f.mjsv("MJSV_Check_Assets", f'''
if(!ok({r}_status)) fail("Step 9 - Fetch assigned assets", {r}_status, {r}_body);
var a = pj({r}_body).result||[];
if(!a.length) throw "Device handover check: no assets tagged SFD-"+EMP.split("-").pop()+"*. Run the ServiceNow demo setup.";
var pend = [], list = [];
for(var i=0;i<a.length;i++){{
  var nm = S(a[i].comments).split("SF-DEMO: ").pop().replace(/^\\s+|\\s+$/g,"")||S(a[i].asset_tag);
  list.push({{asset_tag:S(a[i].asset_tag), name:nm, serial:S(a[i].serial_number)}});
  var st = S(a[i].install_status); if(st!="6" && st!="7") pend.push(nm);
}}
var f_pending = pend.length ? "Y" : "N";
var f_names = pend.join(", ");
var f_assets_json = js(list);
var f_evt_s9 = evt("Step 9 - Fetch assigned assets", "ServiceNow", "SUCCESS", a.length+" asset(s)");''',
           ["f_pending", "f_names", "f_assets_json", "f_evt_s9"])
    f.log("ARC_Log_Step_9", "f_evt_s9")
    r = f.arc("ARC_Intune_Cross_Check", "GET", "f_url_dev", "sim")
    f.mjsv("MJSV_Cross_Check", f'''
var d = ok({r}_status) ? (pj({r}_body).value||[]) : null, parts = [];
if(d) {{ for(var i=0;i<d.length;i++){{ parts.push(S(d[i].deviceName)+": "+S(d[i].managementState)+" / "+S(d[i].onlineStatus)); }} }}
var f_evt_x = d ? evt("Intune - Device state cross-check", "Intune", "INFO", parts.join("; "))
  : evt("Intune - Device state cross-check", "Intune", "FAILED", "", "HTTP "+code({r}_status));''', ["f_evt_x"])
    f.log("ARC_Log_Cross_Check", "f_evt_x")
    f.filter("FR_Devices_Pending", "f_pending", "Y", 0, 2)
    col = f.w.col(0)
    f.branch(0)
    f.mjsv("MJSV_Prep_Pending_Context", 'var f_ctx_pd = js({Device_Handover_Status:"PENDING", Pending_Devices:f_names});\nvar f_ctxu_pd = ctxurl();',
           ["f_ctx_pd", "f_ctxu_pd"])
    f.patch_ctx("ARC_Patch_Pending", "f_ctx_pd", "f_ctxu_pd")
    f.email("WE_Send_T4", "T4_DEVICE_HANDOVER_PENDING", "T4_Sent_For", once_value_field="f_names")
    sn_note_steps(f, "Pending", '"Pending Device Handover: "+f_names+"."')
    f.outcome("Halted", '"HALTED_DEVICE"')
    f.split_from, f.split_col = "FR_Devices_Pending", col
    f.branch(2)
    f.mjsv("MJSV_Prep_Returned_Context", 'var f_ctx_rt = js({Device_Handover_Status:"RETURNED", Pending_Devices:""});\nvar f_ctxu_rt = ctxurl();',
           ["f_ctx_rt", "f_ctxu_rt"])
    f.patch_ctx("ARC_Patch_Returned", "f_ctx_rt", "f_ctxu_rt")
    sn_note_steps(f, "Returned", '"IT Devices Verified as Returned."')
    f.mjsv("MJSV_HITL_3", '''
var f_evt_h3 = evt("HITL #3 - Physical device inspection sign-off", "Control Centre", "WAITING", "Review task created for IT Asset Admin", null, "HITL_3");''',
           ["f_evt_h3"])
    f.log("ARC_Log_HITL_3", "f_evt_h3")
    f.outcome("HITL_3", '"HITL_3"', '{assets:pj(f_assets_json), checklist:["Laptop condition","Charger & accessories","ID badge returned","No pending damage deductions"]}')
    return f.finish()


def w2_s4() -> object:
    f = Flow("WF_W2_S4_Identity_Final", "Step 10: on-prem AD (not configured in Demo V1) and Entra read-back verification",
             note("Workflow 2, Step 10 (On-prem AD and identity verification)",
                  "Records that no Active Directory system is in the Demo V1 scope (coverage NOT_CONFIGURED) and\n"
                  "verifies by read-back that Entra sign-in is blocked, then opens the pre-settlement review.",
                  "outcome HITL_4."), WF2, "W2_S4_Identity_Final")
    f.mjsv("MJSV_Prep_Identity", '''
var f_evt_ad = evt("Step 10 - Deactivate on-prem AD account", "Active Directory", "NOT_CONFIGURED",
  "No Active Directory system in Demo V1 scope (coverage NOT_CONFIGURED). Hybrid identity is contained via Entra (Step 8); AD sync could re-enable cloud sign-in until AD is disabled - flagged for the reviewer.");
var f_url_rb = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+g("Entra_Account_ID");''', ["f_evt_ad", "f_url_rb"])
    f.log("ARC_Log_AD_Not_Configured", "f_evt_ad")
    r = f.arc("ARC_Entra_Read_Back", "GET", "f_url_rb", "sim")
    f.mjsv("MJSV_Check_Read_Back", f'''
if(!ok({r}_status)) fail("Entra - Verify containment (read-back)", {r}_status, {r}_body);
var a = pj({r}_body), blocked = (a.sign_in_allowed===false);
var f_evt_rb = evt("Entra - Verify containment (read-back)", "Entra ID", "SUCCESS", "sign_in_allowed="+S(a.sign_in_allowed)+" lifecycle="+S(a.lifecycle_state));
var f_ctx_id = js({{Identity_Verified:blocked}});
var f_ctxu_id = ctxurl();
var f_id_note = blocked ? "AD deactivation: NOT_CONFIGURED (no AD system in scope). Entra sign-in verified blocked."
  : "AD deactivation: NOT_CONFIGURED. WARNING: Entra read-back does not show sign-in blocked.";
var f_sign_in = S(a.sign_in_allowed);''', ["f_evt_rb", "f_ctx_id", "f_ctxu_id", "f_id_note", "f_sign_in"])
    f.log("ARC_Log_Read_Back", "f_evt_rb")
    f.patch_ctx("ARC_Patch_Identity", "f_ctx_id", "f_ctxu_id")
    sn_note_steps(f, "Identity", "f_id_note")
    f.mjsv("MJSV_HITL_4", '''
var f_evt_h4 = evt("HITL #4 - Pre-settlement HR & payroll clearance", "Control Centre", "WAITING", "Review task created for HR / Payroll Officer", null, "HITL_4");''',
           ["f_evt_h4"])
    f.log("ARC_Log_HITL_4", "f_evt_h4")
    f.outcome("HITL_4", '"HITL_4"', '{entra_sign_in_allowed:(f_sign_in=="true"), ad_coverage:"NOT_CONFIGURED", '
              'security_summary:pj(g("Security_Summary")), device_handover:(g("Device_Handover_Status")||null), clearance_id:(g("Clearance_ID")||null)}')
    return f.finish()


def w2_s5() -> object:
    f = Flow("WF_W2_S5_Settlement", "Step 11: final settlement - check payment, pay the remaining amount, T5 when paid",
             note("Workflow 2, Step 11 (Final settlement)",
                  "Reads the final-pay summary from Payroll. Paid: T5 (once) and work note. Ready: submits the\n"
                  "remaining amount (the 'Pay Remaining Amount' action) and waits for verification. In\n"
                  "verification: waits. Clearance not approved: halts. Waits are re-checked automatically.",
                  "outcome NEXT, HALTED_PAYMENT_VERIFICATION or HALTED_FINANCE.",
                  "Runs only after HITL 3 and HITL 4 are approved (decision C4)."), WF2, "W2_S5_Settlement")
    f.mjsv("MJSV_Prep_Final_Pay_Summary",
           'var f_url_fps = base("P_Payroll_URL")+"/v1/finance/workers/"+enc(EMP)+"/final-pay-summary";', ["f_url_fps"])
    r = f.arc("ARC_Payroll_Final_Pay_Summary", "GET", "f_url_fps", "sim")
    f.mjsv("MJSV_Check_Final_Pay", f'''
if(!ok({r}_status)) fail("Step 11 - Check final payment status", {r}_status, {r}_body);
var d = pj({r}_body), stg = S(d.payment_stage);
var amt = parseFloat(S(d.settlement_amount)||"0");
var amount = S(d.currency)+" "+amt.toFixed(2).replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ",");
var f_branch = (S(d.final_payment_status)=="PAID") ? "PAID" : (stg=="READY_FOR_FINAL_PAY") ? "READY" : (stg.indexOf("FINAL_PAY_")==0) ? "VERIFY" : "BLOCKED";
var f_clr = S(d.clearance_id)||g("Clearance_ID");
var f_txn = S(d.payment_transaction_id);
var f_blocked = S(d.blocked_reason)||stg;
var f_stage = stg;
var c = {{Final_Payment_Status:S(d.final_payment_status), Pending_Amount:amount, Clearance_ID:f_clr}};
if(f_txn!=="") c.Payment_Transaction_ID = f_txn;
var f_ctx_fp = js(c);
var f_ctxu_fp = ctxurl();
var f_url_pay = base("P_Payroll_URL")+"/v1/finance/clearances/"+f_clr+"/final-pay";
var f_body_pay = "{{}}";
var f_idem_pay = CID()+"-final-pay";
var f_evt_s11 = evt("Step 11 - Check final payment status", "Payroll", "SUCCESS", S(d.final_payment_status)+" / "+stg+" / pending "+S(d.pending_amount)+" "+S(d.currency));''',
           ["f_branch", "f_clr", "f_txn", "f_blocked", "f_stage", "f_ctx_fp", "f_ctxu_fp", "f_url_pay", "f_body_pay", "f_idem_pay", "f_evt_s11"])
    f.log("ARC_Log_Step_11", "f_evt_s11")
    f.patch_ctx("ARC_Patch_Final_Pay", "f_ctx_fp", "f_ctxu_fp")
    f.put("SWC_Payment_Stage", "SwitchCase", c_switch("f_branch", [("PAID", "WE_Send_T5"), ("READY", "ARC_Payroll_Pay_Remaining"),
                                                                     ("VERIFY", "MJSV_Payment_Verification")], "MJSV_Finance_Blocked"))
    f.split_from, f.split_col = "SWC_Payment_Stage", f.w.col(0)
    # PAID
    f.branch(0)
    f.email("WE_Send_T5", "T5_FINAL_PAYMENT_COMPLETED", "T5_Sent", "true")
    sn_note_steps(f, "Paid", '"Final payment completed and verified. Payment_Transaction_ID "+f_txn+"."')
    f.outcome("Paid", '"NEXT"')
    # READY
    f.branch(2)
    r = f.arc("ARC_Payroll_Pay_Remaining", "POST", "f_url_pay", "sim", body_field="f_body_pay", idem_field="f_idem_pay")
    f.mjsv("MJSV_Check_Pay", f'''
if(!ok({r}_status)) fail("Pay Remaining Amount (Payroll portal action, API path)", {r}_status, {r}_body);
var b = pj({r}_body);
var f_txn_new = S(b.operation_id);
var f_evt_pay = evt("Pay Remaining Amount (Payroll portal action, API path)", "Payroll", "SUCCESS", S(b.status)+" transaction "+f_txn_new);
var f_ctx_txn = js({{Payment_Transaction_ID:f_txn_new}});
var f_ctxu_txn = ctxurl();''', ["f_txn_new", "f_evt_pay", "f_ctx_txn", "f_ctxu_txn"])
    f.log("ARC_Log_Pay", "f_evt_pay")
    f.patch_ctx("ARC_Patch_Transaction", "f_ctx_txn", "f_ctxu_txn")
    sn_note_steps(f, "Pay", '"Final pay submitted. Payment_Transaction_ID "+f_txn_new+"; awaiting payroll partner confirmation."')
    f.outcome("Submitted", '"HALTED_PAYMENT_VERIFICATION"')
    # VERIFY
    f.branch(4)
    f.mjsv("MJSV_Payment_Verification",
           'var f_evt_ver = evt("Payment verification", "Payroll", "HALTED", f_stage+": waiting for partner confirmation and verification");',
           ["f_evt_ver"])
    f.log("ARC_Log_Verification", "f_evt_ver")
    f.outcome("Verifying", '"HALTED_PAYMENT_VERIFICATION"')
    # BLOCKED
    f.branch(5)
    f.mjsv("MJSV_Finance_Blocked", 'var f_evt_blk = evt("Finance clearance gate", "Payroll", "HALTED", f_blocked);', ["f_evt_blk"])
    f.log("ARC_Log_Finance_Gate", "f_evt_blk")
    f.outcome("Blocked", '"HALTED_FINANCE"')
    return f.finish()


def w2_s6() -> object:
    f = Flow("WF_W2_S6_Close", "Step 12: close the ticket (Closed Complete), Workday status Completed, T6",
             note("Workflow 2, Step 12 (Close and complete)",
                  "Closes the offboarding RITM as Closed Complete (and its parent request), sets the Workday\n"
                  "offboarding status to COMPLETED and sends the completion email (T6).",
                  "outcome NEXT - the case is closed."), WF2, "W2_S6_Close")
    f.mjsv("MJSV_Prep_Close", '''
var f_ts_c = g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID");
var f_closed = "3";
var f_close_note = "[SupportFlo] Offboarding completed by SupportFlo Demo V1.";
var f_url_rt = SN+"/api/now/table/"+p("P_SN_Ticket_Table")+"/"+f_ts_c+"?sysparm_fields=number,state,request";''',
           ["f_ts_c", "f_closed", "f_close_note", "f_url_rt"])
    f.put("SN_Close_Ticket", "ServiceNow_UpdateRecord",
          c_sn_update("${P_SN_Ticket_Table}", "sys_id", "f_ts_c", [("state", "f_closed"), ("work_notes", "f_close_note")]))
    r = f.arc("ARC_SN_Read_Closed_Ticket", "GET", "f_url_rt", "sn")
    f.mjsv("MJSV_Check_Closed", f'''
if(!ok({r}_status)) fail("Step 12a - Close ticket (Closed Complete)", {r}_status, {r}_body);
var t = pj({r}_body).result||{{}};
var rq = t.request;
var f_req_id = (rq && typeof rq==="object") ? S(rq.value) : S(rq);
var f_req_state = "closed_complete";
var f_evt_12a = evt("Step 12a - Close ticket (Closed Complete)", "ServiceNow", "SUCCESS", S(t.number)+" state "+S(t.state));''',
           ["f_req_id", "f_req_state", "f_evt_12a"])
    f.log("ARC_Log_Step_12a", "f_evt_12a")
    f.put("SN_Close_Request", "ServiceNow_UpdateRecord",
          c_sn_update("sc_request", "sys_id", "f_req_id", [("request_state", "f_req_state"), ("state", "f_closed")]))
    f.mjsv("MJSV_Prep_Workday_Completed", '''
var f_url_wdc = base("P_Workday_URL")+"/v1/workday/exits/"+enc(g("Exit_ID"))+"/offboarding-status";
var f_body_wdc = js({employment_id:g("Employment_ID"), status:"COMPLETED", ticket_number:g("Ticket_Number"), note:"Closed by SupportFlo"});
var f_idem_wdc = CID()+"-wd-completed";''', ["f_url_wdc", "f_body_wdc", "f_idem_wdc"])
    r = f.arc("ARC_Workday_Completed", "PUT", "f_url_wdc", "sim", body_field="f_body_wdc", idem_field="f_idem_wdc")
    f.mjsv("MJSV_Check_Workday_Completed", f'''
if(!ok({r}_status)) fail("Step 12b - Workday Offboarding_Status = Completed", {r}_status, {r}_body);
var f_evt_12b = evt("Step 12b - Workday Offboarding_Status = Completed", "Workday", "SUCCESS", S(pj({r}_body).result_code)||"COMPLETED");''',
           ["f_evt_12b"])
    f.log("ARC_Log_Step_12b", "f_evt_12b")
    f.email("WE_Send_T6", "T6_OFFBOARDING_COMPLETED")
    f.outcome("Closed", '"NEXT"')
    return f.finish()


# s1d / s1g and w2_s3..w2_s6 are superseded by defs_v2_stages (C07, C11, W2_S3..W2_S6)
ALL = [w1_s1, w1_s2, w1_s3, s1a, s1b, s1c, s1e, s1f, s1h, s1i, w2_s1, w2_s2]
