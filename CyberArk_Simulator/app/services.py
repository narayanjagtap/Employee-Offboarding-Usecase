"""Domain behaviour mirroring CyberArk PAM (PVWA REST v2, legacy PIMServices, CCP, PSM).

Every mutating function takes a Ctx: `actor` is the vault user whose safe permissions are checked, `audit_actor` is
what the simulator audit records (e.g. portal:pam.admin), plus request id and SupportFlo case id.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.config import get_settings
from app.core import (
    CPM_ONLY_MODES, SimError, audit, check_fault, raise_for_http_fault, raise_if_timeout_after_mutation,
)
from app.db import (
    Account, Activity, AppAuth, Application, CpmOperation, DependentAccount, LiveSession, Recording, Safe,
    SafeMember, VaultGroup, VaultUser, meta_get, meta_set, now,
)

settings = get_settings()

PERMISSION_KEYS = [
    "useAccounts", "retrieveAccounts", "listAccounts", "addAccounts", "updateAccountContent",
    "updateAccountProperties", "initiateCPMAccountManagementOperations", "specifyNextAccountContent",
    "renameAccounts", "deleteAccounts", "unlockAccounts", "manageSafe", "manageSafeMembers", "backupSafe",
    "viewAuditLog", "viewSafeMembers", "accessWithoutConfirmation", "createFolders", "deleteFolders",
    "moveAccountsAndFolders", "requestsAuthorizationLevel1", "requestsAuthorizationLevel2",
]
CPM_USER = "PasswordManager"
UNKNOWN_CONSUMER_APP = "APP-LEGACY-REPORTING"

# Simulator-assigned activity codes (real ActionIDs vary by version; do not rely on the numbers).
ACTION_IDS = {"Retrieve password": 295, "Use password": 300, "CPM Verify Password": 22, "CPM Change Password": 38,
              "CPM Reconcile Password": 60, "CPM Change Password Failed": 39, "Change password (flagged for CPM)": 7,
              "Verify password (flagged for CPM)": 8, "Reconcile password (flagged for CPM)": 9}


@dataclass
class Ctx:
    actor: str
    audit_actor: str
    rid: str = ""
    case: str | None = None


def full_permissions() -> dict:
    return {k: True for k in PERMISSION_KEYS}


def perms(*keys: str) -> dict:
    return {k: (k in keys) for k in PERMISSION_KEYS}


def _fault_note(mode: str | None) -> str:
    return {"SUCCESS_NO_MUTATION": "FAULT_SUCCESS_NO_MUTATION (nothing changed)",
            "TIMEOUT_AFTER_MUTATION": "OK (response lost: injected TIMEOUT_AFTER_MUTATION)"}.get(mode or "", "OK")


def _gate(db: Session, ctx: Ctx, operation: str, action: str, target: str, *ids: str | None) -> str | None:
    """Check fault rules; HTTP-style faults are audited and raised here, others are returned to the caller."""
    mode = check_fault(db, operation, target, *ids)
    if mode in {"HTTP_503", "HTTP_429", "PERMISSION_DENIED"}:
        audit(db, ctx.audit_actor, action, target, f"FAULT_{mode}", rid=ctx.rid, case=ctx.case,
              detail="Injected fault; nothing changed")
        raise_for_http_fault(mode)
    return mode


# ======================= users & groups =======================

def groups_of(db: Session, username: str) -> list[VaultGroup]:
    return [g for g in db.query(VaultGroup).order_by(VaultGroup.id).all() if username in (g.members or [])]


def ser_user(db: Session, u: VaultUser, extended: bool = False) -> dict:
    out = {"id": u.id, "username": u.username, "source": u.source, "userType": u.user_type,
           "componentUser": u.component_user, "enableUser": u.enable_user, "suspended": u.suspended,
           "location": u.location,
           "personalDetails": {"firstName": u.first_name, "lastName": u.last_name, "department": u.department},
           "internet": {"businessEmail": u.email}}
    if extended:
        out["userDN"] = u.user_dn
        out["groupsMembership"] = [{"groupID": g.id, "groupName": g.group_name, "groupType": g.group_type}
                                   for g in groups_of(db, u.username)]
        out["vaultAuthorization"] = list(u.vault_authorization or [])
    return out


def ser_user_detail(db: Session, u: VaultUser) -> dict:
    out = ser_user(db, u, extended=True)
    out.update({"distinguishedName": u.user_dn, "description": u.description,
                "lastSuccessfulLoginDate": u.last_login, "changePassOnNextLogon": False, "expiryDate": None,
                "authenticationMethod": ["AuthTypeLDAP"] if u.source == "LDAP" else ["AuthTypePass"]})
    return out


def require_vault_auth(db: Session, username: str, *any_of: str) -> None:
    u = db.query(VaultUser).filter(VaultUser.username == username).first()
    have = set(u.vault_authorization or []) if u else set()
    if not have.intersection(any_of):
        raise SimError(403, "SIM_PERMISSION_DENIED",
                       f"User [{username}] is missing vault authorization {' or '.join(any_of)}")


def search_users(db: Session, actor: str, search: str | None, extended: bool) -> dict:
    require_vault_auth(db, actor, "AuditUsers", "AddUpdateUsers")
    rows = db.query(VaultUser).order_by(VaultUser.id).all()
    if search:
        s = search.strip().lower()
        rows = [u for u in rows if s in u.username.lower() or s in u.first_name.lower() or s in u.last_name.lower()
                or s in f"{u.first_name} {u.last_name}".lower()]
    return {"Users": [ser_user(db, u, extended) for u in rows], "Total": len(rows)}


def get_user(db: Session, user_id) -> VaultUser:
    try:
        u = db.get(VaultUser, int(user_id))
    except (TypeError, ValueError):
        u = None
    if not u:
        raise SimError(404, "SIM_NOT_FOUND", f"User [{user_id}] was not found")
    return u


def set_user_enabled(db: Session, ctx: Ctx, user_id, enable: bool) -> dict:
    require_vault_auth(db, ctx.actor, "AddUpdateUsers")
    u = get_user(db, user_id)
    action = "USER_ENABLE" if enable else "USER_DISABLE"
    mode = None if enable else _gate(db, ctx, "disable_user", action, u.username, str(u.id))
    before = {"enableUser": u.enable_user, "suspended": u.suspended}
    if mode != "SUCCESS_NO_MUTATION":
        u.enable_user = enable
    db.flush()
    audit(db, ctx.audit_actor, action, u.username, _fault_note(mode), rid=ctx.rid, case=ctx.case, before=before,
          after={"enableUser": u.enable_user, "suspended": u.suspended},
          detail="Existing PSM sessions are NOT ended by disabling the vault user" if not enable else "")
    raise_if_timeout_after_mutation(mode)
    return ser_user_detail(db, u)


def activate_user(db: Session, ctx: Ctx, user_id) -> dict:
    require_vault_auth(db, ctx.actor, "AddUpdateUsers")
    u = get_user(db, user_id)
    before = {"suspended": u.suspended}
    u.suspended = False
    audit(db, ctx.audit_actor, "USER_ACTIVATE", u.username, "OK", rid=ctx.rid, case=ctx.case, before=before,
          after={"suspended": False})
    return ser_user_detail(db, u)


def delete_user_blocked(db: Session, ctx: Ctx, user_id) -> None:
    u = get_user(db, user_id)
    audit(db, ctx.audit_actor, "USER_DELETE", u.username, "SIM_POLICY_BLOCKED", rid=ctx.rid, case=ctx.case,
          detail="Deletion disabled in the demo (design S4)")
    raise SimError(403, "SIM_POLICY_BLOCKED",
                   "Vault user deletion is disabled in this demo (design S4: disable, never delete). The real "
                   "PVWA API supports DELETE /API/Users/{id}.")


def list_groups(db: Session, search: str | None, include_members: bool) -> dict:
    rows = db.query(VaultGroup).order_by(VaultGroup.id).all()
    if search:
        rows = [g for g in rows if search.lower() in g.group_name.lower()]
    users = {u.username: u.id for u in db.query(VaultUser).all()}
    out = []
    for g in rows:
        item = {"id": g.id, "groupName": g.group_name, "groupType": g.group_type, "description": g.description,
                "location": "\\", "directory": g.directory, "dn": g.dn}
        if include_members:
            item["members"] = [{"id": users.get(m), "username": m} for m in g.members or []]
        out.append(item)
    return {"value": out, "count": len(out)}


# ======================= safes & members =======================

def effective_permissions(db: Session, principal: str, safe_name: str) -> dict:
    """Direct membership OR-ed with every group membership (group-inherited access)."""
    groups = {g.group_name for g in groups_of(db, principal)}
    eff = {k: False for k in PERMISSION_KEYS}
    for m in db.query(SafeMember).filter(SafeMember.safe_name == safe_name).all():
        direct = m.member_type == "User" and m.member_name.lower() == principal.lower()
        via_group = m.member_type == "Group" and m.member_name in groups
        if direct or via_group:
            for k, v in (m.permissions or {}).items():
                eff[k] = eff.get(k, False) or bool(v)
    return eff


def require_perm(db: Session, actor: str, safe_name: str, perm: str) -> None:
    if not effective_permissions(db, actor, safe_name).get(perm):
        raise SimError(403, "SIM_PERMISSION_DENIED",
                       f"User [{actor}] does not have the [{perm}] permission on Safe [{safe_name}]")


def ser_safe(s: Safe) -> dict:
    return {"safeUrlId": s.safe_name, "safeName": s.safe_name, "safeNumber": s.safe_number,
            "description": s.description, "location": s.location, "managingCPM": s.managing_cpm,
            "numberOfVersionsRetention": None, "numberOfDaysRetention": s.retention_days, "olacEnabled": False,
            "creator": {"id": s.creator_id, "name": s.creator_name}, "creationTime": s.created_time}


def get_safe(db: Session, safe_url_id: str) -> Safe:
    s = db.query(Safe).filter(Safe.safe_name == safe_url_id).first()
    if not s:
        s = next((x for x in db.query(Safe).all() if x.safe_name.lower() == (safe_url_id or "").lower()), None)
    if not s:
        raise SimError(404, "SIM_NOT_FOUND", f"Safe [{safe_url_id}] was not found")
    return s


def visible_safes(db: Session, actor: str) -> list[Safe]:
    return [s for s in db.query(Safe).order_by(Safe.safe_number).all()
            if any(effective_permissions(db, actor, s.safe_name).values())]


def list_safes(db: Session, actor: str, search: str | None) -> dict:
    rows = visible_safes(db, actor)
    if search:
        rows = [s for s in rows if search.lower() in s.safe_name.lower() or search.lower() in s.description.lower()]
    return {"value": [ser_safe(s) for s in rows], "count": len(rows)}


def ser_member(m: SafeMember) -> dict:
    p = {k: bool((m.permissions or {}).get(k, False)) for k in PERMISSION_KEYS}
    return {"safeUrlId": m.safe_name, "safeName": m.safe_name, "safeNumber": None, "memberId": m.member_id,
            "memberName": m.member_name, "memberType": m.member_type, "isPredefinedUser": m.is_predefined,
            "isExpiredMembershipEnable": False, "membershipExpirationDate": m.expiration, "permissions": p}


def _parse_filter(filter_: str | None) -> dict:
    out = {}
    for part in re.split(r"\s+and\s+", filter_ or "", flags=re.I):
        mt = re.match(r"\s*(\w+)\s+eq\s+(.+?)\s*$", part, flags=re.I)
        if mt:
            out[mt.group(1).lower()] = mt.group(2).strip().strip("'\"")
    return out


def list_members(db: Session, actor: str, safe_url_id: str, filter_: str | None) -> dict:
    s = get_safe(db, safe_url_id)
    require_perm(db, actor, s.safe_name, "viewSafeMembers")
    f = _parse_filter(filter_)
    rows = db.query(SafeMember).filter(SafeMember.safe_name == s.safe_name).order_by(SafeMember.id).all()
    if f.get("includepredefinedusers", "false").lower() != "true":
        rows = [m for m in rows if not m.is_predefined]
    if "membertype" in f:
        rows = [m for m in rows if m.member_type.lower() == f["membertype"].lower()]
    out = [ser_member(m) for m in rows]
    for item in out:
        item["safeNumber"] = s.safe_number
    return {"value": out, "count": len(out)}


def find_member(db: Session, safe_name: str, member_name: str) -> SafeMember | None:
    return next((m for m in db.query(SafeMember).filter(SafeMember.safe_name == safe_name).all()
                 if m.member_name.lower() == (member_name or "").lower()), None)


def _member_id_for(db: Session, name: str, member_type: str) -> str | None:
    if member_type == "Group":
        g = db.query(VaultGroup).filter(VaultGroup.group_name == name).first()
        return str(g.id) if g else None
    u = db.query(VaultUser).filter(VaultUser.username == name).first()
    if u:
        return str(u.id)
    return name if db.get(Application, name) else None


def add_member(db: Session, ctx: Ctx, safe_url_id: str, body: dict) -> dict:
    s = get_safe(db, safe_url_id)
    require_perm(db, ctx.actor, s.safe_name, "manageSafeMembers")
    name = body.get("memberName") or ""
    mtype = "Group" if str(body.get("memberType", "User")).lower() == "group" else "User"
    mid = _member_id_for(db, name, mtype)
    if not mid:
        raise SimError(404, "SIM_NOT_FOUND", f"{mtype} [{name}] was not found in the Vault")
    if find_member(db, s.safe_name, name):
        raise SimError(409, "SIM_ALREADY_MEMBER", f"[{name}] is already a member of Safe [{s.safe_name}]")
    p = {k: bool((body.get("permissions") or {}).get(k, False)) for k in PERMISSION_KEYS}
    m = SafeMember(safe_name=s.safe_name, member_name=name, member_type=mtype, member_id=mid, permissions=p,
                   expiration=body.get("membershipExpirationDate"))
    db.add(m)
    db.flush()
    audit(db, ctx.audit_actor, "SAFE_MEMBER_ADD", f"{s.safe_name}/{name}", "OK", rid=ctx.rid, case=ctx.case,
          after=ser_member(m))
    return ser_member(m)


def update_member(db: Session, ctx: Ctx, safe_url_id: str, member_name: str, body: dict) -> dict:
    s = get_safe(db, safe_url_id)
    require_perm(db, ctx.actor, s.safe_name, "manageSafeMembers")
    m = find_member(db, s.safe_name, member_name)
    if not m:
        raise SimError(404, "SFWS0007", f"Member [{member_name}] was not found in Safe [{s.safe_name}]")
    before = ser_member(m)
    newp = dict(m.permissions or {})
    for k, v in (body.get("permissions") or {}).items():
        if k in PERMISSION_KEYS:
            newp[k] = bool(v)
    m.permissions = newp
    flag_modified(m, "permissions")
    if "membershipExpirationDate" in body:
        m.expiration = body["membershipExpirationDate"]
    db.flush()
    audit(db, ctx.audit_actor, "SAFE_MEMBER_UPDATE", f"{s.safe_name}/{m.member_name}", "OK", rid=ctx.rid,
          case=ctx.case, before=before, after=ser_member(m))
    return ser_member(m)


def remove_member(db: Session, ctx: Ctx, safe_url_id: str, member_name: str) -> None:
    s = get_safe(db, safe_url_id)
    require_perm(db, ctx.actor, s.safe_name, "manageSafeMembers")
    m = find_member(db, s.safe_name, member_name)
    target = f"{s.safe_name}/{member_name}"
    if not m:
        audit(db, ctx.audit_actor, "SAFE_MEMBER_REMOVE", target, "NOT_FOUND", rid=ctx.rid, case=ctx.case)
        raise SimError(404, "SFWS0007", f"Member [{member_name}] was not found in Safe [{s.safe_name}]")
    if m.is_predefined:
        audit(db, ctx.audit_actor, "SAFE_MEMBER_REMOVE", target, "REJECTED_PREDEFINED", rid=ctx.rid, case=ctx.case)
        raise SimError(400, "SIM_PREDEFINED_MEMBER",
                       f"[{m.member_name}] is a predefined member of Safe [{s.safe_name}] and cannot be removed")
    mode = _gate(db, ctx, "remove_member", "SAFE_MEMBER_REMOVE", target, member_name, s.safe_name)
    before = ser_member(m)
    if mode != "SUCCESS_NO_MUTATION":
        db.delete(m)
    db.flush()
    inherited = [g.group_name for g in groups_of(db, member_name)
                 if find_member(db, s.safe_name, g.group_name)]
    audit(db, ctx.audit_actor, "SAFE_MEMBER_REMOVE", target, _fault_note(mode), rid=ctx.rid, case=ctx.case,
          before=before, after=None if mode != "SUCCESS_NO_MUTATION" else before,
          detail=(f"Direct membership removed; access still inherited via group(s) {', '.join(inherited)}"
                  if inherited else ""))
    raise_if_timeout_after_mutation(mode)


# ======================= accounts, CPM, activities =======================

def cpm_cycle_seconds(db: Session) -> int:
    return int(meta_get(db, "cpm_cycle_seconds", str(settings.cpm_cycle_seconds)))


def ser_account(a: Account) -> dict:
    sm = {"automaticManagementEnabled": a.auto_mgmt, "status": a.status, "lastModifiedTime": a.last_modified,
          "lastReconciledTime": a.last_reconciled, "lastVerifiedTime": a.last_verified}
    if a.cpm_error:
        sm["CPMErrorDetails"] = a.cpm_error
    return {"id": a.id, "name": a.name, "address": a.address, "userName": a.user_name, "platformId": a.platform_id,
            "safeName": a.safe_name, "secretType": "password", "platformAccountProperties": dict(a.platform_props or {}),
            "secretManagement": sm, "createdTime": a.created_time, "categoryModificationTime": a.created_time}


def get_account(db: Session, account_id: str) -> Account:
    a = db.get(Account, account_id)
    if not a:
        raise SimError(404, "SIM_NOT_FOUND", f"Account [{account_id}] was not found")
    return a


def list_accounts(db: Session, actor: str, search: str | None, filter_: str | None, offset: int, limit: int) -> dict:
    allowed = {s.safe_name for s in db.query(Safe).all()
               if effective_permissions(db, actor, s.safe_name).get("listAccounts")}
    rows = [a for a in db.query(Account).order_by(Account.id).all() if a.safe_name in allowed]
    f = _parse_filter(filter_)
    if "safename" in f:
        rows = [a for a in rows if a.safe_name.lower() == f["safename"].lower()]
    if search:
        words = search.lower().split()
        rows = [a for a in rows if all(any(w in str(v).lower() for v in
                (a.name, a.user_name, a.address, a.platform_id, a.safe_name, *(a.platform_props or {}).values()))
                for w in words)]
    total = len(rows)
    rows = rows[max(offset, 0):max(offset, 0) + max(min(limit, 1000), 1)]
    return {"value": [ser_account(a) for a in rows], "count": total}


def read_account(db: Session, actor: str, account_id: str) -> dict:
    a = get_account(db, account_id)
    require_perm(db, actor, a.safe_name, "listAccounts")
    return ser_account(a)


def add_activity(db: Session, account_id: str, user: str, action: str, *, client: str = "PVWA", reason: str = "",
                 more: str = "", date: int | None = None, tag: str | None = None) -> None:
    db.add(Activity(account_id=account_id, date=date if date is not None else now(), user=user, action=action,
                    action_id=ACTION_IDS.get(action, 0), client_id=client, reason=reason, more_info=more, sim_tag=tag))
    db.flush()


def list_activities(db: Session, actor: str, account_id: str) -> dict:
    a = get_account(db, account_id)
    require_perm(db, actor, a.safe_name, "viewAuditLog")
    rows = db.query(Activity).filter(Activity.account_id == a.id).order_by(Activity.date.desc(), Activity.id.desc())
    return {"Activities": [{"Date": x.date, "User": x.user, "Action": x.action, "ActionID": x.action_id,
                            "ClientID": x.client_id, "Alert": x.alert, "Reason": x.reason, "MoreInfo": x.more_info}
                           for x in rows.all()]}


def ser_dependent(d: DependentAccount) -> dict:
    sm = {"status": d.status, "lastModifiedTime": d.last_modified}
    if d.cpm_error:
        sm["CPMErrorDetails"] = d.cpm_error
    return {"id": d.id, "name": d.name, "platformId": d.platform_id, "address": d.address,
            "masterAccountId": d.master_account_id, "platformAccountProperties": dict(d.platform_props or {}),
            "secretManagement": sm}


def list_dependents(db: Session, actor: str, master_id: str) -> dict:
    a = get_account(db, master_id)
    require_perm(db, actor, a.safe_name, "listAccounts")
    rows = db.query(DependentAccount).filter(DependentAccount.master_account_id == a.id).order_by(
        DependentAccount.id).all()
    return {"dependentAccounts": [ser_dependent(d) for d in rows], "count": len(rows)}


def list_all_dependents(db: Session, actor: str, master_id: str | None) -> dict:
    if master_id:
        return list_dependents(db, actor, master_id)
    rows = [d for d in db.query(DependentAccount).order_by(DependentAccount.id).all()
            if effective_permissions(db, actor, get_account(db, d.master_account_id).safe_name).get("listAccounts")]
    return {"dependentAccounts": [ser_dependent(d) for d in rows], "count": len(rows)}


def request_cpm(db: Session, ctx: Ctx, account_id: str, op_type: str) -> None:
    """Change / Verify / Reconcile only FLAG the account; the simulated CPM completes it later."""
    a = get_account(db, account_id)
    require_perm(db, ctx.actor, a.safe_name, "initiateCPMAccountManagementOperations")
    action = f"ACCOUNT_{op_type.upper()}_REQUESTED"
    mode = _gate(db, ctx, "change", action, a.id, a.name) if op_type == "change" else None
    before = ser_account(a)["secretManagement"]
    if mode == "SUCCESS_NO_MUTATION":
        audit(db, ctx.audit_actor, action, a.id, _fault_note(mode), rid=ctx.rid, case=ctx.case, before=before,
              after=before)
        return
    pending = db.query(CpmOperation).filter(CpmOperation.account_id == a.id, CpmOperation.op_type == op_type,
                                            CpmOperation.state == "pending").first()
    if not pending:
        t = now()
        db.add(CpmOperation(account_id=a.id, op_type=op_type, requested_by=ctx.actor, requested_at=t,
                            due_at=t + cpm_cycle_seconds(db), case_id=ctx.case,
                            fault_mode=mode if mode in CPM_ONLY_MODES else None))
        a.status, a.cpm_error = "inProcess", None
        add_activity(db, a.id, ctx.actor, f"{op_type.capitalize()} password (flagged for CPM)",
                     reason=f"SupportFlo case {ctx.case}" if ctx.case else "")
    db.flush()
    audit(db, ctx.audit_actor, action, a.id, _fault_note(mode) if not pending else "OK (already flagged)",
          rid=ctx.rid, case=ctx.case, before=before, after=ser_account(a)["secretManagement"],
          detail="Flagged for CPM; completion is asynchronous (read secretManagement.status)")
    raise_if_timeout_after_mutation(mode)


def _complete(db: Session, op: CpmOperation, t: int) -> None:
    a = db.get(Account, op.account_id)
    op.completed_at = t
    if not a:
        op.state = "failed"
        return
    before = ser_account(a)["secretManagement"]
    deps = db.query(DependentAccount).filter(DependentAccount.master_account_id == a.id).order_by(
        DependentAccount.id).all()
    if op.op_type == "change" and op.fault_mode == "CPM_CHANGE_FAILED":
        a.status = "failed"
        a.cpm_error = ("Simulated CPM failure: the CPM could not change the password on the target "
                       "(injected CPM_CHANGE_FAILED). The old password is still valid.")
        op.state = "failed"
        add_activity(db, a.id, CPM_USER, "CPM Change Password Failed", client="CPM", more=a.cpm_error, date=t)
    elif op.op_type == "verify":
        a.status, a.last_verified, a.cpm_error = "succeeded", t, None
        op.state = "succeeded"
        add_activity(db, a.id, CPM_USER, "CPM Verify Password", client="CPM", date=t)
    else:
        a.status, a.last_modified, a.cpm_error = "succeeded", t, None
        a.secret_version += 1
        if op.op_type == "reconcile":
            a.last_reconciled = t
        op.state = "succeeded"
        label = "CPM Change Password" if op.op_type == "change" else "CPM Reconcile Password"
        add_activity(db, a.id, CPM_USER, label, client="CPM", date=t, more=f"New version v{a.secret_version}")
        for i, d in enumerate(deps):
            if op.fault_mode == "DEPENDENT_UPDATE_FAILED" and i == len(deps) - 1:
                d.status = "failed"
                d.cpm_error = (f"Simulated CPM failure: could not update {d.platform_id} "
                               f"{list((d.platform_props or {}).values())[:1]} on {d.address} "
                               "(injected DEPENDENT_UPDATE_FAILED). The usage still holds the OLD password.")
            else:
                d.status, d.last_modified, d.cpm_error = "succeeded", t, None
            add_activity(db, a.id, CPM_USER, f"CPM update dependent {d.platform_id} [{d.name}]: {d.status}",
                         client="CPM", date=t)
    db.flush()
    audit(db, CPM_USER, f"CPM_{op.op_type.upper()}_COMPLETED", a.id, op.state, case=op.case_id, before=before,
          after={**ser_account(a)["secretManagement"],
                 "dependents": [{"id": d.id, "status": d.status} for d in deps]})


def advance_cpm(db: Session, force: bool = False) -> int:
    t = now()
    q = db.query(CpmOperation).filter(CpmOperation.state == "pending")
    if not force:
        q = q.filter(CpmOperation.due_at <= t)
    ops = q.order_by(CpmOperation.id).all()
    for op in ops:
        _complete(db, op, t if force else min(op.due_at, t))
    return len(ops)


def retrieve_password(db: Session, ctx: Ctx, account_id: str, reason: str | None) -> str:
    a = get_account(db, account_id)
    require_perm(db, ctx.actor, a.safe_name, "retrieveAccounts")
    add_activity(db, a.id, ctx.actor, "Retrieve password", reason=reason or "")
    audit(db, ctx.audit_actor, "PASSWORD_RETRIEVE", a.id, "OK", rid=ctx.rid, case=ctx.case,
          detail="Synthetic placeholder returned; no real secret exists in the simulator")
    return f"SIMULATED-SECRET-v{a.secret_version}"


# ======================= applications (legacy AAM) & CCP =======================

def ser_app(app: Application) -> dict:
    return {"AppID": app.app_id, "Description": app.description, "Location": app.location, "Disabled": app.disabled,
            "BusinessOwnerFName": app.bo_fname, "BusinessOwnerLName": app.bo_lname,
            "BusinessOwnerEmail": app.bo_email, "BusinessOwnerPhone": "", "AccessPermittedFrom": 0,
            "AccessPermittedTo": 24, "ExpirationDate": None, "AllowExtendedAuthenticationRestrictions": False}


def get_app(db: Session, app_id: str) -> Application:
    app = db.get(Application, app_id)
    if not app:
        raise SimError(404, "SIM_NOT_FOUND", f"Application [{app_id}] was not found")
    return app


def list_auths(db: Session, app_id: str) -> dict:
    get_app(db, app_id)
    rows = db.query(AppAuth).filter(AppAuth.app_id == app_id).order_by(AppAuth.auth_id).all()
    return {"authentication": [{"AppID": r.app_id, "AuthType": r.auth_type, "AuthValue": r.auth_value,
                                "authID": str(r.auth_id)} for r in rows]}


def ccp_retrieve(db: Session, rid: str, case: str | None, app_id: str | None, safe: str | None,
                 obj: str | None, client_addr: str | None) -> dict:
    target = f"{safe}/{obj}"

    def deny(msg: str):
        audit(db, f"ccp:{app_id}", "CCP_RETRIEVE", target, "DENIED", rid=rid, case=case,
              detail=f"{msg} (client address {client_addr or 'unknown'})")
        raise SimError(403, "APPAP008E", msg, extra={"ErrorMsg": msg})

    mode = check_fault(db, "ccp_retrieve", target, app_id, obj)
    if mode in {"HTTP_503", "HTTP_429", "PERMISSION_DENIED"}:
        audit(db, f"ccp:{app_id}", "CCP_RETRIEVE", target, f"FAULT_{mode}", rid=rid, case=case)
        raise_for_http_fault(mode)
    if not app_id or not safe or not obj:
        raise SimError(400, "APPAP306E", "AppID, Safe and Object are required",
                       extra={"ErrorMsg": "AppID, Safe and Object are required"})
    app = db.get(Application, app_id)
    if not app:
        deny(f"Application [{app_id}] is not defined in the Vault")
    if app.disabled:
        deny(f"Application [{app_id}] is disabled")
    acc = db.query(Account).filter(Account.safe_name == safe, Account.name == obj).first()
    if not acc:
        msg = f"Password object matching query [Safe={safe};Object={obj}] was not found"
        raise SimError(404, "APPAP004E", msg, extra={"ErrorMsg": msg})
    if not effective_permissions(db, app_id, safe).get("retrieveAccounts"):
        deny(f"Application [{app_id}] is not authorized to retrieve from Safe [{safe}]")
    machines = [r.auth_value for r in db.query(AppAuth).filter(AppAuth.app_id == app_id,
                                                                AppAuth.auth_type == "machineAddress").all()]
    if machines and (client_addr or "") not in machines:
        deny(f"Application [{app_id}] is not allowed to retrieve from address [{client_addr}]")
    if mode != "SUCCESS_NO_MUTATION":
        add_activity(db, acc.id, app_id, "Retrieve password", client="AIMWebService", reason="CCP request",
                     more=f"Client address {client_addr}")
    audit(db, f"ccp:{app_id}", "CCP_RETRIEVE", target, _fault_note(mode), rid=rid, case=case,
          detail=f"Client address {client_addr}")
    raise_if_timeout_after_mutation(mode)
    return {"Content": f"SIMULATED-SECRET-v{acc.secret_version}", "UserName": acc.user_name,
            "Address": acc.address, "Safe": acc.safe_name, "Folder": "Root", "Name": acc.name,
            "PolicyID": acc.platform_id, "DeviceType": "Operating System",
            "PasswordChangeInProcess": acc.status == "inProcess"}


# ======================= PSM =======================

def ser_session(s: LiveSession) -> dict:
    end = s.end if s.end else now()
    return {"SessionID": s.session_id, "SessionGuid": s.guid, "User": s.user, "FromIP": s.from_ip,
            "RemoteMachine": s.remote_machine, "AccountUsername": s.account_username,
            "AccountAddress": s.account_address, "AccountID": s.account_id, "SafeName": s.safe_name,
            "Protocol": s.protocol, "ConnectionComponentID": s.connection_component, "Start": s.start,
            "End": s.end, "Duration": end - s.start, "IsLive": s.is_live, "CanTerminate": s.can_terminate and s.is_live,
            "CanSuspend": s.can_suspend and s.is_live, "RiskScore": s.risk_score}


def _match(search: str | None, *values) -> bool:
    return not search or any(search.lower() in str(v).lower() for v in values)


def list_live_sessions(db: Session, search: str | None) -> dict:
    rows = [s for s in db.query(LiveSession).filter(LiveSession.is_live.is_(True)).order_by(LiveSession.start).all()
            if _match(search, s.user, s.account_username, s.remote_machine, s.safe_name, s.account_address)]
    return {"LiveSessions": [ser_session(s) for s in rows], "Total": len(rows)}


def get_session(db: Session, session_id: str) -> LiveSession:
    s = db.get(LiveSession, session_id)
    if not s:
        raise SimError(404, "SIM_NOT_FOUND", f"Session [{session_id}] was not found")
    return s


def terminate_session(db: Session, ctx: Ctx, session_id: str) -> None:
    s = get_session(db, session_id)
    if not s.is_live:
        audit(db, ctx.audit_actor, "PSM_SESSION_TERMINATE", s.session_id, "REJECTED_NOT_LIVE", rid=ctx.rid,
              case=ctx.case)
        raise SimError(400, "SIM_SESSION_NOT_LIVE", f"Session [{session_id}] is not live and cannot be terminated")
    mode = _gate(db, ctx, "terminate_session", "PSM_SESSION_TERMINATE", s.session_id, s.user)
    before = {"IsLive": s.is_live}
    if mode != "SUCCESS_NO_MUTATION":
        t = now()
        s.is_live, s.end = False, t
        db.add(Recording(session_id=s.session_id, user=s.user, account_username=s.account_username,
                         remote_machine=s.remote_machine, start=s.start, end=t, protocol=s.protocol,
                         safe_name=s.safe_name, risk_score=s.risk_score, terminated_by=ctx.audit_actor))
    db.flush()
    audit(db, ctx.audit_actor, "PSM_SESSION_TERMINATE", s.session_id, _fault_note(mode), rid=ctx.rid, case=ctx.case,
          before=before, after={"IsLive": s.is_live}, detail=f"{s.user} -> {s.account_username}@{s.remote_machine}")
    raise_if_timeout_after_mutation(mode)


def list_recordings(db: Session, search: str | None) -> dict:
    rows = [r for r in db.query(Recording).order_by(Recording.start.desc()).all()
            if _match(search, r.user, r.account_username, r.remote_machine, r.safe_name)]
    return {"Recordings": [{"SessionID": r.session_id, "User": r.user, "AccountUsername": r.account_username,
                            "RemoteMachine": r.remote_machine, "Start": r.start, "End": r.end,
                            "Duration": r.end - r.start, "Protocol": r.protocol, "SafeName": r.safe_name,
                            "RiskScore": r.risk_score} for r in rows], "Total": len(rows)}


# ======================= consumer map (portal only, NOT a CyberArk endpoint) =======================

def consumer_map(db: Session, account_id: str) -> dict:
    """Combine what a real integration would combine: safe members with retrieveAccounts (AppIDs and users), the
    Applications registry, dependent accounts and the account's Activities. CyberArk has no single endpoint."""
    a = get_account(db, account_id)
    apps = {x.app_id: x for x in db.query(Application).all()}
    users = {u.username for u in db.query(VaultUser).all()}
    retrievers = []
    for m in db.query(SafeMember).filter(SafeMember.safe_name == a.safe_name).order_by(SafeMember.id).all():
        if not (m.permissions or {}).get("retrieveAccounts") or m.is_predefined:
            continue
        kind = "Group" if m.member_type == "Group" else ("Application" if m.member_name in apps else "User")
        item = {"memberName": m.member_name, "kind": kind}
        if kind == "Application":
            item["machineAddresses"] = [r.auth_value for r in db.query(AppAuth).filter(
                AppAuth.app_id == m.member_name, AppAuth.auth_type == "machineAddress").all()]
            item["disabled"] = apps[m.member_name].disabled
        retrievers.append(item)
    seen: dict[str, dict] = {}
    for act in db.query(Activity).filter(Activity.account_id == a.id, Activity.action == "Retrieve password").all():
        row = seen.setdefault(act.user, {"user": act.user, "count": 0, "last": 0, "clients": set()})
        row["count"] += 1
        row["last"] = max(row["last"], act.date)
        if act.more_info:
            row["clients"].add(act.more_info)
    attributed = []
    for user, row in sorted(seen.items(), key=lambda kv: -kv[1]["last"]):
        perm = effective_permissions(db, user, a.safe_name).get("retrieveAccounts")
        if user in apps and perm:
            why = "Registered AppID and safe member with retrieveAccounts"
        elif user in users and perm:
            why = "Vault user with retrieveAccounts (direct or via group)"
        elif user in users:
            # a known person whose access was removed (e.g. the leaver after offboarding): a past viewer of the secret,
            # which is the reason to rotate it, not an unattributed system consumer
            why = "Vault user, no longer has retrieve access (past viewer: reason to rotate, not a consumer)"
        elif user in apps:
            why = "Registered AppID but NOT a safe member: UNKNOWN consumer"
        else:
            why = "UNKNOWN consumer: not a registered application and not a safe member"
        attributed.append({**row, "clients": sorted(row["clients"]), "attribution": why,
                           "unknown": why.startswith("UNKNOWN") or "UNKNOWN" in why})
    deps = [ser_dependent(d) for d in db.query(DependentAccount).filter(
        DependentAccount.master_account_id == a.id).order_by(DependentAccount.id).all()]
    unknown = [x["user"] for x in attributed if x["unknown"]]
    return {"account": ser_account(a), "retrievers": retrievers, "dependents": deps, "activity": attributed,
            "unknown_consumers": unknown,
            "note": ("CyberArk has no 'consumers of an account' endpoint. This map is assembled from safe members, "
                     "the Applications API, dependent accounts and account Activities. Any unattributed consumer "
                     "means rotation must WAIT (design S3 / T19); that decision belongs to the caller.")}


# ======================= scenario =======================

def get_scenario(db: Session) -> dict:
    return {"unknown_consumer": meta_get(db, "unknown_consumer", "false") == "true",
            "cpm_cycle_seconds": cpm_cycle_seconds(db)}


def set_scenario(db: Session, body: dict, actor: str = "admin") -> dict:
    before = get_scenario(db)
    if "cpm_cycle_seconds" in body:
        secs = int(body["cpm_cycle_seconds"])
        if secs < 0 or secs > 3600:
            raise SimError(422, "SIM_VALIDATION", "cpm_cycle_seconds must be 0..3600")
        meta_set(db, "cpm_cycle_seconds", str(secs))
    if "unknown_consumer" in body:
        on = bool(body["unknown_consumer"])
        meta_set(db, "unknown_consumer", "true" if on else "false")
        db.query(Activity).filter(Activity.sim_tag == "unknown_consumer").delete()
        if on:
            add_activity(db, "21_5", UNKNOWN_CONSUMER_APP, "Retrieve password", client="AIMWebService",
                         reason="CCP request", more="Client address 10.10.30.77", date=now() - 2 * 3600,
                         tag="unknown_consumer")
    after = get_scenario(db)
    audit(db, actor, "SCENARIO_SET", "scenario", "OK", before=before, after=after)
    return after
