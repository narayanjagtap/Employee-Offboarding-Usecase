"""
Tests for the additive offboarding features: response metadata, LDAP-shaped fault modes,
server-side name-collision classification, eligible-group removal, reconciliation
test-admin endpoints and the opt-in AD_ADMIN_KEY guard.

Shares the temp store set up by test_offboarding (imported first), so the real
ad_directory.json is never touched.
"""
import re

import pytest

from test_offboarding import AUTH, CASE, DISABLED_OU, WORKER, audit, body, hdr, srv  # noqa: F401
from test_offboarding import client  # noqa: F401  (fixture)

ISO = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
IT_OPS_OU = "OU=Users,OU=IT Operations,DC=contoso,DC=sim"


def fault(c, op, mode, **kw):
    r = c.post("/api/ad/faults", json=dict({"operation": op, "mode": mode}, **kw))
    assert r.status_code == 201, r.get_json()


def get(c, sam):
    return c.get(f"/v1/ad/accounts/{sam}", headers=AUTH).get_json()


# --------------------------------------------------------------- 1. metadata
def test_write_response_has_observed_at_and_echoes_execution_id_from_body(client):
    d = client.post("/v1/ad/accounts/rmehta/disable", json=body(execution_id="exec-77"), headers=hdr()).get_json()
    assert ISO.match(d["observed_at"]) and d["execution_id"] == "exec-77"
    assert d["result_code"] == "COMPLETED" and "account" in d and "request_id" in d


def test_execution_id_from_header_and_on_error_responses(client):
    b = body()
    del b["execution_id"]
    h = dict(hdr(), **{"X-Execution-Id": "exec-hdr-1"})
    d = client.post("/v1/ad/accounts/rmehta/move", json=b, headers=h).get_json()
    assert d["execution_id"] == "exec-hdr-1" and ISO.match(d["observed_at"])
    assert audit(client, target="rmehta")[0]["execution_id"] == "exec-hdr-1"
    # error paths carry the metadata too
    r = client.post("/v1/ad/accounts/ghost/disable", json=b, headers=h)
    assert r.status_code == 404 and r.get_json()["execution_id"] == "exec-hdr-1"
    r = client.post("/v1/ad/accounts/rmehta2/disable", json=b, headers=h)
    assert r.status_code == 409 and ISO.match(r.get_json()["observed_at"])
    # no execution id sent -> none echoed
    b2 = body()
    del b2["execution_id"]
    d = client.post("/v1/ad/accounts/rmehta/disable", json=b2, headers=hdr()).get_json()
    assert "execution_id" not in d and "observed_at" in d


def test_get_account_metadata_and_worker_id(client):
    a = get(client, "rmehta")
    assert ISO.match(a["observed_at"]) and a["request_id"].startswith("req-ad-")
    assert a["worker_id"] == WORKER
    adm = get(client, "rmehta-admin")
    assert adm["employeeID"] == "" and adm["worker_id"] == WORKER  # from owner_worker_id
    assert get(client, "rmehta")["request_id"] != a["request_id"]
    r = client.get("/v1/ad/accounts/nobody", headers=AUTH).get_json()
    assert r["result_code"] == "NOT_FOUND" and "observed_at" in r


# ------------------------------------------------------------------ 2. faults
def test_timeout_after_mutation_applies_change_returns_504(client):
    fault(client, "disable", "TIMEOUT_AFTER_MUTATION")
    key = f"{CASE}:ad:rmehta:disable:v1"
    r = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(key))
    assert r.status_code == 504
    d = r.get_json()
    assert d["result_code"] == "UNKNOWN_OUTCOME" and d["execution_id"] == "exec-1" and "observed_at" in d
    assert "account" not in d
    # the change really happened
    assert get(client, "rmehta")["enabled"] is False
    # replay with the same key returns the real outcome
    r2 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(key))
    assert r2.status_code == 200 and r2.get_json()["result_code"] == "COMPLETED"
    assert r2.headers.get("Idempotent-Replayed") == "true" and r2.get_json()["account"]["enabled"] is False
    # a fresh re-run is a no-op
    r3 = client.post("/v1/ad/accounts/rmehta/disable", json=body(), headers=hdr(f"{key}:rerun"))
    assert r3.status_code == 200 and r3.get_json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    ev = audit(client, target="rmehta")
    assert ev[-1]["result"] == "COMPLETED" and ev[-1]["client_response"] == "UNKNOWN_OUTCOME"
    assert ev[-1]["before"]["enabled"] is True and ev[-1]["after"]["enabled"] is False


@pytest.mark.parametrize("mode,status,code,ldap", [
    ("PERMISSION_DENIED", 403, "PERMISSION_DENIED", 50),
    ("NOT_FOUND", 404, "NOT_FOUND", 32),
    ("BUSY", 503, "RETRYABLE_ERROR", 51),
])
def test_reject_faults_change_nothing(client, mode, status, code, ldap):
    before = get(client, "rmehta")
    fault(client, "remove_groups", mode, target="rmehta")
    r = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr(f"{CASE}:rg:{mode}"))
    assert r.status_code == status
    d = r.get_json()
    assert d["result_code"] == code and d["ldap"]["resultCode"] == ldap and d["mutation_applied"] is False
    assert d["execution_id"] == "exec-1"
    if mode == "BUSY":
        assert r.headers.get("Retry-After") == "2"
    assert get(client, "rmehta")["memberOf"] == before["memberOf"]
    ev = audit(client, target="rmehta")[0]
    assert ev["result"] == code and ev["before"] == ev["after"] and ev["injected_fault"] == mode
    # not cached: retry with the same key executes for real
    r2 = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(), headers=hdr(f"{CASE}:rg:{mode}"))
    assert r2.status_code == 200 and r2.get_json()["result_code"] == "COMPLETED"


def test_new_fault_modes_listed_in_portal(client):
    html = client.get("/", headers={"Accept": "text/html"}).get_data(as_text=True)
    for m in ("TIMEOUT_AFTER_MUTATION", "PERMISSION_DENIED", "NOT_FOUND", "BUSY"):
        assert f'value="{m}"' in html
    assert "Reconciliation test (test admin)" in html
    assert "AMBIGUOUS - name only, not actionable" in html


# -------------------------------------------------------- 3. name collisions
def test_discovery_confirmed_and_name_collisions(client):
    d = client.get(f"/v1/ad/accounts?worker_id={WORKER}", headers=AUTH).get_json()
    assert {a["sAMAccountName"] for a in d["items"]} == {"rmehta", "rmehta-admin"}
    assert all(a["match_status"] == "CONFIRMED" and a["actionable"] is True for a in d["items"])
    coll = {c["sAMAccountName"]: c for c in d["name_collisions"]}
    assert set(coll) == {"rmehta2"}
    c = coll["rmehta2"]
    assert c["match_status"] == "AMBIGUOUS_NAME_ONLY" and c["actionable"] is False
    assert c["worker_id"] == "EMP-10483" and c["matched_on"] == "givenName+sn"
    # the portal helper returns the same classification without a bearer token
    p = client.get(f"/api/ad/offboarding/discovery?worker_id={WORKER}").get_json()
    assert [x["sAMAccountName"] for x in p["name_collisions"]] == ["rmehta2"]


def test_name_collisions_symmetric_and_no_false_positives(client):
    d = client.get("/v1/ad/accounts?worker_id=EMP-10483", headers=AUTH).get_json()
    assert [a["sAMAccountName"] for a in d["items"]] == ["rmehta2"]
    assert {c["sAMAccountName"] for c in d["name_collisions"]} == {"rmehta", "rmehta-admin"}
    d = client.get("/v1/ad/accounts?worker_id=EMP-20001", headers=AUTH).get_json()
    assert d["name_collisions"] == []


# -------------------------------------------------------- 4. eligible groups
def test_remove_selected_groups_only(client):
    b = body(parameters={"groups": ["GG-VPN-Users", "CN=GG-ServiceNow-ITIL,OU=Groups,DC=contoso,DC=sim",
                                    "Domain Users", "GG-Not-A-Member"]})
    d = client.post("/v1/ad/accounts/rmehta/remove-groups", json=b, headers=hdr()).get_json()
    assert d["result_code"] == "COMPLETED"
    assert d["removed_groups"] == ["GG-VPN-Users", "GG-ServiceNow-ITIL"] == d["removed"]
    assert d["retained_groups"] == ["Domain Users", "GG-IT-Operations", "GG-FileShare-ITOps-RW"]
    assert {"group": "Domain Users", "reason": "PRIMARY_GROUP"} in d["retained"]
    assert {"group": "GG-IT-Operations", "reason": "NOT_REQUESTED"} in d["retained"]
    assert d["not_member"] == ["GG-Not-A-Member"]
    assert get(client, "rmehta")["memberOf"] == ["Domain Users", "GG-IT-Operations", "GG-FileShare-ITOps-RW"]
    d2 = client.post("/v1/ad/accounts/rmehta/remove-groups", json=b, headers=hdr()).get_json()
    assert d2["result_code"] == "ALREADY_IN_DESIRED_STATE" and d2["removed_groups"] == []


def test_remove_groups_default_reports_new_fields_and_validates(client):
    d = client.post("/v1/ad/accounts/rmehta-admin/remove-groups", json=body(), headers=hdr()).get_json()
    assert d["removed_groups"] == ["GG-Server-Admins", "GG-Backup-Operators"]
    assert d["retained_groups"] == ["Domain Users"]
    r = client.post("/v1/ad/accounts/rmehta/remove-groups", json=body(parameters={"groups": "GG-VPN-Users"}),
                    headers=hdr())
    assert r.status_code == 400 and r.get_json()["reason"] == "INVALID_GROUPS"


# ----------------------------------------------- 5. reconciliation test admin
def _offboard(c):
    for op in ("disable", "remove-groups", "move"):
        assert c.post(f"/v1/ad/accounts/rmehta/{op}", json=body(), headers=hdr()).status_code == 200


def test_test_admin_reenable(client):
    _offboard(client)
    r = client.post("/api/ad/test/reenable/rmehta")
    assert r.status_code == 200 and r.get_json()["result_code"] == "COMPLETED"
    a = get(client, "rmehta")
    assert a["enabled"] is True and a["userAccountControl"] == 512 and a["ou"] == DISABLED_OU
    items = client.get(f"/v1/ad/accounts?worker_id={WORKER}", headers=AUTH).get_json()["items"]
    assert next(i for i in items if i["sAMAccountName"] == "rmehta")["enabled"] is True
    ev = audit(client, target="rmehta")[0]
    assert ev["actor"] == "test-admin" and ev["action"] == "test_reenable"
    assert ev["before"]["enabled"] is False and ev["after"]["enabled"] is True
    assert client.post("/api/ad/test/reenable/rmehta").get_json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    assert client.post("/api/ad/test/reenable/ghost").status_code == 404


def test_test_admin_recreate(client):
    _offboard(client)
    old = get(client, "rmehta")
    r = client.post("/api/ad/test/recreate/rmehta")
    assert r.status_code == 200
    a = get(client, "rmehta")
    assert a["enabled"] is True and a["recreated"] is True and a["employeeID"] == WORKER
    assert a["ou"] == IT_OPS_OU and a["distinguishedName"] == f"CN=Rahul Mehta,{IT_OPS_OU}"
    assert ISO.match(a["whenCreated"]) and a["whenCreated"] != old["whenCreated"]
    assert a["onPremisesImmutableId"] != old["onPremisesImmutableId"]
    items = client.get(f"/v1/ad/accounts?worker_id={WORKER}", headers=AUTH).get_json()["items"]
    assert "rmehta" in {i["sAMAccountName"] for i in items}
    ev = audit(client, target="rmehta")[0]
    assert ev["actor"] == "test-admin" and ev["action"] == "test_recreate" and ev["after"]["recreated"] is True
    # also works after the account has been deleted through the legacy API
    client.post("/api/ad/delete_user", json={"username": "rmehta-admin"})
    assert client.get("/v1/ad/accounts/rmehta-admin", headers=AUTH).status_code == 404
    assert client.post("/api/ad/test/recreate/rmehta-admin").status_code == 200
    adm = get(client, "rmehta-admin")
    assert adm["enabled"] and adm["owner_worker_id"] == WORKER and adm["recreated"] is True
    # reset restores the seed
    client.post("/api/ad/reset_test_data")
    assert get(client, "rmehta")["recreated"] is False


def test_test_admin_not_under_v1(client):
    assert client.post("/v1/ad/test/reenable/rmehta", headers=AUTH).status_code in (404, 405)


# ----------------------------------------------------- 6. admin key (opt-in)
def test_admin_key_guard(client):
    srv.app.config["AD_ADMIN_KEY"] = "k-123"
    try:
        assert client.get("/api/ad/faults").status_code == 401
        assert client.post("/api/ad/reset_test_data").status_code == 401
        assert client.post("/api/ad/test/reenable/rmehta").status_code == 401
        assert client.get("/api/ad/faults", headers={"X-Admin-Key": "wrong"}).status_code == 401
        k = {"X-Admin-Key": "k-123"}
        assert client.get("/api/ad/faults", headers=k).status_code == 200
        assert client.post("/api/ad/test/reenable/rmehta", headers=k).status_code == 200
        # runtime, legacy and portal pages are not affected
        assert client.get(f"/v1/ad/accounts?worker_id={WORKER}", headers=AUTH).status_code == 200
        assert client.get("/api/ad/users").status_code == 200
        assert client.get("/", headers={"Accept": "text/html"}).status_code == 200
    finally:
        srv.app.config["AD_ADMIN_KEY"] = ""
    assert client.get("/api/ad/faults").status_code == 200
