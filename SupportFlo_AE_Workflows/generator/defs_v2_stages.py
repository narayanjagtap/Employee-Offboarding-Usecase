"""v2 stage and containment workflows (AE-only execution, 16 Dec 2026). Logic mirrors SupportFlo_Orchestrator/app/stages.py
and app/pam.py; the API contracts come from the simulator source (AD, Entra, M365/Purview, Intune, CyberArk, Payroll).

Kettle rule kept throughout: branches whose rows carry different fields never merge into one step. A per-item section
that WRITES is guarded at list level (FR_*_Any) and each branch ends on its own; GET-only per-item sections run unguarded
(an empty list yields at most one null row, which the scripts treat as 'nothing')."""
from __future__ import annotations

from defs_stages import _account_lookup, _list_section, note, sn_note_steps
from defs_v2_shared import T, poll_exec
from flow import WF2, Flow
from lib import c_filter, c_json_input, c_mgb, c_sn_update, c_switch

ST1 = "W2_S1_Security_Containment"
SEP = "|~|"
CAA = 'base("P_CyberArk_URL")+"/PasswordVault/API'
CA_CASE = [("X-SupportFlo-Case-Id", "f_caseh")]
PAM_FINAL_JS = '["ROTATED_VERIFIED","DECLINED","NONE","NO_SHARED_SECRET","NOT_CONFIGURED"]'


class Guard:
    """FilterRows on field == 'Y'. Call yes() first, then no(); each branch ends on its own (never merges)."""

    def __init__(self, f: Flow, name: str, field: str, yes_lane: int, no_lane: int):
        f.filter(name, field, "Y", yes_lane, no_lane)
        self.f, self.name, self.col, self.yl, self.nl = f, name, f.split_col, yes_lane, no_lane

    def yes(self) -> None:
        self.f.split_from, self.f.split_col = self.name, self.col
        self.f.branch(self.yl)

    def no(self) -> None:
        if self.f.last is not None:
            self.f.end_branch()
        self.f.split_from, self.f.split_col = self.name, self.col
        self.f.branch(self.nl)
        self._no = True

    def done(self) -> None:
        if not getattr(self, "_no", False):  # FilterRows needs both targets: an empty false lane ends on a no-op
            self.no()
            self.f.mjsv(f"MJSV_{self.name[3:]}_None", f'var f_{self.name[3:].lower()}_none = "Y";', [f"f_{self.name[3:].lower()}_none"])
        if self.f.last is not None:
            self.f.end_branch()


def items(f: Flow, name: str, json_field: str, idx_field: str) -> None:
    """One row per element of a JSON array (built by a script with an 'i' index on every element)."""
    f.put(name, "JsonInput", c_json_input(json_field, [(idx_field, "$[*].i")]))


def mgb(f: Flow, name: str, aggs: list[tuple[str, str]]) -> None:
    """Collapse the per-item rows back to one row: (aggregate, subject) joined with |~| (read with L() / LJ())."""
    f.put(name, "MemoryGroupBy", c_mgb("f_k", [(a, s, "CONCAT_STRING", SEP) for a, s in aggs]))


def outcome_t(f: Flow, label: str, outcome_js: str, result_js: str = "{}", tracks_js: str = "{}") -> None:
    f.mjsv(f"MJSV_Outcome_{label}", f"var f_outcome = {outcome_js};\nvar f_result = js({result_js});\nvar f_err = \"\";\n"
                                    f"var f_tracks = js({tracks_js});", ["f_outcome", "f_result", "f_err", "f_tracks"])
    f.spsv(f"SPSV_Outcome_{label}", [("f_outcome", "SF_Outcome"), ("f_result", "SF_Result_JSON"), ("f_err", "SF_Error"),
                                     ("f_tracks", "SF_Tracks_JSON")])
    f.end_branch()


def check_account(f: Flow, r: str) -> None:
    f.mjsv("MJSV_Check_Account", T('''
if(!ok(<<r>>_status)) fail("Entra - Resolve account", <<r>>_status, <<r>>_body);
var it = (pj(<<r>>_body).items||[])[0];
if(!it) throw "Entra - Resolve account: no Entra account for "+EMP;
var f_aid = S(it.account_id), f_upn = S(it.user_principal_name);''', r=r), ["f_aid", "f_upn"])


def readback_list(f: Flow, label: str, title: str, url_js: str, key: str, still_js: str, name_js: str, kept_field: str,
                  system: str = "Entra ID") -> None:
    """Independent re-list after the removals: anything left must be one of the items recorded as not removable."""
    f.mjsv(f"MJSV_Prep_Readback_{label}", f"var f_url_rb_{label} = {url_js};", [f"f_url_rb_{label}"])
    r = f.arc(f"ARC_Readback_{label}", "GET", f"f_url_rb_{label}", "sim")
    f.mjsv(f"MJSV_Check_Readback_{label}", T('''
if(!ok(<<r>>_status)) fail("<<title>> (read-back)", <<r>>_status, <<r>>_body);
var list = pj(<<r>>_body).<<key>>||[], left = [];
for(var i=0;i<list.length;i++){ var it = list[i]; if(<<still>>) left.push(<<name>>); }
var kept = split(<<kept>>);
var f_evt_rb_<<l>> = evt("<<title>> (read-back)", "<<sys>>", left.length<=kept.length ? "SUCCESS" : "PARTIAL",
  left.length ? left.length+" remaining: "+left.join(", ")+" ("+kept.length+" recorded as not removable)" : "None remaining");''',
                                                    r=r, title=title, key=key, still=still_js, name=name_js, kept=kept_field, l=label,
                                                    sys=system), [f"f_evt_rb_{label}"])
    f.log(f"ARC_Log_Readback_{label}", f"f_evt_rb_{label}")


# ====================================================================== C01 additions (globals for later children)
def c01_globals(f: Flow) -> None:
    f.spsv("SPSV_Entra_Account", [("f_aid", "SF_Entra_Account_ID"), ("f_upn", "SF_Entra_UPN")])


# ====================================================================== C04 / C05 Entra groups and SSO apps
def _entra_remove(name: str, title: str, does: str, list_path: str, id_key: str, name_key: str, kind: str,
                  event_title: str, ctx_prefix: str, extra_detail: str = ""):
    f = Flow(name, title, note(f"Workflow 2, Step 8 - {title.split(': ', 1)[-1]}", does, f"{ctx_prefix} removed / not removed saved to the case."),
             WF2, ST1)
    check_account(f, _account_lookup(f))
    sel = "$.items[*]"
    lid = f"f_{kind}_id"
    _list_section(
        f, list_name=f"List_{kind.title()}", list_url_js=f'base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/{list_path}"',
        check_label=f"Entra - List {list_path}", ji=f"JI_{kind.title()}", ji_fields=[(lid, f"{sel}.{id_key}"), (f"f_{kind}_name", f"{sel}.{name_key}")],
        prep=f"MJSV_Prep_Remove_{kind.title()}", prep_js=T('''
var id = S(<<lid>>);
var f_url_<<k>>rm = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/<<path>>/"+enc(id||"none")+"/remove";
var f_body_<<k>>rm = js(mix(env(("<<k>>-"+id).substring(0,60)), {expected_owner:f_upn, expected_worker_id:EMP, justification:EMP+" offboarding"}));''',
                                                           lid=lid, k=kind, path=list_path),
        prep_outs=[f"f_url_{kind}rm", f"f_body_{kind}rm"], call=f"ARC_Entra_Remove_{kind.title()}", method="POST",
        url_field=f"f_url_{kind}rm", body_field=f"f_body_{kind}rm", idem=None, result=f"MJSV_{kind.title()}_Result",
        result_js_fn=lambda rc: T('''
var nm = S(f_<<k>>_name)||S(<<lid>>), b = pj(<<rc>>_body), f_<<k>>_done = null, f_<<k>>_kept = null;
if(S(<<lid>>)!==""){ if(ok(<<rc>>_status)) f_<<k>>_done = nm; else f_<<k>>_kept = nm+" ("+S(b.message_code||b.status||code(<<rc>>_status))+")"; }''',
                                  k=kind, lid=lid, rc=rc),
        result_outs=[f"f_{kind}_done", f"f_{kind}_kept"], mgb=f"MGB_{kind.title()}_Summary",
        aggs=[(f"f_{kind}d_all", f"f_{kind}_done", "CONCAT_COMMA"), (f"f_{kind}k_all", f"f_{kind}_kept", "CONCAT_COMMA")],
        final=f"MJSV_{kind.title()}_Event", final_js=T('''
var rm = split(f_<<k>>d_all), bl = split(f_<<k>>k_all);
var f_evt_<<k>> = evt("<<title>>", "Entra ID", bl.length ? "PARTIAL" : "SUCCESS",
  "Removed "+rm.length+": "+rm.join(", ")+"<<extra>>"+(bl.length ? " | Not removed: "+bl.join(", ") : ""));
var f_ctx_<<k>> = js({<<cp>>_Removed:rm.join(", "), <<cp>>_Blocked:bl.join(", ")});
var f_ctxu_<<k>> = ctxurl();''', k=kind, title=event_title, extra=extra_detail, cp=ctx_prefix),
        final_outs=[f"f_evt_{kind}", f"f_ctx_{kind}", f"f_ctxu_{kind}"], final_evt=f"f_evt_{kind}",
        final_ctx=(f"f_ctx_{kind}", f"f_ctxu_{kind}"))
    readback_list(f, kind.title(), event_title,
                  f'base("P_Entra_URL")+"/v1/apps/entra/accounts/"+g("Entra_Account_ID")+"/{list_path}"', "items",
                  'S(it.status)!=="Removed" && S(it.status)!=="REMOVED"', f"S(it.{name_key})||S(it.{id_key})", f"f_{kind}k_all")
    return f.finish()


def c04():
    return _entra_remove("WF_W2_C04_Entra_Groups", "Step 8 (Entra): remove group memberships (dynamic groups are recorded)",
                         "Lists the account's group memberships and removes each one. A dynamic group cannot be edited by\n"
                         "hand (the directory returns POLICY_BLOCKED): it is recorded and ends when the attribute rule\n"
                         "stops matching. Re-lists the groups afterwards (read-back).",
                         "groups", "group_id", "display_name", "grp", "Entra - Remove group memberships", "Entra_Groups")


def c05():
    return _entra_remove("WF_W2_C05_Entra_App_Assignments", "Step 8 (Entra): remove enterprise application (SSO) assignments",
                         "Lists the account's enterprise application assignments and removes each one. Local accounts\n"
                         "inside those applications are out of the Demo V1 scope (coverage gap). Re-lists afterwards.",
                         "app-assignments", "assignment_id", "resource_display_name", "app",
                         "Entra - Remove enterprise app (SSO) assignments", "Entra_Apps",
                         ". Removes the SSO assignment in Entra only; local accounts inside those applications are out of Demo V1 scope")


# ====================================================================== C06 guest sponsors
def c06():
    f = Flow("WF_W2_C06_Entra_Guest_Sponsors", "Step 8 (Entra): move the sponsorship of guests the leaver sponsors to the successor",
             note("Workflow 2, Step 8 - Entra ID guest sponsors",
                  "Lists the guest accounts the leaver sponsors and makes the successor (else the manager) their\n"
                  "sponsor in place of the leaver, then reads each guest's sponsors back. The guests' own access is\n"
                  "not the leaver's and is not changed here.",
                  "moved guests saved to the case."), WF2, ST1)
    check_account(f, _account_lookup(f))
    f.mjsv("MJSV_Prep_Guests", '''
var f_k = "1";
var f_url_sg = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+f_aid+"/sponsored-guests";
var f_succ = g("New_Employee_ID")||g("Manager_ID");''', ["f_k", "f_url_sg", "f_succ"])
    r = f.arc("ARC_Entra_Sponsored_Guests", "GET", "f_url_sg", "sim")
    f.mjsv("MJSV_Check_Guests", T('''
if(!ok(<<r>>_status)) fail("Entra - List sponsored guests", <<r>>_status, <<r>>_body);
var it = pj(<<r>>_body).items||[], gl = [];
for(var i=0;i<it.length;i++){ gl.push({i:i, id:S(it[i].account_id), upn:S(it[i].user_principal_name||it[i].account_id)}); }
var f_guests_json = js(gl), f_has_g = gl.length ? "Y" : "N";
var f_evt_sg = evt("Entra - Guests sponsored by the leaver", "Entra ID", "SUCCESS", gl.length ? gl.length+" guest(s), new sponsor "+(f_succ||"(none)") : "No guest sponsored by the leaver");''', r=r),
           ["f_guests_json", "f_has_g", "f_evt_sg"])
    f.log("ARC_Log_Guests", "f_evt_sg")
    gd = Guard(f, "FR_Guests_Any", "f_has_g", 0, 4)
    gd.yes()
    items(f, "JI_Guests", "f_guests_json", "f_gi")
    f.mjsv("MJSV_Prep_Sponsor", '''
var gst = pj(f_guests_json)[parseInt(S(f_gi),10)]||{};
var f_g_upn = S(gst.upn);
var f_url_sp = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+enc(S(gst.id)||"none")+"/sponsors";
var f_body_sp = js(mix(env(("sponsor-"+S(gst.id)).substring(0,60)), {successor_worker_id:f_succ, replace_sponsor_worker_id:EMP}));''',
           ["f_g_upn", "f_url_sp", "f_body_sp"])
    r1 = f.arc("ARC_Entra_Move_Sponsor", "POST", "f_url_sp", "sim", body_field="f_body_sp")
    r2 = f.arc("ARC_Entra_Read_Sponsors", "GET", "f_url_sp", "sim")
    f.mjsv("MJSV_Sponsor_Result", T('''
var b = pj(<<r1>>_body), sp = ok(<<r2>>_status) ? (pj(<<r2>>_body).items||[]) : [], has = false, still = false;
for(var i=0;i<sp.length;i++){ if(S(sp[i].worker_id)==f_succ) has = true; if(S(sp[i].worker_id)==EMP) still = true; }
var moved = ok(<<r1>>_status) && has && !still;
var f_g_moved = moved ? f_g_upn : null;
var f_evt_spm = evt("Entra - Move sponsor of guest "+f_g_upn, "Entra ID", moved ? "SUCCESS" : "FAILED",
  moved ? S(b.status)+" -> "+f_succ+" (read-back: sponsor set, leaver removed)" : "",
  moved ? null : "HTTP "+code(<<r1>>_status)+" "+S(b.message_code||"")+"; read-back successor="+has+" leaver_still="+still);''', r1=r1, r2=r2),
           ["f_g_moved", "f_evt_spm"])
    f.log("ARC_Log_Sponsor", "f_evt_spm")
    mgb(f, "MGB_Sponsor_Summary", [("f_moved_all", "f_g_moved")])
    f.mjsv("MJSV_Sponsor_Context", 'var f_ctx_spm = js({Entra_Guests_Moved:L(f_moved_all).join(", ")});\nvar f_ctxu_spm = ctxurl();',
           ["f_ctx_spm", "f_ctxu_spm"])
    f.patch_ctx("ARC_Patch_Sponsors", "f_ctx_spm", "f_ctxu_spm")
    gd.no()
    f.mjsv("MJSV_No_Guests", 'var f_ctx_ng = js({Entra_Guests_Moved:""});\nvar f_ctxu_ng = ctxurl();', ["f_ctx_ng", "f_ctxu_ng"])
    f.patch_ctx("ARC_Patch_No_Guests", "f_ctx_ng", "f_ctxu_ng")
    gd.done()
    return f.finish()


# ====================================================================== C07 Purview preservation with operation wait
def c07():
    f = Flow("WF_W2_C07_Purview_Preservation", "Step 8 (Purview): legal holds and preservation of mailbox and OneDrive (async)",
             note("Workflow 2, Step 8 - Purview legal holds and preservation",
                  "Checks the employee's legal holds, then applies the retention / preservation policy to the\n"
                  "mailbox and OneDrive before anything is removed. Preservation is asynchronous: each operation\n"
                  "is polled until COMPLETED (WF_Wait_Async_Operation).",
                  "legal holds saved to the case; one event per preserved resource and operation."), WF2, ST1)
    f.mjsv("MJSV_Prep_Holds", 'var f_k = "1";\nvar f_url_holds = base("P_M365_URL")+"/v1/purview/workers/"+enc(EMP)+"/holds";',
           ["f_k", "f_url_holds"])
    r = f.arc("ARC_Purview_Holds", "GET", "f_url_holds", "sim")
    f.mjsv("MJSV_Check_Holds", T('''
if(!ok(<<r>>_status)) fail("Purview - Check legal holds", <<r>>_status, <<r>>_body);
var h = pj(<<r>>_body), ids = [];
for(var i=0;i<(h.holds||[]).length;i++){ ids.push(S(h.holds[i].hold_id)); }
var f_evt_holds = evt("Purview - Check legal holds", "Purview", "SUCCESS", (h.has_active_hold===true) ? "Active hold: "+ids.join(", ") : "No active hold");
var f_ctx_holds = js({Purview_Holds:ids.join(", ")});
var f_ctxu_holds = ctxurl();''', r=r), ["f_evt_holds", "f_ctx_holds", "f_ctxu_holds"])
    f.log("ARC_Log_Holds", "f_evt_holds")
    f.patch_ctx("ARC_Patch_Holds", "f_ctx_holds", "f_ctxu_holds")
    f.mjsv("MJSV_Prep_Footprint", 'var f_url_fp = base("P_M365_URL")+"/v1/m365/workers/"+enc(EMP)+"/footprint";', ["f_url_fp"])
    r = f.arc("ARC_M365_Footprint", "GET", "f_url_fp", "sim")
    f.mjsv("MJSV_Select_Preserve", T('''
if(!ok(<<r>>_status)) fail("M365 - Read footprint", <<r>>_status, <<r>>_body);
var res = pj(<<r>>_body).resources||[], sel = [], other = [];
for(var i=0;i<res.length;i++){ var x = res[i]; if(S(x.kind)!="MAILBOX" && S(x.kind)!="ONEDRIVE") continue;
  if(S(x.worker_id)==EMP) sel.push({i:sel.length, id:S(x.resource_id), kind:S(x.kind)}); else other.push(S(x.resource_id)); }
var f_pres_json = js(sel), f_has_pres = sel.length ? "Y" : "N";
var f_evt_sel = evt("Purview - Resources to preserve", "Purview", sel.length ? "SUCCESS" : "SKIPPED",
  sel.length ? sel.length+" (mailbox / OneDrive owned by "+EMP+")"+(other.length ? "; co-owned, not the leaver's: "+other.join(", ") : "") : "No mailbox or OneDrive in the footprint");''', r=r),
           ["f_pres_json", "f_has_pres", "f_evt_sel"])
    f.log("ARC_Log_Preserve_Selection", "f_evt_sel")
    gd = Guard(f, "FR_Preserve_Any", "f_has_pres", 0, 5)
    gd.yes()
    items(f, "JI_Preserve_Resources", "f_pres_json", "f_pi")
    f.mjsv("MJSV_Prep_Preserve", '''
var x = pj(f_pres_json)[parseInt(S(f_pi),10)]||{};
var f_res_id = S(x.id), f_res_kind = S(x.kind);
var f_url_pres = base("P_M365_URL")+"/v1/m365/resources/"+enc(f_res_id)+"/preserve";
var f_body_pres = js({expected_worker_id:EMP, policy_ref:"RET-OFFBOARDING-7Y", execution_id:g("Run_ID")});
var f_idem_pres = CID()+"-pres-"+f_res_id;''', ["f_res_id", "f_res_kind", "f_url_pres", "f_body_pres", "f_idem_pres"])
    rp = f.arc("ARC_Purview_Preserve", "POST", "f_url_pres", "sim", body_field="f_body_pres", idem_field="f_idem_pres")
    f.mjsv("MJSV_Preserve_Result", T('''
if(!ok(<<r>>_status)) fail("Purview - Apply retention / preserve "+f_res_kind.toLowerCase(), <<r>>_status, <<r>>_body);
var b = pj(<<r>>_body);
var f_op = S(b.operation_id);
var f_url_op = (f_op!=="") ? base("P_M365_URL")+"/v1/operations/"+enc(f_op) : "";
var f_evt_pres = evt("Purview - Apply retention / preserve "+f_res_kind.toLowerCase(), "Purview", "SUCCESS",
  S(b.result_code||b.status)+(f_op!=="" ? " op "+f_op+" (asynchronous)" : " (already preserved)"));''', r=rp),
           ["f_op", "f_url_op", "f_evt_pres"])
    f.log("ARC_Log_Preserve", "f_evt_pres")
    poll_exec(f, "WE_Wait_Preservation_Op", "f_url_op", "state", "^(ACCEPTED|RUNNING|PENDING)$", "Purview preservation")
    f.mjsv("MJSV_Preservation_Op_Result", '''
var v = g("Poll_Value"), st = g("Poll_Status");
var f_evt_op = (f_op==="") ? evt("Purview - Preservation operation", "Purview", "SUCCESS", f_res_id+": already in the desired state")
  : evt("Purview - Preservation operation", "Purview", (st=="DONE" && v=="COMPLETED") ? "SUCCESS" : "PENDING", f_op+": "+(v||st));''',
           ["f_evt_op"])
    f.log("ARC_Log_Preservation_Op", "f_evt_op")
    gd.done()
    return f.finish()


# ====================================================================== C09 meetings
def c09():
    f = Flow("WF_W2_C09_M365_Meetings", "Step 8 (M365): cancel future meetings organised by the leaver, read back",
             note("Workflow 2, Step 8 - Microsoft 365 organised meetings",
                  "Exchange cannot reassign the organiser of a meeting, so the leaver's future meetings are cancelled\n"
                  "(attendees are notified) and the successor creates new series. Reads the organised meetings back.",
                  "cancelled count saved to the case."), WF2, ST1)
    f.mjsv("MJSV_Prep_Meetings", '''
var w = base("P_M365_URL")+"/v1/m365/workers/"+enc(EMP)+"/calendar/";
var f_url_cancel = w+"cancel-organized-meetings", f_url_mt = w+"organized-meetings";
var f_body_cancel = js({expected_worker_id:EMP});
var f_idem_cancel = CID()+"-cal-cancel";''', ["f_url_cancel", "f_url_mt", "f_body_cancel", "f_idem_cancel"])
    r = f.arc("ARC_M365_Cancel_Meetings", "POST", "f_url_cancel", "sim", body_field="f_body_cancel", idem_field="f_idem_cancel")
    f.mjsv("MJSV_Cancel_Result", T('''
var b = pj(<<r>>_body);
var f_evt_cancel = ok(<<r>>_status) ? evt("M365 - Cancel recurring meetings organised by the leaver", "M365", "SUCCESS",
    S(b.result_code)+": "+(b.cancelled||[]).length+" cancelled; organiser cannot be reassigned, successor creates new series")
  : evt("M365 - Cancel recurring meetings organised by the leaver", "M365", "FAILED", "", "HTTP "+code(<<r>>_status)+" "+S(b.result_code||""));''', r=r),
           ["f_evt_cancel"])
    f.log("ARC_Log_Cancel", "f_evt_cancel")
    r = f.arc("ARC_M365_Read_Meetings", "GET", "f_url_mt", "sim")
    f.mjsv("MJSV_Check_Meetings", T('''
if(!ok(<<r>>_status)) fail("M365 - Verify meetings cancelled (read-back)", <<r>>_status, <<r>>_body);
var m = pj(<<r>>_body), list = m.meetings||m.items||[], open = 0;
for(var i=0;i<list.length;i++){ if(S(list[i].state)!="CANCELLED") open++; }
var f_evt_mt = evt("M365 - Verify meetings cancelled (read-back)", "M365", open ? "PARTIAL" : "SUCCESS",
  list.length ? (list.length-open)+"/"+list.length+" cancelled" : "No meetings organised by the leaver");
var f_ctx_mt = js({Meetings_Cancelled:(list.length-open)+"/"+list.length});
var f_ctxu_mt = ctxurl();''', r=r), ["f_evt_mt", "f_ctx_mt", "f_ctxu_mt"])
    f.log("ARC_Log_Meetings", "f_evt_mt")
    f.patch_ctx("ARC_Patch_Meetings", "f_ctx_mt", "f_ctxu_mt")
    return f.finish()


# ====================================================================== C11 Intune (canonical contract)
def c11():
    f = Flow("WF_W2_C11_Intune_Devices", "Step 8 (Intune): lock corporate devices, retire BYOD (never wipe), record operations",
             note("Workflow 2, Step 8 - Intune device actions",
                  "Discovers the employee's managed devices by worker id. Corporate devices get a remote lock, personal\n"
                  "(BYOD) devices a selective retire - never a full wipe. Every command carries the identity check, the\n"
                  "case id and an idempotency key. A device that is offline stays PENDING (no false success); its\n"
                  "operation is re-read in Steps 9 and 12.",
                  "Intune_Ops (operation id -> device, action, status) saved to the case."), WF2, ST1)
    f.mjsv("MJSV_Prep_Devices", 'var f_k = "1";\nvar f_url_devs = base("P_Intune_URL")+"/v1/intune/devices?worker_id="+enc(EMP);',
           ["f_k", "f_url_devs"])
    r = f.arc("ARC_Intune_Discover_Devices", "GET", "f_url_devs", "sim")
    f.mjsv("MJSV_Check_Devices", T('''
if(!ok(<<r>>_status)) fail("Intune - Discover devices", <<r>>_status, <<r>>_body);
var it = pj(<<r>>_body).items||[], dl = [], d = [];
for(var i=0;i<it.length;i++){ dl.push({i:i, id:S(it[i].id), name:S(it[i].deviceName), owner:S(it[i].managedDeviceOwnerType)});
  d.push(S(it[i].deviceName)+" ("+S(it[i].managedDeviceOwnerType)+", "+S(it[i].onlineStatus)+")"); }
var f_devs_json = js(dl), f_has_dev = dl.length ? "Y" : "N";
var f_evt_disc = evt("Intune - Discover devices", "Intune", "SUCCESS", dl.length+" device(s) by worker id: "+(d.join(", ")||"none"));''', r=r),
           ["f_devs_json", "f_has_dev", "f_evt_disc"])
    f.log("ARC_Log_Discover", "f_evt_disc")
    gd = Guard(f, "FR_Devices_Any", "f_has_dev", 0, 5)
    gd.yes()
    items(f, "JI_Devices", "f_devs_json", "f_di")
    f.mjsv("MJSV_Prep_Command", '''
var dv = pj(f_devs_json)[parseInt(S(f_di),10)]||{};
var f_dev_id = S(dv.id), f_dev_name = S(dv.name);
var f_action = (S(dv.owner)=="company") ? "remoteLock" : "retire";
var f_url_cmd = base("P_Intune_URL")+"/v1/intune/devices/"+enc(f_dev_id)+"/commands";
var cmd = {command:f_action, expected_worker_id:EMP, case_id:CID(), execution_id:g("Run_ID")};
if(p("P_Intune_Callback_URL")!=="") cmd.callbackUrl = p("P_Intune_Callback_URL");
var f_body_cmd = js(cmd);
var f_idem_cmd = CID()+"-intune-"+f_dev_id+"-"+f_action;''', ["f_dev_id", "f_dev_name", "f_action", "f_url_cmd", "f_body_cmd", "f_idem_cmd"])
    rc = f.arc("ARC_Intune_Command", "POST", "f_url_cmd", "sim", body_field="f_body_cmd", idem_field="f_idem_cmd")
    f.mjsv("MJSV_Command_Result", T('''
var b = pj(<<rc>>_body), st = ok(<<rc>>_status) ? S(b.status) : "FAILED", op = S(b.operation_id);
var f_dev_state = f_dev_name+": "+st;
var rec = {}; if(op!==""){ rec[op] = {device:f_dev_name, device_id:f_dev_id, action:f_action, status:st}; }
var f_op_part = js(rec);
var f_evt_cmd = (st=="FAILED") ? evt("Intune - "+f_action+" "+f_dev_name, "Intune", "FAILED", "",
    "HTTP "+code(<<rc>>_status)+" "+S((b.error&&b.error.code)||b.reason||b.result_code||"")+" "+S((b.error&&b.error.message)||"").substring(0,160))
  : evt("Intune - "+f_action+" "+f_dev_name, "Intune", (st=="PENDING") ? "PENDING" : "SUCCESS",
    (st=="PENDING") ? st+" - device offline: queued until it checks in; AutomationEdge verifies by reading operation "+op
                    : st+" - "+S(b.message).substring(0,140));''', rc=rc), ["f_dev_state", "f_op_part", "f_evt_cmd"])
    f.log("ARC_Log_Command", "f_evt_cmd")
    mgb(f, "MGB_Device_Summary", [("f_ops_all", "f_op_part"), ("f_dev_all", "f_dev_state")])
    f.mjsv("MJSV_Device_Context", '''
var ops = pj(g("Intune_Ops")), parts = LJ(f_ops_all);
for(var i=0;i<parts.length;i++){ for(var k in parts[i]) ops[k] = parts[i][k]; }
var f_ops_json = js(ops);
var f_ctx_dev = js({Intune_Ops:ops, Intune_Summary:L(f_dev_all).join(", ")});
var f_ctxu_dev = ctxurl();
var f_evt_dev = evt("Intune - Device actions summary", "Intune", "INFO", L(f_dev_all).join(", "));''',
           ["f_ops_json", "f_ctx_dev", "f_ctxu_dev", "f_evt_dev"])
    f.log("ARC_Log_Device_Summary", "f_evt_dev")
    f.patch_ctx("ARC_Patch_Devices", "f_ctx_dev", "f_ctxu_dev")
    f.spsv("SPSV_Intune_Ops", [("f_ops_json", "SF_Intune_Ops")])
    gd.no()
    f.mjsv("MJSV_No_Devices", 'var f_ctx_nd = js({Intune_Summary:"No managed devices"});\nvar f_ctxu_nd = ctxurl();', ["f_ctx_nd", "f_ctxu_nd"])
    f.patch_ctx("ARC_Patch_No_Devices", "f_ctx_nd", "f_ctxu_nd")
    gd.done()
    return f.finish()


# ====================================================================== D01 Intune operations re-read (Steps 9, 12)
def d01():
    f = Flow("WF_W2_D01_Intune_Ops_Refresh", "Steps 9/12 (Intune): independent read of every device command this case issued",
             note("Workflow 2 - Intune operation re-read",
                  "Reads every Intune operation recorded for the case (Intune_Ops) and updates its status. A device\n"
                  "callback is never trusted on its own: this read is the verification.",
                  "Intune_Ops updated on the case and in SF_Intune_Ops; SF_Intune_Pending lists commands still pending."),
             None, None)
    f.mjsv("MJSV_Prep_Ops", '''
var f_k = "1";
var ops = pj(g("Intune_Ops")), ol = [];
for(var k in ops){ ol.push({i:ol.length, op:k}); }
var f_ops_list = js(ol);''', ["f_k", "f_ops_list"])
    items(f, "JI_Intune_Ops", "f_ops_list", "f_oi")
    f.mjsv("MJSV_Prep_Op_Read", '''
var o = pj(f_ops_list)[parseInt(S(f_oi),10)]||{};
var f_op_id = S(o.op);
var f_url_opr = base("P_Intune_URL")+"/v1/operations/"+enc(f_op_id||"none");''', ["f_op_id", "f_url_opr"])
    r = f.arc("ARC_Intune_Read_Operation", "GET", "f_url_opr", "sim")
    f.mjsv("MJSV_Op_Status", T('''
var b = pj(<<r>>_body), u = {};
if(f_op_id!=="" && ok(<<r>>_status)) u[f_op_id] = S(b.status);
var f_op_upd = js(u);''', r=r), ["f_op_upd"])
    mgb(f, "MGB_Op_Status", [("f_upd_all", "f_op_upd")])
    f.mjsv("MJSV_Merge_Ops", '''
var ops = pj(g("Intune_Ops")), up = LJ(f_upd_all), pend = [];
for(var i=0;i<up.length;i++){ for(var k in up[i]){ if(ops[k]) ops[k].status = up[i][k]; } }
for(var k2 in ops){ if(S(ops[k2].status)=="PENDING") pend.push(ops[k2].action+" "+ops[k2].device); }
var f_ops_new = js(ops), f_pending = pend.join(", ");
var f_ctx_ops = js({Intune_Ops:ops});
var f_ctxu_ops = ctxurl();''', ["f_ops_new", "f_pending", "f_ctx_ops", "f_ctxu_ops"])
    f.patch_ctx("ARC_Patch_Ops", "f_ctx_ops", "f_ctxu_ops")
    f.spsv("SPSV_Ops", [("f_ops_new", "SF_Intune_Ops"), ("f_pending", "SF_Intune_Pending")])
    return f.finish()


# ====================================================================== CyberArk (Step 8) C12-C15
def _ca_prep(f: Flow, extra: str, outs: list[str]) -> None:
    f.mjsv("MJSV_Prep_CyberArk", '''
var f_k = "1", f_caseh = CID();
var st = g("PAM_Status"), users = pj(g("PAM_Users"));
var f_go = (base("P_CyberArk_URL")!=="" && st!="NONE" && st!="NOT_CONFIGURED" && users.length) ? "Y" : "N";
''' + extra, ["f_k", "f_caseh", "f_go"] + outs)


def _problems_js(new_list_js: str) -> str:
    return f'var probs = pj(g("PAM_Problems")); if(!(probs instanceof Array)) probs = [];\nvar np = {new_list_js};\n' \
           'for(var pi=0;pi<np.length;pi++) probs.push(np[pi]);\nvar f_probs = js(probs);'


def c12():
    f = Flow("WF_W2_C12_CyberArk_Vault_Users", "Step 8 (CyberArk): resolve the leaver's vault users through AD ownership, disable them",
             note("Workflow 2, Step 8 - CyberArk vault users",
                  "Resolves the leaver's vault users through the AD accounts the worker owns (never by name: the\n"
                  "name search can return other people, who are listed and left untouched), disables each one and\n"
                  "reads it back. No CyberArk URL = NOT_CONFIGURED.",
                  "PAM_Users / PAM_Groups / PAM_Status / PAM_Problems on the case and in SF_PAM_*."), WF2, ST1)
    f.mjsv("MJSV_Prep_Vault", '''
var f_k = "1", f_caseh = CID();
var f_ca_on = base("P_CyberArk_URL")!=="" ? "Y" : "N", f_ad_on = base("P_AD_URL")!=="" ? "Y" : "N";
var last = (g("Employee_Name")||"").split(" ").pop()||EMP;
var f_url_users = base("P_CyberArk_URL")+"/PasswordVault/API/Users?search="+enc(last)+"&ExtendedDetails=true";
var f_url_adown = (f_ad_on=="Y") ? base("P_AD_URL")+"/v1/ad/accounts?worker_id="+enc(EMP) : f_url_users;''',
           ["f_k", "f_caseh", "f_ca_on", "f_ad_on", "f_url_users", "f_url_adown"])
    gd = Guard(f, "FR_CyberArk_Configured", "f_ca_on", 0, 6)
    gd.yes()
    ra = f.arc("ARC_AD_Owned_Accounts", "GET", "f_url_adown", "sim")
    ru = f.arc("ARC_CyberArk_Search_Users", "GET", "f_url_users", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Match_Vault_Users", T('''
if(f_ad_on=="Y" && !ok(<<ra>>_status)) fail("AD - Accounts owned by the worker (vault matching)", <<ra>>_status, <<ra>>_body);
if(!ok(<<ru>>_status)) fail("CyberArk - Search vault users", <<ru>>_status, <<ru>>_body);
var owned = {}, basis = "";
if(f_ad_on=="Y"){ var ad = pj(<<ra>>_body).items||[]; for(var i=0;i<ad.length;i++) owned[S(ad[i].sAMAccountName).toLowerCase()] = 1; basis = "AD accounts owned by "+EMP; }
else { var upn = (g("Entra_UPN")||g("Employee_Email")).toLowerCase(); if(upn!=="") owned[upn] = 1; basis = "business email "+upn; }
var found = pj(<<ru>>_body).Users||[], ul = [], names = [], desc = [], excluded = [], groups = {};
for(var j=0;j<found.length;j++){ var u = found[j]; if(u.componentUser===true) continue;
  var key = (f_ad_on=="Y") ? S(u.username).toLowerCase() : S((u.internet||{}).businessEmail).toLowerCase();
  if(owned[key]){ ul.push({i:ul.length, id:S(u.id), username:S(u.username)}); names.push(S(u.username)); desc.push(S(u.username)+" ("+S(u.source)+")");
    var gm = u.groupsMembership||[]; for(var q=0;q<gm.length;q++) groups[S(gm[q].groupName)] = 1; }
  else excluded.push(S(u.username)); }
var gl = []; for(var gk in groups) gl.push(gk);
var f_vu_json = js(ul), f_has_vu = ul.length ? "Y" : "N", f_pam_users = js(names), f_pam_groups = js(gl);
var f_evt_vu = evt("CyberArk - Resolve vault users", "CyberArk", "SUCCESS", ul.length+" vault user(s) by "+basis+": "+(desc.join(", ")||"none")
  +(excluded.length ? ". Same-name search results NOT touched: "+excluded.join(", ") : ""));
var f_ctx_vu = js({PAM_Users:names, PAM_Groups:gl, PAM_Problems:[]});
var f_ctxu_vu = ctxurl();
var f_probs0 = "[]";''', ra=ra, ru=ru), ["f_vu_json", "f_has_vu", "f_pam_users", "f_pam_groups", "f_evt_vu", "f_ctx_vu", "f_ctxu_vu", "f_probs0"])
    f.log("ARC_Log_Vault_Users", "f_evt_vu")
    f.patch_ctx("ARC_Patch_Vault_Users", "f_ctx_vu", "f_ctxu_vu")
    f.spsv("SPSV_Vault_Users", [("f_pam_users", "SF_PAM_Users"), ("f_pam_groups", "SF_PAM_Groups"), ("f_probs0", "SF_PAM_Problems")])
    gu = Guard(f, "FR_Vault_Users_Any", "f_has_vu", 0, 3)
    gu.yes()
    items(f, "JI_Vault_Users", "f_vu_json", "f_ui")
    f.mjsv("MJSV_Prep_Disable", '''
var u = pj(f_vu_json)[parseInt(S(f_ui),10)]||{};
var f_un = S(u.username), f_url_vuser = base("P_CyberArk_URL")+"/PasswordVault/API/Users/"+enc(S(u.id));
var f_url_vdis = f_url_vuser+"/disable";''', ["f_un", "f_url_vuser", "f_url_vdis"])
    rd = f.arc("ARC_CyberArk_Disable_User", "POST", "f_url_vdis", "sim", headers_extra=CA_CASE)
    rb = f.arc("ARC_CyberArk_Read_User", "GET", "f_url_vuser", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Disable_Result", T('''
var d = pj(<<rd>>_body), v = ok(<<rb>>_status) ? pj(<<rb>>_body) : null;
var disabled = (v!==null && v.enableUser===false);
var f_evt_vd = ok(<<rd>>_status) ? evt("CyberArk - Disable vault user "+f_un, "CyberArk", "SUCCESS", "enableUser="+S(d.enableUser))
  : evt("CyberArk - Disable vault user "+f_un, "CyberArk", "FAILED", "", "HTTP "+code(<<rd>>_status)+" "+S(d.ErrorCode||"")+" "+S(d.ErrorMessage||""));
var f_evt_vr = evt("CyberArk - Verify vault user "+f_un+" (read-back)", "CyberArk", disabled ? "SUCCESS" : "FAILED",
  v ? "enableUser="+S(v.enableUser)+" suspended="+S(v.suspended) : "", disabled ? null : "Vault user is still enabled after the disable call");
var f_vu_prob = disabled ? null : "vault user "+f_un+" still enabled";''', rd=rd, rb=rb), ["f_evt_vd", "f_evt_vr", "f_vu_prob"])
    f.log("ARC_Log_Disable", "f_evt_vd")
    f.log("ARC_Log_Disable_Readback", "f_evt_vr")
    mgb(f, "MGB_Vault_User_Problems", [("f_vup_all", "f_vu_prob")])
    f.mjsv("MJSV_Vault_Users_Done", _problems_js("L(f_vup_all)") + '''
var f_status_vu = probs.length ? "CONTAINMENT_NOT_VERIFIED" : "CONTAINING";
var f_ctx_vd = js({PAM_Status:f_status_vu, PAM_Problems:probs});
var f_ctxu_vd = ctxurl();''', ["f_probs", "f_status_vu", "f_ctx_vd", "f_ctxu_vd"])
    f.patch_ctx("ARC_Patch_Vault_Disabled", "f_ctx_vd", "f_ctxu_vd")
    f.spsv("SPSV_Vault_Disabled", [("f_status_vu", "SF_PAM_Status"), ("f_probs", "SF_PAM_Problems")])
    gu.no()
    f.mjsv("MJSV_No_Vault_User", 'var f_none = "NONE";\nvar f_ctx_nv = js({PAM_Status:"NONE", PAM_Users:[]});\nvar f_ctxu_nv = ctxurl();',
           ["f_none", "f_ctx_nv", "f_ctxu_nv"])
    f.patch_ctx("ARC_Patch_No_Vault_User", "f_ctx_nv", "f_ctxu_nv")
    f.spsv("SPSV_No_Vault_User", [("f_none", "SF_PAM_Status")])
    gu.done()
    gd.no()
    f.mjsv("MJSV_CyberArk_Not_Configured", '''
var f_nc = "NOT_CONFIGURED";
var f_evt_nc = evt("CyberArk - Vault containment", "CyberArk", "NOT_CONFIGURED", "No CyberArk system configured (P_CyberArk_URL empty)");
var f_ctx_nc = js({PAM_Status:"NOT_CONFIGURED"});
var f_ctxu_nc = ctxurl();''', ["f_nc", "f_evt_nc", "f_ctx_nc", "f_ctxu_nc"])
    f.log("ARC_Log_Not_Configured", "f_evt_nc")
    f.patch_ctx("ARC_Patch_Not_Configured", "f_ctx_nc", "f_ctxu_nc")
    f.spsv("SPSV_Not_Configured", [("f_nc", "SF_PAM_Status")])
    gd.done()
    return f.finish()


def c13():
    f = Flow("WF_W2_C13_CyberArk_Sessions", "Step 8 (CyberArk): terminate the leaver's live PSM sessions, read back",
             note("Workflow 2, Step 8 - CyberArk live PSM sessions",
                  "Lists live privileged sessions, terminates every one opened by the leaver's vault users and lists\n"
                  "the sessions again (read-back). Disabling a vault user does not end its open sessions.",
                  "terminated count; problems added to PAM_Problems."), WF2, ST1)
    _ca_prep(f, 'var f_url_live = base("P_CyberArk_URL")+"/PasswordVault/API/LiveSessions";', ["f_url_live"])
    gd = Guard(f, "FR_CyberArk_Go", "f_go", 0, 7)
    gd.yes()
    r = f.arc("ARC_CyberArk_Live_Sessions", "GET", "f_url_live", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Select_Sessions", T('''
if(!ok(<<r>>_status)) fail("CyberArk - Live PSM sessions", <<r>>_status, <<r>>_body);
var names = pj(g("PAM_Users")), nm = {}; for(var i=0;i<names.length;i++) nm[names[i]] = 1;
var ls = pj(<<r>>_body).LiveSessions||[], sl = [];
for(var j=0;j<ls.length;j++){ var s = ls[j]; if(nm[S(s.User)] && s.IsLive===true)
  sl.push({i:sl.length, id:S(s.SessionID), user:S(s.User), target:S(s.AccountUsername)+"@"+S(s.RemoteMachine)+" ("+S(s.Protocol)+")"}); }
var f_live_json = js(sl), f_has_live = sl.length ? "Y" : "N";
var f_evt_nolive = evt("CyberArk - Live PSM sessions", "CyberArk", "SUCCESS", "No live session for the leaver");''', r=r),
           ["f_live_json", "f_has_live", "f_evt_nolive"])
    gl = Guard(f, "FR_Live_Any", "f_has_live", 0, 4)
    gl.yes()
    items(f, "JI_Live_Sessions", "f_live_json", "f_si")
    f.mjsv("MJSV_Prep_Terminate", '''
var s = pj(f_live_json)[parseInt(S(f_si),10)]||{};
var f_sid = S(s.id), f_s_desc = S(s.user)+" -> "+S(s.target);
var f_url_term = base("P_CyberArk_URL")+"/PasswordVault/API/LiveSessions/"+enc(f_sid)+"/Terminate";''', ["f_sid", "f_s_desc", "f_url_term"])
    rt = f.arc("ARC_CyberArk_Terminate_Session", "POST", "f_url_term", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Terminate_Result", T('''
var b = pj(<<rt>>_body);
var f_evt_term = ok(<<rt>>_status) ? evt("CyberArk - Terminate PSM session "+f_sid, "CyberArk", "SUCCESS", f_s_desc)
  : evt("CyberArk - Terminate PSM session "+f_sid, "CyberArk", "FAILED", f_s_desc, "HTTP "+code(<<rt>>_status)+" "+S(b.ErrorCode||""));
var f_term_one = f_sid;''', rt=rt), ["f_evt_term", "f_term_one"])
    f.log("ARC_Log_Terminate", "f_evt_term")
    mgb(f, "MGB_Terminated", [("f_term_all", "f_term_one")])
    f.mjsv("MJSV_Prep_Session_Readback", 'var f_url_live2 = base("P_CyberArk_URL")+"/PasswordVault/API/LiveSessions";\nvar f_caseh = CID();',
           ["f_url_live2", "f_caseh"])
    r2 = f.arc("ARC_CyberArk_Live_Sessions_Readback", "GET", "f_url_live2", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Session_Readback", T('''
if(!ok(<<r>>_status)) fail("CyberArk - Verify PSM sessions ended (read-back)", <<r>>_status, <<r>>_body);
var names = pj(g("PAM_Users")), nm = {}; for(var i=0;i<names.length;i++) nm[names[i]] = 1;
var ls = pj(<<r>>_body).LiveSessions||[], still = [], ended = L(f_term_all);
for(var j=0;j<ls.length;j++){ if(nm[S(ls[j].User)] && ls[j].IsLive===true) still.push("session "+S(ls[j].SessionID)+" still live"); }
var f_evt_srb = evt("CyberArk - Verify PSM sessions ended (read-back)", "CyberArk", still.length ? "FAILED" : "SUCCESS",
  (ended.length-still.length)+"/"+ended.length+" live session(s) ended");
''' + _problems_js("still") + '''
var f_status_s = probs.length ? "CONTAINMENT_NOT_VERIFIED" : g("PAM_Status");
var f_ctx_srb = js({PAM_Problems:probs, PAM_Status:f_status_s, PAM_Sessions_Terminated:ended.length-still.length});
var f_ctxu_srb = ctxurl();''', r=r2), ["f_evt_srb", "f_probs", "f_status_s", "f_ctx_srb", "f_ctxu_srb"])
    f.log("ARC_Log_Session_Readback", "f_evt_srb")
    f.patch_ctx("ARC_Patch_Sessions", "f_ctx_srb", "f_ctxu_srb")
    f.spsv("SPSV_Sessions", [("f_probs", "SF_PAM_Problems"), ("f_status_s", "SF_PAM_Status")])
    gl.no()
    f.log("ARC_Log_No_Live_Session", "f_evt_nolive")
    gl.done()
    gd.no()
    f.mjsv("MJSV_Skip_Sessions", 'var f_skip = "Y";', ["f_skip"])
    gd.done()
    return f.finish()


def c14():
    f = Flow("WF_W2_C14_CyberArk_Safe_Access", "Step 8 (CyberArk): snapshot safe access, remove direct safe memberships, read back",
             note("Workflow 2, Step 8 - CyberArk safe access",
                  "Snapshots every safe the leaver could reach (direct member, or through a vault group) with the\n"
                  "Retrieve / Use permissions - this decides which credentials were exposed. Removes the direct\n"
                  "memberships and lists the members again (read-back). Group-inherited access cannot be removed by\n"
                  "deleting a safe member: it ends with the AD group membership (Step 10); the vault user is disabled.",
                  "PAM_Access (the snapshot) on the case and in SF_PAM_Access; problems added to PAM_Problems."), WF2, ST1)
    _ca_prep(f, 'var f_url_safes = base("P_CyberArk_URL")+"/PasswordVault/API/Safes";', ["f_url_safes"])
    gd = Guard(f, "FR_CyberArk_Go", "f_go", 0, 9)
    gd.yes()
    r = f.arc("ARC_CyberArk_Safes", "GET", "f_url_safes", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_List_Safes", T('''
if(!ok(<<r>>_status)) fail("CyberArk - List safes", <<r>>_status, <<r>>_body);
var sv = pj(<<r>>_body).value||[], sl = [];
for(var i=0;i<sv.length;i++) sl.push({i:i, url:S(sv[i].safeUrlId), name:S(sv[i].safeName)});
var f_safes_json = js(sl);''', r=r), ["f_safes_json"])
    items(f, "JI_Safes", "f_safes_json", "f_sfi")
    f.mjsv("MJSV_Prep_Members", '''
var sf = pj(f_safes_json)[parseInt(S(f_sfi),10)]||{};
var f_sf_url = S(sf.url), f_sf_name = S(sf.name);
var f_url_mem = base("P_CyberArk_URL")+"/PasswordVault/API/Safes/"+enc(f_sf_url||"none")+"/Members";''', ["f_sf_url", "f_sf_name", "f_url_mem"])
    rm = f.arc("ARC_CyberArk_Safe_Members", "GET", "f_url_mem", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Safe_Access", T('''
var names = pj(g("PAM_Users")), groups = pj(g("PAM_Groups")), nm = {}, gm = {}, acc = [];
for(var i=0;i<names.length;i++) nm[names[i]] = 1;
for(var j=0;j<groups.length;j++) gm[groups[j]] = 1;
if(f_sf_url!=="" && !ok(<<rm>>_status)) fail("CyberArk - Safe members of "+f_sf_name, <<rm>>_status, <<rm>>_body);
var ms = (f_sf_url!=="") ? (pj(<<rm>>_body).value||[]) : [];
for(var q=0;q<ms.length;q++){ var m = ms[q], mn = S(m.memberName);
  var via = nm[mn] ? "direct" : (S(m.memberType)=="Group" && gm[mn]) ? "group" : "";
  if(via!=="") acc.push({safe:f_sf_name, safe_url_id:f_sf_url, member:mn, via:via,
    retrieve:((m.permissions||{}).retrieveAccounts===true), use:((m.permissions||{}).useAccounts===true)}); }
var f_acc_part = js(acc);''', rm=rm), ["f_acc_part"])
    mgb(f, "MGB_Safe_Access", [("f_acc_all", "f_acc_part")])
    f.mjsv("MJSV_Access_Snapshot", '''
var acc = LJ(f_acc_all), direct = [], inh = [];
for(var i=0;i<acc.length;i++){ if(acc[i].via=="direct"){ var d = acc[i]; direct.push({i:direct.length, safe:d.safe, safe_url_id:d.safe_url_id, member:d.member}); }
  else inh.push(acc[i].safe+" via vault group "+acc[i].member); }
var f_access_json = js(acc), f_direct_json = js(direct), f_has_direct = direct.length ? "Y" : "N";
var f_evt_snap = evt("CyberArk - Safe access snapshot", "CyberArk", "SUCCESS", acc.length+" access path(s): "+direct.length+" direct, "+inh.length+" via vault group");
var f_evt_inh = evt("CyberArk - Group-inherited safe access", "CyberArk", "INFO", inh.length ? inh.join("; ")
  +". Not removable by deleting a safe member: it ends when the AD group membership is removed (Step 10). The vault user is disabled, so it cannot log on meanwhile."
  : "No group-inherited safe access");
var f_ctx_acc = js({PAM_Access:acc, PAM_Inherited:inh});
var f_ctxu_acc = ctxurl();''', ["f_access_json", "f_direct_json", "f_has_direct", "f_evt_snap", "f_evt_inh", "f_ctx_acc", "f_ctxu_acc"])
    f.log("ARC_Log_Snapshot", "f_evt_snap")
    f.patch_ctx("ARC_Patch_Access", "f_ctx_acc", "f_ctxu_acc")
    f.spsv("SPSV_Access", [("f_access_json", "SF_PAM_Access")])
    f.log("ARC_Log_Inherited", "f_evt_inh")
    gdir = Guard(f, "FR_Direct_Any", "f_has_direct", 0, 5)
    gdir.yes()
    items(f, "JI_Direct_Memberships", "f_direct_json", "f_dmi")
    f.mjsv("MJSV_Prep_Remove_Member", '''
var d = pj(f_direct_json)[parseInt(S(f_dmi),10)]||{};
var f_dm_label = S(d.member)+"@"+S(d.safe);
var f_url_dm = base("P_CyberArk_URL")+"/PasswordVault/API/Safes/"+enc(S(d.safe_url_id))+"/Members/"+enc(S(d.member));''',
           ["f_dm_label", "f_url_dm"])
    rr = f.arc("ARC_CyberArk_Remove_Member", "DELETE", "f_url_dm", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Remove_Member_Result", T('''
var c = code(<<rr>>_status), b = pj(<<rr>>_body);
var f_evt_dm = (c==200||c==204) ? evt("CyberArk - Remove safe member "+f_dm_label, "CyberArk", "SUCCESS", "removed")
  : (c==404) ? evt("CyberArk - Remove safe member "+f_dm_label, "CyberArk", "SUCCESS", "already not a member (404)")
  : evt("CyberArk - Remove safe member "+f_dm_label, "CyberArk", "FAILED", "", "HTTP "+c+" "+S(b.ErrorCode||"")+" "+S(b.ErrorMessage||""));
var f_dm_one = f_dm_label;''', rr=rr), ["f_evt_dm", "f_dm_one"])
    f.log("ARC_Log_Remove_Member", "f_evt_dm")
    mgb(f, "MGB_Removed_Members", [("f_dm_all", "f_dm_one")])
    f.mjsv("MJSV_Prep_Member_Readback", '''
var f_caseh = CID();
var acc = pj(g("PAM_Access")), seen = {}, sl = [];
for(var i=0;i<acc.length;i++){ if(acc[i].via=="direct" && !seen[acc[i].safe_url_id]){ seen[acc[i].safe_url_id] = 1; sl.push({i:sl.length, url:acc[i].safe_url_id}); } }
var f_rb_safes = js(sl);''', ["f_caseh", "f_rb_safes"])
    items(f, "JI_Readback_Safes", "f_rb_safes", "f_rbi")
    f.mjsv("MJSV_Prep_Member_Read", '''
var sf = pj(f_rb_safes)[parseInt(S(f_rbi),10)]||{};
var f_rb_safe = S(sf.url);
var f_url_mrb = base("P_CyberArk_URL")+"/PasswordVault/API/Safes/"+enc(f_rb_safe||"none")+"/Members";''', ["f_rb_safe", "f_url_mrb"])
    rb = f.arc("ARC_CyberArk_Members_Readback", "GET", "f_url_mrb", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Member_Left", T('''
var names = pj(g("PAM_Users")), nm = {}, left = [];
for(var i=0;i<names.length;i++) nm[names[i]] = 1;
if(f_rb_safe!=="" && !ok(<<rb>>_status)) fail("CyberArk - Verify safe memberships removed (read-back)", <<rb>>_status, <<rb>>_body);
var ms = (f_rb_safe!=="") ? (pj(<<rb>>_body).value||[]) : [];
for(var q=0;q<ms.length;q++){ if(nm[S(ms[q].memberName)]) left.push(S(ms[q].memberName)+" still a member of "+f_rb_safe); }
var f_left_part = left.length ? left.join("|~|") : null;''', rb=rb), ["f_left_part"])
    mgb(f, "MGB_Members_Left", [("f_left_all", "f_left_part")])
    f.mjsv("MJSV_Member_Readback_Event", _problems_js("L(f_left_all)") + '''
var f_status_m = probs.length ? "CONTAINMENT_NOT_VERIFIED" : g("PAM_Status");
var f_evt_mrb = evt("CyberArk - Verify safe memberships removed (read-back)", "CyberArk", np.length ? "FAILED" : "SUCCESS",
  "Direct memberships removed: "+(L(f_dm_all).join(", ")||"none")+(np.length ? " | "+np.join("; ") : ""));
var f_ctx_mrb = js({PAM_Problems:probs, PAM_Status:f_status_m, PAM_Memberships_Removed:L(f_dm_all)});
var f_ctxu_mrb = ctxurl();''', ["f_probs", "f_status_m", "f_evt_mrb", "f_ctx_mrb", "f_ctxu_mrb"])
    f.log("ARC_Log_Member_Readback", "f_evt_mrb")
    f.patch_ctx("ARC_Patch_Member_Readback", "f_ctx_mrb", "f_ctxu_mrb")
    f.spsv("SPSV_Member_Readback", [("f_probs", "SF_PAM_Problems"), ("f_status_m", "SF_PAM_Status")])
    gdir.no()
    f.mjsv("MJSV_No_Direct_Membership",
           'var f_evt_nodm = evt("CyberArk - Verify safe memberships removed (read-back)", "CyberArk", "SUCCESS", "Direct memberships removed: none");',
           ["f_evt_nodm"])
    f.log("ARC_Log_No_Direct_Membership", "f_evt_nodm")
    gdir.done()
    gd.no()
    f.mjsv("MJSV_Skip_Safes", 'var f_skip = "Y";', ["f_skip"])
    gd.done()
    return f.finish()


def c15():
    f = Flow("WF_W2_C15_CyberArk_Credentials", "Step 8 (CyberArk): classify exposed credentials, start the personal credential rotation",
             note("Workflow 2, Step 8 - CyberArk exposed credentials",
                  "From the access snapshot, takes every safe where the leaver's access included Retrieve (use-only\n"
                  "safes connect through PSM and never reveal the password). Each account there is personal (owned by\n"
                  "the leaver, no dependants: the CPM change starts now, verified in Step 8b) or shared (consumer review\n"
                  "and PAM-owner approval in Steps 8b / HITL #5). Never reads or stores a secret value.",
                  "PAM_Personal / PAM_Shared / PAM_Status on the case and in SF_PAM_*."), WF2, ST1)
    _ca_prep(f, '''
var acc = pj(g("PAM_Access")), ret = {}, all = {}, sl = [], uo = [];
for(var i=0;i<acc.length;i++){ all[acc[i].safe] = 1; if(acc[i].retrieve===true) ret[acc[i].safe] = 1; }
for(var s in all){ if(ret[s]) sl.push({i:sl.length, safe:s}); else uo.push(s); }
var f_ret_json = js(sl), f_has_ret = sl.length ? "Y" : "N";
var f_evt_uo = evt("CyberArk - Use-only access (no rotation needed)", "CyberArk", "INFO",
  uo.length ? uo.join(", ")+": connect through PSM only, password never revealed to the leaver" : "No use-only safe");''',
            ["f_ret_json", "f_has_ret", "f_evt_uo"])
    gd = Guard(f, "FR_CyberArk_Go", "f_go", 0, 10)
    gd.yes()
    f.log("ARC_Log_Use_Only", "f_evt_uo")
    gr = Guard(f, "FR_Retrieve_Any", "f_has_ret", 0, 7)
    gr.yes()
    items(f, "JI_Retrieve_Safes", "f_ret_json", "f_rsi")
    f.mjsv("MJSV_Prep_Accounts", '''
var sf = pj(f_ret_json)[parseInt(S(f_rsi),10)]||{};
var f_acc_safe = S(sf.safe);
var f_url_accts = base("P_CyberArk_URL")+"/PasswordVault/API/Accounts?filter="+enc("safeName eq "+f_acc_safe);''', ["f_acc_safe", "f_url_accts"])
    ra = f.arc("ARC_CyberArk_Accounts", "GET", "f_url_accts", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Safe_Accounts", T('''
if(!ok(<<ra>>_status)) fail("CyberArk - Accounts in "+f_acc_safe, <<ra>>_status, <<ra>>_body);
var v = pj(<<ra>>_body).value||[], out = [];
for(var i=0;i<v.length;i++){ var a = v[i];
  out.push({id:S(a.id), name:S(a.name), userName:S(a.userName), address:S(a.address), safe:f_acc_safe,
    before:((a.secretManagement||{}).lastModifiedTime||0), owner:S((a.platformAccountProperties||{}).Owner)}); }
var f_ac_part = js(out);''', ra=ra), ["f_ac_part"])
    mgb(f, "MGB_Exposed_Accounts", [("f_ac_all", "f_ac_part")])
    f.mjsv("MJSV_Exposed_List", '''
var f_caseh = CID();
var ac = LJ(f_ac_all); for(var i=0;i<ac.length;i++) ac[i].i = i;
var f_exp_json = js(ac);''', ["f_caseh", "f_exp_json"])
    items(f, "JI_Exposed_Accounts", "f_exp_json", "f_ei")
    f.mjsv("MJSV_Prep_Dependents", '''
var a = pj(f_exp_json)[parseInt(S(f_ei),10)]||{};
var f_ex_id = S(a.id);
var f_url_deps = base("P_CyberArk_URL")+"/PasswordVault/API/Accounts/"+enc(f_ex_id||"none")+"/dependentAccounts";''', ["f_ex_id", "f_url_deps"])
    rd = f.arc("ARC_CyberArk_Dependents", "GET", "f_url_deps", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Classify_Account", T('''
var a = pj(f_exp_json)[parseInt(S(f_ei),10)]||null, f_cls = null;
if(a && f_ex_id!==""){
  if(!ok(<<rd>>_status)) fail("CyberArk - Dependent accounts of "+S(a.name), <<rd>>_status, <<rd>>_body);
  var n = (pj(<<rd>>_body).dependentAccounts||[]).length;
  f_cls = js({id:a.id, name:a.name, userName:a.userName, address:a.address, safe:a.safe, before:a.before,
    personal:(S(a.owner)==EMP), dependents:n, rotate_now:(S(a.owner)==EMP && n==0)}); }''', rd=rd), ["f_cls"])
    mgb(f, "MGB_Classified", [("f_cls_all", "f_cls")])
    f.mjsv("MJSV_Credentials_Classified", '''
var f_caseh = CID();
var cl = LJ(f_cls_all), personal = [], shared = [];
for(var i=0;i<cl.length;i++){ var a = cl[i], x = {id:a.id, name:a.name, userName:a.userName, address:a.address, safe:a.safe, before:a.before};
  if(a.rotate_now===true){ x.i = personal.length; personal.push(x); } else shared.push(x); }
var probs = pj(g("PAM_Problems"));
var f_status_c = (probs instanceof Array && probs.length) ? "CONTAINMENT_NOT_VERIFIED" : "CONTAINED";
var f_personal_json = js(personal), f_shared_json = js(shared), f_has_personal = personal.length ? "Y" : "N";
var sn = []; for(var j=0;j<shared.length;j++) sn.push(shared[j].name);
var f_evt_cls = evt("CyberArk - Exposed credentials", "CyberArk", "SUCCESS", "Personal (rotate now): "+(personal.length||"none")
  +"; shared for consumer review + PAM owner approval: "+(sn.join(", ")||"none"));
var f_ctx_cls = js({PAM_Personal:personal, PAM_Shared:shared, PAM_Status:f_status_c});
var f_ctxu_cls = ctxurl();''', ["f_caseh", "f_status_c", "f_personal_json", "f_shared_json", "f_has_personal", "f_evt_cls", "f_ctx_cls", "f_ctxu_cls"])
    f.log("ARC_Log_Classified", "f_evt_cls")
    f.patch_ctx("ARC_Patch_Classified", "f_ctx_cls", "f_ctxu_cls")
    f.spsv("SPSV_Classified", [("f_personal_json", "SF_PAM_Personal"), ("f_shared_json", "SF_PAM_Shared"), ("f_status_c", "SF_PAM_Status")])
    gp = Guard(f, "FR_Personal_Any", "f_has_personal", 0, 4)
    gp.yes()
    items(f, "JI_Personal_Accounts", "f_personal_json", "f_pai")
    f.mjsv("MJSV_Prep_Personal_Change", '''
var a = pj(f_personal_json)[parseInt(S(f_pai),10)]||{};
var f_pa_label = S(a.userName)+" ("+S(a.name)+" in "+S(a.safe)+")";
var f_url_pchg = base("P_CyberArk_URL")+"/PasswordVault/API/Accounts/"+enc(S(a.id))+"/Change";
var f_body_pchg = js({ChangeEntireGroup:false});''', ["f_pa_label", "f_url_pchg", "f_body_pchg"])
    rc = f.arc("ARC_CyberArk_Change_Personal", "POST", "f_url_pchg", "sim", body_field="f_body_pchg", headers_extra=CA_CASE)
    f.mjsv("MJSV_Personal_Change_Result", T('''
var b = pj(<<rc>>_body);
var f_evt_pchg = ok(<<rc>>_status) ? evt("CyberArk - Rotate personal privileged credential "+f_pa_label+" (CPM, async)", "CyberArk", "SUCCESS",
    "Flagged for change; owner "+EMP+" (platform property). The result is verified in Step 8b")
  : evt("CyberArk - Rotate personal privileged credential "+f_pa_label+" (CPM, async)", "CyberArk", "FAILED", "", "HTTP "+code(<<rc>>_status)+" "+S(b.ErrorCode||""));''',
                                                  rc=rc), ["f_evt_pchg"])
    f.log("ARC_Log_Personal_Change", "f_evt_pchg")
    gp.no()
    f.mjsv("MJSV_No_Personal", 'var f_np = "Y";', ["f_np"])
    gp.done()
    gr.no()
    f.mjsv("MJSV_No_Retrieve", '''
var probs = pj(g("PAM_Problems"));
var f_status_nr = (probs instanceof Array && probs.length) ? "CONTAINMENT_NOT_VERIFIED" : "CONTAINED", f_empty = "[]";
var f_ctx_nr = js({PAM_Personal:[], PAM_Shared:[], PAM_Status:f_status_nr});
var f_ctxu_nr = ctxurl();''', ["f_status_nr", "f_empty", "f_ctx_nr", "f_ctxu_nr"])
    f.patch_ctx("ARC_Patch_No_Retrieve", "f_ctx_nr", "f_ctxu_nr")
    f.spsv("SPSV_No_Retrieve", [("f_empty", "SF_PAM_Personal"), ("f_empty", "SF_PAM_Shared"), ("f_status_nr", "SF_PAM_Status")])
    gr.done()
    gd.no()
    f.mjsv("MJSV_Skip_Credentials", 'var f_skip = "Y";', ["f_skip"])
    gd.done()
    return f.finish()


# ====================================================================== Step 8b (stage) + children
def p01():
    f = Flow("WF_W2_P01_PAM_Verify_Personal", "Step 8b (CyberArk): wait for the CPM and verify each personal credential rotation",
             note("Workflow 2, Step 8b - personal credential rotation check",
                  "For each personal privileged account flagged in Step 8, waits until the CPM has finished\n"
                  "(WF_Wait_Async_Operation on secretManagement.status) and verifies by read-back that it succeeded\n"
                  "after the flag (lastModifiedTime later than before).",
                  "one verification event per account."), WF2, "W2_S1b_PAM_Credentials")
    f.mjsv("MJSV_Prep_Personal", '''
var f_k = "1";
var pl = pj(g("PAM_Personal")); if(!(pl instanceof Array)) pl = [];
for(var i=0;i<pl.length;i++) pl[i].i = i;
var f_pl_json = js(pl), f_has_pl = pl.length ? "Y" : "N";''', ["f_k", "f_pl_json", "f_has_pl"])
    gd = Guard(f, "FR_Personal_Any", "f_has_pl", 0, 3)
    gd.yes()
    items(f, "JI_Personal", "f_pl_json", "f_pli")
    f.mjsv("MJSV_Prep_Account_Read", '''
var a = pj(f_pl_json)[parseInt(S(f_pli),10)]||{};
var f_pl_user = S(a.userName), f_pl_before = S(a.before||0), f_caseh = CID();
var f_url_pacct = base("P_CyberArk_URL")+"/PasswordVault/API/Accounts/"+enc(S(a.id));''', ["f_pl_user", "f_pl_before", "f_caseh", "f_url_pacct"])
    poll_exec(f, "WE_Wait_Personal_CPM", "f_url_pacct", "secretManagement.status", "^inProcess$", "CyberArk CPM (personal)")
    r = f.arc("ARC_CyberArk_Personal_Readback", "GET", "f_url_pacct", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Personal_Verified", T('''
if(!ok(<<r>>_status)) fail("CyberArk - Verify personal credential rotated "+f_pl_user+" (read-back)", <<r>>_status, <<r>>_body);
var a = pj(<<r>>_body), sm = a.secretManagement||{}, st = S(sm.status);
var okr = (st=="succeeded" && (parseFloat(S(sm.lastModifiedTime))||0) > (parseFloat(f_pl_before)||0));
var f_evt_pv = evt("CyberArk - Verify personal credential rotated "+f_pl_user+" (read-back)", "CyberArk",
  okr ? "SUCCESS" : (st=="inProcess" ? "PENDING" : "FAILED"),
  "CPM status "+st+", lastModifiedTime "+S(sm.lastModifiedTime)+(st=="failed" ? ", error "+js(sm.CPMErrorDetails||a.CPMErrorDetails||"") : ""));''', r=r),
           ["f_evt_pv"])
    f.log("ARC_Log_Personal_Verified", "f_evt_pv")
    gd.no()
    f.mjsv("MJSV_No_Personal", 'var f_np = "Y";', ["f_np"])
    gd.done()
    return f.finish()


def p02():
    f = Flow("WF_W2_P02_PAM_Consumer_Map", "Step 8b (CyberArk): consumer map of each shared credential the leaver could retrieve",
             note("Workflow 2, Step 8b - shared credential consumer map",
                  "For every shared account the leaver could retrieve, builds the consumer map from what CyberArk\n"
                  "exposes: dependent accounts, registered applications that are safe members (with their\n"
                  "authentications) and who retrieved the password (account activities). Any retriever that is not\n"
                  "a registered application, a vault user or the leaver is UNATTRIBUTED and blocks rotation.",
                  "PAM_Rotation_Plan / PAM_Status (NO_SHARED_SECRET, WAITING_CONSUMERS or AWAITING_APPROVAL)."),
             WF2, "W2_S1b_PAM_Credentials")
    f.mjsv("MJSV_Prep_Shared", '''
var f_k = "1", f_caseh = CID();
var sh = pj(g("PAM_Shared")); if(!(sh instanceof Array)) sh = [];
var f_has_sh = sh.length ? "Y" : "N";
var f_url_apps = base("P_CyberArk_URL")+"/PasswordVault/WebServices/PIMServices.svc/Applications";''', ["f_k", "f_caseh", "f_has_sh", "f_url_apps"])
    gd = Guard(f, "FR_Shared_Any", "f_has_sh", 0, 9)
    gd.yes()
    r = f.arc("ARC_CyberArk_Applications", "GET", "f_url_apps", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_List_Applications", T('''
if(!ok(<<r>>_status)) fail("CyberArk - Registered applications", <<r>>_status, <<r>>_body);
var ap = pj(<<r>>_body).application||[], al = [];
for(var i=0;i<ap.length;i++) al.push({i:i, id:S(ap[i].AppID), desc:S(ap[i].Description), disabled:S(ap[i].Disabled)});
var f_apps_json = js(al);''', r=r), ["f_apps_json"])
    items(f, "JI_Applications", "f_apps_json", "f_api")
    f.mjsv("MJSV_Prep_Authentications", '''
var ap = pj(f_apps_json)[parseInt(S(f_api),10)]||{};
var f_app_id = S(ap.id);
var f_url_auth = base("P_CyberArk_URL")+"/PasswordVault/WebServices/PIMServices.svc/Applications/"+enc(f_app_id||"none")+"/Authentications";''',
           ["f_app_id", "f_url_auth"])
    ra = f.arc("ARC_CyberArk_App_Authentications", "GET", "f_url_auth", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_App_Entry", T('''
var ap = pj(f_apps_json)[parseInt(S(f_api),10)]||null, e = {};
if(ap && f_app_id!==""){ var au = ok(<<ra>>_status) ? (pj(<<ra>>_body).authentication||[]) : [], al = [];
  for(var i=0;i<au.length;i++) al.push(S(au[i].AuthType)+"="+S(au[i].AuthValue));
  e[f_app_id] = {description:ap.desc, disabled:ap.disabled, auth:al}; }
var f_app_part = js(e);''', ra=ra), ["f_app_part"])
    mgb(f, "MGB_Applications", [("f_app_all", "f_app_part")])
    f.mjsv("MJSV_Prep_Vault_Users", '''
var f_caseh = CID();
var am = {}, parts = LJ(f_app_all); for(var i=0;i<parts.length;i++){ for(var k in parts[i]) am[k] = parts[i][k]; }
var f_appmap = js(am);
var f_url_allusers = base("P_CyberArk_URL")+"/PasswordVault/API/Users";''', ["f_caseh", "f_appmap", "f_url_allusers"])
    ru = f.arc("ARC_CyberArk_All_Vault_Users", "GET", "f_url_allusers", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Shared_List", T('''
if(!ok(<<ru>>_status)) fail("CyberArk - Vault users", <<ru>>_status, <<ru>>_body);
var us = pj(<<ru>>_body).Users||[], vu = [];
for(var i=0;i<us.length;i++) vu.push(S(us[i].username));
var f_vusers = js(vu);
var sh = pj(g("PAM_Shared")); for(var j=0;j<sh.length;j++) sh[j].i = j;
var f_sh_json = js(sh);''', ru=ru), ["f_vusers", "f_sh_json"])
    items(f, "JI_Shared_Accounts", "f_sh_json", "f_shi")
    f.mjsv("MJSV_Prep_Consumer_Reads", '''
var a = pj(f_sh_json)[parseInt(S(f_shi),10)]||{};
var ca = base("P_CyberArk_URL")+"/PasswordVault/API";
var f_url_cdeps = ca+"/Accounts/"+enc(S(a.id))+"/dependentAccounts";
var f_url_cmem = ca+"/Safes/"+enc(S(a.safe))+"/Members";
var f_url_cact = ca+"/Accounts/"+enc(S(a.id))+"/Activities";''', ["f_url_cdeps", "f_url_cmem", "f_url_cact"])
    r1 = f.arc("ARC_CyberArk_Shared_Dependents", "GET", "f_url_cdeps", "sim", headers_extra=CA_CASE)
    r2 = f.arc("ARC_CyberArk_Shared_Safe_Members", "GET", "f_url_cmem", "sim", headers_extra=CA_CASE)
    r3 = f.arc("ARC_CyberArk_Shared_Activities", "GET", "f_url_cact", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Consumer_Map", T('''
var a = pj(f_sh_json)[parseInt(S(f_shi),10)]||{};
if(!ok(<<r1>>_status)) fail("CyberArk - Dependents of "+S(a.name), <<r1>>_status, <<r1>>_body);
if(!ok(<<r2>>_status)) fail("CyberArk - Safe members of "+S(a.safe), <<r2>>_status, <<r2>>_body);
if(!ok(<<r3>>_status)) fail("CyberArk - Activities of "+S(a.name), <<r3>>_status, <<r3>>_body);
var apps = pj(f_appmap), vu = {}, lv = {}, vl = pj(f_vusers), ll = pj(g("PAM_Users"));
for(var i=0;i<vl.length;i++) vu[vl[i]] = 1;
for(var j=0;j<ll.length;j++) lv[ll[j]] = 1;
var deps = pj(<<r1>>_body).dependentAccounts||[], dl = [], dd = [];
for(var d=0;d<deps.length;d++){ dl.push({name:S(deps[d].name), platform:S(deps[d].platformId), address:S(deps[d].address)});
  dd.push(S(deps[d].name)+" ("+S(deps[d].platformId)+" on "+S(deps[d].address)+")"); }
var ms = pj(<<r2>>_body).value||[], appm = {}, ac = [], an = [];
for(var m=0;m<ms.length;m++){ var mn = S(ms[m].memberName);
  if(apps[mn] && (ms[m].permissions||{}).retrieveAccounts===true){ appm[mn] = 1;
    ac.push({app_id:mn, description:apps[mn].description, disabled:apps[mn].disabled, auth:apps[mn].auth}); an.push(mn); } }
var acts = pj(<<r3>>_body).Activities||[], rb = {}, unknown = [], rl = [];
for(var q=0;q<acts.length;q++){ if(S(acts[q].Action).toLowerCase().indexOf("retriev")<0) continue; var who = S(acts[q].User);
  rb[who] = appm[who] ? "registered application (safe member)" : lv[who] ? "the leaver (reason for rotation)" : vu[who] ? "vault user" : "UNKNOWN"; }
for(var w in rb){ rl.push(w+" ["+rb[w]+"]"); if(rb[w]=="UNKNOWN") unknown.push(w); }
var entry = {id:a.id, name:a.name, userName:a.userName, address:a.address, safe:a.safe, before:a.before, dependents:dl,
  applications:ac, retrieved_by:rb, unknown_consumers:unknown};
var f_plan_part = js(entry);
var un = []; for(var u=0;u<unknown.length;u++) un.push(unknown[u]+" on "+S(a.name));
var f_unk_part = un.length ? un.join("|~|") : null;
var f_evt_cm = evt("CyberArk - Consumer map "+S(a.name), "CyberArk", unknown.length ? "BLOCKED" : "SUCCESS",
  "Dependents: "+(dd.join(", ")||"none")+"; applications: "+(an.join(", ")||"none")+"; retrieved by: "+(rl.join(", ")||"nobody")
  +(unknown.length ? ". UNATTRIBUTED consumer(s): "+unknown.join(", ") : ""));''', r1=r1, r2=r2, r3=r3), ["f_plan_part", "f_unk_part", "f_evt_cm"])
    f.log("ARC_Log_Consumer_Map", "f_evt_cm")
    mgb(f, "MGB_Consumer_Map", [("f_plan_all", "f_plan_part"), ("f_unk_all", "f_unk_part")])
    f.mjsv("MJSV_Rotation_Plan", '''
var plan = LJ(f_plan_all), unk = L(f_unk_all);
var f_pam_st = unk.length ? "WAITING_CONSUMERS" : "AWAITING_APPROVAL";
var f_plan_json = js(plan), f_unknown = unk.join("; ");
var f_ctx_plan = js({PAM_Rotation_Plan:plan, PAM_Status:f_pam_st, PAM_Unknown_Consumers:unk});
var f_ctxu_plan = ctxurl();''', ["f_pam_st", "f_plan_json", "f_unknown", "f_ctx_plan", "f_ctxu_plan"])
    f.patch_ctx("ARC_Patch_Rotation_Plan", "f_ctx_plan", "f_ctxu_plan")
    f.spsv("SPSV_Rotation_Plan", [("f_pam_st", "SF_PAM_Status"), ("f_plan_json", "SF_PAM_Rotation_Plan"), ("f_unknown", "SF_PAM_Unknown")])
    gd.no()
    f.mjsv("MJSV_No_Shared_Secret", '''
var f_nss = "NO_SHARED_SECRET";
var f_evt_nss = evt("CyberArk - Shared credential review", "CyberArk", "SUCCESS", "The leaver could not retrieve any shared credential");
var f_ctx_nss = js({PAM_Status:"NO_SHARED_SECRET"});
var f_ctxu_nss = ctxurl();''', ["f_nss", "f_evt_nss", "f_ctx_nss", "f_ctxu_nss"])
    f.log("ARC_Log_No_Shared", "f_evt_nss")
    f.patch_ctx("ARC_Patch_No_Shared", "f_ctx_nss", "f_ctxu_nss")
    f.spsv("SPSV_No_Shared", [("f_nss", "SF_PAM_Status")])
    gd.done()
    return f.finish()


def w2_s1b():
    st = "W2_S1b_PAM_Credentials"
    f = Flow("WF_W2_S1b_PAM_Credentials", "Step 8b: CyberArk personal rotation check, shared-credential consumer map, HITL #5",
             note("Workflow 2, Step 8b (CyberArk shared privileged credentials)",
                  "Re-runs the vault containment (C12-C15) if it had not run or was not verified, and fails the stage\n"
                  "if it still is not verified. Verifies the personal credential rotation, builds the consumer map of\n"
                  "every shared credential the leaver could retrieve and: unattributed consumer -> HALTED_PAM_CONSUMERS\n"
                  "(re-checked; T19); all attributed -> HITL #5 (PAM owner approves the rotation in ServiceNow).",
                  "outcome NEXT, HALTED_PAM_CONSUMERS or HITL_5; PAM track on the case."), WF2, st)
    f.mjsv("MJSV_Check_PAM_State", '''
var s0 = g("PAM_Status");
var f_recontain = (s0==="" || s0=="CONTAINMENT_NOT_VERIFIED") ? "Y" : "N";
var f_evt_state = evt("CyberArk - Containment state", "CyberArk", "INFO", f_recontain=="Y"
  ? (s0==="" ? "Vault containment has not run for this case: running it now" : "Previous containment not verified: re-running it (safe to repeat)")
  : "PAM status "+s0);''', ["f_recontain", "f_evt_state"])
    f.log("ARC_Log_PAM_State", "f_evt_state")
    fr = f._put("FR_Recontain", "FilterRows", c_filter("f_recontain", "Y", "WE_C12_CyberArk_Vault_Users", "MJSV_PAM_Gate"))
    for n, file in (("WE_C12_CyberArk_Vault_Users", "WF_W2_C12_CyberArk_Vault_Users.psw"), ("WE_C13_CyberArk_Sessions", "WF_W2_C13_CyberArk_Sessions.psw"),
                    ("WE_C14_CyberArk_Safe_Access", "WF_W2_C14_CyberArk_Safe_Access.psw"),
                    ("WE_C15_CyberArk_Credentials", "WF_W2_C15_CyberArk_Credentials.psw")):
        f.wexec(n, file)
    # rows leave the executors unchanged (pass-through), so both FR_Recontain lanes have the same layout and may merge here
    f.mjsv("MJSV_PAM_Gate", '''
var s1 = g("PAM_Status"), pr = pj(g("PAM_Problems"));
var f_gate = (s1=="CONTAINMENT_NOT_VERIFIED") ? "FAIL" : (s1=="NONE" || s1=="NOT_CONFIGURED") ? "SKIP" : "GO";
var f_pam_probs = (pr instanceof Array) ? pr.join("; ") : "";
var f_skip_track = (s1=="NONE") ? "NO_VAULT_ACCESS" : s1;''', ["f_gate", "f_pam_probs", "f_skip_track"])
    f.w.hop(fr, "MJSV_PAM_Gate")
    f.put("SWC_PAM_Gate", "SwitchCase", c_switch("f_gate", [("FAIL", "MJSV_Prep_Note_Unverified"), ("SKIP", "MJSV_Outcome_Skip")],
                                                 "WE_P01_Verify_Personal"))
    f.split_from, f.split_col = "SWC_PAM_Gate", f.w.col(0)
    f.branch(2)
    sn_note_steps(f, "Unverified", '"CyberArk containment NOT verified: "+f_pam_probs+". Retry is safe."')
    f.mjsv("MJSV_Fail_Unverified", 'throw "CyberArk containment not verified: "+f_pam_probs;', [])
    f.end_branch()
    f.branch(4)
    outcome_t(f, "Skip", '"NEXT"', "{}", "{pam:f_skip_track}")
    f.branch(0)
    f.wexec("WE_P01_Verify_Personal", "WF_W2_P01_PAM_Verify_Personal.psw")
    f.wexec("WE_P02_Consumer_Map", "WF_W2_P02_PAM_Consumer_Map.psw")
    f.mjsv("MJSV_PAM_Decision", '''
var s2 = g("PAM_Status"), plan = pj(g("PAM_Rotation_Plan")), nm = [];
if(plan instanceof Array){ for(var i=0;i<plan.length;i++) nm.push(plan[i].name); }
var f_dec = (s2=="WAITING_CONSUMERS") ? "WAIT" : (s2=="AWAITING_APPROVAL") ? "APPROVAL" : "NONE";
var f_names = nm.join(", "), f_unknown = g("PAM_Unknown");''', ["f_dec", "f_names", "f_unknown"])
    f.put("SWC_PAM_Decision", "SwitchCase", c_switch("f_dec", [("WAIT", "MJSV_Prep_Note_Blocked"), ("APPROVAL", "MJSV_Prep_Note_Approval")],
                                                     "MJSV_Outcome_No_Shared"))
    f.split_from, f.split_col = "SWC_PAM_Decision", f.w.col(0)
    f.branch(0)
    sn_note_steps(f, "Blocked", '"Shared credential rotation BLOCKED (design 10.2: unknown consumers -> WAIT): "+f_unknown+". Rotating now could break an unregistered system. The PAM owner must register or retire the consumer; SupportFlo re-checks automatically."')
    outcome_t(f, "Blocked", '"HALTED_PAM_CONSUMERS"', "{}", '{pam:"ROTATION_BLOCKED_UNKNOWN_CONSUMER"}')
    f.branch(1)
    sn_note_steps(f, "Approval", '"Shared privileged credential(s) the leaver could retrieve: "+f_names+". All consumers attributed; rotation awaits PAM owner approval (HITL #5, risk S3) in ServiceNow."')
    outcome_t(f, "HITL_5", '"HITL_5"', '{accounts:pj(g("PAM_Rotation_Plan")), risk:"S3 - shared privileged credential rotation", '
              'on_approve:"CyberArk CPM changes the password and updates the dependent services; SupportFlo verifies", '
              'on_reject:"Recorded as an exception; containment (vault user disabled, memberships removed) stays in force"}',
              '{pam:"ROTATION_AWAITING_APPROVAL"}')
    f.branch(3)
    outcome_t(f, "No_Shared", '"NEXT"', "{}", '{pam:"CONTAINED_NO_SHARED_SECRET"}')
    return f.finish()


# ====================================================================== Step 8c (stage)
def w2_s1c():
    st = "W2_S1c_PAM_Rotate"
    f = Flow("WF_W2_S1c_PAM_Rotate", "Step 8c: after HITL #5 approval, CPM change of each shared credential, verified by read-back",
             note("Workflow 2, Step 8c (CyberArk shared credential rotation)",
                  "For each account of the approved rotation plan: reads lastModifiedTime, asks the CPM to change the\n"
                  "password (asynchronous), waits until the CPM finishes (WF_Wait_Async_Operation), verifies the\n"
                  "change succeeded after the request and that every dependent account was updated. Any mismatch\n"
                  "fails the stage (retry re-runs the change).",
                  "outcome NEXT (PAM_Status ROTATED_VERIFIED) or FAILED."), WF2, st)
    f.mjsv("MJSV_Prep_Plan", '''
var f_k = "1", f_caseh = CID();
var plan = pj(g("PAM_Rotation_Plan")); if(!(plan instanceof Array)) plan = [];
for(var i=0;i<plan.length;i++) plan[i].i = i;
var f_plan_json = js(plan), f_has_plan = plan.length ? "Y" : "N";
var f_ctx_rot = js({PAM_Status:"ROTATING"});
var f_ctxu_rot = ctxurl();''', ["f_k", "f_caseh", "f_plan_json", "f_has_plan", "f_ctx_rot", "f_ctxu_rot"])
    gd = Guard(f, "FR_Plan_Any", "f_has_plan", 0, 9)
    gd.yes()
    f.patch_ctx("ARC_Patch_Rotating", "f_ctx_rot", "f_ctxu_rot")
    items(f, "JI_Rotation_Plan", "f_plan_json", "f_rpi")
    f.mjsv("MJSV_Prep_Rotate", '''
var a = pj(f_plan_json)[parseInt(S(f_rpi),10)]||{};
var f_rp_name = S(a.name);
var f_url_racct = base("P_CyberArk_URL")+"/PasswordVault/API/Accounts/"+enc(S(a.id));
var f_url_rchg = f_url_racct+"/Change", f_url_rdeps = f_url_racct+"/dependentAccounts";
var f_body_rchg = js({ChangeEntireGroup:false});''', ["f_rp_name", "f_url_racct", "f_url_rchg", "f_url_rdeps", "f_body_rchg"])
    r0 = f.arc("ARC_CyberArk_Read_Before", "GET", "f_url_racct", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Before", T('''
if(!ok(<<r>>_status)) fail("CyberArk - Read "+f_rp_name+" before the change", <<r>>_status, <<r>>_body);
var f_rp_before = S((pj(<<r>>_body).secretManagement||{}).lastModifiedTime||0);''', r=r0), ["f_rp_before"])
    rc = f.arc("ARC_CyberArk_Change_Shared", "POST", "f_url_rchg", "sim", body_field="f_body_rchg", headers_extra=CA_CASE)
    f.mjsv("MJSV_Change_Result", T('''
var b = pj(<<rc>>_body), f_chg_ok = ok(<<rc>>_status) ? "Y" : "N";
var f_evt_rchg = (f_chg_ok=="Y") ? evt("CyberArk - Change shared credential "+f_rp_name+" (CPM)", "CyberArk", "SUCCESS", "Flagged for immediate change; the CPM performs it asynchronously")
  : evt("CyberArk - Change shared credential "+f_rp_name+" (CPM)", "CyberArk", "FAILED", "", "HTTP "+code(<<rc>>_status)+" "+S(b.ErrorCode||"")+" "+S(b.ErrorMessage||""));''', rc=rc),
           ["f_chg_ok", "f_evt_rchg"])
    f.log("ARC_Log_Change_Shared", "f_evt_rchg")
    poll_exec(f, "WE_Wait_Shared_CPM", "f_url_racct", "secretManagement.status", "^inProcess$", "CyberArk CPM (shared)")
    r1 = f.arc("ARC_CyberArk_Read_After", "GET", "f_url_racct", "sim", headers_extra=CA_CASE)
    r2 = f.arc("ARC_CyberArk_Read_Dependents", "GET", "f_url_rdeps", "sim", headers_extra=CA_CASE)
    f.mjsv("MJSV_Verify_Rotation", T('''
if(!ok(<<r1>>_status)) fail("CyberArk - Verify "+f_rp_name+" rotated (read-back)", <<r1>>_status, <<r1>>_body);
var a = pj(<<r1>>_body), sm = a.secretManagement||{}, before = parseFloat(f_rp_before)||0;
var okr = (f_chg_ok=="Y" && S(sm.status)=="succeeded" && (parseFloat(S(sm.lastModifiedTime))||0) > before);
var f_evt_rv = evt("CyberArk - Verify "+f_rp_name+" rotated (read-back)", "CyberArk", okr ? "SUCCESS" : "FAILED",
  "CPM status "+S(sm.status)+", lastModifiedTime "+before+" -> "+S(sm.lastModifiedTime),
  okr ? null : js(sm.CPMErrorDetails||a.CPMErrorDetails||("status "+S(sm.status))));
var deps = ok(<<r2>>_status) ? (pj(<<r2>>_body).dependentAccounts||[]) : [], bad = [], dn = [];
for(var i=0;i<deps.length;i++){ var dm = deps[i].secretManagement||{}; dn.push(S(deps[i].name));
  if(S(dm.status)!="succeeded" || (parseFloat(S(dm.lastModifiedTime))||0) <= before) bad.push(S(deps[i].name)); }
var f_evt_rd = !okr ? null : evt("CyberArk - Verify dependents of "+f_rp_name+" updated (read-back)", "CyberArk", bad.length ? "FAILED" : "SUCCESS",
  (deps.length-bad.length)+"/"+deps.length+" dependent(s) updated by the CPM: "+dn.join(", ")
  +". Applications retrieve the credential through the Credential Provider at run time, so they get the new value on their next retrieval.",
  bad.length ? "not updated: "+bad.join(", ") : null);
var f_rot_prob = !okr ? f_rp_name+": CPM change "+S(sm.status) : (bad.length ? f_rp_name+": dependents not updated ("+bad.join(", ")+")" : null);
var f_rot_done = (okr && !bad.length) ? f_rp_name : null;''', r1=r1, r2=r2), ["f_evt_rv", "f_evt_rd", "f_rot_prob", "f_rot_done"])
    f.log("ARC_Log_Rotation_Verified", "f_evt_rv")
    f.mjsv("MJSV_Prep_Dependents_Event", 'var f_evt_rd2 = S(f_evt_rd)!=="" ? f_evt_rd : evt("CyberArk - Verify dependents of "+f_rp_name+" updated (read-back)", "CyberArk", "SKIPPED", "Rotation not verified");',
           ["f_evt_rd2"])
    f.log("ARC_Log_Dependents_Verified", "f_evt_rd2")
    mgb(f, "MGB_Rotation", [("f_rp_all", "f_rot_prob"), ("f_rd_all", "f_rot_done")])
    f.mjsv("MJSV_Rotation_Result", '''
var probs = L(f_rp_all), done = L(f_rd_all);
var f_rot_ok = probs.length ? "N" : "Y", f_probs_txt = probs.join("; "), f_done_txt = done.join(", ");
var f_ctx_rres = js({PAM_Status:probs.length ? "FAILED" : "ROTATED_VERIFIED"});
var f_ctxu_rres = ctxurl();''', ["f_rot_ok", "f_probs_txt", "f_done_txt", "f_ctx_rres", "f_ctxu_rres"])
    f.patch_ctx("ARC_Patch_Rotation_Result", "f_ctx_rres", "f_ctxu_rres")
    go = Guard(f, "FR_Rotation_Verified", "f_rot_ok", 0, 6)
    go.yes()
    sn_note_steps(f, "Rotated", '"Shared credential(s) rotated by the CyberArk CPM and verified, dependents updated: "+f_done_txt+"."')
    outcome_t(f, "Rotated", '"NEXT"', "{}", '{pam:"ROTATED_VERIFIED"}')
    go.no()
    sn_note_steps(f, "Not_Rotated", '"Shared credential rotation NOT verified: "+f_probs_txt+". Needs the PAM team; retry re-runs the change."')
    f.mjsv("MJSV_Fail_Rotation", 'throw "Rotation not verified: "+f_probs_txt;', [])
    go.done()
    gd.no()
    f.mjsv("MJSV_Empty_Plan", 'var f_ctx_ep = js({PAM_Status:"NO_SHARED_SECRET"});\nvar f_ctxu_ep = ctxurl();', ["f_ctx_ep", "f_ctxu_ep"])
    f.patch_ctx("ARC_Patch_Empty_Plan", "f_ctx_ep", "f_ctxu_ep")
    outcome_t(f, "Empty_Plan", '"NEXT"', "{}", '{pam:"CONTAINED_NO_SHARED_SECRET"}')
    return f.finish()


# ====================================================================== Step 10 AD (child of W2_S4)
AD_OU = "OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim"


def i01():
    f = Flow("WF_W2_I01_AD_Deactivate", "Step 10 (Active Directory): disable, remove groups, move to Disabled Users OU, read back",
             note("Workflow 2, Step 10 - on-prem Active Directory",
                  "Finds every AD account owned by the worker (employeeID or the PAM owner attribute, never the name).\n"
                  "For each: disable -> remove group memberships -> move to the Disabled Users OU, each idempotent and\n"
                  "identity-checked, then verifies by read-back. A write that reports success but did not change AD\n"
                  "fails the stage (ATTENTION; retry is safe). No AD URL = coverage NOT_CONFIGURED.",
                  "SF_AD_Coverage / SF_AD_Summary; AD_Accounts and AD_Summary on the case."), WF2, "W2_S4_Identity_Final")
    f.mjsv("MJSV_Prep_AD", '''
var f_k = "1";
var f_ad_on = base("P_AD_URL")!=="" ? "Y" : "N";
var f_url_adacc = base("P_AD_URL")+"/v1/ad/accounts?worker_id="+enc(EMP);''', ["f_k", "f_ad_on", "f_url_adacc"])
    gd = Guard(f, "FR_AD_Configured", "f_ad_on", 0, 8)
    gd.yes()
    r = f.arc("ARC_AD_Discover_Accounts", "GET", "f_url_adacc", "sim")
    f.mjsv("MJSV_AD_Accounts", T('''
if(!ok(<<r>>_status)) fail("Step 10 - Discover AD accounts", <<r>>_status, <<r>>_body);
var b = pj(<<r>>_body), it = b.items||[], al = [], d = [];
for(var i=0;i<it.length;i++){ al.push({i:i, sam:S(it[i].sAMAccountName), type:S(it[i].account_type), match:S(it[i].match_method)});
  d.push(S(it[i].sAMAccountName)+" ("+S(it[i].account_type)+", by "+S(it[i].match_method)+")"); }
var f_ad_json = js(al), f_has_ad = al.length ? "Y" : "N", f_ad_cov = S(b.coverage)||"COMPLETE";
var f_evt_add = evt("Step 10 - Discover AD accounts", "Active Directory", "SUCCESS", al.length+" account(s): "+(d.join(", ")||"none")+" - coverage "+f_ad_cov);''', r=r),
           ["f_ad_json", "f_has_ad", "f_ad_cov", "f_evt_add"])
    f.log("ARC_Log_AD_Discover", "f_evt_add")
    ga = Guard(f, "FR_AD_Accounts_Any", "f_has_ad", 0, 5)
    ga.yes()
    items(f, "JI_AD_Accounts", "f_ad_json", "f_adi")
    f.mjsv("MJSV_Prep_AD_Ops", '''
var a = pj(f_ad_json)[parseInt(S(f_adi),10)]||{};
var f_sam = S(a.sam), f_sam_type = S(a.type), f_sam_match = S(a.match);
var u = base("P_AD_URL")+"/v1/ad/accounts/"+enc(f_sam);
var f_url_add = u+"/disable", f_url_adg = u+"/remove-groups", f_url_adm = u+"/move", f_url_adr = u;
var f_body_ad = js({expected_worker_id:EMP, exit_authority_ref:(g("Approval_Ref")||g("Exit_ID")), case_id:CID(), execution_id:g("Run_ID")});
var f_body_adm = js({expected_worker_id:EMP, exit_authority_ref:(g("Approval_Ref")||g("Exit_ID")), case_id:CID(), execution_id:g("Run_ID"),
  target_ou:"''' + AD_OU + '''"});
var f_idem_add = CID()+"-ad-"+f_sam+"-disable", f_idem_adg = CID()+"-ad-"+f_sam+"-remove-groups", f_idem_adm = CID()+"-ad-"+f_sam+"-move";''',
           ["f_sam", "f_sam_type", "f_sam_match", "f_url_add", "f_url_adg", "f_url_adm", "f_url_adr", "f_body_ad", "f_body_adm",
            "f_idem_add", "f_idem_adg", "f_idem_adm"])
    r1 = f.arc("ARC_AD_Disable", "POST", "f_url_add", "sim", body_field="f_body_ad", idem_field="f_idem_add")
    r2 = f.arc("ARC_AD_Remove_Groups", "POST", "f_url_adg", "sim", body_field="f_body_ad", idem_field="f_idem_adg")
    r3 = f.arc("ARC_AD_Move_OU", "POST", "f_url_adm", "sim", body_field="f_body_adm", idem_field="f_idem_adm")
    r4 = f.arc("ARC_AD_Read_Back", "GET", "f_url_adr", "sim")
    f.mjsv("MJSV_AD_Verify", T('''
function res(label, st, body, detail){ var b = pj(body);
  return ok(st) ? evt("AD - "+label+" "+f_sam, "Active Directory", "SUCCESS", S(b.result_code)+" - "+detail(b))
    : evt("AD - "+label+" "+f_sam, "Active Directory", (code(st)==504) ? "PENDING" : "FAILED", "",
          "HTTP "+code(st)+" "+S(b.result_code||"")+" "+S(b.reason||"")+((code(st)==504) ? " (outcome unknown: verified by read-back)" : "")); }
var f_evt_ad1 = res("Disable account", <<r1>>_status, <<r1>>_body, function(b){ return "enabled="+S((b.account||{}).enabled); });
var f_evt_ad2 = res("Remove group memberships", <<r2>>_status, <<r2>>_body, function(b){ var k = [], rt = b.retained||[];
  for(var i=0;i<rt.length;i++) k.push(S(rt[i].group)+" ("+S(rt[i].reason)+")");
  return "removed "+((b.removed||[]).join(", ")||"none")+"; kept "+(k.join(", ")||"none"); });
var f_evt_ad3 = res("Move to Disabled Users OU", <<r3>>_status, <<r3>>_body, function(b){ return S(b.from_ou)+" -> "+S(b.to_ou); });
var probs = [], v = ok(<<r4>>_status) ? pj(<<r4>>_body) : null, gaps = [];
if(!ok(<<r1>>_status) && code(<<r1>>_status)!=504) probs.push(f_sam+": disable failed");
if(!ok(<<r2>>_status) && code(<<r2>>_status)!=504) probs.push(f_sam+": remove-groups failed");
if(!ok(<<r3>>_status) && code(<<r3>>_status)!=504) probs.push(f_sam+": move failed");
if(v===null){ probs.push(f_sam+": read-back failed"); }
else { var pg = S(v.primaryGroup)||"Domain Users", extra = [], mo = v.memberOf||[];
  for(var i=0;i<mo.length;i++){ if(S(mo[i])!=pg) extra.push(S(mo[i])); }
  if(v.enabled!==false) gaps.push("still enabled");
  if(S(v.distinguishedName).indexOf("<<ou>>")<0 && S(v.ou)!="<<ou>>") gaps.push("not in Disabled OU");
  if(extra.length) gaps.push("still in "+extra.join(", "));
  if(gaps.length) probs.push(f_sam+": "+gaps.join(", ")); }
var f_evt_ad4 = (v===null) ? evt("AD - Verify "+f_sam+" (read-back)", "Active Directory", "FAILED", "", "HTTP "+code(<<r4>>_status))
  : evt("AD - Verify "+f_sam+" (read-back)", "Active Directory", gaps.length ? "FAILED" : "SUCCESS",
        "enabled="+S(v.enabled)+" UAC="+S(v.userAccountControl)+" OU="+S(v.ou)+" groups="+((v.memberOf||[]).join(", ")||"none"),
        gaps.length ? "AD reported success but read-back shows: "+gaps.join(", ") : null);
var f_ad_part = js({sam:f_sam, account_type:f_sam_type, match:f_sam_match, enabled:(v ? v.enabled : null), ou:(v ? S(v.ou) : null), verified:(v!==null && !gaps.length)});
var f_ad_prob = probs.length ? probs.join("|~|") : null;''', r1=r1, r2=r2, r3=r3, r4=r4, ou=AD_OU),
           ["f_evt_ad1", "f_evt_ad2", "f_evt_ad3", "f_evt_ad4", "f_ad_part", "f_ad_prob"])
    f.log("ARC_Log_AD_Disable", "f_evt_ad1")
    f.log("ARC_Log_AD_Groups", "f_evt_ad2")
    f.log("ARC_Log_AD_Move", "f_evt_ad3")
    f.log("ARC_Log_AD_Readback", "f_evt_ad4")
    mgb(f, "MGB_AD_Results", [("f_adp_all", "f_ad_part"), ("f_adq_all", "f_ad_prob")])
    f.mjsv("MJSV_AD_Result", '''
var acc = LJ(f_adp_all), probs = L(f_adq_all), sams = [];
for(var i=0;i<acc.length;i++) sams.push(acc[i].sam);
var f_ad_ok = probs.length ? "N" : "Y", f_ad_probs = probs.join("; "), f_ad_sum = js(acc), f_cov = "COMPLETE";
var f_ctx_ad = js({AD_Accounts:sams.join(", "), AD_Summary:acc, AD_Coverage:"COMPLETE"});
var f_ctxu_ad = ctxurl();''', ["f_ad_ok", "f_ad_probs", "f_ad_sum", "f_cov", "f_ctx_ad", "f_ctxu_ad"])
    f.patch_ctx("ARC_Patch_AD", "f_ctx_ad", "f_ctxu_ad")
    f.spsv("SPSV_AD", [("f_cov", "SF_AD_Coverage"), ("f_ad_sum", "SF_AD_Summary")])
    gv = Guard(f, "FR_AD_Verified", "f_ad_ok", 0, 4)
    gv.yes()
    f.mjsv("MJSV_AD_Verified", 'var f_adv = "Y";', ["f_adv"])
    gv.no()
    sn_note_steps(f, "AD_Not_Verified", '"AD deactivation NOT verified: "+f_ad_probs+". Needs attention (retry is safe: every write is idempotent)."')
    f.mjsv("MJSV_Fail_AD", 'throw "AD deactivation not verified: "+f_ad_probs;', [])
    gv.done()
    ga.no()
    f.mjsv("MJSV_No_AD_Account", '''
var f_cov0 = "COMPLETE", f_sum0 = "[]";
var f_ctx_noad = js({AD_Accounts:"", AD_Summary:[], AD_Coverage:"COMPLETE"});
var f_ctxu_noad = ctxurl();''', ["f_cov0", "f_sum0", "f_ctx_noad", "f_ctxu_noad"])
    f.patch_ctx("ARC_Patch_No_AD", "f_ctx_noad", "f_ctxu_noad")
    f.spsv("SPSV_No_AD", [("f_cov0", "SF_AD_Coverage"), ("f_sum0", "SF_AD_Summary")])
    ga.done()
    gd.no()
    f.mjsv("MJSV_AD_Not_Configured", '''
var f_covn = "NOT_CONFIGURED", f_sumn = "[]";
var f_evt_adnc = evt("Step 10 - Deactivate on-prem AD account", "Active Directory", "NOT_CONFIGURED",
  "No Active Directory system configured (P_AD_URL empty): coverage NOT_CONFIGURED. Hybrid identity is contained via Entra (Step 8); AD sync could re-enable cloud sign-in until AD is disabled - flagged for the reviewer.");
var f_ctx_adnc = js({AD_Coverage:"NOT_CONFIGURED"});
var f_ctxu_adnc = ctxurl();''', ["f_covn", "f_sumn", "f_evt_adnc", "f_ctx_adnc", "f_ctxu_adnc"])
    f.log("ARC_Log_AD_Not_Configured", "f_evt_adnc")
    f.patch_ctx("ARC_Patch_AD_Not_Configured", "f_ctx_adnc", "f_ctxu_adnc")
    f.spsv("SPSV_AD_Not_Configured", [("f_covn", "SF_AD_Coverage"), ("f_sumn", "SF_AD_Summary")])
    gd.done()
    return f.finish()


# ====================================================================== W2_S3 .. W2_S6 (v2)
def w2_s3():
    f = Flow("WF_W2_S3_Device_Handover", "Step 9: device handover check (ServiceNow assets + Intune re-read); T4 when devices are pending",
             note("Workflow 2, Step 9 (Device handover check)",
                  "Reads the employee's assets in ServiceNow, re-reads every Intune command of Step 8 (the\n"
                  "verification of any device callback) and the device states. All returned: work note and device\n"
                  "inspection review (HITL #3, ServiceNow approval). Otherwise: T4 to the personal email (once per\n"
                  "pending set), work note and halt - re-checked automatically.",
                  "outcome HITL_3 or HALTED_DEVICE."), WF2, "W2_S3_Device_Handover")
    f.mjsv("MJSV_Prep_Assets", '''
var tag = "SFD-"+EMP.split("-").pop();
var f_url_as = SN+"/api/now/table/alm_hardware?sysparm_query="+enc("asset_tagSTARTSWITH"+tag)+"&sysparm_fields=sys_id,asset_tag,display_name,comments,install_status,substatus,serial_number&sysparm_limit=20";
var f_url_dev = base("P_Intune_URL")+"/v1/intune/devices?worker_id="+enc(EMP);''', ["f_url_as", "f_url_dev"])
    r = f.arc("ARC_SN_Assigned_Assets", "GET", "f_url_as", "sn")
    f.mjsv("MJSV_Check_Assets", T('''
if(!ok(<<r>>_status)) fail("Step 9 - Fetch assigned assets", <<r>>_status, <<r>>_body);
var a = pj(<<r>>_body).result||[];
if(!a.length) throw "Device handover check: no assets tagged SFD-"+EMP.split("-").pop()+"*. Run scripts\\\\demo_data.ps1 sn-setup.";
var pend = [], list = [];
for(var i=0;i<a.length;i++){
  var nm = S(a[i].comments).split("SF-DEMO: ").pop().replace(/^\\s+|\\s+$/g,"")||S(a[i].asset_tag);
  list.push({asset_tag:S(a[i].asset_tag), name:nm, serial:S(a[i].serial_number)});
  var st = S(a[i].install_status); if(st!="6" && st!="7") pend.push(nm);
}
var f_pending = pend.length ? "Y" : "N";
var f_names = pend.join(", ");
var f_assets_json = js(list);
var f_evt_s9 = evt("Step 9 - Fetch assigned assets", "ServiceNow", "SUCCESS", a.length+" asset(s)"+(pend.length ? "; pending: "+f_names : "; all returned"));''', r=r),
           ["f_pending", "f_names", "f_assets_json", "f_evt_s9"])
    f.log("ARC_Log_Step_9", "f_evt_s9")
    f.wexec("WE_Intune_Ops_Refresh", "WF_W2_D01_Intune_Ops_Refresh.psw")
    r = f.arc("ARC_Intune_Device_States", "GET", "f_url_dev", "sim")
    f.mjsv("MJSV_Cross_Check", T('''
var d = ok(<<r>>_status) ? (pj(<<r>>_body).items||[]) : null, parts = [], ops = pj(g("Intune_Ops")), oc = [];
if(d){ for(var i=0;i<d.length;i++) parts.push(S(d[i].deviceName)+": "+S(d[i].managementState)+" / "+S(d[i].onlineStatus)); }
for(var k in ops) oc.push(S(ops[k].action)+" "+S(ops[k].device)+" "+S(ops[k].status));
var f_evt_x = d ? evt("Intune - Device state cross-check", "Intune", "INFO", parts.join("; ")+(oc.length ? " | commands (re-read): "+oc.join(", ") : ""))
  : evt("Intune - Device state cross-check", "Intune", "FAILED", "", "HTTP "+code(<<r>>_status));''', r=r), ["f_evt_x"])
    f.log("ARC_Log_Cross_Check", "f_evt_x")
    gp = Guard(f, "FR_Devices_Pending", "f_pending", 0, 3)
    gp.yes()
    f.mjsv("MJSV_Prep_Pending_Context", 'var f_ctx_pd = js({Device_Handover_Status:"PENDING", Pending_Devices:f_names});\nvar f_ctxu_pd = ctxurl();',
           ["f_ctx_pd", "f_ctxu_pd"])
    f.patch_ctx("ARC_Patch_Pending", "f_ctx_pd", "f_ctxu_pd")
    f.email("WE_Send_T4", "T4_DEVICE_HANDOVER_PENDING", "T4_Sent_For", once_value_field="f_names")
    sn_note_steps(f, "Pending", '"Pending Device Handover: "+f_names+"."')
    outcome_t(f, "Halted", '"HALTED_DEVICE"')
    gp.no()
    f.mjsv("MJSV_Prep_Returned_Context", 'var f_ctx_rt = js({Device_Handover_Status:"RETURNED", Pending_Devices:""});\nvar f_ctxu_rt = ctxurl();',
           ["f_ctx_rt", "f_ctxu_rt"])
    f.patch_ctx("ARC_Patch_Returned", "f_ctx_rt", "f_ctxu_rt")
    sn_note_steps(f, "Returned", '"IT Devices Verified as Returned."')
    f.mjsv("MJSV_HITL_3", '''
var f_evt_h3 = evt("HITL #3 - Physical device inspection sign-off", "ServiceNow", "INFO", "Approval to be requested in ServiceNow for the IT Asset Admin", null, "HITL_3");''',
           ["f_evt_h3"])
    f.log("ARC_Log_HITL_3", "f_evt_h3")
    outcome_t(f, "HITL_3", '"HITL_3"', '{assets:pj(f_assets_json), intune_commands:pj(g("Intune_Ops")), '
              'checklist:["Laptop condition","Charger & accessories","ID badge returned","No pending damage deductions"]}')
    return f.finish()


def w2_s4():
    f = Flow("WF_W2_S4_Identity_Final", "Step 10: on-prem AD deactivation (verified) and Entra read-back; HITL #4",
             note("Workflow 2, Step 10 (On-prem AD and identity verification)",
                  "Runs the AD deactivation (WF_W2_I01_AD_Deactivate: disable, remove groups, move OU, read back),\n"
                  "verifies by read-back that Entra sign-in is blocked, writes the result on the ticket and opens the\n"
                  "pre-settlement review (HITL #4, ServiceNow approval).",
                  "outcome HITL_4; identity track on the case."), WF2, "W2_S4_Identity_Final")
    f.wexec("WE_AD_Deactivate", "WF_W2_I01_AD_Deactivate.psw")
    f.mjsv("MJSV_Prep_Identity", 'var f_url_rb = base("P_Entra_URL")+"/v1/apps/entra/accounts/"+enc(g("Entra_Account_ID"));', ["f_url_rb"])
    r = f.arc("ARC_Entra_Read_Back", "GET", "f_url_rb", "sim")
    f.mjsv("MJSV_Check_Read_Back", T('''
if(!ok(<<r>>_status)) fail("Entra - Verify containment (read-back)", <<r>>_status, <<r>>_body);
var a = pj(<<r>>_body), blocked = (a.sign_in_allowed===false);
var cov = g("AD_Coverage")||"NOT_CONFIGURED", acc = pj(g("AD_Summary")), parts = [];
if(acc instanceof Array){ for(var i=0;i<acc.length;i++) parts.push(acc[i].sam+" ("+acc[i].account_type+") disabled, groups removed, moved to Disabled Users OU"); } else acc = [];
var adt = (cov=="NOT_CONFIGURED") ? "AD deactivation: NOT_CONFIGURED (no AD system in scope)."
  : (parts.length ? "AD deactivation verified: "+parts.join("; ")+"." : "AD: no account found for this worker (coverage COMPLETE).");
var f_evt_rb = evt("Entra - Verify containment (read-back)", "Entra ID", blocked ? "SUCCESS" : "FAILED",
  "sign_in_allowed="+S(a.sign_in_allowed)+" lifecycle="+S(a.lifecycle_state), blocked ? null : "Entra read-back does not show sign-in blocked");
var f_ctx_id = js({Identity_Verified:blocked, AD_Coverage:cov});
var f_ctxu_id = ctxurl();
var f_id_note = adt+" "+(blocked ? "Entra sign-in verified blocked." : "WARNING: Entra read-back does not show sign-in blocked.");
var f_sign_in = S(a.sign_in_allowed), f_cov = cov;
var f_id_track = (cov=="NOT_CONFIGURED") ? "VERIFIED_AD_NOT_CONFIGURED" : (blocked ? "AD_DISABLED_VERIFIED" : "AD_DISABLED_ENTRA_NOT_VERIFIED");''', r=r),
           ["f_evt_rb", "f_ctx_id", "f_ctxu_id", "f_id_note", "f_sign_in", "f_cov", "f_id_track"])
    f.log("ARC_Log_Read_Back", "f_evt_rb")
    f.patch_ctx("ARC_Patch_Identity", "f_ctx_id", "f_ctxu_id")
    sn_note_steps(f, "Identity", "f_id_note")
    f.mjsv("MJSV_HITL_4", '''
var f_evt_h4 = evt("HITL #4 - Pre-settlement HR & payroll clearance", "ServiceNow", "INFO", "Approval to be requested in ServiceNow for HR / Payroll Officer", null, "HITL_4");''',
           ["f_evt_h4"])
    f.log("ARC_Log_HITL_4", "f_evt_h4")
    outcome_t(f, "HITL_4", '"HITL_4"', '{entra_sign_in_allowed:(f_sign_in=="true"), ad_coverage:f_cov, ad_accounts:pj(g("AD_Summary")), '
              'security_summary:pj(g("Security_Summary")), device_handover:(g("Device_Handover_Status")||null), clearance_id:(g("Clearance_ID")||null)}',
              "{identity:f_id_track}")
    return f.finish()


def w2_s5():
    f = Flow("WF_W2_S5_Settlement", "Step 11: final settlement - payroll input end, pay the remaining amount, verify, T5",
             note("Workflow 2, Step 11 (Final settlement)",
                  "Reads the final-pay summary and the clearance's next actions from Payroll. Clearance asks for it:\n"
                  "submits the payroll-input-end requests for review. Ready: submits the remaining amount ('Pay\n"
                  "Remaining Amount'). Partner reported completion: AutomationEdge verifies the payment, reads the\n"
                  "summary back, sends T5 (once) and writes the work note. Waits are re-checked automatically.",
                  "outcome NEXT, HALTED_PAYMENT_VERIFICATION or HALTED_FINANCE.",
                  "Runs only after HITL 3 and HITL 4 are approved (decision C4). The payroll reviewers and the payroll\n"
                  "partner act in the Payroll portal."), WF2, "W2_S5_Settlement")
    f.mjsv("MJSV_Prep_Final_Pay_Summary",
           'var f_url_fps = base("P_Payroll_URL")+"/v1/finance/workers/"+enc(EMP)+"/final-pay-summary";', ["f_url_fps"])
    r = f.arc("ARC_Payroll_Final_Pay_Summary", "GET", "f_url_fps", "sim")
    f.mjsv("MJSV_Check_Final_Pay", T('''
if(!ok(<<r>>_status)) fail("Step 11 - Check final payment status", <<r>>_status, <<r>>_body);
var d = pj(<<r>>_body), stg = S(d.payment_stage);
var amt = parseFloat(S(d.settlement_amount)||"0");
var amount = S(d.currency)+" "+amt.toFixed(2).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ",");
var f_paid = (S(d.final_payment_status)=="PAID") ? "Y" : "N";
var f_clr = S(d.clearance_id)||g("Clearance_ID");
var f_txn = S(d.payment_transaction_id);
var f_blocked = S(d.blocked_reason)||stg;
var f_stage = stg;
var c = {Final_Payment_Status:S(d.final_payment_status), Pending_Amount:amount, Clearance_ID:f_clr};
if(f_txn!=="") c.Payment_Transaction_ID = f_txn;
var f_ctx_fp = js(c);
var f_ctxu_fp = ctxurl();
var f_url_clr = base("P_Payroll_URL")+"/v1/finance/clearances/"+enc(f_clr||"none");
var f_evt_s11 = evt("Step 11 - Check final payment status", "Payroll", "SUCCESS", S(d.final_payment_status)+" / "+stg+" / pending "+S(d.pending_amount)+" "+S(d.currency));''', r=r),
           ["f_paid", "f_clr", "f_txn", "f_blocked", "f_stage", "f_ctx_fp", "f_ctxu_fp", "f_url_clr", "f_evt_s11"])
    f.log("ARC_Log_Step_11", "f_evt_s11")
    f.patch_ctx("ARC_Patch_Final_Pay", "f_ctx_fp", "f_ctxu_fp")
    r = f.arc("ARC_Payroll_Clearance", "GET", "f_url_clr", "sim")
    f.mjsv("MJSV_Next_Actions", T('''
var cl = ok(<<r>>_status) ? pj(<<r>>_body) : {}, cv = cl.clearance||cl, na = cv.next_actions||[], aw = [];
var has = function(x){ for(var i=0;i<na.length;i++){ if(S(na[i])==x) return true; } return false; };
for(var j=0;j<na.length;j++){ if(S(na[j]).indexOf("AWAIT_APPROVAL:")==0 || S(na[j]).indexOf("RESOLVE_OBLIGATION:")==0) aw.push(S(na[j])); }
var f_branch = (f_paid=="Y") ? "PAID" : (f_stage=="READY_FOR_FINAL_PAY") ? "READY"
  : (has("VERIFY_CLEARANCE")) ? "VERIFY" : (f_stage.indexOf("FINAL_PAY_")==0) ? "WAITPAY"
  : (has("SUBMIT_PAYROLL_INPUT_END_REQUESTS")) ? "SUBMIT" : "BLOCKED";
var f_awaiting = aw.join(", ");
var f_url_pay = base("P_Payroll_URL")+"/v1/finance/clearances/"+enc(f_clr)+"/final-pay";
var f_body_pay = js({execution_id:g("Run_ID"), idempotency_key:CID()+"-final-pay"});
var f_idem_pay = CID()+"-final-pay";
var f_url_ver = base("P_Payroll_URL")+"/v1/finance/clearances/"+enc(f_clr)+"/verify";
var f_body_ver = js({execution_id:g("Run_ID")});
var f_url_sub = base("P_Payroll_URL")+"/v1/finance/clearances/"+enc(f_clr)+"/payroll-input-end-requests/submit";
var f_body_sub = js({execution_id:g("Run_ID"), idempotency_key:CID()+"-input-end"});
var f_idem_sub = CID()+"-input-end";''', r=r),
           ["f_branch", "f_awaiting", "f_url_pay", "f_body_pay", "f_idem_pay", "f_url_ver", "f_body_ver", "f_url_sub", "f_body_sub", "f_idem_sub"])
    f.put("SWC_Payment_Stage", "SwitchCase", c_switch("f_branch", [
        ("PAID", "WE_Send_T5"), ("READY", "ARC_Payroll_Pay_Remaining"), ("VERIFY", "ARC_Payroll_Verify_Payment"),
        ("WAITPAY", "MJSV_Payment_Waiting"), ("SUBMIT", "ARC_Payroll_Submit_Input_End")], "MJSV_Finance_Blocked"))
    swc_col = f.w.col(0)
    f.split_from, f.split_col = "SWC_Payment_Stage", swc_col
    # PAID (verified earlier)
    f.branch(0)
    f.email("WE_Send_T5", "T5_FINAL_PAYMENT_COMPLETED", "T5_Sent", "true")
    sn_note_steps(f, "Paid", '"Final payment completed and verified. Payment_Transaction_ID "+f_txn+"."')
    outcome_t(f, "Paid", '"NEXT"')
    # READY
    f.branch(2)
    r = f.arc("ARC_Payroll_Pay_Remaining", "POST", "f_url_pay", "sim", body_field="f_body_pay", idem_field="f_idem_pay")
    f.mjsv("MJSV_Check_Pay", T('''
if(!ok(<<r>>_status)) fail("Pay Remaining Amount (Payroll portal action, API path)", <<r>>_status, <<r>>_body);
var b = pj(<<r>>_body);
var f_txn_new = S(b.operation_id);
var f_evt_pay = evt("Pay Remaining Amount (Payroll portal action, API path)", "Payroll", "SUCCESS", S(b.status)+" transaction "+f_txn_new);
var f_ctx_txn = js({Payment_Transaction_ID:f_txn_new});
var f_ctxu_txn = ctxurl();''', r=r), ["f_txn_new", "f_evt_pay", "f_ctx_txn", "f_ctxu_txn"])
    f.log("ARC_Log_Pay", "f_evt_pay")
    f.patch_ctx("ARC_Patch_Transaction", "f_ctx_txn", "f_ctxu_txn")
    sn_note_steps(f, "Pay", '"Final pay submitted. Payment_Transaction_ID "+f_txn_new+"; awaiting payroll partner confirmation."')
    outcome_t(f, "Submitted", '"HALTED_PAYMENT_VERIFICATION"')
    # VERIFY (partner reported completion): AE verifies, reads the summary back
    f.branch(4)
    r = f.arc("ARC_Payroll_Verify_Payment", "POST", "f_url_ver", "sim", body_field="f_body_ver")
    r2 = f.arc("ARC_Payroll_Summary_Readback", "GET", "f_url_fps", "sim")
    f.mjsv("MJSV_Verify_Result", T('''
if(!ok(<<r>>_status)) fail("Step 11 - Verify final payment", <<r>>_status, <<r>>_body);
if(!ok(<<r2>>_status)) fail("Step 11 - Final pay summary (read-back)", <<r2>>_status, <<r2>>_body);
var v = pj(<<r>>_body), s = pj(<<r2>>_body), mc = S(v.message_code);
var f_ver_ok = (S(s.final_payment_status)=="PAID") ? "Y" : "N";
var f_txn_v = S(s.payment_transaction_id)||f_txn;
var f_evt_ver = evt("Step 11 - Verify final payment", "Payroll", (f_ver_ok=="Y") ? "SUCCESS" : "HALTED",
  mc+" | read-back: "+S(s.final_payment_status)+" / "+S(s.payment_stage)+" / transaction "+f_txn_v);
var f_ctx_ver = js({Final_Payment_Status:S(s.final_payment_status), Payment_Transaction_ID:f_txn_v});
var f_ctxu_ver = ctxurl();''', r=r, r2=r2), ["f_ver_ok", "f_txn_v", "f_evt_ver", "f_ctx_ver", "f_ctxu_ver"])
    f.log("ARC_Log_Verify", "f_evt_ver")
    f.patch_ctx("ARC_Patch_Verify", "f_ctx_ver", "f_ctxu_ver")
    gv = Guard(f, "FR_Payment_Verified", "f_ver_ok", 4, 6)
    gv.yes()
    f.email("WE_Send_T5_Verified", "T5_FINAL_PAYMENT_COMPLETED", "T5_Sent", "true")
    sn_note_steps(f, "Verified", '"Final payment completed and verified. Payment_Transaction_ID "+f_txn_v+"."')
    outcome_t(f, "Verified", '"NEXT"')
    gv.no()
    outcome_t(f, "Not_Verified", '"HALTED_PAYMENT_VERIFICATION"')
    # WAITPAY
    f.split_from, f.split_col = "SWC_Payment_Stage", swc_col
    f.branch(8)
    f.mjsv("MJSV_Payment_Waiting",
           'var f_evt_wt = evt("Payment verification", "Payroll", "HALTED", f_stage+": waiting for the payroll partner to report completion (Payroll portal)");',
           ["f_evt_wt"])
    f.log("ARC_Log_Waiting", "f_evt_wt")
    outcome_t(f, "Waiting", '"HALTED_PAYMENT_VERIFICATION"')
    # SUBMIT payroll input end
    f.branch(10)
    r = f.arc("ARC_Payroll_Submit_Input_End", "POST", "f_url_sub", "sim", body_field="f_body_sub", idem_field="f_idem_sub")
    f.mjsv("MJSV_Input_End_Result", T('''
var b = pj(<<r>>_body), c = code(<<r>>_status);
if(!ok(<<r>>_status) && c!=409) fail("Payroll - Submit payroll input end requests", <<r>>_status, <<r>>_body);
var f_evt_sub = evt("Payroll - Submit payroll input end requests", "Payroll", ok(<<r>>_status) ? "SUCCESS" : "HALTED",
  S(b.message_code||b.status)+(ok(<<r>>_status) ? " - awaiting the payroll reviewer (Payroll portal)" : ""));''', r=r), ["f_evt_sub"])
    f.log("ARC_Log_Input_End", "f_evt_sub")
    sn_note_steps(f, "Input_End", '"Payroll input end requests submitted for review (Payroll)."')
    outcome_t(f, "Input_End", '"HALTED_FINANCE"')
    # BLOCKED
    f.branch(12)
    f.mjsv("MJSV_Finance_Blocked", 'var f_evt_blk = evt("Finance clearance gate", "Payroll", "HALTED", f_blocked+(f_awaiting!=="" ? " | waiting for: "+f_awaiting : ""));',
           ["f_evt_blk"])
    f.log("ARC_Log_Finance_Gate", "f_evt_blk")
    outcome_t(f, "Blocked", '"HALTED_FINANCE"')
    return f.finish()


def w2_s6():
    f = Flow("WF_W2_S6_Close", "Step 12: PAM closure gate, final Intune read, close the ticket, Workday Completed, T6",
             note("Workflow 2, Step 12 (Close and complete)",
                  "Waits while a shared privileged credential is still exposed (PAM status not final: rotation\n"
                  "verified, declined, none). Re-reads the Intune commands (pending = WAITING_EXTERNAL, recorded on\n"
                  "the ticket - the device is physically returned and sign-in is blocked). Closes the RITM as Closed\n"
                  "Complete (and its request), reads it back, sets Workday COMPLETED and sends T6.",
                  "outcome NEXT (case closed) or HALTED_PAM_ROTATION."), WF2, "W2_S6_Close")
    f.mjsv("MJSV_PAM_Closure_Gate", T('''
var ps = g("PAM_Status"), fin = <<fin>>, isfin = (ps==="");
for(var i=0;i<fin.length;i++){ if(fin[i]==ps) isfin = true; }
var f_pam_wait = isfin ? "N" : "Y";
var f_evt_pamw = evt("Step 12 - Closure waits for CyberArk", "CyberArk", "WAITING",
  "PAM status "+ps+": the shared credential rotation must be verified or declined (HITL #5) first");''', fin=PAM_FINAL_JS), ["f_pam_wait", "f_evt_pamw"])
    gw = Guard(f, "FR_PAM_Wait", "f_pam_wait", 0, 3)
    gw.yes()
    f.log("ARC_Log_PAM_Wait", "f_evt_pamw")
    outcome_t(f, "PAM_Wait", '"HALTED_PAM_ROTATION"', "{}", '{closure:"WAITING_PAM_ROTATION"}')
    gw.no()
    f.wexec("WE_Intune_Ops_Final", "WF_W2_D01_Intune_Ops_Refresh.psw")
    f.mjsv("MJSV_Prep_Close", '''
var ops = pj(g("Intune_Ops")), all = [], pend = L(g("Intune_Pending").split(", ").join("|~|"));
for(var k in ops) all.push(S(ops[k].action)+" "+S(ops[k].device));
var f_evt_iops = !all.length ? evt("Intune - Final device command status", "Intune", "INFO", "No device command recorded for this case")
  : evt("Intune - Final device command status", "Intune", pend.length ? "PENDING" : "SUCCESS", pend.length
    ? "Still waiting for device check-in: "+pend.join(", ")+" (WAITING_EXTERNAL; device was physically returned and sign-in is already blocked, so closure is not held)"
    : "All device commands completed: "+all.join(", "));
var f_ts_c = g("Ticket_Sys_ID")||p("P_Ticket_Sys_ID");
var f_closed = "3";
var f_close_note = "[SupportFlo] Offboarding completed by SupportFlo Demo V1."+(pend.length ? " Device commands still pending check-in at closure: "+pend.join(", ")+" (WAITING_EXTERNAL)." : "");
var f_url_rt = SN+"/api/now/table/"+p("P_SN_Ticket_Table")+"/"+f_ts_c+"?sysparm_fields=number,state,request";''',
           ["f_evt_iops", "f_ts_c", "f_closed", "f_close_note", "f_url_rt"])
    f.log("ARC_Log_Intune_Final", "f_evt_iops")
    f.put("SN_Close_Ticket", "ServiceNow_UpdateRecord",
          c_sn_update("${P_SN_Ticket_Table}", "sys_id", "f_ts_c", [("state", "f_closed"), ("work_notes", "f_close_note")]))
    r = f.arc("ARC_SN_Read_Closed_Ticket", "GET", "f_url_rt", "sn")
    f.mjsv("MJSV_Check_Closed", T('''
if(!ok(<<r>>_status)) fail("Step 12a - Close ticket (Closed Complete)", <<r>>_status, <<r>>_body);
var t = pj(<<r>>_body).result||{};
if(S(t.state)!="3") throw "Step 12a - Close ticket: read-back shows state "+S(t.state)+", expected 3 (Closed Complete)";
var rq = t.request;
var f_req_id = (rq && typeof rq==="object") ? S(rq.value) : S(rq);
var f_req_state = "closed_complete";
var f_evt_12a = evt("Step 12a - Close ticket (Closed Complete)", "ServiceNow", "SUCCESS", S(t.number)+" state "+S(t.state)+" (read-back)");''', r=r),
           ["f_req_id", "f_req_state", "f_evt_12a"])
    f.log("ARC_Log_Step_12a", "f_evt_12a")
    f.put("SN_Close_Request", "ServiceNow_UpdateRecord",
          c_sn_update("sc_request", "sys_id", "f_req_id", [("request_state", "f_req_state"), ("state", "f_closed")]))
    f.mjsv("MJSV_Prep_Workday_Completed", '''
var f_url_wdc = base("P_Workday_URL")+"/v1/workday/exits/"+enc(g("Exit_ID"))+"/offboarding-status";
var f_body_wdc = js({employment_id:g("Employment_ID"), status:"COMPLETED", ticket_number:g("Ticket_Number"), note:"Closed by SupportFlo"});
var f_idem_wdc = CID()+"-wd-completed";
var f_url_wdr = base("P_Workday_URL")+"/v1/workday/offboarding-requests?status=all&employee_id="+enc(EMP);''',
           ["f_url_wdc", "f_body_wdc", "f_idem_wdc", "f_url_wdr"])
    r = f.arc("ARC_Workday_Completed", "PUT", "f_url_wdc", "sim", body_field="f_body_wdc", idem_field="f_idem_wdc")
    r2 = f.arc("ARC_Workday_Status_Readback", "GET", "f_url_wdr", "sim")
    f.mjsv("MJSV_Check_Workday_Completed", T('''
if(!ok(<<r>>_status)) fail("Step 12b - Workday Offboarding_Status = Completed", <<r>>_status, <<r>>_body);
var rows = ok(<<r2>>_status) ? (pj(<<r2>>_body).data||[]) : [], st = "";
for(var i=0;i<rows.length;i++){ if(S(rows[i].exit_id)==g("Exit_ID")) st = S(rows[i].offboarding_status); }
var f_evt_12b = evt("Step 12b - Workday Offboarding_Status = Completed", "Workday", (st=="COMPLETED") ? "SUCCESS" : "FAILED",
  S(pj(<<r>>_body).result_code)+" | read-back: "+(st||"not found"), (st=="COMPLETED") ? null : "Read-back does not show COMPLETED");''', r=r, r2=r2),
           ["f_evt_12b"])
    f.log("ARC_Log_Step_12b", "f_evt_12b")
    f.email("WE_Send_T6", "T6_OFFBOARDING_COMPLETED")
    outcome_t(f, "Closed", '"NEXT"', "{}", '{closure:"CLOSED"}')
    gw.done()
    return f.finish()


ALL = [c04, c05, c06, c07, c09, c11, d01, c12, c13, c14, c15, p01, p02, w2_s1b, w2_s1c, i01, w2_s3, w2_s4, w2_s5, w2_s6]
