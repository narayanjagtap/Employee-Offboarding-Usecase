"""
SupportFlo employee-offboarding extension for the Active Directory simulator.

Adds, without changing the existing help-desk behaviour:
  * offboarding seed data (Rahul Mehta EMP-10482, his PAM-owned admin account,
    a same-name decoy for EMP-10483, manager and successor),
  * a groups collection and an OU list (kept in a sidecar JSON file next to
    ad_directory.json so the flat user dictionary format stays unchanged),
  * engine operations used by the canonical /v1/ad API and by the portal:
    discovery by worker id, disable, remove groups, move OU,
  * an audit trail, Idempotency-Key replay store and deterministic fault rules.

The user records stay in ad_directory.json (one flat dict keyed by lower-case
sAMAccountName). Everything else lives in <db name>_offboarding_state.json.
"""
import copy
import json
import os
import re
import uuid
from datetime import datetime, timezone

UAC_NORMAL_ACCOUNT = 512
UAC_ACCOUNTDISABLE_FLAG = 0x0002

DOMAIN_DN = "DC=contoso,DC=sim"
PRIMARY_GROUP = "Domain Users"
DISABLED_USERS_OU = "OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim"
IT_OPS_OU = "OU=Users,OU=IT Operations,DC=contoso,DC=sim"
FINANCE_OU = "OU=Users,OU=Finance,DC=contoso,DC=sim"
ADMIN_OU = "OU=Admin Accounts,OU=Tier1,DC=contoso,DC=sim"
LEGACY_DEFAULT_OU = "CN=Users,DC=bank,DC=corp"

SEED_WHEN_CHANGED = "2026-11-02T09:15:00Z"
SEED_EPOCH = 1793610900  # 2026-11-02T09:15:00Z

DEFAULT_OUS = [
    "CN=Users,DC=contoso,DC=sim",
    IT_OPS_OU,
    FINANCE_OU,
    ADMIN_OU,
    "OU=Service Accounts,DC=contoso,DC=sim",
    DISABLED_USERS_OU,
    LEGACY_DEFAULT_OU,
]

DEFAULT_GROUPS = [
    ("Domain Users", "CN=Domain Users,CN=Users,DC=contoso,DC=sim", "All domain users (primary group, cannot be removed)"),
    ("GG-IT-Operations", "CN=GG-IT-Operations,OU=Groups,DC=contoso,DC=sim", "IT Operations staff"),
    ("GG-IT-Managers", "CN=GG-IT-Managers,OU=Groups,DC=contoso,DC=sim", "IT Operations people managers"),
    ("GG-VPN-Users", "CN=GG-VPN-Users,OU=Groups,DC=contoso,DC=sim", "Remote access VPN"),
    ("GG-FileShare-ITOps-RW", "CN=GG-FileShare-ITOps-RW,OU=Groups,DC=contoso,DC=sim", "\\\\fs01\\itops read/write"),
    ("GG-ServiceNow-ITIL", "CN=GG-ServiceNow-ITIL,OU=Groups,DC=contoso,DC=sim", "ServiceNow ITIL role (SSO-mapped)"),
    ("GG-Server-Admins", "CN=GG-Server-Admins,OU=Tier1 Groups,DC=contoso,DC=sim", "Tier 1 server local administrators"),
    ("GG-Backup-Operators", "CN=GG-Backup-Operators,OU=Tier1 Groups,DC=contoso,DC=sim", "Backup operators (Tier 1)"),
    ("GG-Finance-Users", "CN=GG-Finance-Users,OU=Groups,DC=contoso,DC=sim", "Finance department staff"),
]


def _utc_now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _split_name(display):
    """givenName / sn for a seed display name ("Rahul S. Mehta" -> Rahul, Mehta; "(Admin)" dropped)."""
    toks = re.sub(r"\(.*?\)", " ", display or "").split()
    toks = [t for t in toks if not re.fullmatch(r"[A-Za-z]\.?", t)]  # drop middle initials
    if not toks:
        return "", ""
    return toks[0], (toks[-1] if len(toks) > 1 else "")


def _seed_record(sam, display, upn, employee_id, owner_worker_id, account_type, ou, groups,
                 department, description, immutable_id=""):
    given, sn = _split_name(display)
    return {
        "sAMAccountName": sam,
        "employeeID": employee_id,
        "displayName": display,
        "userPrincipalName": upn,
        "mail": upn if account_type != "ADMIN" else "",
        "email": upn if account_type != "ADMIN" else "",
        "userAccountControl": UAC_NORMAL_ACCOUNT,
        "is_active": True,
        "lockoutTime": 0,
        "is_locked": False,
        "badPwdCount": 0,
        "pwdLastSet": SEED_EPOCH,
        "department": department,
        "last_action": "Initial Provisioning",
        "last_action_time": "2026-11-02 09:15:00",
        "updated_at": SEED_EPOCH,
        # Offboarding attributes
        "distinguishedName": f"CN={display},{ou}",
        "ou": ou,
        "memberOf": list(groups),
        "primaryGroup": PRIMARY_GROUP,
        "account_type": account_type,
        "owner_worker_id": owner_worker_id,
        "onPremisesImmutableId": immutable_id,
        "description": description,
        "whenChanged": SEED_WHEN_CHANGED,
        "givenName": given,
        "sn": sn,
        "whenCreated": SEED_WHEN_CHANGED,
    }


def offboarding_seed_users():
    """The five contoso.sim accounts used by the SupportFlo offboarding demo."""
    return {
        "rmehta": _seed_record(
            "rmehta", "Rahul Mehta", "rahul.mehta@contoso.sim", "EMP-10482", "EMP-10482", "PRIMARY",
            IT_OPS_OU,
            ["Domain Users", "GG-IT-Operations", "GG-VPN-Users", "GG-FileShare-ITOps-RW", "GG-ServiceNow-ITIL"],
            "IT Operations", "IT Operations Engineer", immutable_id="imm-emp-10482-ad-guid=="),
        "rmehta-admin": _seed_record(
            "rmehta-admin", "Rahul Mehta (Admin)", "rmehta-admin@contoso.sim", "", "EMP-10482", "ADMIN",
            ADMIN_OU, ["Domain Users", "GG-Server-Admins", "GG-Backup-Operators"],
            "IT Operations", "Tier 1 admin account - owner EMP-10482 (PAM owner attribute)"),
        "rmehta2": _seed_record(
            "rmehta2", "Rahul S. Mehta", "rahul.mehta2@contoso.sim", "EMP-10483", "EMP-10483", "PRIMARY",
            FINANCE_OU, ["Domain Users", "GG-Finance-Users", "GG-VPN-Users"],
            "Finance", "Finance Analyst"),
        "adesai": _seed_record(
            "adesai", "Anita Desai", "anita.desai@contoso.sim", "EMP-20001", "EMP-20001", "STANDARD",
            IT_OPS_OU, ["Domain Users", "GG-IT-Operations", "GG-IT-Managers", "GG-VPN-Users", "GG-ServiceNow-ITIL"],
            "IT Operations", "IT Operations Manager"),
        "pnair": _seed_record(
            "pnair", "Priya Nair", "priya.nair@contoso.sim", "EMP-20002", "EMP-20002", "STANDARD",
            IT_OPS_OU, ["Domain Users", "GG-IT-Operations", "GG-VPN-Users", "GG-FileShare-ITOps-RW", "GG-ServiceNow-ITIL"],
            "IT Operations", "Senior IT Operations Engineer"),
    }


def apply_offboarding_seed(users, overwrite=False):
    """Adds the offboarding accounts to a user dict. Existing ones are kept (only missing
    attributes are filled) unless overwrite=True. Returns True if anything changed."""
    changed = False
    for key, rec in offboarding_seed_users().items():
        if overwrite or key not in users:
            users[key] = rec
            changed = True
            continue
        existing = users[key]
        for attr, val in rec.items():
            if attr not in existing:
                existing[attr] = copy.deepcopy(val)
                changed = True
    return changed


def default_state():
    return {
        "groups": [{"name": n, "dn": dn, "description": d} for n, dn, d in DEFAULT_GROUPS],
        "ous": list(DEFAULT_OUS),
        "audit": [],
        "idempotency": {},
        "faults": [],
        "seq": 0,
    }


_CASE_RE = re.compile(r"^(OFF-[A-Za-z0-9]+-[A-Za-z0-9]+)(?:[:/|]|$)")


def case_id_from(body_case_id, idempotency_key):
    if body_case_id:
        return str(body_case_id)
    if idempotency_key:
        m = _CASE_RE.match(str(idempotency_key).strip())
        if m:
            return m.group(1)
    return None


class OffboardingEngine:
    """Offboarding operations on top of an ActiveDirectorySimulator instance."""

    OPERATIONS = ("disable", "remove_groups", "move")
    FAULT_MODES = ("HTTP_503", "SUCCESS_NO_MUTATION", "TIMEOUT_AFTER_MUTATION", "PERMISSION_DENIED",
                   "NOT_FOUND", "BUSY")
    # result_code values the engine can return (documentation / clients)
    RESULT_CODES = ("COMPLETED", "ALREADY_IN_DESIRED_STATE", "CONFLICT", "BAD_REQUEST", "NOT_FOUND",
                    "RETRYABLE_ERROR", "UNKNOWN_OUTCOME", "PERMISSION_DENIED")

    # Failure faults that reject the write before anything changes: (http, result_code, ldap code,
    # ldap name, AD diagnostic message, error code, retry-after)
    _REJECT_FAULTS = {
        "PERMISSION_DENIED": (403, "PERMISSION_DENIED", 50, "insufficientAccessRights",
                              "00002098: SecErr: DSID-03150F94, problem 4003 (INSUFF_ACCESS_RIGHTS), data 0",
                              "InsufficientAccessRights", None),
        "NOT_FOUND": (404, "NOT_FOUND", 32, "noSuchObject",
                      "0000208D: NameErr: DSID-03100241, problem 2001 (NO_OBJECT), data 0, best match of: '{base}'",
                      "NoSuchObject", None),
        "BUSY": (503, "RETRYABLE_ERROR", 51, "busy",
                 "00002024: SvcErr: DSID-03380CF3, problem 5001 (BUSY), data 0",
                 "Busy", "2"),
    }

    def __init__(self, ad):
        self.ad = ad
        self.lock = ad.lock
        self.state_path = os.path.splitext(ad.db_path)[0] + "_offboarding_state.json"
        self._state_mtime = 0
        self.state = default_state()
        self._load_state()

    # ------------------------------------------------------------------ state
    def _load_state(self):
        with self.lock:
            if os.path.exists(self.state_path):
                try:
                    with open(self.state_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    base = default_state()
                    base.update({k: v for k, v in data.items() if k in base})
                    self.state = base
                    self._state_mtime = os.path.getmtime(self.state_path)
                    return
                except Exception as e:
                    print(f"[AD Simulator] Warning: could not read {self.state_path}: {e}")
            self.state = default_state()
            self._save_state()

    def _reload_state_if_changed(self):
        try:
            if os.path.exists(self.state_path) and os.path.getmtime(self.state_path) != self._state_mtime:
                self._load_state()
        except Exception:
            pass

    def _save_state(self):
        with self.lock:
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
            self._state_mtime = os.path.getmtime(self.state_path)

    def ensure_seed(self):
        """Idempotently add the offboarding accounts to the loaded directory (startup)."""
        with self.lock:
            if apply_offboarding_seed(self.ad.users):
                self.ad.save()

    def reset(self):
        """Clears audit, idempotency store and faults; restores groups and OUs."""
        with self.lock:
            self.state = default_state()
            self._save_state()

    def refresh(self):
        self.ad.reload_if_changed()
        self._reload_state_if_changed()

    # --------------------------------------------------------------- reading
    def known_ous(self):
        return list(self.state.get("ous") or DEFAULT_OUS)

    def find_key(self, sam):
        if not sam:
            return None
        s = str(sam).strip().lower()
        if s in self.ad.users:
            return s
        for k, u in self.ad.users.items():
            if str(u.get("sAMAccountName", "")).strip().lower() == s:
                return k
        return None

    @staticmethod
    def account_view(u):
        uac = int(u.get("userAccountControl", UAC_NORMAL_ACCOUNT) or UAC_NORMAL_ACCOUNT)
        enabled = (uac & UAC_ACCOUNTDISABLE_FLAG) == 0
        display = u.get("displayName") or u.get("sAMAccountName", "")
        ou = u.get("ou") or LEGACY_DEFAULT_OU
        when = u.get("whenChanged")
        if not when:
            ts = u.get("updated_at") or u.get("pwdLastSet") or 0
            try:
                when = datetime.fromtimestamp(int(ts), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if ts else None
            except Exception:
                when = None
        member_of = u.get("memberOf")
        if member_of is None:
            member_of = [PRIMARY_GROUP]
        return {
            "sAMAccountName": u.get("sAMAccountName", ""),
            "userPrincipalName": u.get("userPrincipalName", ""),
            "displayName": display,
            "employeeID": u.get("employeeID", "") or "",
            "owner_worker_id": u.get("owner_worker_id", "") or "",
            "account_type": u.get("account_type") or "STANDARD",
            "enabled": enabled,
            "userAccountControl": uac,
            "distinguishedName": u.get("distinguishedName") or f"CN={display},{ou}",
            "ou": ou,
            "memberOf": list(member_of),
            "primaryGroup": u.get("primaryGroup") or PRIMARY_GROUP,
            "is_locked": bool(u.get("is_locked", False)),
            "description": u.get("description", "") or "",
            "whenChanged": when,
            "onPremisesImmutableId": u.get("onPremisesImmutableId", "") or "",
            # Added later (additive): real AD naming / lifecycle attributes.
            "givenName": u.get("givenName", "") or "",
            "sn": u.get("sn", "") or "",
            "whenCreated": u.get("whenCreated") or None,
            "recreated": bool(u.get("recreated", False)),
        }

    def get_account(self, sam):
        with self.lock:
            key = self.find_key(sam)
            if not key:
                return None
            return self.account_view(self.ad.users[key])

    def list_accounts(self, contoso_only=True):
        with self.lock:
            items = [self.account_view(u) for u in self.ad.users.values()]
        if contoso_only:
            items = [a for a in items if a["distinguishedName"].lower().endswith(DOMAIN_DN.lower())]
        items.sort(key=lambda a: a["sAMAccountName"].lower())
        return items

    def search_by_worker(self, worker_id):
        """Discovery: employeeID == worker_id (EMPLOYEE_ID) or owner_worker_id == worker_id
        (PAM_OWNER_ATTRIBUTE). Never by name."""
        wid = str(worker_id or "").strip().lower()
        items = []
        if not wid:
            return items
        with self.lock:
            for u in self.ad.users.values():
                emp = str(u.get("employeeID", "") or "").strip().lower()
                owner = str(u.get("owner_worker_id", "") or "").strip().lower()
                method = None
                if emp and emp == wid:
                    method = "EMPLOYEE_ID"
                elif owner and owner == wid:
                    method = "PAM_OWNER_ATTRIBUTE"
                if method:
                    view = self.account_view(u)
                    view["match_method"] = method
                    view["match_status"] = "CONFIRMED"
                    view["actionable"] = True
                    items.append(view)
        items.sort(key=lambda a: (a["account_type"] != "PRIMARY", a["sAMAccountName"].lower()))
        return items

    @staticmethod
    def _name_tokens(text):
        text = re.sub(r"\(.*?\)", " ", str(text or "")).lower()
        return [t for t in re.split(r"[^a-z]+", text) if len(t) > 1]

    @classmethod
    def _name_keys(cls, v):
        """(givenName, sn) and the first/last display-name tokens of an account view."""
        keys = set()
        if v.get("givenName") and v.get("sn"):
            keys.add((v["givenName"].strip().lower(), v["sn"].strip().lower()))
        toks = cls._name_tokens(v.get("displayName"))
        if len(toks) >= 2:
            keys.add((toks[0], toks[-1]))
        return keys

    def name_collisions(self, worker_id, confirmed):
        """Accounts that share a name with a confirmed account of worker_id but carry a different
        (or no) worker id. Reported for operator visibility only: never actionable."""
        wid = str(worker_id or "").strip().lower()
        ref = {}
        for a in confirmed:
            for k in self._name_keys(a):
                ref.setdefault(k, a["sAMAccountName"])
        if not ref:
            return []
        confirmed_sams = {a["sAMAccountName"].lower() for a in confirmed}
        out = []
        with self.lock:
            views = [self.account_view(u) for u in self.ad.users.values()]
        for v in views:
            if v["sAMAccountName"].lower() in confirmed_sams:
                continue
            ids = {x.strip().lower() for x in (v["employeeID"], v["owner_worker_id"]) if x}
            if wid in ids:
                continue
            hit = next((k for k in self._name_keys(v) if k in ref), None)
            if not hit:
                continue
            on = ("givenName+sn" if v.get("givenName") and v.get("sn")
                  and (v["givenName"].lower(), v["sn"].lower()) == hit else "displayName")
            out.append({
                "sAMAccountName": v["sAMAccountName"],
                "displayName": v["displayName"],
                "givenName": v["givenName"],
                "sn": v["sn"],
                "userPrincipalName": v["userPrincipalName"],
                "employeeID": v["employeeID"],
                "owner_worker_id": v["owner_worker_id"],
                "worker_id": v["employeeID"] or v["owner_worker_id"] or None,
                "account_type": v["account_type"],
                "enabled": v["enabled"],
                "distinguishedName": v["distinguishedName"],
                "match_status": "AMBIGUOUS_NAME_ONLY",
                "matched_on": on,
                "collides_with": ref[hit],
                "actionable": False,
                "reason": "Name matches a confirmed account but the worker id differs; never act on a name match.",
            })
        out.sort(key=lambda a: a["sAMAccountName"].lower())
        return out

    def list_groups(self):
        with self.lock:
            views = [self.account_view(u) for u in self.ad.users.values()]
            out = []
            for g in self.state.get("groups", []):
                members = sorted(v["sAMAccountName"] for v in views if g["name"] in v["memberOf"])
                out.append({"name": g["name"], "dn": g["dn"], "description": g.get("description", ""),
                            "members": members})
            return out

    def get_audit(self, case_id=None, target=None):
        with self.lock:
            items = list(self.state.get("audit", []))
        if case_id:
            items = [a for a in items if (a.get("case_id") or "") == case_id]
        if target:
            t = target.strip().lower()
            items = [a for a in items if (a.get("target") or "").lower() == t]
        items.reverse()  # newest first
        return items

    # ---------------------------------------------------------------- faults
    def list_faults(self):
        with self.lock:
            return copy.deepcopy(self.state.get("faults", []))

    def add_fault(self, operation, mode, occurrence=1, target=None):
        op = str(operation or "").strip().lower().replace("-", "_")
        if op not in self.OPERATIONS:
            raise ValueError(f"operation must be one of {', '.join(self.OPERATIONS)}")
        md = str(mode or "").strip().upper()
        if md not in self.FAULT_MODES:
            raise ValueError(f"mode must be one of {', '.join(self.FAULT_MODES)}")
        try:
            occ = int(occurrence if occurrence is not None else 1)
        except (TypeError, ValueError):
            raise ValueError("occurrence must be an integer >= 1")
        if occ < 1:
            raise ValueError("occurrence must be an integer >= 1")
        with self.lock:
            self.state["seq"] = int(self.state.get("seq", 0)) + 1
            rule = {
                "id": f"fault-{self.state['seq']:04d}",
                "operation": op,
                "mode": md,
                "occurrence": occ,
                "target": (str(target).strip() or None) if target else None,
                "seen": 0,
                "triggered": False,
                "triggered_at": None,
                "created_at": _utc_now_iso(),
            }
            self.state.setdefault("faults", []).append(rule)
            self._save_state()
            return copy.deepcopy(rule)

    def clear_faults(self):
        with self.lock:
            n = len(self.state.get("faults", []))
            self.state["faults"] = []
            self._save_state()
            return n

    def _consume_fault(self, operation, sam):
        """Called once per runtime call that passed validation. Returns the mode or None."""
        hit = None
        for rule in self.state.get("faults", []):
            if rule.get("triggered") or rule.get("operation") != operation:
                continue
            if rule.get("target") and rule["target"].strip().lower() != sam.lower():
                continue
            rule["seen"] = int(rule.get("seen", 0)) + 1
            if hit is None and rule["seen"] >= int(rule.get("occurrence", 1)):
                rule["triggered"] = True
                rule["triggered_at"] = _utc_now_iso()
                hit = rule["mode"]
        return hit

    # -------------------------------------------------------------- mutation
    def _next_request_id(self):
        self.state["seq"] = int(self.state.get("seq", 0)) + 1
        return f"req-ad-{self.state['seq']:05d}"

    def _audit(self, actor, action, target, worker_id, before, after, result, case_id, idem_key,
               request_id, extra=None):
        entry = {
            "at": _utc_now_iso(),
            "actor": actor,
            "action": action,
            "target": target,
            "worker_id": worker_id,
            "before": before,
            "after": after,
            "result": result,
            "case_id": case_id,
            "idempotency_key": idem_key,
            "request_id": request_id,
        }
        if extra:
            entry.update(extra)
        audit = self.state.setdefault("audit", [])
        audit.append(entry)
        if len(audit) > 5000:
            del audit[: len(audit) - 5000]

    @staticmethod
    def _materialize(u):
        """Writes default offboarding attributes into a legacy record before mutating it."""
        view = OffboardingEngine.account_view(u)
        for attr in ("distinguishedName", "ou", "memberOf", "primaryGroup", "account_type",
                     "owner_worker_id", "description", "onPremisesImmutableId"):
            if attr not in u or u.get(attr) is None:
                u[attr] = copy.deepcopy(view[attr])

    def execute(self, operation, sam, body, idempotency_key=None, actor="runtime", apply_faults=True):
        """Runs disable / remove_groups / move. Returns (http_status, body_dict, headers)."""
        body = body or {}
        idem_key = (idempotency_key or "").strip() or None
        with self.lock:
            self.refresh()

            # 1. Idempotent replay (runtime only; the key namespace is global).
            if idem_key and idem_key in self.state.get("idempotency", {}):
                stored = self.state["idempotency"][idem_key]
                if stored.get("operation") != operation or stored.get("target", "").lower() != str(sam).lower():
                    return 422, {"result_code": "CONFLICT", "reason": "IDEMPOTENCY_KEY_REUSED",
                                 "message": "Idempotency-Key was already used for a different operation or target"}, {}
                return stored["status"], copy.deepcopy(stored["body"]), {"Idempotent-Replayed": "true"}

            # 2. Target lookup.
            key = self.find_key(sam)
            if not key:
                return 404, {"result_code": "NOT_FOUND", "sAMAccountName": sam}, {}
            u = self.ad.users[key]
            real_sam = u.get("sAMAccountName", key)

            # 3. Input validation.
            expected = str(body.get("expected_worker_id") or "").strip()
            if not expected:
                return 400, {"result_code": "BAD_REQUEST", "reason": "MISSING_EXPECTED_WORKER_ID",
                             "message": "expected_worker_id is required"}, {}
            target_ou = None
            if operation == "move":
                target_ou = str(body.get("target_ou") or "").strip() or DISABLED_USERS_OU
                if target_ou.lower() not in [o.lower() for o in self.known_ous()]:
                    return 400, {"result_code": "BAD_REQUEST", "reason": "UNKNOWN_OU", "target_ou": target_ou,
                                 "known_ous": self.known_ous()}, {}
                target_ou = next(o for o in self.known_ous() if o.lower() == target_ou.lower())
            requested_groups = None
            if operation == "remove_groups":
                params = body.get("parameters") if isinstance(body.get("parameters"), dict) else {}
                if params.get("groups") is not None:
                    raw = params.get("groups")
                    if not isinstance(raw, list) or not all(isinstance(g, str) and g.strip() for g in raw):
                        return 400, {"result_code": "BAD_REQUEST", "reason": "INVALID_GROUPS",
                                     "message": "parameters.groups must be a list of group CNs or DNs"}, {}
                    requested_groups = [self._group_name(g) for g in raw]

            case_id = case_id_from(body.get("case_id"), idem_key)
            exit_ref = body.get("exit_authority_ref")
            execution_id = body.get("execution_id")
            request_id = self._next_request_id()
            extra = {"execution_id": execution_id, "exit_authority_ref": exit_ref,
                     "expected_worker_id": expected}
            emp = str(u.get("employeeID", "") or "").strip()
            owner = str(u.get("owner_worker_id", "") or "").strip()
            worker_id = emp or owner or None
            action = operation

            # 4. Identity revalidation immediately before the write.
            if expected.lower() not in [x.lower() for x in (emp, owner) if x]:
                snap = self._snapshot(operation, u)
                self._audit(actor, action, real_sam, worker_id, snap, snap, "CONFLICT", case_id, idem_key,
                            request_id, dict(extra, reason="IDENTITY_MISMATCH"))
                self._save_state()
                return 409, {"result_code": "CONFLICT", "reason": "IDENTITY_MISMATCH",
                             "sAMAccountName": real_sam, "expected_worker_id": expected,
                             "request_id": request_id}, {}

            # 5. Deterministic fault injection (runtime calls only).
            fault = self._consume_fault(operation, real_sam) if apply_faults else None
            if fault in self._REJECT_FAULTS:
                # The DC rejects the LDAP modify: nothing is written.
                status, rcode, ldap_code, ldap_name, diag, err_code, retry = self._REJECT_FAULTS[fault]
                base = u.get("ou") or DOMAIN_DN
                snap = self._snapshot(operation, u)
                self._audit(actor, action, real_sam, worker_id, snap, snap, rcode, case_id, idem_key,
                            request_id, dict(extra, injected_fault=fault, ldap_result_code=ldap_code))
                self._save_state()
                resp = {"result_code": rcode, "sAMAccountName": real_sam, "request_id": request_id,
                        "error": {"code": err_code, "message": diag.format(base=base)},
                        "ldap": {"resultCode": ldap_code, "resultName": ldap_name,
                                 "diagnosticMessage": diag.format(base=base)},
                        "mutation_applied": False}
                return status, resp, ({"Retry-After": retry} if retry else {})
            if fault == "HTTP_503":
                snap = self._snapshot(operation, u)
                self._audit(actor, action, real_sam, worker_id, snap, snap, "HTTP_503", case_id, idem_key,
                            request_id, dict(extra, injected_fault=True))
                self._save_state()
                return 503, {"result_code": "RETRYABLE_ERROR", "error": {"code": "ServiceUnavailable",
                             "message": "Domain controller temporarily unavailable"},
                             "request_id": request_id}, {"Retry-After": "1"}

            # 6. Apply (or pretend to apply) the change.
            # TIMEOUT_AFTER_MUTATION really writes (LDAP modify is synchronous and did commit); only the
            # reply to the caller is lost.
            mutate = fault in (None, "TIMEOUT_AFTER_MUTATION")
            work = u if mutate else copy.deepcopy(u)
            self._materialize(work)
            before = self._snapshot(operation, work)
            result_body = self._apply(operation, work, body, case_id, exit_ref, target_ou, requested_groups)
            after = self._snapshot(operation, work)
            result_code = result_body["result_code"]

            result_body["account"] = self.account_view(work)
            result_body["request_id"] = request_id
            result_body["observed_at"] = _utc_now_iso()
            if execution_id:
                result_body["execution_id"] = execution_id

            if mutate:
                if result_code == "COMPLETED":
                    now = datetime.now()
                    work["last_action"] = {"disable": "Disabled by SupportFlo",
                                           "remove_groups": "Groups removed by SupportFlo",
                                           "move": "Moved to Disabled Users OU" if target_ou == DISABLED_USERS_OU
                                           else "Moved OU by SupportFlo"}[operation]
                    if actor == "portal":
                        work["last_action"] += " (portal)"
                    work["last_action_time"] = now.strftime("%Y-%m-%d %H:%M:%S")
                    work["updated_at"] = int(now.timestamp())
                    self.ad.save()
                audit_extra = extra
                if fault == "TIMEOUT_AFTER_MUTATION":
                    audit_extra = dict(extra, injected_fault=fault, client_response="UNKNOWN_OUTCOME",
                                       http_status=504)
                self._audit(actor, action, real_sam, worker_id, before, after, result_code, case_id, idem_key,
                            request_id, audit_extra)
                if idem_key:
                    self.state.setdefault("idempotency", {})[idem_key] = {
                        "operation": operation, "target": real_sam, "status": 200,
                        "body": copy.deepcopy(result_body), "at": _utc_now_iso()}
            # SUCCESS_NO_MUTATION: reply as if it worked, persist nothing, no audit, no replay entry,
            # so the caller's independent read-back is what exposes it.
            self._save_state()
            if fault == "TIMEOUT_AFTER_MUTATION":
                # The change is persisted (and stored for Idempotency-Key replay as the real 200 outcome),
                # but the caller only sees a gateway timeout and must read back to learn what happened.
                timeout_body = {
                    "result_code": "UNKNOWN_OUTCOME", "sAMAccountName": real_sam, "request_id": request_id,
                    "observed_at": result_body["observed_at"],
                    "error": {"code": "Timeout", "message": "The LDAP operation timed out waiting for the "
                              "domain controller reply; the change may or may not have been applied. "
                              "Read the account back before retrying."},
                    "ldap": {"resultCode": 85, "resultName": "timeout",
                             "diagnosticMessage": "LDAP_TIMEOUT (client-side): no response received"}}
                if execution_id:
                    timeout_body["execution_id"] = execution_id
                return 504, timeout_body, {}
            return 200, result_body, {}

    # ------------------------------------------------ reconciliation test admin
    # Not part of the runtime API: these simulate someone (or a provisioning source) undoing the
    # offboarding so post-exit reconciliation (design 13.3 / test T24) has something to detect.
    def test_reenable(self, sam, body=None):
        body = body or {}
        with self.lock:
            self.refresh()
            key = self.find_key(sam)
            if not key:
                return 404, {"result_code": "NOT_FOUND", "sAMAccountName": sam}
            u = self.ad.users[key]
            real_sam = u.get("sAMAccountName", key)
            self._materialize(u)
            before = self._snapshot("disable", u)
            request_id = self._next_request_id()
            uac = int(u.get("userAccountControl", UAC_NORMAL_ACCOUNT) or UAC_NORMAL_ACCOUNT)
            if uac & UAC_ACCOUNTDISABLE_FLAG:
                now = datetime.now()
                u["userAccountControl"] = uac & ~UAC_ACCOUNTDISABLE_FLAG
                u["is_active"] = True
                u["whenChanged"] = _utc_now_iso()
                u["last_action"] = "Re-enabled (reconciliation test admin)"
                u["last_action_time"] = now.strftime("%Y-%m-%d %H:%M:%S")
                u["updated_at"] = int(now.timestamp())
                self.ad.save()
                result = "COMPLETED"
            else:
                result = "ALREADY_IN_DESIRED_STATE"
            after = self._snapshot("disable", u)
            wid = (u.get("employeeID") or u.get("owner_worker_id") or None)
            self._audit("test-admin", "test_reenable", real_sam, wid, before, after, result,
                        body.get("case_id"), None, request_id, {"test_admin": True})
            self._save_state()
            return 200, {"result_code": result, "request_id": request_id, "observed_at": _utc_now_iso(),
                         "account": self.account_view(u)}

    def test_recreate(self, sam, body=None):
        """Recreates the account as a new directory object in its original OU (seed OU for the
        demo accounts), keeping sAMAccountName and employeeID. New object => new whenCreated and a
        new source anchor; groups come from the provisioning template (seed) unless body.groups."""
        body = body or {}
        with self.lock:
            self.refresh()
            s = str(sam or "").strip().lower()
            key = self.find_key(s)
            old = self.ad.users.get(key) if key else None
            seed = offboarding_seed_users().get(s)
            if not seed and not old:
                return 404, {"result_code": "NOT_FOUND", "sAMAccountName": sam}
            if seed:
                rec = copy.deepcopy(seed)
            else:
                rec = copy.deepcopy(old)
                self._materialize(rec)
            original_ou = str(body.get("ou") or "").strip() or (seed or {}).get("ou")
            if not original_ou:
                cur = rec.get("ou") or ""
                original_ou = cur if cur and cur.lower() != DISABLED_USERS_OU.lower() else None
            if not original_ou:
                return 400, {"result_code": "BAD_REQUEST", "reason": "ORIGINAL_OU_UNKNOWN",
                             "message": "Pass body.ou for accounts that are not part of the demo seed"}
            if old:
                for attr in ("employeeID", "owner_worker_id"):
                    if old.get(attr):
                        rec[attr] = old[attr]  # employeeID is kept
            if isinstance(body.get("groups"), list):
                groups = [self._group_name(g) for g in body["groups"]]
                primary = rec.get("primaryGroup") or PRIMARY_GROUP
                rec["memberOf"] = [primary] + [g for g in groups if g != primary]
            now = datetime.now()
            now_iso = _utc_now_iso()
            display = rec.get("displayName") or rec.get("sAMAccountName", s)
            rec.update({
                "userAccountControl": UAC_NORMAL_ACCOUNT, "is_active": True, "lockoutTime": 0,
                "is_locked": False, "badPwdCount": 0, "pwdLastSet": int(now.timestamp()),
                "ou": original_ou, "distinguishedName": f"CN={display},{original_ou}",
                "whenCreated": now_iso, "whenChanged": now_iso, "recreated": True,
                "objectGUID": str(uuid.uuid4()),
                "last_action": "Recreated (reconciliation test admin)",
                "last_action_time": now.strftime("%Y-%m-%d %H:%M:%S"), "updated_at": int(now.timestamp()),
            })
            if rec.get("onPremisesImmutableId"):
                rec["onPremisesImmutableId"] = "imm-recreated-" + uuid.uuid4().hex[:12] + "=="
            before = self.account_view(old) if old else None
            self.ad.users[key or s] = rec
            self.ad.save()
            request_id = self._next_request_id()
            after = self.account_view(rec)
            snap = lambda v: None if v is None else {k: v[k] for k in (
                "enabled", "ou", "distinguishedName", "memberOf", "whenCreated", "recreated")}
            self._audit("test-admin", "test_recreate", rec.get("sAMAccountName", s),
                        rec.get("employeeID") or rec.get("owner_worker_id") or None, snap(before), snap(after),
                        "COMPLETED", body.get("case_id"), None, request_id, {"test_admin": True})
            self._save_state()
            return 200, {"result_code": "COMPLETED", "request_id": request_id, "observed_at": now_iso,
                         "account": after}

    @staticmethod
    def _snapshot(operation, u):
        v = OffboardingEngine.account_view(u)
        if operation == "disable":
            return {"enabled": v["enabled"], "userAccountControl": v["userAccountControl"],
                    "description": v["description"]}
        if operation == "remove_groups":
            return {"memberOf": v["memberOf"]}
        return {"ou": v["ou"], "distinguishedName": v["distinguishedName"]}

    def _group_name(self, g):
        """Group CN or DN -> the group name stored in memberOf."""
        g = str(g).strip()
        for grp in self.state.get("groups", []):
            if grp["dn"].lower() == g.lower() or grp["name"].lower() == g.lower():
                return grp["name"]
        m = re.match(r"^CN=([^,]+),", g, re.IGNORECASE)
        return m.group(1) if m else g

    def _apply(self, operation, u, body, case_id, exit_ref, target_ou, requested_groups=None):
        now_iso = _utc_now_iso()
        if operation == "disable":
            uac = int(u.get("userAccountControl", UAC_NORMAL_ACCOUNT) or UAC_NORMAL_ACCOUNT)
            if uac & UAC_ACCOUNTDISABLE_FLAG:
                return {"result_code": "ALREADY_IN_DESIRED_STATE"}
            u["userAccountControl"] = uac | UAC_ACCOUNTDISABLE_FLAG
            u["is_active"] = False
            u["description"] = f"Disabled by SupportFlo {case_id or '-'} ({exit_ref or '-'}) on {now_iso}"
            u["whenChanged"] = now_iso
            return {"result_code": "COMPLETED"}

        if operation == "remove_groups":
            primary = u.get("primaryGroup") or PRIMARY_GROUP
            groups = list(u.get("memberOf") or [])
            extra = {}
            if requested_groups is None:
                removed = [g for g in groups if g != primary]
                retained = [{"group": g, "reason": "PRIMARY_GROUP"} for g in groups if g == primary]
            else:
                req = {g.lower() for g in requested_groups}
                removed = [g for g in groups if g != primary and g.lower() in req]
                retained = [{"group": g, "reason": "PRIMARY_GROUP" if g == primary else "NOT_REQUESTED"}
                            for g in groups if g not in removed]
                have = {g.lower() for g in groups}
                extra = {"requested_groups": list(requested_groups),
                         "not_member": [g for g in requested_groups if g.lower() not in have]}
            retained_names = [r["group"] for r in retained]
            if not removed:
                return dict({"result_code": "ALREADY_IN_DESIRED_STATE", "removed": [], "retained": retained,
                             "removed_groups": [], "retained_groups": retained_names}, **extra)
            u["memberOf"] = [g for g in groups if g not in removed]
            u["whenChanged"] = now_iso
            return dict({"result_code": "COMPLETED", "removed": removed, "retained": retained,
                         "removed_groups": list(removed), "retained_groups": retained_names}, **extra)

        # move
        from_ou = u.get("ou") or LEGACY_DEFAULT_OU
        if from_ou.lower() == target_ou.lower():
            return {"result_code": "ALREADY_IN_DESIRED_STATE", "from_ou": from_ou, "to_ou": target_ou}
        display = u.get("displayName") or u.get("sAMAccountName", "")
        u["ou"] = target_ou
        u["distinguishedName"] = f"CN={display},{target_ou}"
        u["whenChanged"] = now_iso
        return {"result_code": "COMPLETED", "from_ou": from_ou, "to_ou": target_ou}

