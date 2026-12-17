"""Fault injection, admin plane, simulator audit, reset and portal."""
from tests.conftest import ADMIN, PV, UI

MON = "ITOps-Monitoring-Shared"
RAHUL_ID = 10


def _fault(c, op, mode, **kw):
    r = c.post("/_admin/faults", json={"operation": op, "mode": mode, **kw}, headers=ADMIN)
    assert r.status_code == 200, r.text


def test_fault_503_and_429(c):
    _fault(c, "disable_user", "HTTP_503")
    r = c.post(f"{PV}/Users/{RAHUL_ID}/disable")
    assert r.status_code == 503 and r.json()["ErrorCode"]
    assert c.get(f"{PV}/Users/{RAHUL_ID}").json()["enableUser"] is True
    _fault(c, "remove_member", "HTTP_429")
    r = c.delete(f"{PV}/Safes/{MON}/Members/rmehta")
    assert r.status_code == 429 and r.headers["Retry-After"] == "5"
    assert c.delete(f"{PV}/Safes/{MON}/Members/rmehta").status_code == 204  # one-shot


def test_fault_permission_denied(c):
    _fault(c, "terminate_session", "PERMISSION_DENIED")
    assert c.post(f"{PV}/LiveSessions/psm-7f3a91/Terminate").status_code == 403


def test_fault_timeout_after_mutation(c):
    _fault(c, "disable_user", "TIMEOUT_AFTER_MUTATION", target_id="rmehta")
    r = c.post(f"{PV}/Users/{RAHUL_ID}/disable")
    assert r.status_code == 504
    assert c.get(f"{PV}/Users/{RAHUL_ID}").json()["enableUser"] is False  # applied anyway


def test_fault_success_no_mutation(c):
    _fault(c, "remove_member", "SUCCESS_NO_MUTATION")
    assert c.delete(f"{PV}/Safes/{MON}/Members/rmehta").status_code == 204
    assert "rmehta" in {m["memberName"] for m in c.get(f"{PV}/Safes/{MON}/Members").json()["value"]}


def test_fault_ccp(raw_client):
    _fault(raw_client, "ccp_retrieve", "HTTP_503")
    r = raw_client.get("/AIMWebService/api/Accounts", params={"AppID": "APP-Monitoring-Nagios", "Safe": MON,
                                                              "Object": "svc-monitoring"},
                       headers={"X-Sim-Client-Address": "10.10.20.11"})
    assert r.status_code == 503


def test_fault_validation_and_admin_key(c):
    r = c.post("/_admin/faults", json={"operation": "change", "mode": "EXPLODE"}, headers=ADMIN)
    assert r.status_code == 422
    r = c.post("/_admin/faults", json={"operation": "disable_user", "mode": "CPM_CHANGE_FAILED"}, headers=ADMIN)
    assert r.status_code == 422
    assert c.post("/_admin/reset").status_code == 401
    assert c.post("/_admin/reset", headers={"X-Admin-Key": "wrong"}).status_code == 401
    assert c.get("/_admin/faults", headers=ADMIN).json()["faults"] == []
    _fault(c, "change", "HTTP_503")
    assert len(c.get("/_admin/faults", headers=ADMIN).json()["faults"]) == 1
    c.delete("/_admin/faults", headers=ADMIN)
    assert c.get("/_admin/faults", headers=ADMIN).json()["faults"] == []


def test_audit_rows_carry_case_id(c):
    case = "OFF-10482-68E3"
    c.post(f"{PV}/Users/{RAHUL_ID}/disable", headers={"X-SupportFlo-Case-Id": case})
    c.delete(f"{PV}/Safes/{MON}/Members/rmehta", headers={"X-SupportFlo-Case-Id": case})
    rows = c.get("/_sim/audit", params={"case_id": case}).json()["events"]
    assert {r["action"] for r in rows} == {"USER_DISABLE", "SAFE_MEMBER_REMOVE"}
    row = next(r for r in rows if r["action"] == "USER_DISABLE")
    assert row["actor"] == "svc-supportflo" and row["case_id"] == case and row["request_id"].startswith("req-cyb-")
    assert row["before"]["enableUser"] is True and row["after"]["enableUser"] is False
    assert {"at", "actor", "action", "target", "result", "case_id", "before", "after", "request_id"} <= set(row)


def test_reset_restores_seed(c):
    c.post(f"{PV}/Users/{RAHUL_ID}/disable")
    c.delete(f"{PV}/Safes/{MON}/Members/rmehta")
    c.post(f"{PV}/LiveSessions/psm-7f3a91/Terminate")
    c.put("/_admin/scenario", json={"unknown_consumer": True, "cpm_cycle_seconds": 9}, headers=ADMIN)
    assert c.post("/_admin/reset", headers=ADMIN).json()["reset"] is True
    assert c.get(f"{PV}/Users/{RAHUL_ID}").json()["enableUser"] is True
    assert "rmehta" in {m["memberName"] for m in c.get(f"{PV}/Safes/{MON}/Members").json()["value"]}
    assert any(s["SessionID"] == "psm-7f3a91" for s in c.get(f"{PV}/LiveSessions").json()["LiveSessions"])
    assert c.get("/_admin/scenario", headers=ADMIN).json() == {"unknown_consumer": False, "cpm_cycle_seconds": 3}


def test_health_and_unknown_route(raw_client):
    assert raw_client.get("/health").json()["status"] == "ok"
    assert raw_client.get("/ready").json()["vault_users"] >= 10
    r = raw_client.get("/PasswordVault/API/Nope")
    assert r.status_code == 404 and "ErrorCode" in r.json()


# ---------------- portal ----------------

def test_portal_login_required_and_wrong_password(raw_client):
    assert raw_client.get("/_ui/state").status_code == 401
    r = raw_client.post("/_ui/login", json={"username": "pam.admin", "password": "x"}, headers=UI)
    assert r.status_code == 401
    assert raw_client.get("/ui").status_code == 200


def test_portal_state_and_actions(ui):
    st = ui.get("/_ui/state").json()
    assert st["user"] == "pam.admin" and len(st["accounts"]) == 5 and len(st["safes"]) == 4
    assert ui.post("/_ui/actions/users/10/disable").status_code == 403  # CSRF header required
    r = ui.post("/_ui/actions/users/10/disable", headers=UI)
    assert r.status_code == 200 and r.json()["enableUser"] is False
    r = ui.post("/_ui/actions/accounts/21_5/change", headers=UI)
    assert r.json()["secretManagement"]["status"] == "inProcess"
    assert ui.post("/_ui/cpm/run-cycle", headers=UI).json()["completed"] == 1
    assert ui.post("/_ui/actions/sessions/psm-7f3a91/terminate", headers=UI).status_code == 200
    rows = ui.get("/_ui/audit").json()["events"]
    assert any(e["actor"] == "portal:pam.admin" and e["action"] == "USER_DISABLE" for e in rows)


def test_portal_consumer_map_flags_unknown(ui):
    m = ui.get("/_ui/consumers/21_5").json()
    assert m["unknown_consumers"] == []
    assert {r["memberName"] for r in m["retrievers"]} >= {"APP-Monitoring-Nagios", "APP-AE-WF77-ProdMonitor", "rmehta"}
    assert len(m["dependents"]) == 2
    ui.put("/_ui/scenario", json={"unknown_consumer": True}, headers=UI)
    m = ui.get("/_ui/consumers/21_5").json()
    assert m["unknown_consumers"] == ["APP-LEGACY-REPORTING"]


def test_former_member_is_a_past_viewer_not_an_unknown_consumer(ui):
    """After offboarding removes rmehta from the safe, his old retrieval must not raise the T19 unknown-consumer flag."""
    from tests.conftest import SHARED
    r = ui.delete("/PasswordVault/API/Safes/ITOps-Monitoring-Shared/Members/rmehta", headers={"Authorization": SHARED})
    assert r.status_code == 204
    m = ui.get("/_ui/consumers/21_5").json()
    assert m["unknown_consumers"] == []
    row = next(x for x in m["activity"] if x["user"] == "rmehta")
    assert not row["unknown"] and "past viewer" in row["attribution"]
