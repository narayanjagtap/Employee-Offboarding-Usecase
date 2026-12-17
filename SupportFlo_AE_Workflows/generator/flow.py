"""Higher-level helpers on top of lib.Psw: the SupportFlo conventions (event logging, Try/Catch, outcome variables)."""
from __future__ import annotations

from lib import (Psw, c_arc, c_catch, c_filter, c_mjsv, c_spsv, c_swr, c_try, c_wexec)

WF1 = "Workflow 1 - Intake, Ticket & KT"
WF2 = "Workflow 2 - Revocation, Assets & Settlement"

PRELUDE = r'''
function S(v){ return (v===null||v===undefined)?"":String(v); }
function esc(s){ s=S(s); return s.replace(/\\/g,"\\\\").replace(/"/g,"\\\"").replace(/\r/g,"\\r").replace(/\n/g,"\\n").replace(/\t/g," "); }
function js(v){
  if(v===null||v===undefined) return "null";
  if(typeof v==="boolean") return String(v);
  if(typeof v==="number") return isFinite(v) ? String(v) : "null";
  if(v instanceof Array){ var a=[]; for(var i=0;i<v.length;i++){ a.push(js(v[i])); } return "["+a.join(",")+"]"; }
  if(typeof v==="object" && !v.getClass){ var o=[]; for(var k in v){ o.push("\""+esc(k)+"\":"+js(v[k])); } return "{"+o.join(",")+"}"; }
  return "\""+esc(v)+"\"";
}
function pj(s){ s=S(s); if(s==="") return {}; var r; try { r = JSON.parse(s); } catch(e1) { try { r = eval("("+s+")"); } catch(e2) { r = {}; } }
  return (r===null||r===undefined||typeof r!=="object") ? {} : r; }
function code(st){ var m=S(st).match(/(\d{3})/); return m?parseInt(m[1],10):0; }
function ok(st){ var c=code(st); return c>=200&&c<300; }
function fail(what,st,body){ throw what+": HTTP "+code(st)+" "+S(body).substring(0,300); }
function g(k){ return S(getPSVariable("SF_"+k,"","G")); }
function CID(){ return g("Case_ID")||S(getVariable("P_Case_ID","")); }
function L(s){ s=S(s); if(s==="") return []; var a=s.split("|~|"),o=[]; for(var i=0;i<a.length;i++){ if(a[i]!=="") o.push(a[i]); } return o; }
function LJ(s){ var a=L(s),o=[]; for(var i=0;i<a.length;i++){ var x=pj(a[i]); if(x && (x instanceof Array)){ for(var j=0;j<x.length;j++) o.push(x[j]); } else o.push(x); } return o; }
function p(k){ return S(getVariable(k,"")); }
function base(k){ return p(k).replace(/\/+$/,""); }
function enc(s){ return encodeURIComponent(S(s)); }
function evt(step,system,status,detail,error,hitl){
  return js({case_id:CID(),run_id:g("Run_ID"),Workflow_Name:WFN,stage:STAGE,Step_Name:step,System:system,
    HITL_Stage:hitl?hitl:null,Status:status,detail:S(detail).substring(0,900),Error_Details:error?S(error).substring(0,900):null,
    Employee_ID:(g("Employee_ID")||p("P_Employee_ID")),Ticket_Number:(g("Ticket_Number")||p("P_Ticket_Number")||null),data:{executor:"ae"}});
}
function env(task){ var c=CID(); return {case_id:c,task_id:task,execution_id:g("Run_ID")+"-"+task,idempotency_key:(c+"-"+task).substring(0,160),plan_revision:1}; }
function mix(a,b){ var o={},k; for(k in a){o[k]=a[k];} for(k in b){o[k]=b[k];} return o; }
function ctxurl(){ return ORCH+"/v1/cases/"+CID()+"/context"; }
function split(s){ s=S(s); if(s==="") return []; var a=s.split(", "),o=[]; for(var i=0;i<a.length;i++){ if(a[i]!=="") o.push(a[i]); } return o; }
var EMP = g("Employee_ID")||p("P_Employee_ID");
var SN = base("P_SN_Instance_URL"), ORCH = base("P_Orchestrator_BaseURL");
'''


class Flow:
    """One .psw following the SupportFlo pattern: StartWorkflow -> Try -> ... -> Catch; Catch errors -> failure rail."""

    def __init__(self, name: str, description: str, note: str, wfn: str | None, stage: str | None, params=None,
                 region: bool = True):
        self.w = Psw(name, description, note, params or [])
        self.wfn = wfn
        self.stage = stage
        self.n = 0
        self.members: list[str] = []
        self.region = region
        self.pair = f"PS_Try{abs(hash(name)) % 10**12:012d}"
        self.closers: list[str] = []
        self.w.add("StartWorkflow", "StartWorkflow", "", 0)
        if region:
            self.w.add("Try_Main", "Try", c_try(self.pair), 0)
            self.w.hop("StartWorkflow", "Try_Main")
            self.last = "Try_Main"
        else:
            self.last = "StartWorkflow"
        self.lane = 0

    # ------------------------------------------------------------------ primitives
    def _js(self, body: str) -> str:
        wfn = f'"{self.wfn}"' if self.wfn else 'p("SF_Current_Stage").indexOf("W1")==0?"' + WF1 + '":"' + WF2 + '"'
        stage = f'"{self.stage}"' if self.stage else 'p("SF_Current_Stage")'
        return f"var WFN = {wfn};\nvar STAGE = {stage};" + PRELUDE + body.strip("\n")

    def _put(self, name: str, type_: str, config: str, link: bool = True) -> str:
        self.w.add(name, type_, config, self.lane)
        if self.region:
            self.members.append(name)
        if link and self.last:
            self.w.hop(self.last, name)
        self.last = name
        return name

    def mjsv(self, name: str, body: str, outs: list[str], link: bool = True) -> str:
        return self._put(name, "ScriptValueMod", c_mjsv(self._js(body), outs), link)

    def arc(self, name: str, method: str, url: str, kind: str, body_field: str | None = None, idem_field: str | None = None,
            auth_field: str | None = None, urlencode: list | None = None, headers_extra: list | None = None) -> str:
        self.n += 1
        prefix = f"r{self.n}"
        auth = {"sim": ("BEARER_TOKEN", "${P_Sim_Token}"), "orch": ("BEARER_TOKEN", "${P_Orchestrator_Token}"),
                "sn": ("BASIC", "${P_SN_Credential.Username}", "${P_SN_Credential.Password}"),
                "payroll_client": ("BASIC", "${P_Payroll_HR_Client.Username}", "${P_Payroll_HR_Client.Password}"),
                "none": ("NONE",)}[kind]
        headers = []
        if idem_field:
            headers.append(("Idempotency-Key", None, idem_field))
        if auth_field:
            headers.append(("Authorization", None, auth_field))
        for h_name, h_field in headers_extra or []:
            headers.append((h_name, None, h_field))
        body = ("FROM_FIELD", body_field) if body_field else ("URL_ENCODE", urlencode) if urlencode else ("NONE",)
        if body_field:
            headers.append(("Content-Type", "application/json", None))
        self._put(name, "AdvancedRestClient", c_arc(method, url, prefix, auth, body, headers))
        self.prefix = prefix
        return prefix

    def log(self, name: str, evt_field: str) -> str:
        """POST a prepared event JSON (built in the previous script step) to the orchestrator."""
        return self.arc(name, "POST", "${P_Orchestrator_BaseURL}/v1/events", "orch", body_field=evt_field) and name

    def patch_ctx(self, name: str, ctx_field: str, url_field: str) -> str:
        self.arc(name, "PATCH", url_field, "orch", body_field=ctx_field)
        return name

    def put(self, name: str, type_: str, config: str) -> str:
        return self._put(name, type_, config)

    def spsv(self, name: str, pairs: list[tuple[str, str]]) -> str:
        return self._put(name, "SetPSVariables", c_spsv(pairs))

    def outcome(self, label: str, outcome_js: str, result_js: str = "{}") -> None:
        self.mjsv(f"MJSV_Outcome_{label}", f"var f_outcome = {outcome_js};\nvar f_result = js({result_js});\nvar f_err = \"\";",
                  ["f_outcome", "f_result", "f_err"])
        self.spsv(f"SPSV_Outcome_{label}", [("f_outcome", "SF_Outcome"), ("f_result", "SF_Result_JSON"), ("f_err", "SF_Error")])
        self.end_branch()

    def email(self, name: str, template: str, once_key: str | None = None, once_value: str | None = None,
              once_value_field: str | None = None) -> str:
        maps = [("P_Template_ID", None, template), ("P_Once_Key", None, once_key or ""),
                ("P_Once_Value", once_value_field, None if once_value_field else (once_value or ""))]
        return self._put(name, "WorkflowExecutor", c_wexec("WF_Send_Template_Email.psw", maps, "__NEXT__"))

    def wexec(self, name: str, file: str) -> str:
        return self._put(name, "WorkflowExecutor", c_wexec(file, [], "__NEXT__"))

    # ------------------------------------------------------------------ branching
    def filter(self, name: str, field: str, value: str, true_lane: int, false_lane: int) -> tuple[str, str]:
        """Returns the FilterRows name; caller then calls branch(lane, first_step...) for each side."""
        self._put(name, "FilterRows", c_filter(field, value, "__T__", "__F__"))
        self.split_from = name
        self.split_col = self.w.col(self.lane)
        return name, name

    def branch(self, lane: int, label: str = "") -> None:
        """Start a new branch from the last split step; the next added step is linked from the split."""
        self.lane = lane
        self.w.at(lane, self.split_col)
        self.last = self.split_from
        self._branch_label = label

    def end_branch(self) -> None:
        self.closers.append(self.last)
        self.last = None

    # ------------------------------------------------------------------ finish
    def finish(self) -> Psw:
        w = self.w
        if self.last is not None:
            self.closers.append(self.last)
        err_lane = max(s.y for s in w.steps) // 130 + 1
        if self.region:
            catch_col = max(s.x for s in w.steps) // 150 + 1
            w.add("Catch_Main", "Catch", c_catch(self.pair, "SWR_Complete", "MJSV_Failure_Event"), 0, col=catch_col)
            for c in self.closers:
                w.hop(c, "Catch_Main")
            w.add("SWR_Complete", "SetWorkflowResult", c_swr("true", "Complete", "Stage step completed"), 0, col=catch_col + 1)
            w.hop("Catch_Main", "SWR_Complete")
            self.lane = err_lane
            w.at(err_lane, catch_col)
            fail_js = self._js('''
var f_err = S(f_error);
var f_outcome = "FAILED";
var f_failed = "Y";
var f_evt_fail = evt(S(f_error_step)||"Workflow step", "AutomationEdge", "FAILED", "", f_err);''')
            w.add("MJSV_Failure_Event", "ScriptValueMod", c_mjsv(fail_js, ["f_err", "f_outcome", "f_failed", "f_evt_fail"]), err_lane)
            w.hop("Catch_Main", "MJSV_Failure_Event")
            self.region = False
            self.last = "MJSV_Failure_Event"
            self.lane = err_lane
            self.log("ARC_Log_Failure", "f_evt_fail")
            self.spsv("SPSV_Outcome_Failed", [("f_outcome", "SF_Outcome"), ("f_err", "SF_Error"), ("f_failed", "SF_Stage_Failed")])
            w.add("SWR_Failure", "SetWorkflowResult", c_swr("false", "Failure", "f_err"), err_lane)
            w.hop("SPSV_Outcome_Failed", "SWR_Failure")
            members = [m for m in self.members]
            w.protect(self.pair, "Catch_Main", members)
        else:
            w.add("SWR_Complete", "SetWorkflowResult", c_swr("true", "Complete", "Completed"), self.lane)
            for c in self.closers:
                w.hop(c, "SWR_Complete")
        # resolve placeholders: FilterRows targets and Workflow Executor pass-through step
        outgoing: dict[str, list[str]] = {}
        for a, b, v in w.hops:
            if v:
                outgoing.setdefault(a, []).append(b)
        for s in w.steps:
            if "__T__" in s.config:
                t, f = outgoing[s.name][0], outgoing[s.name][1]
                s.config = s.config.replace("__T__", t).replace("__F__", f)
            if "__NEXT__" in s.config:
                nxt = outgoing.get(s.name, [""])[0]
                s.config = s.config.replace("<executors_output_step>__NEXT__</executors_output_step>",
                                            f"<executors_output_step>{nxt}</executors_output_step>")
        return w
