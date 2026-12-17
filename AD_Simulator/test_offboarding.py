"""
Pytest suite for the SupportFlo offboarding extension (canonical /v1/ad API, faults,
audit, portal helpers). Uses Flask's test client against a temporary copy of
ad_directory.json, so the real store is never touched and no server is needed.

Run:  .venv\\Scripts\\python -m pytest -q test_offboarding.py
"""
import json
import os
import shutil
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
_TMP = tempfile.mkdtemp(prefix="ad_sim_test_")
_DB = os.path.join(_TMP, "ad_directory.json")
shutil.copy(os.path.join(HERE, "ad_directory.json"), _DB)
os.environ["AD_SIM_DB_FILE"] = _DB
sys.path.insert(0, HERE)

import ad_rest_server as srv  # noqa: E402  (must be imported after AD_SIM_DB_FILE is set)
from ad_simulator import ActiveDirectorySimulator  # noqa: E402

TOKEN = "unit-test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
WORKER = "EMP-10482"
CASE = "OFF-10482-TEST"
DISABLED_OU = "OU=Disabled Users,OU=Offboarding,DC=contoso,DC=sim"


def body(**kw):
    b = {"expected_worker_id": WORKER, "case_id": CASE, "exit_authority_ref": "EXIT-10482-v3",
         "execution_id": "exec-1"}
    b.update(kw)
    return b


def hdr(key=None):
    h = dict(AUTH)
    if key:
        h["Idempotency-Key"] = key
    return h


@pytest.fixture()
def client():
    assert srv.ad.db_path == os.path.abspath(_DB), "tests must run against the temp store"
    srv.app.config["SIM_SHARED_DEMO_TOKEN"] = TOKEN
    c = srv.app.test_client()
    assert c.post("/api/ad/reset_test_data").status_code == 200
    yield c
    srv.app.config["SIM_SHARED_DEMO_TOKEN"] = TOKEN


def audit(c, **params):
    q = "&".join(f"{k}={v}" for k, v in params.items())
    r = c.get(f"/v1/ad/audit?{q}", headers=AUTH)
    assert r.status_code == 200
    return r.get_json()["items"]


# ------------------------------------------------------------------ basics
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "UP", "service": "Active Directory Simulator", "port": 5000}


def test_discovery_primary_and_admin_decoy_excluded(client):
    r = client.get(f"/v1/ad/accounts?worker_id={WORKER}", headers=AUTH)
    assert r.status_code == 200
    d = r.get_json()
    assert d["worker_id"] == WORKER and d["coverage"] == "COMPLETE"
    got = {a["sAMAccountName"]: a for a in d["items"]}
    assert set(got) == {"rmehta", "rmehta-admin"}
    assert got["rmehta"]["match_method"] == "EMPLOYEE_ID"
    assert got["rmehta-admin"]["match_method"] == "PAM_OWNER_ATTRIBUTE"
    assert got["rmehta-admin"]["employeeID"] == ""
    assert got["rmehta-admin"]["owner_worker_id"] == WORKER
    assert got["rmehta-admin"]["account_type"] == "ADMIN"
    assert got["rmehta"]["onPremisesImmutableId"] == "imm-emp-10482-ad-guid=="
    assert "rmehta2" not in got


def test_discovery_unknown_worker_is_verified_empty(client):
    d = client.get("/v1/ad/accounts?worker_id=EMP-99999", headers=AUTH).get_json()
    assert d == {"worker_id": "EMP-99999", "coverage": "COMPLETE", "items": []}


def test_decoy_found_only_by_its_own_worker(client):
    items = client.get("/v1/ad/accounts?worker_id=EMP-10483", headers=AUTH).get_json()["items"]
    assert [a["sAMAccountName"] for a in items] == ["rmehta2"]


def test_get_account_shape_and_404(client):
    r = client.get("/v1/ad/accounts/rmehta", headers=AUTH)
    assert r.status_code == 200
    a = r.get_json()
    for f in ("sAMAccountName", "userPrincipalName", "displayName", "employeeID", "owner_worker_id",
              "account_type", "enabled", "userAccountControl", "distinguishedName", "ou", "memberOf",
              "primaryGroup", "is_locked", "description", "whenChanged", "onPremisesImmutableId"):
        assert f in a, f
    assert "match_method" not in a
    assert a["enabled"] is True and a["userAccountControl"] == 512
    assert a["userPrincipalName"] == "rahul.mehta@contoso.sim"
    assert a["distinguishedName"] == "CN=Rahul Mehta,OU=Users,OU=IT Operations,DC=contoso,DC=sim"
    assert a["memberOf"] == ["Domain Users", "GG-IT-Operations", "GG-VPN-Users", "GG-FileShare-ITOps-RW",
                             "GG-ServiceNow-ITIL"]
    r = client.get("/v1/ad/accounts/nobody", headers=AUTH)
    assert r.status_code == 404 and r.get_json()["result_code"] == "NOT_FOUND"


def test_legacy_users_get_defaults(client):
    a = client.get("/v1/ad/accounts/cub8785", headers=AUTH).get_json()
    assert a["primaryGroup"] == "Domain Users" and a["memberOf"] == ["Domain Users"]
    assert a["account_type"] == "STANDARD" and a["owner_worker_id"] == ""
    assert a["distinguishedName"].startswith("CN=")


# -------------------------------------------------------------------- auth
def test_401_wrong_or_missing_token(client):
    for h in ({"Authorization": "Bearer wrong"}, {}, {"Authorization": TOKEN}):
        r = client.get(f"/v1/ad/accounts?worker_id={WORKER}", headers=h)
        assert r.status_code == 401
        assert r.get_json()["error"]["code"] == "InvalidAuthenticationToken"
    r = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers={"Authorization": "Bearer wrong"})
    assert r.status_code == 401
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["enabled"] is True


def test_dev_mode_without_token_accepts_any(client):
    srv.app.config["SIM_SHARED_DEMO_TOKEN"] = ""
    assert client.get(f"/v1/ad/accounts?worker_id={WORKER}").status_code == 200


def test_legacy_api_and_portal_stay_unauthenticated(client):
    assert client.get("/api/ad/users").status_code == 200
    assert client.get("/api/ad/is_user_exists?username=rmehta").get_json()["exists"] is True
    assert client.get("/api/ad/faults").status_code == 200
    html = client.get("/", headers={"Accept": "text/html"})
    assert html.status_code == 200
    text = html.get_data(as_text=True)
    assert "Active Directory" in text and 'id="view-offboarding"' in text and 'id="view-directory"' in text


# ----------------------------------------------------------------- disable
def test_disable_happy_path_and_already_in_desired_state(client):
    r = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr())
    assert r.status_code == 200
    d = r.get_json()
    assert d["result_code"] == "COMPLETED"
    assert d["account"]["enabled"] is False and d["account"]["userAccountControl"] == 514
    assert d["account"]["description"].startswith(f"Disabled by SupportFlo {CASE} (EXIT-10482-v3) on ")
    # independent read-back
    a = client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()
    assert a["enabled"] is False and a["userAccountControl"] == 514
    # legacy view agrees
    assert client.get("/api/ad/is_account_disabled?username=rmehta").get_json()["is_disabled"] is True
    r2 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr())
    assert r2.status_code == 200 and r2.get_json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    assert r2.get_json()["account"]["description"] == d["account"]["description"]


def test_disable_admin_account_via_owner_attribute(client):
    r = client.post("/v1/ad/accounts/rmehta-admin/disable", json=body(), headers=hdr())
    assert r.status_code == 200 and r.get_json()["result_code"] == "COMPLETED"
    assert client.get("/v1/ad/accounts/rmehta-admin", headers=AUTH).get_json()["enabled"] is False


def test_idempotent_replay_returns_original_response(client):
    key = f"{CASE}:ad:rmehta:disable:v1"
    r1 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(key))
    r2 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(key))
    assert r1.status_code == r2.status_code == 200
    assert r1.get_json() == r2.get_json()
    assert r2.get_json()["result_code"] == "COMPLETED"  # not ALREADY_IN_DESIRED_STATE: it is a replay
    assert r2.headers.get("Idempotent-Replayed") == "true"
    assert len(audit(client, target="rmehta")) == 1  # replay is not a new mutation
    # same key for another target/operation is rejected
    r3 = client.post("/v1/ad/accounts/rmehta-admin/disable", json=body(), headers=hdr(key))
    assert r3.status_code == 422


def test_identity_mismatch_on_decoy_no_mutation(client):
    before = client.get("/v1/ad/accounts/rmehta2", headers=AUTH).get_json()
    for op in ("disable", "remove-groups", "move"):
        r = client.post(f"/v1/ad/accounts/rmehta2/{op}", json=body(), headers=hdr(f"{CASE}:ad:rmehta2:{op}"))
        assert r.status_code == 409, op
        assert r.get_json()["result_code"] == "CONFLICT" and r.get_json()["reason"] == "IDENTITY_MISMATCH"
    after = client.get("/v1/ad/accounts/rmehta2", headers=AUTH).get_json()
    volatile = ("observed_at", "request_id")  # per-read metadata, differs on every GET
    assert {k: v for k, v in after.items() if k not in volatile} == \
        {k: v for k, v in before.items() if k not in volatile}
    ev = audit(client, target="rmehta2")
    assert len(ev) == 3 and all(e["result"] == "CONFLICT" and e["before"] == e["after"] for e in ev)


def test_missing_expected_worker_id_is_400(client):
    for op in ("disable", "remove-groups", "move"):
        r = client.post(f"/v1/ad/accounts/rmehta/{op}", json={"case_id": CASE}, headers=hdr())
        assert r.status_code == 400, op
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["enabled"] is True


def test_unknown_account_write_is_404(client):
    r = client.post("/v1/ad/accounts/ghost/disable", json=body(), headers=hdr())
    assert r.status_code == 404 and r.get_json()["result_code"] == "NOT_FOUND"


# ------------------------------------------------------------ remove-groups
def test_remove_groups_happy_and_repeat(client):
    r = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr())
    assert r.status_code == 200
    d = r.get_json()
    assert d["result_code"] == "COMPLETED"
    assert d["removed"] == ["GG-IT-Operations", "GG-VPN-Users", "GG-FileShare-ITOps-RW", "GG-ServiceNow-ITIL"]
    assert d["retained"] == [{"group": "Domain Users", "reason": "PRIMARY_GROUP"}]
    assert d["account"]["memberOf"] == ["Domain Users"]
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["memberOf"] == ["Domain Users"]
    groups = {g["name"]: g for g in client.get("/v1/ad/groups", headers=AUTH).get_json()["items"]}
    assert "rmehta" not in groups["GG-VPN-Users"]["members"] and "pnair" in groups["GG-VPN-Users"]["members"]
    r2 = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr())
    d2 = r2.get_json()
    assert d2["result_code"] == "ALREADY_IN_DESIRED_STATE" and d2["removed"] == []


# --------------------------------------------------------------------- move
def test_move_default_target_and_repeat(client):
    r = client.post("/v1/ad/accounts/rmehta-admin/move", json=body(), headers=hdr())
    assert r.status_code == 200
    d = r.get_json()
    assert d["result_code"] == "COMPLETED"
    assert d["from_ou"] == "OU=Admin Accounts,OU=Tier1,DC=contoso,DC=sim" and d["to_ou"] == DISABLED_OU
    assert d["account"]["distinguishedName"] == f"CN=Rahul Mehta (Admin),{DISABLED_OU}"
    r2 = client.post("/v1/ad/accounts/rmehta-admin/move", json=body(target_ou=DISABLED_OU), headers=hdr())
    assert r2.get_json()["result_code"] == "ALREADY_IN_DESIRED_STATE"


def test_move_unknown_ou_is_400(client):
    r = client.post("/v1/ad/accounts/rmehta/move", json=body(target_ou="OU=Nowhere,DC=contoso,DC=sim"),
                    headers=hdr())
    assert r.status_code == 400
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["ou"] == \
        "OU=Users,OU=IT Operations,DC=contoso,DC=sim"


# ------------------------------------------------------------------- faults
def test_fault_http_503_then_retry_with_same_key_succeeds(client):
    r = client.post("/api/ad/faults", json={"operation": "disable", "mode": "HTTP_503", "occurrence": 1,
                                            "target": None})
    assert r.status_code == 201
    key = f"{CASE}:ad:rmehta:disable:v1"
    r1 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(key))
    assert r1.status_code == 503
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["enabled"] is True
    r2 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(key))
    assert r2.status_code == 200 and r2.get_json()["result_code"] == "COMPLETED"
    f = client.get("/api/ad/faults").get_json()["items"][0]
    assert f["triggered"] is True
    results = [e["result"] for e in audit(client, case_id=CASE)]
    assert results == ["COMPLETED", "HTTP_503"]


def test_fault_success_no_mutation_caught_by_read_back(client):
    client.post("/api/ad/faults", json={"operation": "remove_groups", "mode": "SUCCESS_NO_MUTATION"})
    r = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr(f"{CASE}:ad:rmehta:rg"))
    assert r.status_code == 200 and r.get_json()["result_code"] == "COMPLETED"
    a = client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()
    assert len(a["memberOf"]) == 5  # nothing actually changed
    # a retry with the same key really executes (the lie was not cached)
    r2 = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr(f"{CASE}:ad:rmehta:rg"))
    assert r2.status_code == 200 and r2.get_json()["result_code"] == "COMPLETED"
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["memberOf"] == ["Domain Users"]


def test_fault_target_and_occurrence(client):
    client.post("/api/ad/faults", json={"operation": "move", "mode": "HTTP_503", "occurrence": 2,
                                        "target": "rmehta"})
    assert client.post("/v1/ad/accounts/rmehta-admin/move", json=body(), headers=hdr()).status_code == 200
    assert client.post("/v1/ad/accounts/rmehta/move", json=body(), headers=hdr()).status_code == 200  # 1st
    client.post("/api/ad/reset_test_data")  # restore state but faults are cleared too -> re-arm
    client.post("/api/ad/faults", json={"operation": "move", "mode": "HTTP_503", "occurrence": 2,
                                        "target": "rmehta"})
    assert client.post("/v1/ad/accounts/rmehta/move", json=body(target_ou="OU=Service Accounts,DC=contoso,DC=sim"),
                       headers=hdr()).status_code == 200
    assert client.post("/v1/ad/accounts/rmehta/move", json=body(), headers=hdr()).status_code == 503  # 2nd
    assert client.post("/v1/ad/accounts/rmehta/move", json=body(), headers=hdr()).status_code == 200  # consumed


def test_fault_admin_validation_list_and_delete(client):
    assert client.post("/api/ad/faults", json={"operation": "explode", "mode": "HTTP_503"}).status_code == 400
    assert client.post("/api/ad/faults", json={"operation": "disable", "mode": "NOPE"}).status_code == 400
    client.post("/api/ad/faults", json={"operation": "disable", "mode": "HTTP_503"})
    assert len(client.get("/api/ad/faults").get_json()["items"]) == 1
    assert client.delete("/api/ad/faults").get_json()["cleared"] == 1
    assert client.get("/api/ad/faults").get_json()["items"] == []


def test_portal_actions_are_not_faulted(client):
    client.post("/api/ad/faults", json={"operation": "disable", "mode": "HTTP_503"})
    r = client.post("/api/ad/offboarding/accounts/rmehta/disable", json=body())
    assert r.status_code == 200 and r.get_json()["result_code"] == "COMPLETED"


# -------------------------------------------------------------------- audit
def test_audit_records_before_after_newest_first_and_filters(client):
    client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr())
    client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr())
    client.post("/v1/ad/accounts/rmehta/move", json=body(), headers=hdr())
    ev = audit(client, case_id=CASE)
    assert [e["action"] for e in ev] == ["move", "remove_groups", "disable"]
    for e in ev:
        for f in ("at", "actor", "action", "target", "worker_id", "before", "after", "result", "case_id",
                  "idempotency_key", "request_id"):
            assert f in e
        assert e["actor"] == "runtime" and e["worker_id"] == WORKER and e["result"] == "COMPLETED"
    dis = ev[2]
    assert dis["before"]["enabled"] is True and dis["after"]["enabled"] is False
    assert dis["before"]["userAccountControl"] == 512 and dis["after"]["userAccountControl"] == 514
    assert ev[0]["after"]["ou"] == DISABLED_OU
    assert audit(client, target="rmehta-admin") == []


def test_audit_case_id_derived_from_idempotency_key(client):
    b = body()
    del b["case_id"]
    client.post("/v1/ad/accounts/rmehta-admin/disable", json=b,
                headers=hdr("OFF-2026-00482:ad:rmehta-admin:disable:v1"))
    ev = audit(client, case_id="OFF-2026-00482")
    assert len(ev) == 1 and ev[0]["idempotency_key"] == "OFF-2026-00482:ad:rmehta-admin:disable:v1"


def test_portal_action_identity_check_and_actor(client):
    r = client.post("/api/ad/offboarding/accounts/rmehta2/disable", json=body())
    assert r.status_code == 409 and r.get_json()["reason"] == "IDENTITY_MISMATCH"
    r = client.post("/api/ad/offboarding/accounts/rmehta/move", json=body(case_id="OFF-10482-PORTAL"))
    assert r.status_code == 200
    ev = client.get("/api/ad/offboarding/audit?case_id=OFF-10482-PORTAL").get_json()["items"]
    assert ev[0]["actor"] == "portal"
    assert client.post("/api/ad/offboarding/accounts/rmehta/explode", json=body()).status_code == 404
    items = client.get("/api/ad/offboarding/accounts").get_json()["items"]
    assert {a["sAMAccountName"] for a in items} == {"rmehta", "rmehta-admin", "rmehta2", "adesai", "pnair"}


# --------------------------------------------------------- reset & migration
def test_reset_clears_audit_faults_and_restores_seed(client):
    client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr("OFF-10482-TEST:k1"))
    client.post("/api/ad/faults", json={"operation": "move", "mode": "HTTP_503"})
    client.post("/api/ad/reset_test_data")
    assert client.get("/v1/ad/accounts/rmehta", headers=AUTH).get_json()["enabled"] is True
    assert audit(client) == []
    assert client.get("/api/ad/faults").get_json()["items"] == []
    # idempotency store is cleared too: same key executes again
    r = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr("OFF-10482-TEST:k1"))
    assert r.get_json()["result_code"] == "COMPLETED" and r.headers.get("Idempotent-Replayed") is None
    # legacy seed still present
    assert client.get("/api/ad/is_user_exists?username=hritik.sontakke").get_json()["exists"] is True


def test_existing_store_is_migrated_idempotently(tmp_path):
    legacy = {"olduser": {"sAMAccountName": "olduser", "employeeID": "EP_500", "displayName": "Old User",
                          "userAccountControl": 512, "is_active": True}}
    db = tmp_path / "ad_directory.json"
    db.write_text(json.dumps(legacy), encoding="utf-8")
    sim = ActiveDirectorySimulator(str(db))
    assert {"olduser", "rmehta", "rmehta-admin", "rmehta2", "adesai", "pnair"} <= set(sim.users)
    # a later startup keeps runtime changes to seeded accounts (no re-seed over demo progress)
    data = json.loads(db.read_text(encoding="utf-8"))
    data["rmehta"]["userAccountControl"] = 514
    db.write_text(json.dumps(data), encoding="utf-8")
    sim2 = ActiveDirectorySimulator(str(db))
    assert sim2.users["rmehta"]["userAccountControl"] == 514
    assert len(sim2.users) == 6
