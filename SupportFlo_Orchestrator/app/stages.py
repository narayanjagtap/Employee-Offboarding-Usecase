"""The nine Demo V1 stages, implemented for the Python **test executor**.

The AutomationEdge stage workflows implement the same stages, step names and outcomes; this executor exists so the
orchestrator and Control Centre can be exercised end to end before (and independently of) the AE build. Every event it
emits is labelled executor=python.

Outcomes: NEXT, HITL_1..HITL_5, WAITING_NOTICE_PERIOD, HALTED_KT, HALTED_DEVICE, HALTED_FINANCE,
HALTED_PAYMENT_VERIFICATION, HALTED_PAM_CONSUMERS, HALTED_PAM_ROTATION, FAILED.

The CyberArk stages (8b, 8c) are in app/pam.py; they have no AutomationEdge workflow yet, so they always run here.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Callable

from app import mailer, pam, templates
from app.clients import CallError, Systems

WF1, WF2 = "Workflow 1 - Intake, Ticket & KT", "Workflow 2 - Revocation, Assets & Settlement"

STAGES: dict[str, dict] = {
    "W1_S1_Intake_Ticket": {"workflow": WF1, "title": "Intake, notice filter & ticket", "steps": "1-3"},
    "W1_S2_KT_Initiation": {"workflow": WF1, "title": "Ticket details & KT initiation", "steps": "4-5"},
    "W1_S3_KT_Approval_Request": {"workflow": WF1, "title": "Manager KT approval request", "steps": "6"},
    "W2_S1_Security_Containment": {"workflow": WF2, "title": "Security containment (Entra, M365, Purview, Intune, CyberArk)", "steps": "8"},
    "W2_S1b_PAM_Credentials": {"workflow": WF2, "title": "CyberArk shared credential consumers & rotation approval", "steps": "8b"},
    "W2_S1c_PAM_Rotate": {"workflow": WF2, "title": "CyberArk approved rotation & verification", "steps": "8c"},
    "W2_S2_KT_Check": {"workflow": WF2, "title": "KT approval check", "steps": "7"},
    "W2_S3_Device_Handover": {"workflow": WF2, "title": "Device handover check", "steps": "9"},
    "W2_S4_Identity_Final": {"workflow": WF2, "title": "On-prem AD & identity verification", "steps": "10"},
    "W2_S5_Settlement": {"workflow": WF2, "title": "Final settlement (Payroll)", "steps": "11"},
    "W2_S6_Close": {"workflow": WF2, "title": "Close ticket, Workday status & completion", "steps": "12"},
}

# stages with no AutomationEdge workflow yet: the orchestrator runs them itself in ae_staged mode
PYTHON_NATIVE_STAGES = {"W2_S1b_PAM_Credentials", "W2_S1c_PAM_Rotate"}

HITL_DEFS = {
    1: {"title": "Post-ticket creation review", "role": "HR / IT Coordinator", "resume": "W1_S2_KT_Initiation"},
    2: {"title": "KT sessions scheduled / acknowledged", "role": "HR / Coordinator", "resume": "W1_S3_KT_Approval_Request"},
    3: {"title": "Physical device inspection sign-off", "role": "IT Asset Admin", "resume": "W2_S5_Settlement"},
    4: {"title": "Pre-settlement HR & payroll clearance", "role": "HR / Payroll Officer", "resume": "W2_S5_Settlement"},
    5: {"title": "Shared privileged credential rotation (S3)", "role": "PAM Owner / Security", "resume": "W2_S1c_PAM_Rotate"},
}


class StageFailed(Exception):
    pass


class StageCtx:
    def __init__(self, store, systems: Systems, case: dict, run: dict, stage: str):
        self.store, self.sys, self.case, self.run, self.stage = store, systems, case, run, stage
        self.c: dict = dict(case["context"])
        self.workflow = STAGES[stage]["workflow"]

    # ------------------------------------------------------------ logging / context
    def event(self, step: str, status: str, detail: str = "", system: str | None = None, error: str | None = None,
              data: Any = None, hitl: str | None = None) -> None:
        self.store.add_event({"case_id": self.case["case_id"], "run_id": self.run["run_id"], "workflow": self.workflow,
                              "stage": self.stage, "step": step, "system": system, "hitl_stage": hitl, "status": status,
                              "detail": detail, "error": error, "employee_id": self.c.get("Employee_ID"),
                              "ticket_number": self.c.get("Ticket_Number"), "data": data})

    def set(self, **kv) -> None:
        self.c.update(kv)
        self.case = self.store.update_case(self.case["case_id"], context=kv)

    def step(self, name: str, system: str | None, fn: Callable[[], Any], *, critical: bool = True, ok_detail: Callable[[Any], str] | None = None):
        """Try/Catch wrapper: one structured event per step (the prompt's audit-log contract)."""
        self.set(Current_Step=name)
        t0 = time.monotonic()
        try:
            res = fn()
        except CallError as e:
            self.event(name, "FAILED", system=system, error=str(e), data={"http_status": e.status, "code": e.code})
            if critical:
                raise StageFailed(f"{name}: {e}") from e
            return None
        except StageFailed:
            raise
        except Exception as e:  # noqa: BLE001 - every step is wrapped, as the prompt requires
            self.event(name, "FAILED", system=system, error=f"{type(e).__name__}: {e}")
            if critical:
                raise StageFailed(f"{name}: {e}") from e
            return None
        self.event(name, "SUCCESS", ok_detail(res) if ok_detail else "", system=system,
                   data={"ms": int((time.monotonic() - t0) * 1000)})
        return res

    def values(self) -> dict:
        return {**self.c}

    def email(self, template_id: str) -> None:
        mail = templates.render(template_id, self.values())
        self.step(f"Send email {template_id.split('_')[0]} ({template_id[3:].replace('_', ' ').title()})", "SMTP",
                  lambda: mailer.send(self.store, self.case["case_id"], mail),
                  ok_detail=lambda _: f"To {', '.join(mail['to'])}" + (f"; CC {', '.join(mail['cc'])}" if mail["cc"] else ""))

    def note(self, text: str, critical: bool = False) -> None:
        sys_id = self.c.get("Ticket_Sys_ID")
        if not sys_id or self.sys.sn is None:
            self.event("ServiceNow work note", "SKIPPED", "No ticket / ServiceNow not configured", "ServiceNow")
            return
        self.step("ServiceNow work note", "ServiceNow", lambda: self.sys.sn.work_note(sys_id, f"[SupportFlo] {text}"),
                  critical=critical, ok_detail=lambda _: text[:160])

    def hitl(self, n: int, payload: dict) -> dict:
        d = HITL_DEFS[n]
        self.event(f"HITL #{n} - {d['title']}", "WAITING", f"Review task created for {d['role']}", "Control Centre", hitl=f"HITL_{n}")
        return {"outcome": f"HITL_{n}", "hitl": {"checkpoint": n, "title": d["title"], "role": d["role"],
                                                 "resume_stage": d["resume"], "payload": payload}}

    def require_sn(self):
        if self.sys.sn is None:
            raise StageFailed("ServiceNow is not configured (SN_BASE_URL / SN_USERNAME / SN_PASSWORD).")
        return self.sys.sn

    def envelope(self, task: str) -> dict:
        return {"case_id": self.case["case_id"], "task_id": task, "execution_id": f"{self.run['run_id']}-{task}",
                "idempotency_key": f"{self.case['case_id']}-{task}"[:160], "plan_revision": 1}


# ================================================================== Workflow 1
def w1_s1_intake_ticket(x: StageCtx) -> dict:
    s = x.sys

    def fetch():
        rows = s.workday_requests("all", x.c["Employee_ID"])
        row = next((r for r in rows if r["exit_id"] == x.c["Exit_ID"]), None)
        if row is None:
            raise StageFailed(f"Workday exit {x.c['Exit_ID']} is not approved or not found")
        return row

    r = x.step("Step 1 - Fetch offboarding request", "Workday", fetch,
               ok_detail=lambda r: f"{r['employee_name']} | exit {r['exit_status']} | last day {r['last_working_day']}")
    x.set(**context_from_workday(r))

    if not r["notice_period_completed"]:
        x.event("Step 2 - Notice period filter", "HALTED", f"Notice period not complete (exit {r['exit_status']}); "
                "record will be re-evaluated (decision C2)", "Workday")
        if not x.c.get("T1_Sent"):
            x.email("T1_NOTICE_PERIOD_INCOMPLETE")
            x.set(T1_Sent=True)
        return {"outcome": "WAITING_NOTICE_PERIOD"}
    x.event("Step 2 - Notice period filter", "SUCCESS", "Notice period completed (exit effective)", "Workday")

    sn = x.require_sn()
    existing = x.step("Step 3a - Duplicate ticket check", "ServiceNow", lambda: sn.open_ticket_for(x.case["case_id"]),
                      ok_detail=lambda t: f"Existing open ticket {t['number']}" if t else "No open ticket")
    if existing:
        ticket = existing
    else:
        caller = sn.user_by_email(x.c["Employee_Email"]) if x.c.get("Employee_Email") else None
        desc = "\n".join(f"{k}: {x.c.get(k, '')}" for k in (
            "Employee_ID", "Employee_Name", "Department", "Designation", "Last_Working_Day", "Manager_Name",
            "Manager_Email", "New_Employee_Name", "New_Employee_Email", "Personal_Email", "Exit_ID", "Approval_Ref"))
        ticket = x.step("Step 3b - Create offboarding ticket", "ServiceNow", lambda: sn.create_ticket(
            f"Employee offboarding - {x.c['Employee_Name']} ({x.c['Employee_ID']})", desc, x.case["case_id"],
            caller["sys_id"] if caller else None, "[SupportFlo] Offboarding ticket created by SupportFlo Demo V1 (Workflow 1, Step 3)."),
            ok_detail=lambda t: f"Created {t['number']} ({sn.table})")
    x.set(Ticket_Number=ticket["number"], Ticket_Sys_ID=ticket["sys_id"])
    x.store.update_case(x.case["case_id"], ticket_number=ticket["number"], ticket_sys_id=ticket["sys_id"])
    x.step("Update Workday offboarding status", "Workday",
           lambda: s.workday_set_status(x.c["Exit_ID"], x.c["Employment_ID"], "IN_PROGRESS", ticket["number"], "Ticket created"),
           critical=False, ok_detail=lambda _: "IN_PROGRESS")
    return x.hitl(1, {"ticket_number": ticket["number"], "ticket_sys_id": ticket["sys_id"],
                      "ticket_url": f"{x.sys.s.sn_url}/nav_to.do?uri={sn.table}.do?sys_id={ticket['sys_id']}",
                      "employee": {k: x.c.get(k) for k in ("Employee_ID", "Employee_Name", "Department", "Last_Working_Day",
                                                           "Manager_Email", "New_Employee_Email", "Personal_Email")}})


def w1_s2_kt_initiation(x: StageCtx) -> dict:
    sn = x.require_sn()
    t = x.step("Step 4 - Fetch ticket details", "ServiceNow", lambda: sn.get(sn.table, x.c["Ticket_Sys_ID"]),
               ok_detail=lambda t: f"{t['number']} (state {t.get('state')})")
    x.set(Ticket_Number=t["number"])
    x.email("T2_KT_INITIATION")
    x.note(f"KT initiation email (Template 2) sent to {x.c.get('Employee_Email')}, {x.c.get('New_Employee_Email')}; "
           f"CC {x.c.get('HR_Email')}, {x.c.get('Manager_Email')}.")
    return x.hitl(2, {"ticket_number": x.c["Ticket_Number"], "employee": x.c.get("Employee_Name"),
                      "new_employee": x.c.get("New_Employee_Name"), "last_working_day": x.c.get("Last_Working_Day")})


def w1_s3_kt_approval_request(x: StageCtx) -> dict:
    sn = x.require_sn()
    existing = sn.q("sysapproval_approver", f"sysapproval={x.c['Ticket_Sys_ID']}", "sys_id,state", 1)
    if existing:
        appr = existing[0]
        x.event("Step 6 - Create manager KT approval", "SUCCESS", f"Approval already exists (state {appr['state']})", "ServiceNow")
    else:
        mgr = x.step("Find manager in ServiceNow", "ServiceNow", lambda: sn.user_by_email(x.c["Manager_Email"]),
                     ok_detail=lambda u: u["name"] if u else "not found")
        if not mgr:
            x.event("Step 6 - Create manager KT approval", "FAILED", system="ServiceNow",
                    error=f"No ServiceNow user with email {x.c['Manager_Email']}. Run the ServiceNow demo setup.")
            raise StageFailed("Manager user missing in ServiceNow")
        appr = x.step("Step 6 - Create manager KT approval", "ServiceNow", lambda: sn.create("sysapproval_approver", {
            "source_table": sn.table, "sysapproval": x.c["Ticket_Sys_ID"],
            "approver": mgr["sys_id"], "state": "requested",
            "comments": f"Please approve Knowledge Transfer completion for {x.c['Employee_Name']} to {x.c.get('New_Employee_Name')}."}),
            ok_detail=lambda a: f"Approval {a['sys_id'][:8]}... requested from {mgr['name']}")
    x.set(KT_Approval_Sys_ID=appr["sys_id"], Ticket_Label="Awaiting KT Approval")
    x.step("Set ticket state - Awaiting KT Approval", "ServiceNow",
           lambda: sn.patch(sn.table, x.c["Ticket_Sys_ID"], {"state": "2", "approval": "requested",
                                                             "work_notes": "[SupportFlo] State: Awaiting KT Approval. "
                                                             "Workflow 1 complete; handed over to Workflow 2."}), critical=False)
    return {"outcome": "NEXT"}


# ================================================================== Workflow 2
def w2_s1_security_containment(x: StageCtx) -> dict:
    """Step 8, design-safe order (C1): runs once the exit is effective and the ticket exists; never waits for KT or HITL."""
    s, emp = x.sys, x.c["Employee_ID"]
    results: dict[str, Any] = {"entra": {}, "m365": {}, "purview": {}, "intune": {}, "finance": {}}

    # ---- Entra ID
    acct = x.step("Entra - Resolve account", "Entra ID",
                  lambda: s.entra.call("GET", "/v1/apps/entra/accounts", params={"worker_id": emp})[1]["items"][0],
                  ok_detail=lambda a: a["user_principal_name"])
    aid, upn = acct["account_id"], acct["user_principal_name"]
    x.set(Entra_Account_ID=aid, Entra_UPN=upn)
    base = f"/v1/apps/entra/accounts/{aid}"
    r = x.step("Entra - Revoke sign-in sessions", "Entra ID", lambda: s.entra.call(
        "POST", f"{base}/revoke-sessions", json={**x.envelope("revoke-sessions"), "expected_owner": upn, "expected_worker_id": emp})[1],
        ok_detail=lambda b: b.get("status", ""))
    results["entra"]["revoke_sessions"] = r and r.get("status")
    r = x.step("Entra - Block sign-in (accountEnabled=false)", "Entra ID", lambda: s.entra.call(
        "POST", f"{base}/disable", json={**x.envelope("disable"), "expected_owner": upn, "expected_worker_id": emp,
                                         "exit_authority_ref": x.c.get("Approval_Ref") or x.c["Exit_ID"]})[1],
        ok_detail=lambda b: b.get("status", ""))
    results["entra"]["disable"] = r and r.get("status")
    ents = s.entra.call("GET", f"{base}/entitlements")[1]["items"]
    removed, blocked = [], []
    for e in [e for e in ents if e.get("status") in ("Active", "Eligible")]:
        name = e.get("role_display_name") or e["entitlement_id"]
        try:
            s.entra.call("POST", f"{base}/entitlements/{e['entitlement_id']}/remove",
                         json={**x.envelope(f"ent-{e['entitlement_id'][:18]}"), "expected_assignment_kind": e.get("assignment_kind"),
                               "justification": f"{emp} offboarding"})
            removed.append(name)
        except CallError as err:
            blocked.append(f"{name} ({err.code or err.status})")
    x.event("Entra - Remove directory roles & PIM assignments", "SUCCESS" if not blocked else "PARTIAL",
            f"Removed {len(removed)}: {', '.join(removed)}" + (f" | Not removed: {', '.join(blocked)}" if blocked else ""), "Entra ID",
            data={"removed": removed, "blocked": blocked})
    results["entra"]["entitlements_removed"], results["entra"]["entitlements_blocked"] = removed, blocked
    methods = s.entra.call("GET", f"{base}/auth-methods")[1]["items"]
    m_removed, m_blocked = [], []
    for m in sorted(methods, key=lambda m: m.get("phone_type") != "alternateMobile"):  # remove secondary factors first
        if m.get("method_type") == "password":
            continue
        try:
            s.entra.call("POST", f"{base}/auth-methods/{m['method_id']}/remove",
                         json={**x.envelope(f"mfa-{m['method_id'][:20]}"), "method_type": m["method_type"]})
            m_removed.append(m["method_type"])
        except CallError as err:
            m_blocked.append(f"{m['method_type']} ({err.code or err.status})")
    x.event("Entra - Revoke MFA methods", "SUCCESS" if not m_blocked else "PARTIAL",
            f"Removed {len(m_removed)}" + (f" | Kept by policy: {', '.join(m_blocked)}" if m_blocked else ""), "Entra ID",
            data={"removed": m_removed, "blocked": m_blocked})
    results["entra"]["mfa_removed"], results["entra"]["mfa_blocked"] = m_removed, m_blocked

    # Group memberships (Graph: DELETE /groups/{id}/members/{id}/$ref). Dynamic groups cannot be edited manually:
    # the simulator returns POLICY_BLOCKED and the membership ends when the attribute rule stops matching.
    def _remove_all(kind: str, list_path: str, id_key: str, name_key: str, remove_path) -> tuple[list, list]:
        done, kept = [], []
        try:
            items = s.entra.call("GET", f"{base}/{list_path}")[1].get("items", [])
        except CallError as err:
            return [], [f"discovery failed ({err.code or err.status})"]
        for it in items:
            try:
                s.entra.call("POST", remove_path(it), json={**x.envelope(f"{kind}-{it[id_key]}"[:60]),
                                                            "expected_owner": upn, "expected_worker_id": emp,
                                                            "justification": f"{emp} offboarding"})
                done.append(it.get(name_key) or it[id_key])
            except CallError as err:
                kept.append(f"{it.get(name_key) or it[id_key]} ({err.code or err.status})")
        return done, kept

    g_done, g_kept = _remove_all("grp", "groups", "group_id", "display_name",
                                 lambda g: f"{base}/groups/{g['group_id']}/remove")
    x.event("Entra - Remove group memberships", "SUCCESS" if not g_kept else "PARTIAL",
            f"Removed {len(g_done)}: {', '.join(g_done)}" + (f" | Not removed: {', '.join(g_kept)}" if g_kept else ""),
            "Entra ID", data={"removed": g_done, "blocked": g_kept})
    a_done, a_kept = _remove_all("app", "app-assignments", "assignment_id", "resource_display_name",
                                 lambda a: f"{base}/app-assignments/{a['assignment_id']}/remove")
    x.event("Entra - Remove enterprise app (SSO) assignments", "SUCCESS" if not a_kept else "PARTIAL",
            f"Removed {len(a_done)}: {', '.join(a_done)}. Removes SSO assignment in Entra only; local accounts inside "
            "those applications are out of Demo V1 scope (coverage gap)" + (f" | Not removed: {', '.join(a_kept)}" if a_kept else ""),
            "Entra ID", data={"removed": a_done, "blocked": a_kept})
    results["entra"].update(groups_removed=g_done, groups_blocked=g_kept, apps_removed=a_done, apps_blocked=a_kept)

    # Guests sponsored by the leaver (activities 19/64): hand sponsorship to the successor; the guest's own access is
    # not the leaver's and is not disabled here.
    succ = x.c.get("New_Employee_ID") or x.c.get("Manager_ID")
    try:
        guests = s.entra.call("GET", f"{base}/sponsored-guests")[1].get("items", [])
    except CallError:
        guests = []
    moved = []
    for gst in guests:
        r = x.step(f"Entra - Move sponsor of guest {gst.get('user_principal_name', gst['account_id'])}", "Entra ID",
                   lambda gst=gst: s.entra.call("POST", f"/v1/apps/entra/accounts/{gst['account_id']}/sponsors",
                                                json={**x.envelope(f"sponsor-{gst['account_id']}"[:60]),
                                                      "successor_worker_id": succ, "replace_sponsor_worker_id": emp})[1],
                   critical=False, ok_detail=lambda b: f"{b.get('status', '')} -> {succ}")
        if r:
            moved.append(gst.get("user_principal_name", gst["account_id"]))
    results["entra"]["guest_sponsors_moved"] = moved

    # ---- Purview + M365
    holds = x.step("Purview - Check legal holds", "Purview", lambda: s.m365.call("GET", f"/v1/purview/workers/{emp}/holds")[1],
                   ok_detail=lambda h: "Active hold: " + ", ".join(i["hold_id"] for i in h["holds"]) if h["has_active_hold"] else "No active hold")
    results["purview"]["holds"] = [h["hold_id"] for h in holds["holds"]] if holds else []
    fp = s.m365.call("GET", f"/v1/m365/workers/{emp}/footprint")[1]
    ops = []
    for res in [r for r in fp["resources"] if r["kind"] in ("MAILBOX", "ONEDRIVE")]:
        b = x.step(f"Purview - Apply retention / preserve {res['kind'].lower()}", "Purview", lambda res=res: s.m365.call(
            "POST", f"/v1/m365/resources/{res['resource_id']}/preserve", headers={"Idempotency-Key": f"{x.case['case_id']}-pres-{res['resource_id']}"},
            json={"expected_worker_id": emp, "policy_ref": "RET-OFFBOARDING-7Y", "execution_id": x.run["run_id"]})[1],
            ok_detail=lambda b: f"{b.get('result_code')} op {b.get('operation_id')}")
        if b and b.get("operation_id"):
            ops.append(b["operation_id"])
    for op in ops:  # async: poll to completion
        st = {}
        for _ in range(20):
            st = s.m365.call("GET", f"/v1/operations/{op}")[1]
            if st["state"] in ("COMPLETED", "FAILED"):
                break
            time.sleep(0.5)
        x.event("Purview - Preservation operation", "SUCCESS" if st.get("state") == "COMPLETED" else "PENDING",
                f"{op}: {st.get('state')}", "Purview")
    pres = s.m365.call("GET", f"/v1/purview/workers/{emp}/preservation")[1]
    x.event("Purview - Verify preservation (read-back)", "SUCCESS" if pres.get("all_verified") else "PARTIAL",
            ", ".join(f"{r['resource_id']}={r['preservation_state']}" for r in pres["resources"]), "Purview")
    results["purview"]["all_verified"] = pres.get("all_verified")
    for res in [r for r in fp["resources"] if r["kind"] == "MAILBOX"]:
        x.step("M365 - Remove mailbox delegates & forwarding", "M365", lambda res=res: s.m365.call(
            "POST", f"/v1/m365/mailboxes/{res['resource_id']}/remove-delegation",
            headers={"Idempotency-Key": f"{x.case['case_id']}-deleg-{res['resource_id']}"}, json={"expected_worker_id": emp})[1],
            critical=False, ok_detail=lambda b: b.get("result_code", ""))
    for res in [r for r in fp["resources"] if r["kind"] in ("ONEDRIVE", "TEAM", "SHAREPOINT_SITE", "M365_GROUP")]:
        x.step(f"M365 - Delegate {res['kind'].replace('_', ' ').lower()} to manager", "M365", lambda res=res: s.m365.call(
            "POST", f"/v1/m365/resources/{res['resource_id']}/transfer",
            headers={"Idempotency-Key": f"{x.case['case_id']}-xfer-{res['resource_id']}"},
            json={"expected_worker_id": emp, "successor_worker_id": x.c.get("Manager_ID"),
                  "approval_ref": x.c.get("Approval_Ref") or x.c["Exit_ID"]})[1],
            critical=False, ok_detail=lambda b: f"{b.get('result_code')} -> {x.c.get('Manager_Name')}")
    if any(r["kind"] == "CALENDAR_EVENT" for r in fp["resources"]):
        # Exchange Remove-CalendarEvents -CancelOrganizedMeetings: the organiser cannot be reassigned in Exchange,
        # so future meetings are cancelled (attendees notified) and the successor creates new series.
        x.step("M365 - Cancel recurring meetings organised by the leaver", "M365", lambda: s.m365.call(
            "POST", f"/v1/m365/workers/{emp}/calendar/cancel-organized-meetings",
            headers={"Idempotency-Key": f"{x.case['case_id']}-cal-cancel"}, json={"expected_worker_id": emp})[1],
            critical=False, ok_detail=lambda b: f"{b.get('result_code')}: {len(b.get('cancelled', []))} cancelled; "
                                                "organiser cannot be reassigned, successor creates new series")
        mt = s.m365.call("GET", f"/v1/m365/workers/{emp}/calendar/organized-meetings")[1]
        items = mt.get("meetings", mt.get("items", []))
        open_ = [m for m in items if m.get("state") != "CANCELLED"]
        x.event("M365 - Verify meetings cancelled (read-back)", "SUCCESS" if not open_ else "PARTIAL",
                f"{len(items) - len(open_)}/{len(items)} cancelled", "M365")
    lic = s.m365.call("GET", f"/v1/m365/workers/{emp}/licenses")[1]
    reclaimed, retained = [], []
    for l in [l for l in lic.get("items", lic.get("licenses", [])) if l.get("state", l.get("status")) in ("ASSIGNED", "ACTIVE")]:
        try:
            s.m365.call("POST", f"/v1/m365/licenses/{l['assignment_id']}/reclaim",
                        headers={"Idempotency-Key": f"{x.case['case_id']}-lic-{l['assignment_id']}"}, json={"expected_worker_id": emp})
            reclaimed.append(l.get("sku") or l["assignment_id"])
        except CallError as err:
            reason = (err.body or {}).get("reason") if isinstance(err.body, dict) else None
            retained.append(f"{l.get('sku') or l['assignment_id']} ({reason or err.code})")
    x.event("M365 - Reclaim licences", "SUCCESS" if not retained else "RETAINED",
            (f"Reclaimed: {', '.join(reclaimed)}. " if reclaimed else "") +
            (f"Retained by policy (decision C3): {', '.join(retained)}" if retained else ""), "M365",
            data={"reclaimed": reclaimed, "retained": retained})
    results["m365"]["licences_reclaimed"], results["m365"]["licences_retained"] = reclaimed, retained

    # ---- Intune (corporate lock; BYOD selective retire, never wipe). Discovery by worker id; every command carries the
    # identity check, the case id and an idempotency key; an offline device stays PENDING (no false success) and its
    # completion arrives by callback, which is only trusted after an independent read of the operation.
    devs = x.step("Intune - Discover devices", "Intune", lambda: intune_devices(x),
                  ok_detail=lambda ds: f"{len(ds)} device(s) by worker id: " + ", ".join(
                      f"{d['deviceName']} ({d.get('managedDeviceOwnerType')}, {d.get('onlineStatus')})" for d in ds))
    ops: dict[str, dict] = dict(x.c.get("Intune_Ops") or {})
    for d in devs:
        action = "remoteLock" if d.get("managedDeviceOwnerType") == "company" else "retire"
        try:
            b = s.intune.call("POST", f"/v1/intune/devices/{d['id']}/commands",
                              headers={"Idempotency-Key": f"{x.case['case_id']}-intune-{d['id']}-{action}"},
                              json={"command": action, "expected_worker_id": emp, "case_id": x.case["case_id"],
                                    "execution_id": x.run["run_id"],
                                    "callbackUrl": f"{s.s.callback_base}/api/callbacks/intune"})[1]
            st = b.get("status", "")
            ops[b["operation_id"]] = {"device": d["deviceName"], "device_id": d["id"], "action": action, "status": st}
            x.event(f"Intune - {action} {d['deviceName']}", "PENDING" if st == "PENDING" else "SUCCESS",
                    (f"{st} - device offline: queued until it checks in; completion comes by callback and is verified by "
                     f"reading operation {b.get('operation_id')}" if st == "PENDING" else f"{st} - {b.get('message', '')[:140]}"),
                    "Intune", data={"operation_id": b.get("operation_id")})
        except CallError as err:
            st = "FAILED"
            x.event(f"Intune - {action} {d['deviceName']}", "FAILED", system="Intune", error=str(err))
        results["intune"][d["deviceName"]] = st
    x.set(Intune_Ops=ops)

    # ---- CyberArk: vault users disabled, PSM sessions ended, direct safe memberships removed, personal credential rotated
    results["cyberark"] = pam.pam_contain(x)

    # ---- Finance: relay the Workday exit to Payroll and open the clearance (finance track starts at T0)
    results["finance"] = open_finance_clearance(x)

    x.set(Security_Summary=results)
    ent = results["entra"]
    x.note("Access revocation complete (Step 8). Entra: sessions revoked, sign-in blocked, "
           f"{len(ent.get('entitlements_removed', []))} directory roles removed, {len(ent.get('mfa_removed', []))} MFA methods removed, {len(ent.get('groups_removed', []))} groups and {len(ent.get('apps_removed', []))} SSO app assignments removed. "
           f"Licences reclaimed: {', '.join(results['m365']['licences_reclaimed']) or 'none'}; "
           f"retained: {', '.join(results['m365']['licences_retained']) or 'none'}. "
           f"Purview holds: {', '.join(results['purview']['holds']) or 'none'}. Intune: "
           + ", ".join(f"{k}={v}" for k, v in results["intune"].items())
           + ". " + _pam_note(results["cyberark"]) + "Corporate email is now inactive; further mail goes to the personal address.")
    return {"outcome": "NEXT", "detail": results}


def _pam_note(r: dict) -> str:
    if r.get("coverage") == "NOT_CONFIGURED":
        return "CyberArk: not configured. "
    if r.get("coverage") == "FAILED" or not r.get("verified", True):
        return "CyberArk: containment NOT verified (see timeline). "
    if not r.get("users"):
        return "CyberArk: no vault user for this worker. "
    return (f"CyberArk: vault user(s) {', '.join(r['users'])} disabled, {r['sessions_terminated']} PSM session(s) terminated, "
            f"{len(r['memberships_removed'])} safe membership(s) removed; personal credential rotation: "
            f"{', '.join(r['personal_rotation']) or 'none'}; shared credential(s) for review: {', '.join(r['shared_exposed']) or 'none'}. ")


def open_finance_clearance(x: StageCtx) -> dict:
    s = x.sys
    if x.c.get("Clearance_ID"):
        return {"clearance_id": x.c["Clearance_ID"]}
    tok = s.payroll_client_token("workday-hr-source", s.s.payroll_hr_source_secret)
    ev = {"event_id": f"evt-{x.c['Exit_ID']}-v{x.c.get('Source_Version', 1)}", "event_type": "TERMINATION_APPROVED",
          "termination_ref": x.c["Exit_ID"], "authority_ref": x.c.get("Approval_Ref") or x.c["Exit_ID"],
          "worker_id": x.c["Employee_ID"], "employment_id": x.c["Employment_ID"], "version": int(x.c.get("Source_Version") or 1),
          "termination_type": "Resignation", "termination_date": str(x.c.get("Last_Working_Day"))[:10]}
    x.step("Payroll - Relay approved exit (HR event)", "Payroll", lambda: s.payroll.call(
        "POST", "/v1/finance/hr-events", json=ev, headers={"Authorization": f"Bearer {tok}"}, ok=(200, 202, 409))[1],
        critical=False, ok_detail=lambda b: b.get("message_code", "") if isinstance(b, dict) else "")
    b = x.step("Payroll - Open finance clearance", "Payroll", lambda: s.payroll.call(
        "POST", "/v1/finance/clearances", headers={"Idempotency-Key": f"{x.case['case_id']}-clearance"},
        json={"worker_id": x.c["Employee_ID"], "employment_id": x.c["Employment_ID"],
              "authority_ref": x.c.get("Approval_Ref") or x.c["Exit_ID"],
              "supportflo_case_id": x.case["case_id"]}, ok=(200, 201))[1],
        critical=False, ok_detail=lambda b: f"{b['clearance']['clearance_id']} {b['clearance']['status']}")
    if b:
        x.set(Clearance_ID=b["clearance"]["clearance_id"])
        return {"clearance_id": b["clearance"]["clearance_id"], "status": b["clearance"]["status"]}
    return {"clearance_id": None}


def w2_s2_kt_check(x: StageCtx) -> dict:
    sn = x.require_sn()
    rows = x.step("Step 7 - Fetch manager KT approval", "ServiceNow",
                  lambda: sn.q("sysapproval_approver", f"sysapproval={x.c['Ticket_Sys_ID']}", "sys_id,state,approver,comments", 5),
                  ok_detail=lambda r: ", ".join(a["state"] for a in r) or "none")
    states = {a["state"] for a in rows or []}
    if "approved" in states:
        x.set(KT_Status="APPROVED")
        x.note("KT Approved by Manager.")
        return {"outcome": "NEXT"}
    state = "rejected" if "rejected" in states else "requested"
    x.set(KT_Status=state.upper())
    if x.c.get("T3_Sent_For") != state:
        x.email("T3_KT_NOT_APPROVED")
        x.set(T3_Sent_For=state)
    x.note(f"Halted - KT Not Approved (approval state: {state}). Re-checked automatically.")
    x.event("KT gate", "HALTED", f"Manager approval is '{state}'. Continuity halted; security containment is not affected (C1).",
            "ServiceNow")
    return {"outcome": "HALTED_KT"}


DEVICE_RETURNED = {"6", "7"}  # alm_hardware install_status: 6 In stock, 7 Retired


def w2_s3_device_handover(x: StageCtx) -> dict:
    sn = x.require_sn()
    tag = f"SFD-{x.c['Employee_ID'].split('-')[-1]}"
    assets = x.step("Step 9 - Fetch assigned assets", "ServiceNow", lambda: sn.q(
        "alm_hardware", f"asset_tagSTARTSWITH{tag}", "sys_id,asset_tag,display_name,comments,install_status,substatus,serial_number", 20),
        ok_detail=lambda a: f"{len(a)} asset(s)")
    if not assets:
        x.event("Device handover check", "FAILED", system="ServiceNow", error=f"No assets tagged {tag}*. Run the ServiceNow demo setup.")
        raise StageFailed("No demo assets in ServiceNow")
    for a in assets:  # friendly name from the demo setup ("SF-DEMO: <name>"), else the asset tag
        a["name"] = (a.get("comments") or "").split("SF-DEMO: ")[-1].strip() or a["asset_tag"]
    pending = [a for a in assets if str(a.get("install_status")) not in DEVICE_RETURNED]
    # cross-check Intune device state and the Step 8 commands (evidence only; physical return is tracked in ServiceNow)
    try:
        devs = intune_devices(x)
        ops = refresh_intune_ops(x)
        x.event("Intune - Device state cross-check", "INFO", "; ".join(
            f"{d['deviceName']}: {d.get('managementState')} / {d.get('onlineStatus', '')}" for d in devs)
            + (" | commands: " + ", ".join(f"{o['action']} {o['device']} {o['status']}" for o in ops.values()) if ops else ""),
            "Intune")
    except CallError as e:
        x.event("Intune - Device state cross-check", "FAILED", system="Intune", error=str(e))
    if pending:
        names = ", ".join(a["name"] for a in pending)
        x.set(Device_Handover_Status="PENDING", Pending_Devices=names)
        if x.c.get("T4_Sent_For") != names:
            x.email("T4_DEVICE_HANDOVER_PENDING")
            x.set(T4_Sent_For=names)
        x.note(f"Pending Device Handover: {names}.")
        return {"outcome": "HALTED_DEVICE"}
    x.set(Device_Handover_Status="RETURNED", Pending_Devices="")
    x.note("IT Devices Verified as Returned.")
    return x.hitl(3, {"assets": [{"asset_tag": a["asset_tag"], "name": a["name"], "serial": a.get("serial_number")}
                                 for a in assets],
                      "checklist": ["Laptop condition", "Charger & accessories", "ID badge returned", "No pending damage deductions"]})


AD_DISABLED_OU = "OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim"


def _ad_deactivate(x: StageCtx) -> dict:
    """Step 10 on the AD simulator: find every account owned by the worker (employeeID or the PAM owner attribute, never
    the name), then disable -> remove groups -> move to the Disabled OU, each idempotent and identity-checked, and verify
    by read-back. A write that reports success but did not change AD is caught here and fails the stage (ATTENTION)."""
    ad, emp, cid = x.sys.ad, x.c["Employee_ID"], x.case["case_id"]
    found = x.step("Step 10 - Discover AD accounts", "Active Directory",
                   lambda: ad.call("GET", "/v1/ad/accounts", params={"worker_id": emp})[1],
                   ok_detail=lambda r: f"{len(r.get('items', []))} account(s): " + ", ".join(
                       f"{a['sAMAccountName']} ({a.get('account_type')}, by {a.get('match_method')})" for a in r.get("items", []))
                   + f" - coverage {r.get('coverage')}")
    accounts = found.get("items", [])
    body = {"expected_worker_id": emp, "exit_authority_ref": x.c.get("Approval_Ref") or x.c["Exit_ID"],
            "case_id": cid, "execution_id": x.run["run_id"]}
    results, problems = [], []
    for a in accounts:
        sam = a["sAMAccountName"]
        for op, label, detail in (
            ("disable", "Disable account", lambda r: f"{r.get('result_code')} - enabled={r.get('account', {}).get('enabled')}"),
            ("remove-groups", "Remove group memberships", lambda r: f"{r.get('result_code')} - removed "
             f"{', '.join(r.get('removed') or []) or 'none'}; kept " + ", ".join(
                 f"{g.get('group')} ({g.get('reason')})" for g in r.get("retained") or []) or "none"),
            ("move", "Move to Disabled Users OU", lambda r: f"{r.get('result_code')} - {r.get('from_ou')} -> {r.get('to_ou')}"),
        ):
            r = x.step(f"AD - {label} {sam}", "Active Directory", lambda op=op, sam=sam: ad.call(
                "POST", f"/v1/ad/accounts/{sam}/{op}", json=body,
                headers={"Idempotency-Key": f"{cid}-ad-{sam}-{op}"})[1], critical=False, ok_detail=detail)
            if r is None:
                problems.append(f"{sam}: {op} failed")
        rb = x.step(f"AD - Verify {sam} (read-back)", "Active Directory",
                    lambda sam=sam: ad.call("GET", f"/v1/ad/accounts/{sam}")[1], critical=False,
                    ok_detail=lambda v: f"enabled={v.get('enabled')} UAC={v.get('userAccountControl')} OU={v.get('ou')} "
                                        f"groups={', '.join(v.get('memberOf') or []) or 'none'}")
        if rb is None:
            problems.append(f"{sam}: read-back failed")
            continue
        extra = [g for g in rb.get("memberOf") or [] if g != rb.get("primaryGroup", "Domain Users")]
        gaps = ([] if rb.get("enabled") is False else ["still enabled"]) + \
               ([] if AD_DISABLED_OU in (rb.get("distinguishedName") or "") or rb.get("ou") == AD_DISABLED_OU else ["not in Disabled OU"]) + \
               ([f"still in {', '.join(extra)}"] if extra else [])
        if gaps:
            problems.append(f"{sam}: {', '.join(gaps)}")
            x.event(f"AD - Read-back mismatch {sam}", "FAILED", system="Active Directory",
                    error=f"AD reported success but read-back shows: {', '.join(gaps)}")
        results.append({"sam": sam, "account_type": a.get("account_type"), "match": a.get("match_method"),
                        "enabled": rb.get("enabled"), "ou": rb.get("ou"), "verified": not gaps})
    x.set(AD_Accounts=", ".join(r["sam"] for r in results), AD_Summary=results)
    if problems:
        x.note(f"AD deactivation NOT verified: {'; '.join(problems)}. Needs attention (retry is safe: every write is idempotent).")
        raise StageFailed("AD deactivation not verified: " + "; ".join(problems))
    coverage = found.get("coverage") or "COMPLETE"
    return {"coverage": coverage, "accounts": results}


def w2_s4_identity_final(x: StageCtx) -> dict:
    if x.sys.ad is None:
        ad = {"coverage": "NOT_CONFIGURED", "accounts": []}
        x.event("Step 10 - Deactivate on-prem AD account", "NOT_CONFIGURED",
                "No Active Directory system configured (P_AD_BASEURL empty): coverage NOT_CONFIGURED. Hybrid identity is "
                "contained via Entra (Step 8); AD sync could re-enable cloud sign-in until AD is disabled - flagged for the reviewer.",
                "Active Directory")
    else:
        ad = _ad_deactivate(x)
    acct = x.step("Entra - Verify containment (read-back)", "Entra ID", lambda: x.sys.entra.call(
        "GET", f"/v1/apps/entra/accounts/{x.c['Entra_Account_ID']}")[1],
        ok_detail=lambda a: f"sign_in_allowed={a.get('sign_in_allowed')} lifecycle={a.get('lifecycle_state')}")
    ok = acct is not None and acct.get("sign_in_allowed") is False
    x.set(Identity_Verified=ok, AD_Coverage=ad["coverage"])
    if ad["coverage"] == "NOT_CONFIGURED":
        ad_text = "AD deactivation: NOT_CONFIGURED (no AD system in scope)."
    else:
        ad_text = ("AD deactivation verified: " + "; ".join(f"{a['sam']} ({a['account_type']}) disabled, groups removed, "
                                                           f"moved to Disabled Users OU" for a in ad["accounts"])
                   if ad["accounts"] else "AD: no account found for this worker (coverage COMPLETE).")
    x.note(f"{ad_text} " + ("Entra sign-in verified blocked." if ok else "WARNING: Entra read-back does not show sign-in blocked."))
    res = x.hitl(4, {"entra_sign_in_allowed": acct.get("sign_in_allowed") if acct else None,
                     "ad_coverage": ad["coverage"], "ad_accounts": ad["accounts"],
                     "security_summary": x.c.get("Security_Summary"),
                     "device_handover": x.c.get("Device_Handover_Status"), "clearance_id": x.c.get("Clearance_ID")})
    if ad["coverage"] != "NOT_CONFIGURED":
        res["tracks"] = {"identity": "AD_DISABLED_VERIFIED" if ok else "AD_DISABLED_ENTRA_NOT_VERIFIED"}
    return res


def w2_s5_settlement(x: StageCtx) -> dict:
    s, emp = x.sys, x.c["Employee_ID"]
    summ = x.step("Step 11 - Check final payment status", "Payroll",
                  lambda: s.payroll.call("GET", f"/v1/finance/workers/{emp}/final-pay-summary")[1],
                  ok_detail=lambda d: f"{d['final_payment_status']} / {d['payment_stage']} / pending {d['pending_amount']} {d['currency']}")
    x.set(Final_Payment_Status=summ["final_payment_status"], Pending_Amount=f"{summ['currency']} {summ['settlement_amount']:,.2f}",
          Clearance_ID=summ.get("clearance_id") or x.c.get("Clearance_ID"))
    if summ["final_payment_status"] == "PAID":
        if not x.c.get("T5_Sent"):
            x.set(Payment_Transaction_ID=summ.get("payment_transaction_id"))
            x.email("T5_FINAL_PAYMENT_COMPLETED")
            x.set(T5_Sent=True)
            x.note(f"Final payment completed and verified. Payment_Transaction_ID {summ.get('payment_transaction_id')}.")
        else:
            x.note("Final Payment Already Completed.")
        return {"outcome": "NEXT"}
    if summ["payment_stage"] == "READY_FOR_FINAL_PAY":
        b = x.step("Pay Remaining Amount (Payroll portal action, API path)", "Payroll", lambda: s.payroll.call(
            "POST", f"/v1/finance/clearances/{summ['clearance_id']}/final-pay",
            headers={"Idempotency-Key": f"{x.case['case_id']}-final-pay"}, json={})[1],
            ok_detail=lambda b: f"{b.get('status')} transaction {b.get('operation_id')}")
        x.set(Payment_Transaction_ID=b.get("operation_id"))
        x.note(f"Final pay submitted. Payment_Transaction_ID {b.get('operation_id')}; awaiting payroll partner confirmation.")
        return {"outcome": "HALTED_PAYMENT_VERIFICATION"}
    if summ["payment_stage"].startswith("FINAL_PAY_"):
        x.set(Payment_Transaction_ID=summ.get("payment_transaction_id"))
        x.event("Payment verification", "HALTED", f"{summ['payment_stage']}: waiting for partner confirmation and verification",
                "Payroll")
        return {"outcome": "HALTED_PAYMENT_VERIFICATION"}
    x.event("Finance clearance gate", "HALTED", summ.get("blocked_reason") or summ["payment_stage"], "Payroll")
    return {"outcome": "HALTED_FINANCE"}


def w2_s6_close(x: StageCtx) -> dict:
    sn, s = x.require_sn(), x.sys
    ps = x.c.get("PAM_Status")
    if ps and ps not in pam.PAM_FINAL:  # a shared privileged credential is still exposed: do not close yet
        x.event("Step 12 - Closure waits for CyberArk", "WAITING",
                f"PAM status {ps}: the shared credential rotation must be verified or declined (HITL #5) first", "CyberArk")
        return {"outcome": "HALTED_PAM_ROTATION"}
    try:  # final independent read of the device commands, recorded on the ticket before it closes
        ops = refresh_intune_ops(x)
        pending = [f"{o['action']} {o['device']}" for o in ops.values() if o["status"] == "PENDING"]
        if ops:
            x.event("Intune - Final device command status", "PENDING" if pending else "SUCCESS",
                    (f"Still waiting for device check-in: {', '.join(pending)} (WAITING_EXTERNAL; device was physically "
                     f"returned and sign-in is already blocked, so closure is not held)" if pending else
                     "All device commands completed: " + ", ".join(f"{o['action']} {o['device']}" for o in ops.values())),
                    "Intune")
            if pending:
                x.note(f"Device commands still pending check-in at closure: {', '.join(pending)}. Tracked as WAITING_EXTERNAL.")
    except CallError as e:
        x.event("Intune - Final device command status", "FAILED", system="Intune", error=str(e))
    def close():
        return sn.close_ticket(x.c["Ticket_Sys_ID"], "Offboarding completed by SupportFlo Demo V1.")
    t = x.step("Step 12a - Close ticket (Closed Complete)", "ServiceNow", close, ok_detail=lambda t: f"{t['number']} state {t['state']}")
    x.step("Step 12b - Workday Offboarding_Status = Completed", "Workday", lambda: s.workday_set_status(
        x.c["Exit_ID"], x.c["Employment_ID"], "COMPLETED", x.c.get("Ticket_Number"), "Closed by SupportFlo"),
        ok_detail=lambda b: b.get("result_code", "COMPLETED"))
    x.email("T6_OFFBOARDING_COMPLETED")
    return {"outcome": "NEXT", "detail": {"ticket_state": t.get("state") if t else None}}


def intune_devices(x: StageCtx) -> list[dict]:
    """Discovery by worker id (canonical); falls back to the Graph-style user path on an older Intune simulator."""
    emp = x.c["Employee_ID"]
    try:
        return x.sys.intune.call("GET", "/v1/intune/devices", params={"worker_id": emp})[1].get("items", [])
    except CallError as e:
        if e.status != 404:
            raise
        return x.sys.intune.call("GET", f"/v1.0/users/usr-{emp.split('-')[-1]}/managedDevices")[1].get("value", [])


def refresh_intune_ops(x: StageCtx) -> dict[str, dict]:
    """Independent read of every Intune operation this case issued."""
    ops = dict(x.c.get("Intune_Ops") or {})
    for op_id, rec in ops.items():
        rec["status"] = x.sys.intune.call("GET", f"/v1/operations/{op_id}")[1].get("status", rec["status"])
    if ops:
        x.set(Intune_Ops=ops)
    return ops


def record_intune_callback(store, body: dict) -> dict:
    """AE-only mode: record the callback as an unverified notice. The orchestrator makes no Intune call; AutomationEdge
    verifies the operation by reading it (W2_S3 cross-check and W2_S6 final read)."""
    op_id = str(body.get("operation_id") or "")
    case = next((c for c in store.cases() if op_id and op_id in ((c.get("context") or {}).get("Intune_Ops") or {})), None)
    if case is None:
        return {"accepted": False, "reason": "UNKNOWN_OPERATION"}
    rec = ((case.get("context") or {}).get("Intune_Ops") or {}).get(op_id) or {}
    store.add_event({"case_id": case["case_id"], "workflow": STAGES["W2_S1_Security_Containment"]["workflow"],
                     "stage": "W2_S1_Security_Containment", "step": f"Intune callback - {rec.get('action', '')} {rec.get('device', '')}".strip(),
                     "system": "Intune", "status": "INFO",
                     "detail": f"Callback reported {body.get('state')} for operation {op_id} (not verified; AutomationEdge verifies by reading the operation)",
                     "employee_id": case["employee_id"], "ticket_number": (case["context"] or {}).get("Ticket_Number"),
                     "data": {"operation_id": op_id, "callback_event_id": body.get("event_id"), "verified": False}})
    return {"accepted": True, "case_id": case["case_id"], "verified": False}


def handle_intune_callback(store, systems: Systems, body: dict) -> dict:
    """Intune reports that a queued device command finished. A callback wakes the case but proves nothing by itself
    (design: authenticate/validate, deduplicate, then verify with an independent read of the operation)."""
    op_id = str(body.get("operation_id") or "")
    case = next((c for c in store.cases() if op_id and op_id in ((c.get("context") or {}).get("Intune_Ops") or {})), None)
    if case is None:
        return {"accepted": False, "reason": "UNKNOWN_OPERATION"}
    ops = dict(case["context"]["Intune_Ops"])
    rec = dict(ops[op_id])
    op = systems.intune.call("GET", f"/v1/operations/{op_id}")[1]
    if rec.get("status") == op.get("status") == "COMPLETED":
        return {"accepted": True, "duplicate": True, "case_id": case["case_id"]}
    rec["status"] = op.get("status", rec.get("status"))
    ops[op_id] = rec
    store.update_case(case["case_id"], context={"Intune_Ops": ops})
    store.add_event({"case_id": case["case_id"], "workflow": STAGES["W2_S1_Security_Containment"]["workflow"],
                     "stage": "W2_S1_Security_Containment", "step": f"Intune callback - {rec['action']} {rec['device']}",
                     "system": "Intune", "status": "SUCCESS" if rec["status"] == "COMPLETED" else "INFO",
                     "detail": f"Callback reported {body.get('state')}; verified by reading operation {op_id}: {rec['status']}"
                               + (f" - {op.get('message', '')[:120]}" if op.get("message") else ""),
                     "employee_id": case["employee_id"], "ticket_number": (case["context"] or {}).get("Ticket_Number"),
                     "data": {"operation_id": op_id, "callback_event_id": body.get("event_id")}})
    return {"accepted": True, "case_id": case["case_id"], "verified_status": rec["status"]}


IMPL = {
    "W1_S1_Intake_Ticket": w1_s1_intake_ticket, "W1_S2_KT_Initiation": w1_s2_kt_initiation,
    "W1_S3_KT_Approval_Request": w1_s3_kt_approval_request, "W2_S1_Security_Containment": w2_s1_security_containment,
    "W2_S2_KT_Check": w2_s2_kt_check, "W2_S3_Device_Handover": w2_s3_device_handover,
    "W2_S4_Identity_Final": w2_s4_identity_final, "W2_S5_Settlement": w2_s5_settlement, "W2_S6_Close": w2_s6_close,
    "W2_S1b_PAM_Credentials": pam.w2_s1b_pam_credentials, "W2_S1c_PAM_Rotate": pam.w2_s1c_pam_rotate,
}


def context_from_workday(r: dict) -> dict:
    return {
        "Exit_ID": r["exit_id"], "Approval_Ref": r.get("approval_ref"), "Source_Version": r.get("source_version"),
        "Exit_Status": r["exit_status"], "Employee_ID": r["employee_id"], "Employment_ID": r["employment_id"],
        "Employee_Name": r["employee_name"], "Employee_Email": r.get("employee_email"), "Personal_Email": r.get("personal_email"),
        "Department": r.get("department"), "Designation": r.get("designation"), "Last_Working_Day": r.get("last_working_day"),
        "Effective_At": r.get("effective_at"), "Notice_Period_Completed": r["notice_period_completed"],
        "Manager_ID": r.get("manager_id"), "Manager_Name": r.get("manager_name"), "Manager_Email": r.get("manager_email"),
        "HR_Name": r.get("hr_name"), "HR_Email": r.get("hr_email"), "New_Employee_ID": r.get("new_employee_id"),
        "New_Employee_Name": r.get("new_employee_name"), "New_Employee_Email": r.get("new_employee_email"),
    }


def new_case_id(employee_id: str) -> str:
    return f"OFF-{employee_id.split('-')[-1]}-{uuid.uuid4().hex[:4].upper()}"
