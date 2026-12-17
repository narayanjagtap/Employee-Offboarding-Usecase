"""Offboarding_E2E_Orchestrator.psp - the one published workflow (v2, AE-only execution, 16 Dec 2026).

P_Run_Mode=STAGE runs one stage (the orchestrator triggers each stage); P_Run_Mode=E2E runs Steps 1-12 end to end.
Both modes: case registration when no case id is given, stage retry, and every HITL checkpoint decided in ServiceNow.
STAGE extras (P_Current_Step): HITL_CHECK reads one pending approval once; HITL_REQUEST (re)opens a missing approval."""
from __future__ import annotations

from defs_shared import p_
from lib import Psp, e_result, e_set_vars, e_simple_eval, e_start, e_workflow

STAGES = ["W1_S1_Intake_Ticket", "W1_S2_KT_Initiation", "W1_S3_KT_Approval_Request", "W2_S1_Security_Containment",
          "W2_S1b_PAM_Credentials", "W2_S1c_PAM_Rotate", "W2_S2_KT_Check", "W2_S3_Device_Handover", "W2_S4_Identity_Final",
          "W2_S5_Settlement", "W2_S6_Close"]
# E2E order (design v2 §5): security first - containment at T0, the shared-credential decision right after it;
# settlement only after HITL 3 and 4 (C4).
E2E = [("W1_S1_Intake_Ticket", "HITL_1"), ("W2_S1_Security_Containment", "NEXT"), ("W2_S1b_PAM_Credentials", "HITL_5"),
       ("W2_S1c_PAM_Rotate", "NEXT"), ("W2_S4_Identity_Final", "HITL_4"), ("W1_S2_KT_Initiation", "HITL_2"),
       ("W1_S3_KT_Approval_Request", "NEXT"), ("W2_S2_KT_Check", "NEXT"), ("W2_S3_Device_Handover", "HITL_3"),
       ("W2_S5_Settlement", "NEXT"), ("W2_S6_Close", "NEXT")]


def short(st: str) -> str:
    a, b = st.split("_")[:2]
    return f"{a}_{b}"  # W1_S1, W2_S1b ...


PARAMS = [
    p_("P_Run_Mode", "Run mode", "STAGE = run one stage for the orchestrator; E2E = run Steps 1-12 end to end", True, "E2E", optional=False),
    p_("P_Case_ID", "Case id", "SupportFlo case id (set by the orchestrator). Empty = AutomationEdge registers the case from Workday", True),
    p_("P_Run_ID", "Stage run id", "Set by the orchestrator in STAGE mode", True),
    p_("P_Current_Step", "Stage to run", "STAGE mode: stage name, or HITL_CHECK / HITL_REQUEST (orchestrator ticker)", True),
    p_("P_Employee_ID", "Employee id", "e.g. EMP-10482. Empty (new case) = the first approved, open Workday exit", True),
    p_("P_Exit_ID", "Workday exit id", "Approved Workday exit to process", True),
    p_("P_Ticket_Number", "Ticket number", "ServiceNow RITM number once created", True),
    p_("P_Ticket_Sys_ID", "Ticket sys_id", "ServiceNow RITM sys_id once created", True),
    p_("P_Checkpoint", "HITL checkpoint", "HITL_CHECK / HITL_REQUEST: checkpoint 1-5", True),
    p_("P_HITL_Task_ID", "HITL task id", "HITL_CHECK: monitor task id", True),
    p_("P_HITL_SN_Task", "HITL ServiceNow task", "HITL_CHECK: sc_task sys_id of the approval", True),
    p_("P_HITL_SN_Task_No", "HITL ServiceNow task number", "HITL_CHECK: sc_task number", True),
    p_("P_Orchestrator_BaseURL", "Orchestrator URL", "SupportFlo monitor base URL (receives events and results only)", default="http://127.0.0.1:8000"),
    p_("P_Orchestrator_Token", "Orchestrator token", "ORCH_API_TOKEN of the orchestrator - set in AE, never in the file", secret=True),
    p_("P_Sim_Token", "Simulator token", "Shared demo token of the simulators - set in AE, never in the file", secret=True),
    p_("P_Workday_URL", "Workday simulator URL", default="http://127.0.0.1:8040"),
    p_("P_AD_URL", "Active Directory simulator URL", "Empty = Step 10 coverage NOT_CONFIGURED", default="http://127.0.0.1:5000"),
    p_("P_Entra_URL", "Entra ID simulator URL", default="http://127.0.0.1:8030"),
    p_("P_M365_URL", "M365 / Purview simulator URL", default="http://127.0.0.1:8020"),
    p_("P_Intune_URL", "Intune simulator URL", default="http://127.0.0.1:5001"),
    p_("P_Intune_Callback_URL", "Intune callback URL", "Optional. Empty = no callback; AutomationEdge verifies by reading the operation"),
    p_("P_Payroll_URL", "Payroll simulator URL", default="http://127.0.0.1:8060"),
    p_("P_CyberArk_URL", "CyberArk simulator URL", "Empty = CyberArk NOT_CONFIGURED", default="http://127.0.0.1:8070"),
    p_("P_Payroll_HR_Client", "Payroll HR-source client", "Credential: Username = client id (workday-hr-source), Password = client secret",
       type_="Credential"),
    p_("P_SN_Instance_URL", "ServiceNow instance URL", default="https://dev483544.service-now.com"),
    p_("P_SN_Credential", "ServiceNow credential", "Credential: Username / Password of the ServiceNow integration user", type_="Credential"),
    p_("P_SN_Ticket_Table", "ServiceNow ticket table", default="sc_req_item"),
    p_("P_HITL_Approver_1", "HITL #1 approver", "ServiceNow user name (post-ticket review, HR / IT Coordinator)", default="sfdemo.hr.partner"),
    p_("P_HITL_Approver_2", "HITL #2 approver", "ServiceNow user name (KT sessions acknowledged, HR / Coordinator)", default="sfdemo.hr.partner"),
    p_("P_HITL_Approver_3", "HITL #3 approver", "ServiceNow user name (device inspection, IT Asset Admin)", default="sfdemo.it.asset"),
    p_("P_HITL_Approver_4", "HITL #4 approver", "ServiceNow user name (pre-settlement clearance, HR / Payroll)", default="sfdemo.hr.partner"),
    p_("P_HITL_Approver_5", "HITL #5 approver", "ServiceNow user name (shared credential rotation, PAM owner)", default="sfdemo.pam.owner"),
    p_("P_SMTP_Credential", "SMTP server", "Credential: Parameter1 = SMTP host (127.0.0.1), Parameter2 = port (2525, the built-in mail catcher)",
       type_="Credential"),
    p_("P_Mail_From", "Sender address", default="offboarding@demo-enterprise.example"),
    p_("P_Recheck_Seconds", "Re-check interval (s)", "E2E: wait between re-checks of a halted gate", default="30"),
    p_("P_Max_Rechecks", "Maximum re-checks", "E2E: re-checks before the run ends as Diverted (timeout)", default="480"),
    p_("P_HITL_Poll_Seconds", "HITL poll interval (s)", "Wait between reads of a ServiceNow approval", default="15"),
    p_("P_HITL_Max_Polls", "HITL maximum polls", "E2E: reads before a HITL wait ends as Diverted (timeout)", default="2880"),
    p_("P_HITL_Stage_Polls", "HITL reads in STAGE mode", "STAGE: reads right after opening the approval (later reads: HITL_CHECK runs)",
       default="1"),
    p_("P_Stage_Max_Retries", "Stage retries", "Retries of a FAILED stage (every platform write is idempotent)", default="2"),
    p_("P_Stage_Retry_Seconds", "Stage retry wait (s)", default="30"),
    p_("P_Async_Poll_Seconds", "Async poll interval (s)", "Purview operations and the CyberArk CPM", default="3"),
    p_("P_Async_Max_Polls", "Async maximum polls", default="40"),
]

NOTE = ("About: SupportFlo Enterprise Employee Offboarding (Demo V1) - AutomationEdge is the only execution engine.\n"
        "Workflow 1 (Steps 1-6): Workday intake, notice filter, ServiceNow ticket, KT initiation and manager approval.\n"
        "Workflow 2 (Steps 7-12): containment at T0 (Entra, M365, Purview, Intune, CyberArk, Payroll), CyberArk shared\n"
        "credential review and rotation, KT check, device handover, AD + identity verification, settlement, close.\n"
        "The SupportFlo Control Centre only monitors: it receives events and results and never acts on a platform.\n\n"
        "Params: P_Run_Mode STAGE runs P_Current_Step (a stage, or HITL_CHECK / HITL_REQUEST from the orchestrator).\n"
        "P_Run_Mode E2E runs all steps in one run. No case id = the case is registered from the approved Workday exit.\n"
        "HITL #1-#5 are ServiceNow approvals (sc_task + sysapproval_approver) for the configured approvers.\n"
        "Set the tokens and the three credentials in AE before publishing; no secret is stored in this file.\n\n"
        "Output: Complete when the stage / case finished; Diverted when a HITL #1-#4 is rejected or a wait limit is\n"
        "reached (HITL #5 rejected = recorded exception, the case continues); Failure when a step failed after retries\n"
        "(reported to the orchestrator first).\n\n"
        "Errors: every workflow logs its own failures; failed stages are retried; failures of the shared steps go to\n"
        "Report failure.")


def build() -> Psp:
    m = Psp("Offboarding_E2E_Orchestrator", "SupportFlo employee offboarding - one stage (STAGE) or Steps 1-12 end to end (E2E), "
                                            "all platform work in AutomationEdge", NOTE, PARAMS)
    X = lambda c: int(64 + 170 * c)  # noqa: E731
    Y = lambda r: 96 + 110 * r  # noqa: E731
    m.add("START", "SPECIAL", e_start(), X(0), Y(0))
    # ---------------------------------------------------------------- orchestrator ticker entries (no stage run)
    m.add("SEV_Is_HITL_Check", "SIMPLE_EVAL", e_simple_eval("${P_Current_Step}", "equal", "HITL_CHECK"), X(1), Y(0))
    m.hop("START", "SEV_Is_HITL_Check", "always")
    m.add("EWF_HITL_Check", "WORKFLOW", e_workflow("WF_HITL_Wait.psw", [
        ("P_Task_ID", "${P_HITL_Task_ID}"), ("P_SN_Task", "${P_HITL_SN_Task}"), ("P_SN_Task_No", "${P_HITL_SN_Task_No}"),
        ("P_N", "${P_Checkpoint}"), ("P_HITL_Max_Polls", "1")]), X(2), Y(0) - 60)
    m.add("WR_HITL_Checked", "WORKFLOW_RESULT", e_result("true", "Complete", "HITL #${P_Checkpoint} read: ${Global.SF_HITL_Decision}"), X(3), Y(0) - 60)
    m.hop("SEV_Is_HITL_Check", "EWF_HITL_Check", "ok")
    m.hop("EWF_HITL_Check", "WR_HITL_Checked", "ok")
    m.add("SEV_Is_HITL_Request", "SIMPLE_EVAL", e_simple_eval("${P_Current_Step}", "equal", "HITL_REQUEST"), X(2), Y(0))
    m.hop("SEV_Is_HITL_Check", "SEV_Is_HITL_Request", "fail")
    m.add("EWF_HITL_Request_Only", "WORKFLOW", e_workflow("WF_HITL_Request.psw", [
        ("P_Checkpoint", "${P_Checkpoint}"), ("P_HITL_Max_Polls", "${P_HITL_Stage_Polls}")]), X(3), Y(0))
    m.add("WR_HITL_Requested", "WORKFLOW_RESULT", e_result("true", "Complete", "HITL #${P_Checkpoint} approval opened in ServiceNow"), X(4), Y(0))
    m.hop("SEV_Is_HITL_Request", "EWF_HITL_Request_Only", "ok")
    m.hop("EWF_HITL_Request_Only", "WR_HITL_Requested", "ok")
    # ---------------------------------------------------------------- registration (both modes)
    m.add("EWF_Register_Case", "WORKFLOW", e_workflow("WF_Register_Case.psw"), X(3), Y(1))
    m.add("SEV_Is_Stage_Mode", "SIMPLE_EVAL", e_simple_eval("${P_Run_Mode}", "equal", "STAGE"), X(4), Y(1))
    m.hop("SEV_Is_HITL_Request", "EWF_Register_Case", "fail")
    m.hop("EWF_Register_Case", "SEV_Is_Stage_Mode", "ok")
    # ---------------------------------------------------------------- shared terminal entries
    m.add("EWF_Report_Failure", "WORKFLOW", e_workflow("WF_Report_Stage_Result.psw", [("P_Force_Outcome", "FAILED")]), X(16), Y(3))
    m.add("WR_Failure", "WORKFLOW_RESULT", e_result("false", "Failure", "${Global.SF_Error}"), X(17), Y(3))
    m.hop("EWF_Report_Failure", "WR_Failure", "always")
    for src in ("EWF_HITL_Check", "EWF_HITL_Request_Only", "EWF_Register_Case"):
        m.hop(src, "WR_Failure", "fail")
    m.add("WR_Diverted_Rejected", "WORKFLOW_RESULT", e_result("true", "Diverted", "HITL decision ${Global.SF_HITL_Decision}"), X(17), Y(5))
    m.add("WR_Diverted_Timeout", "WORKFLOW_RESULT", e_result("true", "Diverted", "Wait limit reached while ${Global.SF_Outcome}"), X(17), Y(7))
    m.add("WR_Failed_Stage", "WORKFLOW_RESULT", e_result("false", "Failure", "Stage ${SF_Current_Stage} ended ${Global.SF_Outcome}: ${Global.SF_Error}"), X(17), Y(9))

    # ---------------------------------------------------------------- STAGE mode (row 2)
    y = Y(2)
    m.add("SVAR_Stage_From_Param", "SET_VARIABLES", e_set_vars([("SF_Current_Stage", "${P_Current_Step}")]), X(5), y)
    m.add("EWF_Begin_Stage", "WORKFLOW", e_workflow("WF_Begin_Stage.psw"), X(6), y)
    m.add("SEV_Stage_Failed", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Outcome}", "equal", "FAILED"), X(7) + 60, y + 150)
    m.add("EWF_Stage_Retry", "WORKFLOW", e_workflow("WF_Stage_Retry.psw"), X(8) + 60, y + 150)
    m.add("SEV_Stage_Retries_Left", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Retry_Exhausted}", "equal", "N"), X(9) + 60, y + 150)
    m.add("EWF_Report_Stage", "WORKFLOW", e_workflow("WF_Report_Stage_Result.psw"), X(13), y + 150)
    m.add("SEV_Stage_Is_HITL", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Outcome}", "regexp", "HITL_[1-5]"), X(14), y + 150)
    m.add("EWF_Stage_HITL_Request", "WORKFLOW", e_workflow("WF_HITL_Request.psw", [("P_Checkpoint", ""),
                                                                                    ("P_HITL_Max_Polls", "${P_HITL_Stage_Polls}")]), X(15), y + 90)
    m.add("WR_Stage_Complete", "WORKFLOW_RESULT", e_result("true", "Complete", "Stage ${SF_Current_Stage} reported ${Global.SF_Outcome}"), X(16), y + 150)
    m.hop("SEV_Is_Stage_Mode", "SVAR_Stage_From_Param", "ok")
    m.hop("SVAR_Stage_From_Param", "EWF_Begin_Stage", "ok")
    m.hop("EWF_Begin_Stage", "EWF_Report_Failure", "fail")
    m.hop("SEV_Stage_Failed", "EWF_Stage_Retry", "ok")
    m.hop("SEV_Stage_Failed", "EWF_Report_Stage", "fail")
    m.hop("EWF_Stage_Retry", "SEV_Stage_Retries_Left", "ok")
    m.hop("EWF_Stage_Retry", "EWF_Report_Failure", "fail")
    m.hop("SEV_Stage_Retries_Left", "EWF_Begin_Stage", "ok")  # retry: Begin picks up the same RUNNING run
    m.hop("SEV_Stage_Retries_Left", "EWF_Report_Stage", "fail")
    m.hop("EWF_Report_Stage", "SEV_Stage_Is_HITL", "ok")
    m.hop("EWF_Report_Stage", "WR_Failure", "fail")
    m.hop("SEV_Stage_Is_HITL", "EWF_Stage_HITL_Request", "ok")
    m.hop("SEV_Stage_Is_HITL", "WR_Stage_Complete", "fail")
    m.hop("EWF_Stage_HITL_Request", "WR_Stage_Complete", "ok")
    m.hop("EWF_Stage_HITL_Request", "WR_Failure", "fail")
    prev, prev_kind = "EWF_Begin_Stage", "ok"
    for i, st in enumerate(STAGES):
        s = short(st)
        sev = f"SEV_Is_{s}"
        m.add(sev, "SIMPLE_EVAL", e_simple_eval("${SF_Current_Stage}", "equal", st), X(7 + i * 0.5), y - 40 + (0 if i % 2 == 0 else 40))
        m.hop(prev, sev, prev_kind)
        ewf = f"EWF_Stage_{s}"
        m.add(ewf, "WORKFLOW", e_workflow(f"WF_{st}.psw"), X(7 + i * 0.5), y - 110 + (0 if i % 2 == 0 else 40))
        m.hop(sev, ewf, "ok")
        m.hop(ewf, "SEV_Stage_Failed", "always")
        prev, prev_kind = sev, "fail"
    m.hop(prev, "EWF_Report_Failure", "fail")  # unknown stage name

    # ---------------------------------------------------------------- E2E mode (rows 4+)
    entries = {st: f"SVAR_E2E_{short(st)}" for st, _ in E2E}
    nxt = {E2E[i][0]: (E2E[i + 1][0] if i + 1 < len(E2E) else None) for i in range(len(E2E))}
    m.hop("SEV_Is_Stage_Mode", entries[E2E[0][0]], "fail")
    m.add("WR_E2E_Complete", "WORKFLOW_RESULT", e_result("true", "Complete", "Offboarding completed (case ${Global.SF_Case_ID})"),
          X(16), Y(4 + len(E2E) - 1))

    def target(st: str | None) -> str:
        return entries[st] if st else "WR_E2E_Complete"

    for r, (st, expect) in enumerate(E2E):
        s = short(st)
        y = Y(4 + r)
        svar = m.add(entries[st], "SET_VARIABLES", e_set_vars([("SF_Current_Stage", st)]), X(1), y)
        begin = m.add(f"EWF_E2E_Begin_{s}", "WORKFLOW", e_workflow("WF_Begin_Stage.psw"), X(2), y)
        run = m.add(f"EWF_E2E_Run_{s}", "WORKFLOW", e_workflow(f"WF_{st}.psw"), X(3), y)
        failed = m.add(f"SEV_E2E_{s}_Failed", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Outcome}", "equal", "FAILED"), X(4), y)
        retry = m.add(f"EWF_E2E_Retry_{s}", "WORKFLOW", e_workflow("WF_Stage_Retry.psw"), X(4), y + 55)
        left = m.add(f"SEV_E2E_{s}_Retries_Left", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Retry_Exhausted}", "equal", "N"), X(5), y + 55)
        rep = m.add(f"EWF_E2E_Report_{s}", "WORKFLOW", e_workflow("WF_Report_Stage_Result.psw"), X(6), y)
        exp = m.add(f"SEV_E2E_{s}_Is_{expect}", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Outcome}", "equal", expect), X(7), y)
        wait = m.add(f"SEV_E2E_{s}_Is_Waiting", "SIMPLE_EVAL",
                     e_simple_eval("${Global.SF_Outcome}", "regexp", "HALTED_.*|WAITING_NOTICE_PERIOD"), X(8), y + 55)
        rc = m.add(f"EWF_E2E_Recheck_{s}", "WORKFLOW", e_workflow("WF_Recheck_Wait.psw"), X(9), y + 55)
        ex = m.add(f"SEV_E2E_{s}_Exhausted", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Recheck_Exhausted}", "equal", "Y"), X(10), y + 55)
        m.hop(svar, begin, "ok")
        m.hop(begin, run, "ok")
        m.hop(begin, "EWF_Report_Failure", "fail")
        m.hop(run, failed, "always")
        m.hop(failed, retry, "ok")
        m.hop(failed, rep, "fail")
        m.hop(retry, left, "ok")
        m.hop(retry, "EWF_Report_Failure", "fail")
        m.hop(left, svar, "ok")  # retry the stage (idempotent)
        m.hop(left, rep, "fail")
        m.hop(rep, exp, "ok")
        m.hop(rep, "WR_Failure", "fail")
        m.hop(wait, rc, "ok")
        m.hop(wait, "WR_Failed_Stage", "fail")
        m.hop(rc, ex, "ok")
        m.hop(rc, "EWF_Report_Failure", "fail")
        m.hop(ex, "WR_Diverted_Timeout", "ok")
        m.hop(ex, svar, "fail")  # re-run the stage after the wait
        if st == "W2_S1b_PAM_Credentials":
            # HITL_5 -> approval; NEXT (nothing to rotate) -> straight to Step 10; else wait / fail
            nn = m.add(f"SEV_E2E_{s}_Is_NEXT", "SIMPLE_EVAL", e_simple_eval("${Global.SF_Outcome}", "equal", "NEXT"), X(8), y)
            m.hop(exp, nn, "fail")
            m.hop(nn, target("W2_S4_Identity_Final"), "ok")
            m.hop(nn, wait, "fail")
        else:
            m.hop(exp, wait, "fail")
        if expect.startswith("HITL_"):
            n = expect[-1]
            hw = m.add(f"EWF_E2E_HITL_{n}", "WORKFLOW", e_workflow("WF_HITL_Request.psw", [("P_Checkpoint", n)]), X(11), y)
            ap = m.add(f"SEV_E2E_HITL_{n}_Approved", "SIMPLE_EVAL",
                       e_simple_eval("${Global.SF_HITL_Decision}", "equal", "APPROVED"), X(12), y)
            m.hop(exp, hw, "ok")
            m.hop(hw, ap, "ok")
            m.hop(hw, "EWF_Report_Failure", "fail")
            m.hop(ap, target(nxt[st]), "ok")
            if n == "5":
                # rejected = recorded exception (the orchestrator sets PAM_Status DECLINED); timeout = Diverted
                to = m.add("SEV_E2E_HITL_5_Timeout", "SIMPLE_EVAL", e_simple_eval("${Global.SF_HITL_Decision}", "equal", "TIMEOUT"), X(13), y)
                m.hop(ap, to, "fail")
                m.hop(to, "WR_Diverted_Timeout", "ok")
                m.hop(to, target("W2_S4_Identity_Final"), "fail")
            else:
                m.hop(ap, "WR_Diverted_Rejected", "fail")
        else:
            m.hop(exp, target(nxt[st]), "ok")
    return m
