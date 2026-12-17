"""CyberArk steps (8 containment, 8b consumer review + HITL #5, 8c rotation) against an in-process fake PVWA API:
identity by AD ownership (decoy untouched), read-back verification, unknown-consumer block (T19), async CPM result."""
from __future__ import annotations

import json
import os
from urllib.parse import unquote

os.environ["ORCH_NO_APP"] = "1"
os.environ.setdefault("ORCH_SMTP_ENABLED", "false")

import httpx  # noqa: E402
import pytest  # noqa: E402

from app import pam, stages  # noqa: E402
from app.clients import Systems  # noqa: E402
from app.config import Settings, set_settings  # noqa: E402
from app.stages import StageCtx, StageFailed  # noqa: E402
from app.store import Store  # noqa: E402

FULL = {"useAccounts": True, "retrieveAccounts": True, "listAccounts": True}
USE = {"useAccounts": True, "retrieveAccounts": False, "listAccounts": True}


class FakeCyberArk:
    def __init__(self, cpm_fail: bool = False, dep_fail: bool = False, unknown: bool = False, no_disable: bool = False):
        self.cpm_fail, self.dep_fail, self.no_disable = cpm_fail, dep_fail, no_disable
        self.calls: list[tuple[str, str, dict]] = []
        self.t = 1000
        self.users = {
            1: {"id": 1, "username": "rmehta", "source": "LDAP", "componentUser": False, "enableUser": True, "suspended": False,
                "groupsMembership": [{"groupName": "ITOps-PAM-Users"}], "internet": {"businessEmail": "rahul.mehta@contoso.sim"}},
            2: {"id": 2, "username": "rmehta-admin", "source": "LDAP", "componentUser": False, "enableUser": True, "suspended": False,
                "groupsMembership": []},
            3: {"id": 3, "username": "rmehta2", "source": "LDAP", "componentUser": False, "enableUser": True, "suspended": False,
                "groupsMembership": []},
            4: {"id": 4, "username": "PasswordManager", "componentUser": True, "enableUser": True},
        }
        self.members = {
            "ITOps-Monitoring-Shared": [{"memberName": "rmehta", "memberType": "User", "permissions": FULL},
                                        {"memberName": "APP-Monitoring-Nagios", "memberType": "User", "permissions": FULL},
                                        {"memberName": "Vault Admins", "memberType": "Group", "permissions": FULL}],
            "Tier1-Admin-rmehta": [{"memberName": "rmehta", "memberType": "User", "permissions": FULL}],
            "ITOps-Windows-Servers": [{"memberName": "rmehta", "memberType": "User", "permissions": USE},
                                      {"memberName": "ITOps-PAM-Users", "memberType": "Group", "permissions": USE}],
            "Finance-Shared": [{"memberName": "rmehta2", "memberType": "User", "permissions": FULL}],
        }
        sm = {"automaticManagementEnabled": True, "status": "succeeded", "lastModifiedTime": 500}
        self.accounts = {
            "21_5": {"id": "21_5", "name": "svc-monitoring", "userName": "svc-monitoring", "address": "contoso.sim",
                     "safeName": "ITOps-Monitoring-Shared", "platformAccountProperties": {}, "secretManagement": dict(sm)},
            "22_1": {"id": "22_1", "name": "rmehta-admin", "userName": "rmehta-admin", "address": "contoso.sim",
                     "safeName": "Tier1-Admin-rmehta", "platformAccountProperties": {"Owner": "EMP-10482"}, "secretManagement": dict(sm)},
            "23_1": {"id": "23_1", "name": "Administrator-srv-mon-01", "userName": "Administrator", "address": "srv-mon-01",
                     "safeName": "ITOps-Windows-Servers", "platformAccountProperties": {}, "secretManagement": dict(sm)},
            "24_1": {"id": "24_1", "name": "svc-fin-reporting", "userName": "svc-fin-reporting", "address": "contoso.sim",
                     "safeName": "Finance-Shared", "platformAccountProperties": {}, "secretManagement": dict(sm)},
        }
        self.deps = {"21_5": [{"id": "d1", "name": "MonitoringAgentSvc", "platformId": "WinService", "address": "srv-mon-01",
                               "secretManagement": {"status": "succeeded", "lastModifiedTime": 500}}]}
        self.sessions = [{"SessionID": "s-1", "User": "rmehta", "IsLive": True, "AccountUsername": "Administrator",
                          "RemoteMachine": "srv-mon-01", "Protocol": "RDP"},
                         {"SessionID": "s-2", "User": "rmehta2", "IsLive": True}]
        self.activities = [{"User": "APP-Monitoring-Nagios", "Action": "Retrieve password"},
                           {"User": "rmehta", "Action": "Retrieve password"}]
        if unknown:
            self.activities.append({"User": "APP-LEGACY-REPORTING", "Action": "Retrieve password"})
        self.pending: set[str] = set()

    def _cpm(self, aid):  # advance-on-read: the CPM finishes a flagged change on the next read
        if aid in self.pending:
            self.pending.discard(aid)
            self.t += 10
            a = self.accounts[aid]["secretManagement"]
            a.update(status="failed" if self.cpm_fail else "succeeded", lastModifiedTime=self.t)
            for i, d in enumerate(self.deps.get(aid, [])):
                d["secretManagement"] = {"status": "failed" if self.dep_fail and i == 0 else "succeeded", "lastModifiedTime": self.t}

    def __call__(self, req: httpx.Request) -> httpx.Response:
        p = unquote(req.url.path)
        body = json.loads(req.content or b"{}") if req.content else {}
        self.calls.append((req.method, p, dict(req.headers)))
        assert req.headers.get("Authorization") == "t" * 40  # raw PVWA token, no Bearer
        seg = p.split("/")
        if p == "/PasswordVault/API/Users":
            q = (req.url.params.get("search") or "").lower()
            us = [u for u in self.users.values() if not q or q in u["username"].lower() or q == "mehta"]
            return httpx.Response(200, json={"Users": us, "Total": len(us)})
        if p.startswith("/PasswordVault/API/Users/"):
            u = self.users[int(seg[4])]
            if req.method == "POST" and seg[5] == "disable" and not self.no_disable:
                u["enableUser"] = False
            return httpx.Response(200, json=u)
        if p == "/PasswordVault/API/Safes":
            return httpx.Response(200, json={"value": [{"safeUrlId": k, "safeName": k} for k in self.members]})
        if p.startswith("/PasswordVault/API/Safes/") and seg[5] == "Members":
            safe = seg[4]
            if req.method == "DELETE":
                before = len(self.members[safe])
                self.members[safe] = [m for m in self.members[safe] if m["memberName"] != seg[6]]
                return httpx.Response(204 if len(self.members[safe]) < before else 404)
            return httpx.Response(200, json={"value": self.members[safe]})
        if p == "/PasswordVault/API/LiveSessions":
            return httpx.Response(200, json={"LiveSessions": self.sessions})
        if p.endswith("/Terminate"):
            next(s for s in self.sessions if s["SessionID"] == seg[4])["IsLive"] = False
            return httpx.Response(200)
        if p == "/PasswordVault/API/Accounts":
            safe = req.url.params["filter"].split(" eq ")[1]
            return httpx.Response(200, json={"value": [a for a in self.accounts.values() if a["safeName"] == safe]})
        if p.startswith("/PasswordVault/API/Accounts/"):
            aid = seg[4]
            if len(seg) == 5:
                self._cpm(aid)
                return httpx.Response(200, json=self.accounts[aid])
            if seg[5] == "Change":
                self.accounts[aid]["secretManagement"]["status"] = "inProcess"
                self.pending.add(aid)
                return httpx.Response(200)
            if seg[5] == "dependentAccounts":
                self._cpm(aid)
                return httpx.Response(200, json={"dependentAccounts": self.deps.get(aid, [])})
            if seg[5] == "Activities":
                return httpx.Response(200, json={"Activities": self.activities})
        if p.endswith("/Applications"):
            return httpx.Response(200, json={"application": [{"AppID": "APP-Monitoring-Nagios", "Description": "Nagios"}]})
        if p.endswith("/Authentications"):
            return httpx.Response(200, json={"authentication": [{"AuthType": "machineAddress", "AuthValue": "10.10.20.11"}]})
        return httpx.Response(404, json={"ErrorCode": "NOT_IN_FAKE", "ErrorMessage": p})


def fake_ad(req: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"items": [{"sAMAccountName": "rmehta"}, {"sAMAccountName": "rmehta-admin"}], "coverage": "COMPLETE"})


def make(ca: FakeCyberArk, stage: str = "W2_S1b_PAM_Credentials", ctx: dict | None = None):
    s = Settings()
    s.smtp_enabled, s.sim_token, s.cyberark_url, s.ad_url, s.sn_url, s.cpm_wait_seconds = (
        False, "t" * 40, "http://ca.test", "http://ad.test", "", 3)
    set_settings(s)

    def route(req):
        return ca(req) if req.url.host == "ca.test" else fake_ad(req)

    store = Store(":memory:")
    case = store.create_case("OFF-10482-PAM", "EMP-10482", "Rahul Mehta", "exit-2026-482", "python",
                             {"Employee_ID": "EMP-10482", "Employee_Name": "Rahul Mehta", **(ctx or {})})
    run = store.start_run(case["case_id"], stage, "WF2", "python")
    return StageCtx(store, Systems(transport=httpx.MockTransport(route)), case, run, stage), store


def test_containment_by_ad_ownership_never_touches_the_decoy():
    ca = FakeCyberArk()
    x, _ = make(ca, "W2_S1_Security_Containment")
    r = pam.pam_contain(x)
    assert r["verified"] and set(r["users"]) == {"rmehta", "rmehta-admin"}
    assert ca.users[1]["enableUser"] is False and ca.users[2]["enableUser"] is False
    assert ca.users[3]["enableUser"] is True  # rmehta2 (same name search result, owned by EMP-10483)
    assert [s["IsLive"] for s in ca.sessions] == [False, True]  # decoy session untouched
    assert {m["memberName"] for m in ca.members["ITOps-Monitoring-Shared"]} == {"APP-Monitoring-Nagios", "Vault Admins"}
    assert ca.members["Finance-Shared"][0]["memberName"] == "rmehta2"
    assert any(m["memberName"] == "ITOps-PAM-Users" for m in ca.members["ITOps-Windows-Servers"])  # inherited: not removable here
    assert r["personal_rotation"] == ["rmehta-admin"] and r["shared_exposed"] == ["svc-monitoring"]
    assert x.c["PAM_Status"] == "CONTAINED"
    # use-only safe (PSM) is not treated as an exposed credential; decoy safe accounts never listed
    assert not any(p.endswith("Finance-Shared") for _m, p, _h in ca.calls if _m != "GET")
    assert all(h.get("x-supportflo-case-id") == "OFF-10482-PAM" for _m, _p, h in ca.calls)


def test_unverified_disable_fails_step_8b():
    ca = FakeCyberArk(no_disable=True)
    x, _ = make(ca)
    with pytest.raises(StageFailed, match="still enabled"):
        pam.w2_s1b_pam_credentials(x)


def test_consumer_map_then_hitl5_then_verified_rotation():
    ca = FakeCyberArk()
    x, store = make(ca)
    res = pam.w2_s1b_pam_credentials(x)  # runs containment first (no PAM_Status yet, as under an AE containment stage)
    assert res["outcome"] == "HITL_5" and res["tracks"] == {"pam": "ROTATION_AWAITING_APPROVAL"}
    plan = res["hitl"]["payload"]["accounts"]
    assert [p["name"] for p in plan] == ["svc-monitoring"]
    assert plan[0]["applications"][0]["app_id"] == "APP-Monitoring-Nagios" and plan[0]["dependents"][0]["name"] == "MonitoringAgentSvc"
    assert plan[0]["unknown_consumers"] == []
    assert ca.accounts["22_1"]["secretManagement"]["status"] == "succeeded"  # personal credential rotated and verified
    run = store.start_run(x.case["case_id"], "W2_S1c_PAM_Rotate", "WF2", "python")
    y = StageCtx(store, x.sys, store.case(x.case["case_id"]), run, "W2_S1c_PAM_Rotate")
    out = pam.w2_s1c_pam_rotate(y)
    assert out == {"outcome": "NEXT", "tracks": {"pam": "ROTATED_VERIFIED"}}
    assert ca.accounts["21_5"]["secretManagement"]["lastModifiedTime"] > 500
    assert ca.accounts["24_1"]["secretManagement"]["lastModifiedTime"] == 500  # decoy credential never rotated
    assert "password" not in json.dumps(store.case(x.case["case_id"])["context"]).lower().replace("retrieve password", "")


def test_unknown_consumer_blocks_rotation_t19():
    ca = FakeCyberArk(unknown=True)
    x, _ = make(ca)
    res = pam.w2_s1b_pam_credentials(x)
    assert res["outcome"] == "HALTED_PAM_CONSUMERS" and x.c["PAM_Status"] == "WAITING_CONSUMERS"
    assert x.c["PAM_Rotation_Plan"][0]["unknown_consumers"] == ["APP-LEGACY-REPORTING"]
    assert not any(p.endswith("/21_5/Change") for _m, p, _h in ca.calls)


@pytest.mark.parametrize("kw,msg", [({"cpm_fail": True}, "CPM change failed"), ({"dep_fail": True}, "dependents not updated")])
def test_rotation_failures_are_not_reported_as_success(kw, msg):
    ca = FakeCyberArk(**kw)
    plan = [{"id": "21_5", "name": "svc-monitoring", "safe": "ITOps-Monitoring-Shared"}]
    x, _ = make(ca, "W2_S1c_PAM_Rotate", {"PAM_Rotation_Plan": plan, "PAM_Status": "AWAITING_APPROVAL"})
    with pytest.raises(StageFailed, match=msg):
        pam.w2_s1c_pam_rotate(x)
    assert x.c["PAM_Status"] == "FAILED"


def test_closure_waits_for_pam_final_state():
    x, _ = make(FakeCyberArk(), "W2_S6_Close", {"PAM_Status": "AWAITING_APPROVAL"})
    x.sys.sn = object()  # require_sn only checks presence
    assert stages.w2_s6_close(x) == {"outcome": "HALTED_PAM_ROTATION"}
