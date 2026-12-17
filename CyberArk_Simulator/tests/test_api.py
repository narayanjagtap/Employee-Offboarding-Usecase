"""PVWA / CCP / PSM contract behaviour for the Rahul Mehta offboarding scenario."""
from tests.conftest import ADMIN, PIM, PV, SHARED

MON = "ITOps-Monitoring-Shared"
WIN = "ITOps-Windows-Servers"
FIN = "Finance-Shared"


def _uid(c, username):
    users = c.get(f"{PV}/Users", params={"search": username}).json()["Users"]
    return next(u["id"] for u in users if u["username"] == username)


# ---------------- auth ----------------

def test_auth_variants(raw_client, admin_tok):
    c = raw_client
    assert isinstance(admin_tok, str) and len(admin_tok) > 20
    assert c.get(f"{PV}/Safes", headers={"Authorization": admin_tok}).status_code == 200
    assert c.get(f"{PV}/Safes", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200
    assert c.get(f"{PV}/Safes", headers={"Authorization": SHARED}).status_code == 200
    assert c.get(f"{PV}/Safes", headers={"Authorization": f"Bearer {SHARED}"}).status_code == 200
    r = c.get(f"{PV}/Safes", headers={"Authorization": "nope"})
    assert r.status_code == 401 and r.json()["ErrorCode"] == "PASWS006E" and r.json()["request_id"]
    assert r.headers["X-Request-Id"] == r.json()["request_id"]
    assert c.get(f"{PV}/Safes").status_code == 401
    bad = c.post(f"{PV}/auth/CyberArk/Logon", json={"username": "pam.admin", "password": "wrong"})
    assert bad.status_code == 403 and bad.json()["ErrorCode"] == "ITATS004E"
    assert c.post(f"{PV}/Auth/Logoff", headers={"Authorization": admin_tok}).status_code == 200
    assert c.get(f"{PV}/Safes", headers={"Authorization": admin_tok}).status_code == 401


def test_svc_supportflo_logon(raw_client):
    from tests.conftest import S
    tok = raw_client.post(f"{PV}/auth/CyberArk/Logon", json={"username": "svc-supportflo",
                                                             "password": S.svc_password}).json()
    assert raw_client.get(f"{PV}/Users", headers={"Authorization": tok}).status_code == 200


# ---------------- users ----------------

def test_user_search_returns_decoy_and_correlates_by_username(c):
    body = c.get(f"{PV}/Users", params={"search": "Mehta", "ExtendedDetails": "true"}).json()
    names = {u["username"] for u in body["Users"]}
    assert {"rmehta", "rmehta2"} <= names and body["Total"] == len(body["Users"])
    rahul = next(u for u in body["Users"] if u["username"] == "rmehta")
    decoy = next(u for u in body["Users"] if u["username"] == "rmehta2")
    assert rahul["source"] == "LDAP" and rahul["internet"]["businessEmail"] == "rahul.mehta@contoso.sim"
    assert rahul["userDN"] == "CN=Rahul Mehta,OU=Users,OU=IT Operations,DC=contoso,DC=sim"
    assert rahul["groupsMembership"][0]["groupName"] == "ITOps-PAM-Users"
    assert decoy["personalDetails"]["department"] == "Finance"
    plain = c.get(f"{PV}/Users", params={"search": "Mehta"}).json()["Users"][0]
    assert "userDN" not in plain


def test_disable_enable_read_back(c):
    uid = _uid(c, "rmehta")
    r = c.post(f"{PV}/Users/{uid}/disable", headers={"X-SupportFlo-Case-Id": "OFF-10482-A1"})
    assert r.status_code == 200 and r.json()["enableUser"] is False
    assert c.post(f"{PV}/Users/{uid}/disable").status_code == 200  # idempotent in effect
    d = c.get(f"{PV}/Users/{uid}").json()
    assert d["enableUser"] is False and d["distinguishedName"].startswith("CN=Rahul Mehta")
    assert "vaultAuthorization" in d and "lastSuccessfulLoginDate" in d
    assert c.post(f"{PV}/Users/{uid}/enable").json()["enableUser"] is True
    assert c.post(f"{PV}/Users/{uid}/Activate").json()["suspended"] is False


def test_delete_user_blocked(c):
    r = c.delete(f"{PV}/Users/{_uid(c, 'rmehta')}")
    assert r.status_code == 403 and r.json()["ErrorCode"] == "SIM_POLICY_BLOCKED"
    assert "real" in r.json()["ErrorMessage"].lower()


# ---------------- safes & members ----------------

def test_safes_and_members_shape(c):
    safes = c.get(f"{PV}/Safes").json()
    assert {s["safeName"] for s in safes["value"]} == {MON, "Tier1-Admin-rmehta", WIN, FIN}
    assert c.get(f"{PV}/Safes/{MON}").json()["managingCPM"] == "PasswordManager"
    mem = c.get(f"{PV}/Safes/{MON}/Members").json()
    by = {m["memberName"]: m for m in mem["value"]}
    assert by["rmehta"]["permissions"]["retrieveAccounts"] is True
    assert by["APP-AE-WF77-ProdMonitor"]["permissions"]["retrieveAccounts"] is True
    assert len(by["rmehta"]["permissions"]) == 22
    assert "Master" not in by  # predefined hidden by default (real behaviour)
    allm = c.get(f"{PV}/Safes/{MON}/Members", params={"filter": "includePredefinedUsers eq true"}).json()
    assert any(m["memberName"] == "Master" and m["isPredefinedUser"] for m in allm["value"])
    groups = c.get(f"{PV}/Safes/{WIN}/Members", params={"filter": "memberType eq group"}).json()["value"]
    assert {m["memberName"] for m in groups} == {"Vault Admins", "ITOps-PAM-Users"}


def test_member_delete_then_404(c):
    r = c.delete(f"{PV}/Safes/{MON}/Members/rmehta", headers={"X-SupportFlo-Case-Id": "OFF-10482-A1"})
    assert r.status_code == 204
    r2 = c.delete(f"{PV}/Safes/{MON}/Members/rmehta")
    assert r2.status_code == 404 and r2.json()["ErrorCode"] == "SFWS0007"


def test_predefined_member_protected(c):
    r = c.delete(f"{PV}/Safes/{MON}/Members/Master")
    assert r.status_code == 400
    r = c.delete(f"{PV}/Safes/{MON}/Members/PasswordManager")
    assert r.status_code == 400


def test_group_inherited_membership_survives_direct_delete(c):
    assert c.delete(f"{PV}/Safes/{WIN}/Members/rmehta").status_code == 204
    names = {m["memberName"] for m in c.get(f"{PV}/Safes/{WIN}/Members").json()["value"]}
    assert "rmehta" not in names and "ITOps-PAM-Users" in names
    grp = c.get(f"{PV}/UserGroups", params={"search": "ITOps-PAM-Users", "includeMembers": "true"}).json()
    assert "rmehta" in {m["username"] for m in grp["value"][0]["members"]}
    events = c.get("/_sim/audit").json()["events"]
    assert any("inherited via group" in e["detail"] for e in events if e["action"] == "SAFE_MEMBER_REMOVE")


def test_add_and_update_member(c):
    r = c.post(f"{PV}/Safes/{MON}/Members", json={"memberName": "pnair", "permissions": {"listAccounts": True}})
    assert r.status_code == 201 and r.json()["permissions"]["listAccounts"]
    r = c.put(f"{PV}/Safes/{MON}/Members/pnair", json={"permissions": {"useAccounts": True}})
    assert r.json()["permissions"]["useAccounts"] and r.json()["permissions"]["listAccounts"]


# ---------------- accounts & CPM ----------------

def test_accounts_shape_and_owner_property(c):
    body = c.get(f"{PV}/Accounts", params={"filter": f"safeName eq {MON}"}).json()
    assert body["count"] == 1 and body["value"][0]["id"] == "21_5"
    adm = c.get(f"{PV}/Accounts", params={"search": "rmehta-admin"}).json()["value"][0]
    assert adm["platformAccountProperties"]["Owner"] == "EMP-10482"
    a = c.get(f"{PV}/Accounts/21_5").json()
    assert a["secretManagement"]["status"] == "succeeded" and a["secretType"] == "password"
    assert isinstance(a["secretManagement"]["lastModifiedTime"], int)


def test_change_is_async_and_updates_dependents(c):
    before = c.get(f"{PV}/Accounts/21_5").json()["secretManagement"]["lastModifiedTime"]
    r = c.post(f"{PV}/Accounts/21_5/Change", json={"ChangeEntireGroup": False},
               headers={"X-SupportFlo-Case-Id": "OFF-10482-A1"})
    assert r.status_code == 200 and r.content == b""
    assert c.get(f"{PV}/Accounts/21_5").json()["secretManagement"]["status"] == "inProcess"
    assert c.post("/_admin/cpm/run-cycle", headers=ADMIN).json()["completed"] == 1
    sm = c.get(f"{PV}/Accounts/21_5").json()["secretManagement"]
    assert sm["status"] == "succeeded" and sm["lastModifiedTime"] > before
    deps = c.get(f"{PV}/Accounts/21_5/dependentAccounts").json()
    assert deps["count"] == 2
    assert all(d["secretManagement"]["status"] == "succeeded" and d["secretManagement"]["lastModifiedTime"] >= before
               for d in deps["dependentAccounts"])
    assert {d["platformId"] for d in deps["dependentAccounts"]} == {"WinService", "WinScheduledTask"}
    assert c.get(f"{PV}/dependentAccounts", params={"MasterAccountId": "21_5"}).json()["count"] == 2
    audit = c.get("/_sim/audit", params={"case_id": "OFF-10482-A1"}).json()["events"]
    assert {"ACCOUNT_CHANGE_REQUESTED", "CPM_CHANGE_COMPLETED"} <= {e["action"] for e in audit}


def test_change_completes_on_read_after_cycle(c):
    c.put("/_admin/scenario", json={"cpm_cycle_seconds": 0}, headers=ADMIN)
    c.post(f"{PV}/Accounts/23_1/Verify")
    assert c.get(f"{PV}/Accounts/23_1").json()["secretManagement"]["status"] == "succeeded"


def test_cpm_change_failed(c):
    c.post("/_admin/faults", json={"operation": "change", "mode": "CPM_CHANGE_FAILED"}, headers=ADMIN)
    assert c.post(f"{PV}/Accounts/21_5/Change").status_code == 200
    c.post("/_admin/cpm/run-cycle", headers=ADMIN)
    sm = c.get(f"{PV}/Accounts/21_5").json()["secretManagement"]
    assert sm["status"] == "failed" and "CPMErrorDetails" in sm


def test_dependent_update_failed(c):
    c.post("/_admin/faults", json={"operation": "change", "mode": "DEPENDENT_UPDATE_FAILED"}, headers=ADMIN)
    c.post(f"{PV}/Accounts/21_5/Change")
    c.post("/_admin/cpm/run-cycle", headers=ADMIN)
    assert c.get(f"{PV}/Accounts/21_5").json()["secretManagement"]["status"] == "succeeded"
    st = [d["secretManagement"]["status"] for d in
          c.get(f"{PV}/Accounts/21_5/dependentAccounts").json()["dependentAccounts"]]
    assert sorted(st) == ["failed", "succeeded"]


def test_retrieve_needs_permission_and_records_activity(c, admin_tok):
    r = c.post(f"{PV}/Accounts/21_5/Password/Retrieve", json={"reason": "x"})
    assert r.status_code == 403  # svc-supportflo has no retrieveAccounts
    r = c.post(f"{PV}/Accounts/21_5/Password/Retrieve", json={"reason": "break-glass test"},
               headers={"Authorization": admin_tok})
    assert r.status_code == 200 and r.json().startswith("SIMULATED-SECRET-v")
    acts = c.get(f"{PV}/Accounts/21_5/Activities").json()["Activities"]
    assert acts[0]["User"] == "pam.admin" and acts[0]["Action"] == "Retrieve password"
    assert acts[0]["Reason"] == "break-glass test"
    assert {"Date", "User", "Action", "ActionID", "ClientID", "Alert", "Reason", "MoreInfo"} <= set(acts[0])


def test_seed_activities_attribute_consumers(c):
    acts = c.get(f"{PV}/Accounts/21_5/Activities").json()["Activities"]
    users = {a["User"] for a in acts if a["Action"] == "Retrieve password"}
    assert users == {"APP-Monitoring-Nagios", "APP-AE-WF77-ProdMonitor", "rmehta"}


# ---------------- applications & CCP ----------------

def test_applications_legacy_api(c):
    apps = c.get(f"{PIM}/Applications").json()["application"]
    assert {"APP-Monitoring-Nagios", "APP-AE-WF77-ProdMonitor", "APP-Finance-Reporting"} == {a["AppID"] for a in apps}
    auth = c.get(f"{PIM}/Applications/APP-AE-WF77-ProdMonitor/Authentications").json()["authentication"]
    assert {"AuthType": "machineAddress", "AuthValue": "10.10.20.15"}.items() <= next(
        a for a in auth if a["AuthType"] == "machineAddress").items()


def _ccp(client, app_id, addr, safe=MON, obj="svc-monitoring"):
    return client.get("/AIMWebService/api/Accounts", params={"AppID": app_id, "Safe": safe, "Object": obj},
                      headers={"X-Sim-Client-Address": addr})


def test_ccp_success_and_denials(raw_client, c):
    ok = _ccp(raw_client, "APP-AE-WF77-ProdMonitor", "10.10.20.15")
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["Content"].startswith("SIMULATED-SECRET-v") and body["UserName"] == "svc-monitoring"
    assert body["Safe"] == MON and body["PasswordChangeInProcess"] is False
    wrong = _ccp(raw_client, "APP-AE-WF77-ProdMonitor", "10.10.99.99")
    assert wrong.status_code == 403 and wrong.json()["ErrorCode"] == "APPAP008E"
    nonmember = _ccp(raw_client, "APP-Finance-Reporting", "10.20.5.40")
    assert nonmember.status_code == 403
    acts = c.get(f"{PV}/Accounts/21_5/Activities").json()["Activities"]
    assert acts[0]["User"] == "APP-AE-WF77-ProdMonitor" and acts[0]["ClientID"] == "AIMWebService"


def test_ccp_disabled_app(raw_client):
    from app.db import Application, SessionLocal
    with SessionLocal() as db:
        db.get(Application, "APP-Monitoring-Nagios").disabled = True
        db.commit()
    assert _ccp(raw_client, "APP-Monitoring-Nagios", "10.10.20.11").status_code == 403


def test_unknown_consumer_scenario(c):
    assert c.put("/_admin/scenario", json={"unknown_consumer": True}, headers=ADMIN).json()["unknown_consumer"]
    acts = c.get(f"{PV}/Accounts/21_5/Activities").json()["Activities"]
    assert any(a["User"] == "APP-LEGACY-REPORTING" for a in acts)
    apps = {a["AppID"] for a in c.get(f"{PIM}/Applications").json()["application"]}
    members = {m["memberName"] for m in c.get(f"{PV}/Safes/{MON}/Members").json()["value"]}
    assert "APP-LEGACY-REPORTING" not in apps | members
    c.put("/_admin/scenario", json={"unknown_consumer": False}, headers=ADMIN)
    acts = c.get(f"{PV}/Accounts/21_5/Activities").json()["Activities"]
    assert not any(a["User"] == "APP-LEGACY-REPORTING" for a in acts)


# ---------------- PSM ----------------

def test_live_session_terminate(c):
    live = c.get(f"{PV}/LiveSessions", params={"Search": "rmehta"}).json()["LiveSessions"]
    s = next(x for x in live if x["User"] == "rmehta")
    assert s["IsLive"] and s["CanTerminate"] and s["ConnectionComponentID"] == "PSM-RDP"
    assert 24 * 60 <= s["Duration"] <= 27 * 60
    assert c.post(f"{PV}/LiveSessions/{s['SessionID']}/Terminate").status_code == 200
    assert s["SessionID"] not in {x["SessionID"] for x in c.get(f"{PV}/LiveSessions").json()["LiveSessions"]}
    recs = c.get(f"{PV}/Recordings").json()["Recordings"]
    assert any(r["SessionID"] == s["SessionID"] for r in recs)
    again = c.post(f"{PV}/LiveSessions/{s['SessionID']}/Terminate")
    assert again.status_code == 400


# ---------------- decoy ----------------

def test_decoy_untouched_by_rahul_actions(c):
    c.post(f"{PV}/Users/{_uid(c, 'rmehta')}/disable")
    for safe in (MON, WIN, "Tier1-Admin-rmehta"):
        c.delete(f"{PV}/Safes/{safe}/Members/rmehta")
    c.post(f"{PV}/LiveSessions/psm-7f3a91/Terminate")
    decoy = c.get(f"{PV}/Users/{_uid(c, 'rmehta2')}").json()
    assert decoy["enableUser"] is True
    assert "rmehta2" in {m["memberName"] for m in c.get(f"{PV}/Safes/{FIN}/Members").json()["value"]}
    assert any(s["User"] == "rmehta2" for s in c.get(f"{PV}/LiveSessions").json()["LiveSessions"])
    assert c.get(f"{PV}/Accounts/24_1").json()["secretManagement"]["status"] == "succeeded"
