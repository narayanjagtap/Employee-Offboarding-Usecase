"""CyberArk PAM steps of the offboarding (design §4 CyberArk row, §10.2 S3, §18.1 T19).

Step 8 (inside security containment):
  resolve the leaver's vault users through AD ownership (never by name), disable them, terminate their live PSM sessions,
  remove their direct safe memberships, record group-inherited access, and rotate the personal privileged account they own.
Step 8b (W2_S1b_PAM_Credentials):
  for every shared account the leaver could retrieve, build the consumer map from what CyberArk exposes (dependent
  accounts, application safe members, account activities). Any unattributed consumer blocks rotation (WAIT, T19);
  otherwise HITL #5 asks the PAM owner to approve the rotation (S3). Never returns or stores a secret value.
Step 8c (W2_S1c_PAM_Rotate):
  after approval, ask the CPM to change the shared credential (asynchronous in CyberArk), wait for the CPM result and
  verify master and dependent accounts by read-back.

CyberArk itself has no rotation-approval feature (dual control approves access, not password changes), so the approval
lives in the Control Centre.
"""
from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

from app.clients import CallError
from app.config import get_settings

SYSTEM = "CyberArk"
API = "/PasswordVault/API"
LEGACY = "/PasswordVault/WebServices/PIMServices.svc"
# PAM_Status values; closure waits until the status is final
PAM_FINAL = {"ROTATED_VERIFIED", "DECLINED", "NONE", "NO_SHARED_SECRET", "NOT_CONFIGURED"}


def _failed(msg: str):
    from app.stages import StageFailed  # late import: stages imports this module
    return StageFailed(msg)


def _ca(x, method: str, path: str, **kw) -> Any:
    headers = {**kw.pop("headers", {}), "X-SupportFlo-Case-Id": x.case["case_id"]}
    return x.sys.cyberark.call(method, path, headers=headers, **kw)[1]


def _safe_url(name: str) -> str:
    return quote(name, safe="")


def _wait_cpm(x, account_id: str) -> dict:
    """Change/Verify/Reconcile only flag the account; the CPM acts later. Read back until it is no longer inProcess."""
    end = time.monotonic() + get_settings().cpm_wait_seconds
    while True:
        acct = _ca(x, "GET", f"{API}/Accounts/{account_id}")
        if (acct.get("secretManagement") or {}).get("status") != "inProcess" or time.monotonic() >= end:
            return acct
        time.sleep(1)


def _owned_usernames(x) -> tuple[set[str], str]:
    """The leaver's directory accounts. Vault LDAP users carry the AD sAMAccountName as their username."""
    emp = x.c["Employee_ID"]
    if x.sys.ad is not None:
        items = x.sys.ad.call("GET", "/v1/ad/accounts", params={"worker_id": emp})[1].get("items", [])
        return {a["sAMAccountName"].lower() for a in items}, "AD accounts owned by " + emp
    upn = (x.c.get("Entra_UPN") or x.c.get("Employee_Email") or "").lower()
    return ({upn} if upn else set()), "business email " + upn


def pam_contain(x) -> dict:
    """Step 8 vault containment. Never raises for a CyberArk problem: it records PAM_Status=CONTAINMENT_NOT_VERIFIED,
    and Step 8b fails the case into ATTENTION (and retries containment) instead."""
    if x.sys.cyberark is None:
        x.event("CyberArk - Vault containment", "NOT_CONFIGURED", "No CyberArk system configured (P_CYBERARK_BASEURL empty)", SYSTEM)
        x.set(PAM_Status="NOT_CONFIGURED")
        return {"coverage": "NOT_CONFIGURED"}
    emp = x.c["Employee_ID"]
    try:
        return _contain(x, emp)
    except CallError as e:
        x.event("CyberArk - Vault containment", "FAILED", system=SYSTEM, error=str(e))
        x.set(PAM_Status="CONTAINMENT_NOT_VERIFIED", PAM_Problems=[str(e)])
        return {"coverage": "FAILED", "error": str(e)}


def _contain(x, emp: str) -> dict:
    owned, basis = _owned_usernames(x)
    last = (x.c.get("Employee_Name") or "").split()[-1] if x.c.get("Employee_Name") else emp
    found = _ca(x, "GET", f"{API}/Users", params={"search": last, "ExtendedDetails": "true"}).get("Users", [])
    by_ad = bool(x.sys.ad is not None)
    users = [u for u in found if not u.get("componentUser") and (
        u["username"].lower() in owned if by_ad else ((u.get("internet") or {}).get("businessEmail") or "").lower() in owned)]
    excluded = [u["username"] for u in found if u not in users and not u.get("componentUser")]
    x.event("CyberArk - Resolve vault users", "SUCCESS",
            f"{len(users)} vault user(s) by {basis}: {', '.join(u['username'] + ' (' + u.get('source', '') + ')' for u in users) or 'none'}"
            + (f". Same-name search results NOT touched: {', '.join(excluded)}" if excluded else ""), SYSTEM,
            data={"matched": [u["username"] for u in users], "excluded": excluded})
    if not users:
        x.set(PAM_Status="NONE", PAM_Users=[])
        return {"coverage": "COMPLETE", "users": []}
    names = {u["username"] for u in users}
    groups = {g.get("groupName") for u in users for g in u.get("groupsMembership") or []}

    # snapshot of safe access before anything is removed (it decides which credentials were exposed)
    safes = _ca(x, "GET", f"{API}/Safes").get("value", [])
    access: list[dict] = []
    for sf in safes:
        for m in _ca(x, "GET", f"{API}/Safes/{_safe_url(sf['safeUrlId'])}/Members").get("value", []):
            via = "direct" if m["memberName"] in names else (
                "group" if m.get("memberType") == "Group" and m["memberName"] in groups else None)
            if via:
                access.append({"safe": sf["safeName"], "safe_url_id": sf["safeUrlId"], "member": m["memberName"], "via": via,
                               "retrieve": bool((m.get("permissions") or {}).get("retrieveAccounts")),
                               "use": bool((m.get("permissions") or {}).get("useAccounts"))})
    problems: list[str] = []

    for u in users:
        x.step(f"CyberArk - Disable vault user {u['username']}", SYSTEM,
               lambda u=u: _ca(x, "POST", f"{API}/Users/{u['id']}/disable"), critical=False,
               ok_detail=lambda r: f"enableUser={r.get('enableUser') if isinstance(r, dict) else '?'}")
        rb = x.step(f"CyberArk - Verify vault user {u['username']} (read-back)", SYSTEM,
                    lambda u=u: _ca(x, "GET", f"{API}/Users/{u['id']}"), critical=False,
                    ok_detail=lambda r: f"enableUser={r.get('enableUser')} suspended={r.get('suspended')}")
        if rb is None or rb.get("enableUser") is not False:
            problems.append(f"vault user {u['username']} still enabled")
            x.event(f"CyberArk - Read-back mismatch {u['username']}", "FAILED", system=SYSTEM,
                    error="Disable reported success but the vault user is still enabled")

    live = [s for s in _ca(x, "GET", f"{API}/LiveSessions").get("LiveSessions", []) if s.get("User") in names and s.get("IsLive")]
    for s in live:
        x.step(f"CyberArk - Terminate PSM session {s['SessionID']}", SYSTEM,
               lambda s=s: _ca(x, "POST", f"{API}/LiveSessions/{quote(str(s['SessionID']), safe='')}/Terminate"), critical=False,
               ok_detail=lambda _r, s=s: f"{s.get('User')} -> {s.get('AccountUsername')}@{s.get('RemoteMachine')} ({s.get('Protocol')})")
    if live:
        still = [s["SessionID"] for s in _ca(x, "GET", f"{API}/LiveSessions").get("LiveSessions", [])
                 if s.get("User") in names and s.get("IsLive")]
        x.event("CyberArk - Verify PSM sessions ended (read-back)", "SUCCESS" if not still else "FAILED",
                f"{len(live) - len(still)}/{len(live)} live session(s) ended", SYSTEM)
        problems += [f"session {sid} still live" for sid in still]
    else:
        x.event("CyberArk - Live PSM sessions", "SUCCESS", "No live session for the leaver", SYSTEM)

    direct = [a for a in access if a["via"] == "direct"]
    for a in direct:
        x.step(f"CyberArk - Remove safe member {a['member']} from {a['safe']}", SYSTEM, lambda a=a: x.sys.cyberark.call(
            "DELETE", f"{API}/Safes/{_safe_url(a['safe_url_id'])}/Members/{quote(a['member'], safe='')}", ok=(200, 204, 404),
            headers={"X-SupportFlo-Case-Id": x.case["case_id"]})[0], critical=False,
            ok_detail=lambda st: "removed" if st in (200, 204) else "already not a member (404)")
    for safe_url in {a["safe_url_id"] for a in direct}:
        left = [m["memberName"] for m in _ca(x, "GET", f"{API}/Safes/{_safe_url(safe_url)}/Members").get("value", [])
                if m["memberName"] in names]
        if left:
            problems.append(f"{', '.join(left)} still a member of {safe_url}")
    x.event("CyberArk - Verify safe memberships removed (read-back)", "SUCCESS" if not problems else "FAILED",
            f"Direct memberships removed: {', '.join(a['member'] + '@' + a['safe'] for a in direct) or 'none'}", SYSTEM)
    inherited = [a for a in access if a["via"] == "group"]
    if inherited:
        x.event("CyberArk - Group-inherited safe access", "INFO",
                "; ".join(f"{a['safe']} via vault group {a['member']}" for a in inherited)
                + ". Not removable by deleting a safe member: it ends when the AD group membership is removed (Step 10). "
                  "The vault user is disabled, so it cannot log on meanwhile.", SYSTEM)

    # credentials the leaver could see: safes where any access (direct or inherited) included Retrieve
    shared, personal, use_only = [], [], set()
    for safe in sorted({a["safe"] for a in access}):
        rows = [a for a in access if a["safe"] == safe]
        if not any(r["retrieve"] for r in rows):
            use_only.add(safe)
            continue
        for acct in _ca(x, "GET", f"{API}/Accounts", params={"filter": f"safeName eq {safe}"}).get("value", []):
            item = {"id": acct["id"], "name": acct.get("name"), "userName": acct.get("userName"), "address": acct.get("address"),
                    "safe": safe, "before": (acct.get("secretManagement") or {}).get("lastModifiedTime")}
            owner = (acct.get("platformAccountProperties") or {}).get("Owner")
            (personal if owner == emp else shared).append(item)
    if use_only:
        x.event("CyberArk - Use-only access (no rotation needed)", "INFO",
                f"{', '.join(sorted(use_only))}: connect through PSM only, password never revealed to the leaver", SYSTEM)
    for p in personal:  # personal privileged account owned by the leaver: no other consumer, rotate now
        deps = _ca(x, "GET", f"{API}/Accounts/{p['id']}/dependentAccounts").get("dependentAccounts", [])
        if deps:
            shared.append(p)  # something depends on it: treat as shared (needs the consumer review and approval)
            continue
        x.step(f"CyberArk - Rotate personal privileged credential {p['userName']} (CPM, async)", SYSTEM,
               lambda p=p: _ca(x, "POST", f"{API}/Accounts/{p['id']}/Change", json={"ChangeEntireGroup": False}), critical=False,
               ok_detail=lambda _r, p=p: f"{p['name']} in {p['safe']} flagged for change; owner {emp} (platform property). "
                                         "Result is verified in Step 8b")
    personal = [p for p in personal if p not in shared]
    status = "CONTAINMENT_NOT_VERIFIED" if problems else "CONTAINED"
    x.set(PAM_Status=status, PAM_Problems=problems, PAM_Users=sorted(names), PAM_Personal=personal, PAM_Shared=shared,
          PAM_Inherited=[f"{a['safe']} via {a['member']}" for a in inherited])
    return {"coverage": "COMPLETE", "users": sorted(names), "sessions_terminated": len(live),
            "memberships_removed": [f"{a['member']}@{a['safe']}" for a in direct], "inherited": len(inherited),
            "personal_rotation": [p["userName"] for p in personal], "shared_exposed": [s["name"] for s in shared],
            "verified": not problems}


# ------------------------------------------------------------------ Step 8b
def w2_s1b_pam_credentials(x) -> dict:
    if x.sys.cyberark is None:
        x.set(PAM_Status="NOT_CONFIGURED")
        x.event("CyberArk - Shared credential review", "NOT_CONFIGURED", "No CyberArk system configured", SYSTEM)
        return {"outcome": "NEXT", "tracks": {"pam": "NOT_CONFIGURED"}}
    if not x.c.get("PAM_Status") or x.c.get("PAM_Status") == "CONTAINMENT_NOT_VERIFIED":
        pam_contain(x)  # first run under an AE containment workflow, or a retry after an unverified containment
    st = x.c.get("PAM_Status")
    if st == "CONTAINMENT_NOT_VERIFIED":
        x.note(f"CyberArk containment NOT verified: {'; '.join(x.c.get('PAM_Problems') or [])}. Retry is safe.")
        raise _failed("CyberArk containment not verified: " + "; ".join(x.c.get("PAM_Problems") or []))
    if st in ("NONE", "NOT_CONFIGURED"):
        return {"outcome": "NEXT", "tracks": {"pam": "NO_VAULT_ACCESS" if st == "NONE" else st}}

    for p in x.c.get("PAM_Personal") or []:
        a = _wait_cpm(x, p["id"])
        sm = a.get("secretManagement") or {}
        ok = sm.get("status") == "succeeded" and (sm.get("lastModifiedTime") or 0) > (p.get("before") or 0)
        x.event(f"CyberArk - Verify personal credential rotated {p['userName']} (read-back)",
                "SUCCESS" if ok else ("PENDING" if sm.get("status") == "inProcess" else "FAILED"),
                f"CPM status {sm.get('status')}, lastModifiedTime {sm.get('lastModifiedTime')}"
                + (f", error {sm.get('CPMErrorDetails') or a.get('CPMErrorDetails')}" if sm.get("status") == "failed" else ""), SYSTEM)

    shared = x.c.get("PAM_Shared") or []
    if not shared:
        x.set(PAM_Status="NO_SHARED_SECRET")
        x.event("CyberArk - Shared credential review", "SUCCESS", "The leaver could not retrieve any shared credential", SYSTEM)
        return {"outcome": "NEXT", "tracks": {"pam": "CONTAINED_NO_SHARED_SECRET"}}

    apps = {a["AppID"]: a for a in _ca(x, "GET", f"{LEGACY}/Applications").get("application", [])}
    vault_users = {u["username"] for u in _ca(x, "GET", f"{API}/Users").get("Users", [])}
    leaver = set(x.c.get("PAM_Users") or [])
    plan, unknown_all = [], []
    for acct in shared:
        deps = _ca(x, "GET", f"{API}/Accounts/{acct['id']}/dependentAccounts").get("dependentAccounts", [])
        members = _ca(x, "GET", f"{API}/Safes/{_safe_url(acct['safe'])}/Members").get("value", [])
        app_members = [m["memberName"] for m in members if m["memberName"] in apps and (m.get("permissions") or {}).get("retrieveAccounts")]
        app_consumers = []
        for app_id in app_members:
            auth = _ca(x, "GET", f"{LEGACY}/Applications/{quote(app_id, safe='')}/Authentications").get("authentication", [])
            app_consumers.append({"app_id": app_id, "description": apps[app_id].get("Description"),
                                  "disabled": apps[app_id].get("Disabled"),
                                  "auth": [f"{a.get('AuthType')}={a.get('AuthValue')}" for a in auth]})
        acts = _ca(x, "GET", f"{API}/Accounts/{acct['id']}/Activities").get("Activities", [])
        retrievers: dict[str, str] = {}
        for a in acts:
            if "retriev" not in (a.get("Action") or "").lower():
                continue
            who = a.get("User") or ""
            retrievers[who] = ("registered application (safe member)" if who in app_members else
                               "the leaver (reason for rotation)" if who in leaver else
                               "vault user" if who in vault_users else "UNKNOWN")
        unknown = sorted(w for w, k in retrievers.items() if k == "UNKNOWN")
        unknown_all += [f"{u} on {acct['name']}" for u in unknown]
        entry = {**acct, "dependents": [{"name": d.get("name"), "platform": d.get("platformId"), "address": d.get("address")}
                                         for d in deps],
                 "applications": app_consumers, "retrieved_by": retrievers, "unknown_consumers": unknown}
        plan.append(entry)
        x.event(f"CyberArk - Consumer map {acct['name']}", "SUCCESS" if not unknown else "BLOCKED",
                f"Dependents: {', '.join(d['name'] + ' (' + d['platform'] + ' on ' + d['address'] + ')' for d in entry['dependents']) or 'none'}; "
                f"applications: {', '.join(c['app_id'] for c in app_consumers) or 'none'}; "
                f"retrieved by: {', '.join(f'{k} [{v}]' for k, v in retrievers.items()) or 'nobody'}"
                + (f". UNATTRIBUTED consumer(s): {', '.join(unknown)}" if unknown else ""), SYSTEM, data=entry)
    x.set(PAM_Rotation_Plan=plan)
    if unknown_all:
        x.set(PAM_Status="WAITING_CONSUMERS")
        x.note("Shared credential rotation BLOCKED (design §10.2: unknown consumers -> WAIT): "
               + "; ".join(unknown_all) + ". Rotating now could break an unregistered system. The PAM owner must register "
               "or retire the consumer; SupportFlo re-checks automatically.")
        return {"outcome": "HALTED_PAM_CONSUMERS", "tracks": {"pam": "ROTATION_BLOCKED_UNKNOWN_CONSUMER"}}
    x.set(PAM_Status="AWAITING_APPROVAL")
    x.note("Shared privileged credential(s) the leaver could retrieve: " + ", ".join(p["name"] for p in plan)
           + ". All consumers attributed; rotation awaits PAM owner approval (HITL #5, risk S3).")
    res = x.hitl(5, {"accounts": plan, "risk": "S3 - shared privileged credential rotation",
                     "on_approve": "CyberArk CPM changes the password and updates the dependent services; SupportFlo verifies",
                     "on_reject": "Recorded as an exception; containment (vault user disabled, memberships removed) stays in force"})
    res["tracks"] = {"pam": "ROTATION_AWAITING_APPROVAL"}
    return res


# ------------------------------------------------------------------ Step 8c
def w2_s1c_pam_rotate(x) -> dict:
    plan = x.c.get("PAM_Rotation_Plan") or []
    problems, done = [], []
    x.set(PAM_Status="ROTATING")
    for acct in plan:
        before = (_ca(x, "GET", f"{API}/Accounts/{acct['id']}").get("secretManagement") or {}).get("lastModifiedTime") or 0
        x.step(f"CyberArk - Change shared credential {acct['name']} (CPM)", SYSTEM,
               lambda acct=acct: _ca(x, "POST", f"{API}/Accounts/{acct['id']}/Change", json={"ChangeEntireGroup": False}),
               ok_detail=lambda _r: "flagged for immediate change; the CPM performs it asynchronously")
        a = _wait_cpm(x, acct["id"])
        sm = a.get("secretManagement") or {}
        ok = sm.get("status") == "succeeded" and (sm.get("lastModifiedTime") or 0) > before
        x.event(f"CyberArk - Verify {acct['name']} rotated (read-back)", "SUCCESS" if ok else "FAILED",
                f"CPM status {sm.get('status')}, lastModifiedTime {before} -> {sm.get('lastModifiedTime')}",
                SYSTEM, error=None if ok else (sm.get("CPMErrorDetails") or a.get("CPMErrorDetails") or f"status {sm.get('status')}"))
        if not ok:
            problems.append(f"{acct['name']}: CPM change {sm.get('status')}")
            continue
        deps = _ca(x, "GET", f"{API}/Accounts/{acct['id']}/dependentAccounts").get("dependentAccounts", [])
        bad = [d.get("name") for d in deps if (d.get("secretManagement") or {}).get("status") != "succeeded"
               or ((d.get("secretManagement") or {}).get("lastModifiedTime") or 0) <= before]
        x.event(f"CyberArk - Verify dependents of {acct['name']} updated (read-back)", "SUCCESS" if not bad else "FAILED",
                f"{len(deps) - len(bad)}/{len(deps)} dependent(s) updated by the CPM: " + ", ".join(d.get("name", "") for d in deps)
                + ". Applications retrieve the credential through the Credential Provider at run time, so they get the new value on "
                  "their next retrieval.", SYSTEM, error=f"not updated: {', '.join(bad)}" if bad else None)
        if bad:
            problems.append(f"{acct['name']}: dependents not updated ({', '.join(bad)})")
        else:
            done.append(acct["name"])
    if problems:
        x.set(PAM_Status="FAILED")
        x.note(f"Shared credential rotation NOT verified: {'; '.join(problems)}. Needs the PAM team; retry re-runs the change.")
        raise _failed("Rotation not verified: " + "; ".join(problems))
    x.set(PAM_Status="ROTATED_VERIFIED")
    x.note(f"Shared credential(s) rotated by the CyberArk CPM and verified, dependents updated: {', '.join(done)}.")
    return {"outcome": "NEXT", "tracks": {"pam": "ROTATED_VERIFIED"}}
