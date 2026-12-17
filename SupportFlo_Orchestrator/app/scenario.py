"""Demo scenario controls for the Control Centre (operator actions, clearly labelled as demo shortcuts).

Each shortcut stands in for a human acting in the real system's own UI (the manager approving in ServiceNow, the asset desk
receiving devices, finance reviewers approving in the Payroll portal, the payroll partner confirming payment). The
workflows themselves never use these.
"""
from __future__ import annotations

import uuid

import httpx

from app.clients import CallError, Http, ServiceNow, Systems
from app.config import get_settings

DEMO_PEOPLE = [  # ServiceNow sys_user records the demo needs (emails match Workday)
    {"user_name": "sfdemo.rahul.mehta", "first_name": "Rahul", "last_name": "Mehta", "email": "rahul.mehta@demo-enterprise.example",
     "title": "Senior Manager, IT Operations", "employee_number": "EMP-10482"},
    {"user_name": "sfdemo.anita.desai", "first_name": "Anita", "last_name": "Desai", "email": "anita.desai@demo-enterprise.example",
     "title": "Director, IT Operations", "employee_number": "EMP-20001"},
    {"user_name": "sfdemo.priya.nair", "first_name": "Priya", "last_name": "Nair", "email": "priya.nair@demo-enterprise.example",
     "title": "Manager, IT Operations", "employee_number": "EMP-20002"},
    {"user_name": "sfdemo.hr.partner", "first_name": "HR", "last_name": "Partner", "email": "hr.partner@demo-enterprise.example",
     "title": "HR Business Partner", "employee_number": "HR-0001"},
    # HITL approvers in ServiceNow (AE-only mode, user decision 16 Dec): #3 device inspection, #5 credential rotation
    {"user_name": "sfdemo.it.asset", "first_name": "IT Asset", "last_name": "Admin", "email": "it.asset@demo-enterprise.example",
     "title": "IT Asset Administrator", "employee_number": "IT-0001"},
    {"user_name": "sfdemo.pam.owner", "first_name": "PAM", "last_name": "Owner", "email": "pam.owner@demo-enterprise.example",
     "title": "PAM Owner / Security", "employee_number": "SEC-0001"},
]
DEMO_ASSETS = [  # Rahul's hardware (alm_hardware), tagged SFD-10482-*
    ("SFD-10482-LAPTOP", "Dell Latitude 7450 laptop (CORP-LAP-10482)", "PF4X10482"),
    ("SFD-10482-CHARGER", "Dell 90W USB-C charger", "CHG-10482"),
    ("SFD-10482-MONITOR", "Dell P2723DE monitor", "MON-10482"),
    ("SFD-10482-MOBILE", "Corporate mobile handset", "MOB-10482"),
    ("SFD-10482-BADGE", "Employee ID badge", "BADGE-10482"),
]


def _sn() -> ServiceNow:
    if not get_settings().sn_configured:
        raise RuntimeError("ServiceNow is not configured")
    return ServiceNow()


# ---------------------------------------------------------------- ServiceNow
def sn_setup() -> dict:
    sn, out = _sn(), {"users": [], "assets": []}
    ids = {}
    for p in DEMO_PEOPLE:
        u = sn.q("sys_user", f"user_name={p['user_name']}", "sys_id,user_name", 1)
        if u:
            ids[p["employee_number"]] = u[0]["sys_id"]
            out["users"].append({"user_name": p["user_name"], "created": False})
        else:
            r = sn.create("sys_user", {**p, "active": "true", "notification": "1",
                                       "comments": "SF-DEMO synthetic user for the SupportFlo offboarding demo"})
            ids[p["employee_number"]] = r["sys_id"]
            out["users"].append({"user_name": p["user_name"], "created": True})
    from app.clients import OFFBOARDING_ITEM
    if not sn.q("sc_cat_item", f"name={OFFBOARDING_ITEM}", "sys_id", 1):
        try:
            sn.create("sc_cat_item", {"name": OFFBOARDING_ITEM, "short_description": "SF-DEMO: employee offboarding request "
                                      "(created by the SupportFlo demo setup)", "active": "true"})
            out["catalog_item"] = "created"
        except CallError as e:
            out["catalog_item"] = f"not created ({e.status}); tickets are created without a catalogue item"
    cat = sn.q("cmdb_model_category", "name=Computer", "sys_id", 1)
    for tag, name, serial in DEMO_ASSETS:
        a = sn.q("alm_hardware", f"asset_tag={tag}", "sys_id,install_status", 1)
        data = {"asset_tag": tag, "display_name": name, "serial_number": serial, "assigned_to": ids["EMP-10482"],
                "install_status": "1", "substatus": "", "comments": f"SF-DEMO: {name}"}
        if cat:
            data["model_category"] = cat[0]["sys_id"]
        if a:
            sn.patch("alm_hardware", a[0]["sys_id"], data)
            out["assets"].append({"asset_tag": tag, "created": False, "reset_to": "In use"})
        else:
            sn.create("alm_hardware", data)
            out["assets"].append({"asset_tag": tag, "created": True})
    return out


def sn_status() -> dict:
    sn = _sn()
    users = sn.q("sys_user", "user_nameSTARTSWITHsfdemo.", "user_name,email", 20)
    assets = sn.q("alm_hardware", "asset_tagSTARTSWITHSFD-10482", "asset_tag,display_name,install_status", 20)
    return {"users": users, "assets": assets, "ready": len(users) >= 4 and len(assets) >= len(DEMO_ASSETS)}


def sn_kt_decision(ticket_sys_id: str, decision: str) -> dict:
    """Demo shortcut for the manager acting on the approval in ServiceNow."""
    sn = _sn()
    rows = sn.q("sysapproval_approver", f"sysapproval={ticket_sys_id}", "sys_id,state", 5)
    if not rows:
        raise RuntimeError("No KT approval exists on this ticket yet")
    state = {"approve": "approved", "reject": "rejected", "reset": "requested"}[decision]
    return sn.patch("sysapproval_approver", rows[0]["sys_id"], {"state": state, "comments": f"Manager decision (demo): {state}"})


def sn_devices(returned: bool, only: list[str] | None = None) -> list[dict]:
    """Demo shortcut for the IT asset desk receiving (or re-issuing) Rahul's hardware."""
    sn, out = _sn(), []
    for a in sn.q("alm_hardware", "asset_tagSTARTSWITHSFD-10482", "sys_id,asset_tag", 20):
        if only and a["asset_tag"] not in only:
            continue
        data = {"install_status": "6", "substatus": "available"} if returned else {"install_status": "1", "substatus": ""}
        sn.patch("alm_hardware", a["sys_id"], data)
        out.append({"asset_tag": a["asset_tag"], "install_status": data["install_status"]})
    return out


def sn_hitl_decision(ticket_sys_id: str, checkpoint: int, decision: str) -> dict:
    """TEST TOOLING ONLY (stands in for the approver acting in ServiceNow My Approvals): decide the approval that
    AutomationEdge created on the 'SupportFlo HITL #n' catalog task under the offboarding ticket."""
    sn = _sn()
    tasks = sn.q("sc_task", f"request_item={ticket_sys_id}^short_descriptionSTARTSWITHSupportFlo HITL #{checkpoint} ", "sys_id,number", 5)
    if not tasks:
        raise RuntimeError(f"No HITL #{checkpoint} approval task on this ticket yet")
    rows = sn.q("sysapproval_approver", f"sysapproval={tasks[0]['sys_id']}^state=requested", "sys_id,state", 5)
    if not rows:
        raise RuntimeError(f"HITL #{checkpoint} ({tasks[0]['number']}) has no pending approval")
    state = {"approve": "approved", "reject": "rejected"}[decision]
    return sn.patch("sysapproval_approver", rows[0]["sys_id"], {"state": state, "comments": f"Test approver decision: {state}"})


def sn_close_demo_tickets() -> int:
    sn, n = _sn(), 0
    for t in sn.q(sn.table, "correlation_display=SF-DEMO^active=true", "sys_id", 100):
        sn.close_ticket(t["sys_id"], "Demo reset")
        n += 1
    return n


# ---------------------------------------------------------------- Payroll
def payroll_approve_clearance(employee_id: str) -> dict:
    """Demo shortcut for the finance, payroll and HR reviewers approving in the Payroll portal."""
    s = get_settings()
    sysx = Systems()
    tok = sysx.payroll_client_token("finance-approval-channel", s.payroll_approval_secret)
    h = {"Authorization": f"Bearer {tok}"}
    p = sysx.payroll
    summ = p.call("GET", f"/v1/finance/workers/{employee_id}/final-pay-summary")[1]
    cid = summ.get("clearance_id")
    if not cid:
        raise RuntimeError("No clearance case yet (it opens during security containment)")
    case = p.call("GET", f"/v1/finance/clearances/{cid}")[1]
    done = []
    if "SUBMIT_PAYROLL_INPUT_END_REQUESTS" in case.get("next_actions", []):
        r = p.call("POST", f"/v1/finance/clearances/{cid}/payroll-input-end-requests/submit",
                   headers={"Idempotency-Key": uuid.uuid4().hex})[1]
        _decide(p, h, r["approval"]["approval_id"], "REV-PAY-01")
        done.append("PAYROLL_INPUT_END")
    for o in p.call("GET", f"/v1/finance/clearances/{cid}/obligations")[1]["items"]:
        if o["status"] in ("OPEN", "UNDER_REVIEW"):
            rt = "CONFIRMED_REFERENCE" if o["direction"] == "REFERENCE_ONLY" else "SETTLED_SEPARATELY"
            p.call("POST", f"/v1/finance/obligations/{o['obligation_ref']}/resolve", headers={**h, "Idempotency-Key": uuid.uuid4().hex},
                   json={"reviewer_id": "REV-FIN-01", "resolution_type": rt, "resolution_ref": f"EVID-{o['obligation_ref']}"})
            done.append(f"resolved {o['obligation_ref']}")
    for typ, rv in (("PAYROLL_CLEARANCE", "REV-PAY-01"), ("FINANCE_CLEARANCE", "REV-FIN-01"), ("HR_CLEARANCE", "REV-HR-01")):
        items = p.call("GET", "/v1/finance/approvals", params={"clearance_id": cid, "status": "PENDING"})[1]["items"]
        a = next((i for i in items if i["approval_type"] == typ), None)
        if a:
            _decide(p, h, a["approval_id"], rv)
            done.append(typ)
    return {"clearance_id": cid, "actions": done, "status": p.call("GET", f"/v1/finance/clearances/{cid}")[1]["status"]}


def _decide(p: Http, h: dict, approval_id: str, reviewer: str) -> None:
    p.call("POST", f"/v1/finance/approvals/{approval_id}/decision", headers={**h, "Idempotency-Key": uuid.uuid4().hex},
           json={"decision": "APPROVE", "reviewer_id": reviewer})


def payroll_complete_payment(employee_id: str) -> dict:
    """Demo shortcut for the payroll partner confirming the payment, followed by the independent verification read-back."""
    s = get_settings()
    p = Systems().payroll
    summ = p.call("GET", f"/v1/finance/workers/{employee_id}/final-pay-summary")[1]
    op, cid = summ.get("payment_transaction_id"), summ.get("clearance_id")
    if not op:
        raise RuntimeError("Final pay has not been submitted yet")
    adm = {"X-Admin-Key": s.payroll_admin_key, "Authorization": ""}
    if summ.get("processing_status") not in ("COMPLETION_REPORTED", "VERIFIED"):
        p.call("POST", f"/_admin/processing/{op}/advance", headers=adm, json={"state": "COMPLETED", "deliver_callback": True})
    if s.ae_only:  # the independent verification is an AutomationEdge step (W2_S5), not part of the partner's action
        return {"transaction": op, "verification": "left to AutomationEdge (W2_S5)"}
    v = p.call("POST", f"/v1/finance/clearances/{cid}/verify", ok=(200, 201, 202, 409))[1]
    return {"transaction": op, "verification": v.get("verification", v)}


# ---------------------------------------------------------------- Intune
def cyberark_unknown_consumer(on: bool) -> dict:
    """Scenario toggle for test T19: an unregistered AppID retrieving the shared monitoring credential."""
    s = get_settings()
    if not s.cyberark_url:
        return {"cyberark": "NOT_CONFIGURED"}
    h = {"X-Admin-Key": s.cyberark_admin_key}
    cur = httpx.get(f"{s.cyberark_url}/_admin/scenario", headers=h, timeout=20)
    cur.raise_for_status()
    r = httpx.put(f"{s.cyberark_url}/_admin/scenario", headers=h, json={**cur.json(), "unknown_consumer": on}, timeout=20)
    r.raise_for_status()
    return r.json()


def intune_set_online(device_id: str, online: bool) -> dict:
    p = Systems().intune
    dev = p.call("GET", f"/v1.0/deviceManagement/managedDevices/{device_id}")[1]
    if (dev.get("onlineStatus", "online") == "online") != online:
        p.call("POST", f"/api/intune/devices/{device_id}/toggle_online", headers={"Authorization": ""})
    if online:
        p.call("POST", f"/api/intune/devices/{device_id}/checkin", headers={"Authorization": ""})
    return p.call("GET", f"/v1.0/deviceManagement/managedDevices/{device_id}")[1]


# ---------------------------------------------------------------- Workday (HR acting in the Workday console)
class _WdConsole:
    def __init__(self):
        self.s = get_settings()
        self.c = httpx.Client(base_url=self.s.workday_url, timeout=60)
        self.csrf = ""

    def login(self, user: str, pw: str):
        if not pw:
            raise RuntimeError(f"Workday console password for {user} is not configured in .env")
        self.c.cookies.clear()
        r = self.c.post("/console/v1/auth/login", json={"username": user, "password": pw})
        r.raise_for_status()
        self.csrf = r.json()["csrf_token"]

    def post(self, path: str, body: dict | None = None) -> httpx.Response:
        return self.c.post(path, json=body or {}, headers={"X-CSRF-Token": self.csrf, "Idempotency-Key": uuid.uuid4().hex})

    def my_task(self, worker_id: str) -> dict | None:
        items = self.c.get("/console/v1/tasks").json().get("data", [])
        return next((t for t in items if t["event"]["subject_worker_id"] == worker_id), None)


def workday_prepare_exit(worker_id: str = "EMP-10482", last_day: str = "2026-12-11", make_effective: bool = True) -> dict:
    """HR partner initiates the resignation, manager and HR approve, then (optionally) the clock passes the effective time."""
    s, wd, steps = get_settings(), _WdConsole(), []
    wd.login("hr.partner", s.wd_hr_partner_pw)
    w = wd.c.get("/console/v1/workers", params={"search": worker_id}).json()["data"][0]
    r = wd.post("/console/v1/terminations", {"worker_wid": w["wid"], "termination_date": last_day, "last_day_of_work": last_day,
                                             "exact_effective_at": f"{last_day}T18:30:00Z", "primary_reason": "TERM_VOLUNTARY_RESIGNATION",
                                             "comment": "Resignation (SupportFlo demo)"})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Workday termination initiation failed: {r.status_code} {r.text[:300]}")
    steps.append("HR partner initiated resignation")
    for user, pw in (("manager.anita", s.wd_manager_pw), ("hr.partner", s.wd_hr_partner_pw), ("hr.partner", s.wd_hr_partner_pw)):
        wd.login(user, pw)
        t = wd.my_task(worker_id)
        if t is None:
            continue
        r = wd.post(f"/console/v1/tasks/{t['step_wid']}/approve", {"comment": "Approved (SupportFlo demo)"})
        r.raise_for_status()
        steps.append(f"{user} approved")
    if make_effective:
        wd.login("scenario.admin", s.wd_scenario_pw)
        now = wd.c.get("/console/v1/admin/clock").json()["logical_now"][:10]
        if now <= last_day:
            r = wd.post("/console/v1/admin/clock/advance", {"duration": "P3D", "reason": "SupportFlo demo: pass exit effective time"})
            r.raise_for_status()
            steps.append("clock advanced P3D (exit effective)")
    return {"steps": steps}


# ---------------------------------------------------------------- reset everything
def reset_all(store, notice_complete: bool = True) -> dict:
    s = get_settings()
    out: dict = {}

    def attempt(name, fn):
        try:
            out[name] = fn() or "ok"
        except Exception as e:  # noqa: BLE001 - report per system
            out[name] = f"FAILED: {e}"

    def wd():
        with httpx.Client(base_url=s.workday_url, timeout=60) as c:
            r = c.post("/console/v1/auth/login", json={"username": "scenario.admin", "password": s.wd_scenario_pw})
            r.raise_for_status()
            h = {"X-CSRF-Token": r.json()["csrf_token"]}
            tok = c.post("/console/v1/admin/reset", json={}, headers={**h, "Idempotency-Key": uuid.uuid4().hex}).json()["confirm_token"]
            r = c.post("/console/v1/admin/reset", json={"confirm_token": tok, "fixture_id": "planned-manager-v1"},
                       headers={**h, "Idempotency-Key": uuid.uuid4().hex})
            r.raise_for_status()
            return "re-seeded planned-manager-v1"

    attempt("workday", wd)
    attempt("workday_exit", lambda: workday_prepare_exit(make_effective=notice_complete))
    attempt("entra", lambda: httpx.post(f"{s.entra_url}/_admin/scenarios/reset", json={"force": True},
                                        headers={"X-Admin-Api-Key": s.entra_admin_key}, timeout=60).raise_for_status() and "reset")
    attempt("m365_purview", lambda: httpx.post(f"{s.m365_url}/_admin/reset", headers={"X-Admin-Key": s.m365_admin_key},
                                               timeout=60).raise_for_status() and "reset")
    attempt("intune", lambda: httpx.post(f"{s.intune_url}/api/intune/reset_test_data", timeout=60).raise_for_status() and "reset")
    attempt("payroll", lambda: httpx.post(f"{s.payroll_url}/_admin/reset", headers={"X-Admin-Key": s.payroll_admin_key},
                                          timeout=60).raise_for_status() and "reset")
    if s.ad_url:
        attempt("active_directory", lambda: httpx.post(f"{s.ad_url}/api/ad/reset_test_data", timeout=60).raise_for_status() and "reset")
    if s.cyberark_url:
        attempt("cyberark", lambda: httpx.post(f"{s.cyberark_url}/_admin/reset", headers={"X-Admin-Key": s.cyberark_admin_key},
                                               timeout=60).raise_for_status() and "reset")
    if s.sn_configured:
        attempt("servicenow", lambda: f"closed {sn_close_demo_tickets()} demo ticket(s); assets reset: {len(sn_setup()['assets'])}")
    store.wipe()
    out["orchestrator"] = "cases, events, HITL tasks and inbox cleared"
    return out
