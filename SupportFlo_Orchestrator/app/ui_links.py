"""Deep links from the Control Centre into each system's own UI.

During the demo, a presenter can jump from any executed step (e.g. "Entra - Block sign-in") straight to the record the
step changed, in that simulator's own portal, and show the result there. Links are computed from the case context
(Exit_ID, Entra_Account_ID, Clearance_ID, ticket sys_id...), so they are read-only navigation, never an action.
No secret is ever placed in a link or in a login hint.
"""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import quote

from app.config import get_settings


def _bases() -> dict[str, str]:
    s = get_settings()
    return {
        "workday": s.workday_ui_url.rstrip("/"),
        "entra": s.entra_ui_url.rstrip("/"),
        "m365": s.m365_ui_url.rstrip("/"),
        "intune": s.intune_ui_url.rstrip("/"),
        "payroll": s.payroll_ui_url.rstrip("/"),
        "ad": s.ad_ui_url.rstrip("/") if s.ad_url else "",
        "cyberark": s.cyberark_ui_url.rstrip("/") if s.cyberark_url else "",
        "servicenow": s.sn_url.rstrip("/"),
    }


def portals() -> list[dict[str, str]]:
    """The system portals with what a presenter needs to sign in. Hints name the user, never the password."""
    b = _bases()
    out = [
        {"name": "Workday", "url": f"{b['workday']}/", "login": "hr.partner, manager.anita or scenario.admin (console users)",
         "shows": "Termination exit-2026-482, approvals, and the SupportFlo offboarding status written in Steps 3 and 12"},
        {"name": "Entra ID", "url": f"{b['entra']}/overview", "login": "runtime client sf-contoso-client (synthetic dev secret, see runbook)",
         "shows": "Rahul's sign-in block, revoked sessions, removed roles/PIM/MFA, audit log tagged with the case id"},
        {"name": "M365 + Purview", "url": f"{b['m365']}#overview", "login": "sim.admin (UI demo password, see runbook)",
         "shows": "Legal hold, preservation, delegation removal, ownership transfer to the manager, licences retained"},
        {"name": "Intune", "url": f"{b['intune']}/#devices", "login": "no sign-in",
         "shows": "Corporate laptop lock (pending while offline), BYOD selective retire, async command queue"},
        {"name": "Payroll", "url": f"{b['payroll']}/#dashboard", "login": "REV-PAY-01 / REV-FIN-01 / REV-HR-01 / REV-PAYOPS-01 / SIM-ADMIN",
         "shows": "Finance clearance case, approvals, Final pay screen (Step 11) and payment verification"},
    ]
    if b["ad"]:
        out.append({"name": "Active Directory", "url": f"{b['ad']}/#offboarding", "login": "no sign-in",
                    "shows": "Rahul's on-prem accounts (rmehta + rmehta-admin): disabled, groups removed, moved to the "
                             "Disabled Users OU; same-name decoy untouched; audit tagged with the case id"})
    if b["cyberark"]:
        out.append({"name": "CyberArk", "url": f"{b['cyberark']}/#overview", "login": "pam.admin (UI demo password, see runbook)",
                    "shows": "Rahul's vault users disabled, PSM session terminated, safe memberships removed, consumer map of "
                             "svc-monitoring and the CPM rotation with dependents; decoy rmehta2 untouched"})
    if b["servicenow"]:
        out.append({"name": "ServiceNow", "url": f"{b['servicenow']}/now/nav/ui/home", "login": "ServiceNow instance user",
                    "shows": "Offboarding RITM, work notes, manager KT approval, Rahul's five hardware assets"})
    return out


def _pam_shared_id(ctx: dict) -> str:
    shared = ctx.get("PAM_Shared") or []
    return str(shared[0]["id"]) if shared and isinstance(shared[0], dict) and shared[0].get("id") else ""


def _ctx_get(ctx: dict, key: str) -> str:
    v = ctx.get(key)
    return "" if v is None else str(v)


def _sn(ctx: dict, kind: str) -> str | None:
    s = get_settings()
    base = s.sn_url.rstrip("/")
    if not base:
        return None
    if kind == "ticket" and _ctx_get(ctx, "Ticket_Sys_ID"):
        return f"{base}/nav_to.do?uri={s.sn_table}.do?sys_id={_ctx_get(ctx, 'Ticket_Sys_ID')}"
    if kind == "approval":
        if _ctx_get(ctx, "KT_Approval_Sys_ID"):
            return f"{base}/nav_to.do?uri=sysapproval_approver.do?sys_id={_ctx_get(ctx, 'KT_Approval_Sys_ID')}"
        return _sn(ctx, "ticket")
    if kind == "assets":
        emp = _ctx_get(ctx, "Employee_ID")
        tag = f"SFD-{emp.split('-')[-1]}" if emp else "SFD-"
        return f"{base}/nav_to.do?uri=" + quote(f"alm_hardware_list.do?sysparm_query=asset_tagSTARTSWITH{tag}", safe="")
    return None


def event_link(ev: dict, ctx: dict) -> dict[str, str] | None:
    """Pick the screen in the system's own UI that shows the effect of this step."""
    system = (ev.get("system") or "").strip()
    step = (ev.get("step") or "").lower()
    case_id = ev.get("case_id") or ""
    b = _bases()

    def link(label: str, url: str | None) -> dict[str, str] | None:
        return {"label": label, "url": url} if url else None

    if system == "Workday":
        exit_id = _ctx_get(ctx, "Exit_ID")
        return link("Open exit in Workday", f"{b['workday']}/terminations/{quote(exit_id)}" if exit_id else f"{b['workday']}/terminations")
    if system == "Entra ID":
        aid = _ctx_get(ctx, "Entra_Account_ID")
        if "verify" in step or not aid:
            return link("Open user in Entra" if aid else "Open Entra users",
                        f"{b['entra']}/users/{quote(aid)}" if aid else f"{b['entra']}/users")
        return link("Open user in Entra", f"{b['entra']}/users/{quote(aid)}")
    if system == "Purview":
        if "legal hold" in step:
            return link("Open legal holds (Purview)", f"{b['m365']}#holds")
        if "operation" in step:
            return link("Open operations (Purview)", f"{b['m365']}#operations")
        return link("Open activity in M365/Purview", f"{b['m365']}#audit/{quote(case_id)}" if case_id else f"{b['m365']}#audit")
    if system == "M365":
        if "mailbox" in step or ("delegat" in step and "manager" not in step):
            return link("Open mailboxes (M365)", f"{b['m365']}#mailboxes")
        if "licen" in step:
            return link("Open licences (M365)", f"{b['m365']}#licenses")
        if "manager" in step or "transfer" in step:
            return link("Open OneDrive & Teams (M365)", f"{b['m365']}#collab")
        return link("Open activity in M365", f"{b['m365']}#audit/{quote(case_id)}" if case_id else f"{b['m365']}#audit")
    if system == "Intune":
        if "cross-check" in step or "discover" in step:
            emp = _ctx_get(ctx, "Employee_ID")
            return link("Open devices in Intune", f"{b['intune']}/#devices/{quote(emp)}" if emp else f"{b['intune']}/#devices")
        return link("Open command queue (Intune)", f"{b['intune']}/#ops")
    if system == "Active Directory":
        if not b["ad"]:
            return None
        m = re.match(r"AD - .*?([\w.-]+)(?: \(read-back\))?$", ev.get("step") or "")
        if m:  # per-account steps end with the sAMAccountName
            return link("Open account in AD", f"{b['ad']}/#user/{quote(m.group(1))}")
        return link("Open AD activity for this case", f"{b['ad']}/#audit/{quote(case_id)}" if case_id else f"{b['ad']}/#audit")
    if system == "CyberArk":
        if not b["cyberark"]:
            return None
        if "session" in step:
            return link("Open PSM sessions (CyberArk)", f"{b['cyberark']}/#sessions")
        if "consumer" in step or "shared credential" in step or "rotated" in step or "dependents" in step:
            return link("Open consumer map (CyberArk)", f"{b['cyberark']}/#consumers/{quote(_pam_shared_id(ctx))}")
        if "safe member" in step or "memberships" in step or "inherited" in step:
            return link("Open safes (CyberArk)", f"{b['cyberark']}/#safes")
        m = re.match(r"CyberArk - .*vault user ([\w.-]+)", ev.get("step") or "")
        if m:
            return link("Open vault user (CyberArk)", f"{b['cyberark']}/#users/{quote(m.group(1))}")
        return link("Open CyberArk activity for this case", f"{b['cyberark']}/#audit/{quote(case_id)}" if case_id else f"{b['cyberark']}/#audit")
    if system == "Payroll":
        cid = _ctx_get(ctx, "Clearance_ID")
        emp = _ctx_get(ctx, "Employee_ID")
        if "step 11" in step or "pay remaining" in step or ("payment" in step and "verification" in step):
            return link("Open Final pay (Payroll)", f"{b['payroll']}/#finalpay/{quote(emp)}" if emp else f"{b['payroll']}/#finalpay")
        return link("Open clearance case (Payroll)", f"{b['payroll']}/#case/{quote(cid)}" if cid else f"{b['payroll']}/#cases")
    if system == "ServiceNow":
        if "approval" in step or "kt gate" in step or "find manager" in step:
            return link("Open KT approval (ServiceNow)", _sn(ctx, "approval"))
        if "asset" in step:
            return link("Open assets (ServiceNow)", _sn(ctx, "assets"))
        return link("Open ticket (ServiceNow)", _sn(ctx, "ticket"))
    if system == "SMTP":
        return link("Open Inbox", "/inbox")
    if system == "Control Centre" and ev.get("hitl_stage"):
        return link("Open HITL queue", "/hitl")
    return None


def case_links(case: dict) -> list[dict[str, str]]:
    """One "where to look" link per system for the case page."""
    ctx = case.get("context") or {}
    cid = case.get("case_id") or ""
    emp = _ctx_get(ctx, "Employee_ID") or case.get("employee_id") or ""
    b = _bases()
    out = [
        {"system": "Workday", "label": "Exit & SupportFlo status",
         "url": f"{b['workday']}/terminations/{quote(_ctx_get(ctx, 'Exit_ID') or case.get('exit_id') or '')}"},
    ]
    aid = _ctx_get(ctx, "Entra_Account_ID")
    out.append({"system": "Entra ID", "label": "User: sign-in, roles, MFA" if aid else "Users",
                "url": f"{b['entra']}/users/{quote(aid)}" if aid else f"{b['entra']}/users"})
    out.append({"system": "Entra ID", "label": "Audit log (actions tagged with the case id)", "url": f"{b['entra']}/audit-logs"})
    out.append({"system": "Purview", "label": "Legal holds", "url": f"{b['m365']}#holds"})
    out.append({"system": "M365", "label": "Case activity (audit)", "url": f"{b['m365']}#audit/{quote(cid)}"})
    out.append({"system": "M365", "label": "Licences (retained by hold)", "url": f"{b['m365']}#licenses"})
    out.append({"system": "Intune", "label": "Rahul's devices" if emp == "EMP-10482" else "Devices",
                "url": f"{b['intune']}/#devices/{quote(emp)}"})
    out.append({"system": "Intune", "label": "Command queue", "url": f"{b['intune']}/#ops"})
    if b["ad"]:
        out.append({"system": "Active Directory", "label": "On-prem accounts (offboarding view)", "url": f"{b['ad']}/#offboarding"})
        out.append({"system": "Active Directory", "label": "AD audit for this case", "url": f"{b['ad']}/#audit/{quote(cid)}"})
    if b["cyberark"]:
        out.append({"system": "CyberArk", "label": "Vault users & safes (PAM)", "url": f"{b['cyberark']}/#users"})
        out.append({"system": "CyberArk", "label": "Shared credential consumer map", "url": f"{b['cyberark']}/#consumers/{quote(_pam_shared_id(ctx))}"})
        out.append({"system": "CyberArk", "label": "CyberArk audit for this case", "url": f"{b['cyberark']}/#audit/{quote(cid)}"})
    clr = _ctx_get(ctx, "Clearance_ID")
    out.append({"system": "Payroll", "label": "Clearance case" if clr else "Clearance cases",
                "url": f"{b['payroll']}/#case/{quote(clr)}" if clr else f"{b['payroll']}/#cases"})
    out.append({"system": "Payroll", "label": "Final pay screen", "url": f"{b['payroll']}/#finalpay/{quote(emp)}"})
    for kind, label in (("ticket", "Offboarding ticket"), ("approval", "Manager KT approval"), ("assets", "Hardware assets")):
        url = _sn(ctx, kind)
        if url and (kind != "approval" or _ctx_get(ctx, "KT_Approval_Sys_ID")):
            out.append({"system": "ServiceNow", "label": label, "url": url})
    return out


class EventEnricher:
    """Adds `link` to events. Caches case contexts briefly so a list of events costs one read per case."""

    def __init__(self, store: Any):
        self.store = store

    def __call__(self, ev: dict, cache: dict | None = None) -> dict:
        cid = ev.get("case_id")
        ctx: dict = {}
        if cid:
            if cache is not None and cid in cache:
                ctx = cache[cid]
            else:
                c = self.store.case(cid)
                ctx = (c or {}).get("context") or {}
                if cache is not None:
                    cache[cid] = ctx
        try:
            ev["link"] = event_link(ev, ctx)
        except Exception:  # noqa: BLE001 - a link must never break the event feed
            ev["link"] = None
        return ev

    def many(self, events: list[dict]) -> list[dict]:
        cache: dict = {}
        return [self(e, cache) for e in events]
