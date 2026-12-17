"""SupportFlo offboarding role of the Intune simulator (run: .venv\\Scripts\\python -m pytest test_supportflo_offboarding.py).

Each test runs on its own temporary directory file, so the live intune_directory.json is never touched."""
import json

import pytest

import intune_rest_server as srv
from intune_simulator import DECOY_DEVICE_ID, RAHUL_UPN, IntuneSimulator

CASE = "OFF-10482-TEST"


@pytest.fixture
def c(tmp_path, monkeypatch):
    sim = IntuneSimulator(db_path=str(tmp_path / "intune.json"))
    monkeypatch.setattr(srv, "intune", sim)
    monkeypatch.setattr(srv, "SHARED_DEMO_TOKEN", "")
    client = srv.app.test_client()
    client.sim = sim
    return client


def cmd(c, device, command, key=None, worker="EMP-10482"):
    headers = {"Idempotency-Key": key} if key else {}
    return c.post(f"/v1/intune/devices/{device}/commands", headers=headers,
                  json={"command": command, "expected_worker_id": worker, "case_id": CASE, "execution_id": "run-1"})


def test_rahul_uses_the_entra_m365_upn(c):
    devs = c.get("/v1/intune/devices?worker_id=EMP-10482").get_json()["items"]
    assert {d["userPrincipalName"] for d in devs} == {RAHUL_UPN} == {d["emailAddress"] for d in devs}


def test_discovery_by_worker_id_excludes_same_name_decoy(c):
    r = c.get("/v1/intune/devices?worker_id=EMP-10482").get_json()
    assert r["coverage"] == "COMPLETE"
    assert {d["id"] for d in r["items"]} == {"dev-10482-win", "dev-10482-ios", "dev-10482-and"}
    assert {d["managedDeviceOwnerType"] for d in r["items"]} == {"company", "personal"}
    decoy = c.get(f"/v1.0/deviceManagement/managedDevices/{DECOY_DEVICE_ID}").get_json()
    assert decoy["userDisplayName"] == "Rahul S. Mehta" and decoy["workerId"] == "EMP-10483"
    assert c.get("/v1/intune/devices").status_code == 400
    assert c.get("/v1/intune/devices?worker_id=EMP-99999").get_json()["items"] == []


def test_offline_laptop_lock_is_pending_until_check_in_with_case_and_callback(c, monkeypatch):
    sent = []
    monkeypatch.setattr(c.sim, "_send_callback", lambda op: (sent.append(dict(op)), op.update(callbackDelivered=True)))
    r = c.post("/v1/intune/devices/dev-10482-win/commands",
               json={"command": "remoteLock", "expected_worker_id": "EMP-10482", "case_id": CASE,
                     "callbackUrl": "http://orch.test/api/callbacks/intune"})
    assert r.status_code == 202
    op = r.get_json()
    assert op["status"] == "PENDING" and op["case_id"] == CASE and op["requestedBy"] == "supportflo-runtime"
    assert r.headers["Operation-Location"] == f"/v1/operations/{op['operation_id']}"
    assert not sent  # no false success while offline
    c.post("/api/intune/devices/dev-10482-win/checkin")
    done = c.get(f"/v1/operations/{op['operation_id']}").get_json()
    assert done["status"] == "COMPLETED" and done["case_id"] == CASE
    assert sent and sent[0]["status"] == "COMPLETED"
    audit = c.get("/api/intune/dashboard").get_json()["auditEvents"]
    assert any(e["correlationId"] == CASE and e["activity"] == "Complete Pending Action remoteLock" for e in audit)


def test_byod_retire_completes_and_full_wipe_is_blocked(c):
    assert cmd(c, "dev-10482-ios", "retire").get_json()["status"] == "COMPLETED"
    r = cmd(c, "dev-10482-ios", "wipe")
    assert r.status_code == 403 and r.get_json()["error"]["code"] == "PolicyBlocked"


def test_idempotency_key_replays_without_a_duplicate_command(c):
    a = cmd(c, "dev-10482-win", "remoteLock", key=f"{CASE}-intune-dev-10482-win-remoteLock")
    b = cmd(c, "dev-10482-win", "remoteLock", key=f"{CASE}-intune-dev-10482-win-remoteLock")
    assert a.status_code == b.status_code == 202
    assert a.get_json()["operation_id"] == b.get_json()["operation_id"] and b.get_json()["idempotent_replay"]
    ops = [o for o in c.get("/v1/operations").get_json()["value"] if o["device_id"] == "dev-10482-win"]
    assert len(ops) == 1


def test_identity_mismatch_on_the_decoy_changes_nothing(c):
    before = c.get(f"/v1.0/deviceManagement/managedDevices/{DECOY_DEVICE_ID}").get_json()
    r = cmd(c, DECOY_DEVICE_ID, "remoteLock")  # expects EMP-10482, device belongs to EMP-10483
    assert r.status_code == 409 and r.get_json()["reason"] == "IDENTITY_MISMATCH"
    after = c.get(f"/v1.0/deviceManagement/managedDevices/{DECOY_DEVICE_ID}").get_json()
    assert after["managementState"] == before["managementState"]
    assert c.get("/v1/operations").get_json()["count"] == 0


def test_old_directory_is_fixed_in_place_without_reset(tmp_path):
    db = tmp_path / "old.json"
    IntuneSimulator(db_path=str(db))  # seeds a fresh directory, then we make it look like the old version
    data = json.loads(db.read_text(encoding="utf-8"))
    for d in data["managedDevices"].values():
        if d["workerId"] == "EMP-10482":
            d["userPrincipalName"] = d["emailAddress"] = "rahul.mehta@bank.corp"
    del data["managedDevices"][DECOY_DEVICE_ID]
    data["operations"]["keep-me"] = {"operation_id": "keep-me", "device_id": "x", "status": "COMPLETED"}
    db.write_text(json.dumps(data), encoding="utf-8")
    fixed = IntuneSimulator(db_path=str(db))
    devs = fixed.find_devices_by_worker("EMP-10482")
    assert {d["userPrincipalName"] for d in devs} == {RAHUL_UPN}
    assert DECOY_DEVICE_ID in fixed.data["managedDevices"]
    assert "keep-me" in fixed.data["operations"]  # existing data preserved


# -------------------- realism / robustness additions --------------------

def test_rahul_corporate_phone_laptop_model_and_autopilot_upn(c):
    devs = {d["serialNumber"]: d for d in c.get("/v1/intune/devices?worker_id=EMP-10482").get_json()["items"]}
    mob = devs["MOB-10482"]
    assert mob["managedDeviceOwnerType"] == "company" and mob["operatingSystem"] == "Android"
    assert mob["deviceEnrollmentType"] == "androidEnterpriseFullyManaged" and mob["onlineStatus"] == "online"
    assert devs["PF4X10482"]["model"] == "Dell Latitude 7450"
    ap = c.get("/v1.0/deviceManagement/windowsAutopilotDeviceIdentities/ap-10482-win").get_json()
    assert ap["userPrincipalName"] == RAHUL_UPN and ap["model"] == "Dell Latitude 7450"


def test_old_directory_gets_phone_model_and_autopilot_fix_without_reset(tmp_path):
    db = tmp_path / "old.json"
    IntuneSimulator(db_path=str(db))
    data = json.loads(db.read_text(encoding="utf-8"))
    del data["managedDevices"]["dev-10482-and"]
    data["managedDevices"]["dev-10482-win"]["model"] = "ThinkPad X1 Carbon Gen 11"
    data["windowsAutopilotDeviceIdentities"]["ap-10482-win"]["userPrincipalName"] = "rahul.mehta@bank.corp"
    data["managedDevices"]["dev-10482-win"]["isLocked"] = True  # existing state must survive
    db.write_text(json.dumps(data), encoding="utf-8")
    fixed = IntuneSimulator(db_path=str(db))
    assert "dev-10482-and" in fixed.data["managedDevices"]
    assert fixed.data["managedDevices"]["dev-10482-win"]["model"] == "Dell Latitude 7450"
    assert fixed.data["managedDevices"]["dev-10482-win"]["isLocked"] is True
    assert fixed.data["windowsAutopilotDeviceIdentities"]["ap-10482-win"]["userPrincipalName"] == RAHUL_UPN
    assert fixed.apply_data_fixes() is False  # idempotent


def test_byod_wipe_cannot_be_forced_by_runtime_caller(c):
    r = c.post("/v1/intune/devices/dev-10482-ios/commands",
               json={"command": "wipe", "expected_worker_id": "EMP-10482", "parameters": {"forceByodWipe": True}})
    assert r.status_code == 403 and r.get_json()["error"]["code"] == "PolicyBlocked"
    c.post("/api/intune/settings", json={"allowByodFullWipe": True})  # only the admin policy toggle allows it
    assert cmd(c, "dev-10482-ios", "wipe").status_code == 202


def test_wipe_not_supported_on_personal_android_even_with_toggle(c):
    c.post("/api/intune/settings", json={"allowByodFullWipe": True})
    r = cmd(c, "dev-101-and", "wipe", worker="EP_101")
    assert r.status_code == 400 and r.get_json()["error"]["reason"] == "WIPE_NOT_SUPPORTED_ON_PERSONAL_ANDROID"
    assert cmd(c, "dev-101-and", "retire", worker="EP_101").status_code == 202


def test_missing_or_unknown_command_is_400_and_lock_alias(c):
    r = c.post("/v1/intune/devices/dev-10482-win/commands", json={"expected_worker_id": "EMP-10482"})
    assert r.status_code == 400 and r.get_json()["reason"] == "COMMAND_REQUIRED"
    assert c.get("/v1/operations").get_json()["count"] == 0
    assert cmd(c, "dev-10482-win", "selfDestruct").status_code == 400
    r = cmd(c, "dev-10482-win", "lock")
    assert r.status_code == 202 and r.get_json()["action"] == "remoteLock"


def test_idempotency_key_bound_to_device_and_command(c):
    key = f"{CASE}-k1"
    assert cmd(c, "dev-10482-win", "remoteLock", key=key).status_code == 202
    r = cmd(c, "dev-10482-ios", "remoteLock", key=key)
    assert r.status_code == 409 and r.get_json()["reason"] == "IDEMPOTENCY_KEY_REUSED"
    r = cmd(c, "dev-10482-win", "retire", key=key)
    assert r.status_code == 409 and r.get_json()["reason"] == "IDEMPOTENCY_KEY_REUSED"
    assert cmd(c, "CORP-LAP-10482", "remoteLock", key=key).get_json()["idempotent_replay"]  # same device by name


def test_v1_responses_and_operation_reads_carry_request_id_and_observed_at(c):
    r = c.get("/v1/intune/devices?worker_id=EMP-10482")
    body = r.get_json()
    assert body["request_id"] and body["observed_at"].endswith("Z") and r.headers["request-id"] == body["request_id"]
    op = cmd(c, "dev-10482-win", "remoteLock").get_json()
    assert op["request_id"] and op["observed_at"]
    for path in (f"/v1/operations/{op['operation_id']}", f"/v1.0/operations/{op['operation_id']}"):
        read = c.get(path).get_json()
        assert read["request_id"] and read["observed_at"] and read["operation_id"] == op["operation_id"]
    assert c.get("/v1/intune/devices").get_json()["request_id"]  # errors too
    assert "request_id" not in c.get("/v1.0/deviceManagement/managedDevices/dev-10482-win").get_json()  # Graph shape


def test_429_has_retry_after_and_one_shot_fault_clears(c):
    assert c.post("/api/intune/devices/dev-101-win/fault", json={"faultMode": "HTTP_429", "count": 2,
                                                                  "retryAfterSeconds": 7}).status_code == 200
    for _ in range(2):
        r = cmd(c, "dev-101-win", "syncDevice", worker="EP_101")
        assert r.status_code == 429 and r.headers["Retry-After"] == "7"
    assert cmd(c, "dev-101-win", "syncDevice", worker="EP_101").status_code == 202
    dev = c.get("/v1.0/deviceManagement/managedDevices/dev-101-win").get_json()
    assert dev["faultMode"] == "NONE"
    # Graph path also sends Retry-After; a fault without count stays until cleared
    c.post("/api/intune/devices/dev-101-win/fault", json={"faultMode": "HTTP_429"})
    for _ in range(3):
        r = c.post("/v1.0/deviceManagement/managedDevices/dev-101-win/syncDevice", json={})
        assert r.status_code == 429 and r.headers["Retry-After"] == "5"
    assert c.post("/api/intune/devices/dev-101-win/fault", json={"faultMode": "BOGUS"}).status_code == 400


def test_timeout_after_accept_records_command_and_key_replays_it(c):
    c.post("/api/intune/devices/dev-10482-win/fault", json={"faultMode": "TIMEOUT_AFTER_ACCEPT", "count": 1})
    key = f"{CASE}-timeout"
    r = cmd(c, "dev-10482-win", "remoteLock", key=key)
    assert r.status_code == 504 and "operation_id" not in r.get_json()
    ops = [o for o in c.get("/v1/operations").get_json()["value"] if o["device_id"] == "dev-10482-win"]
    assert len(ops) == 1 and ops[0]["status"] == "PENDING" and ops[0]["case_id"] == CASE
    again = cmd(c, "dev-10482-win", "remoteLock", key=key)
    assert again.status_code == 202 and again.get_json()["idempotent_replay"]
    assert again.get_json()["operation_id"] == ops[0]["operation_id"]
    assert len([o for o in c.get("/v1/operations").get_json()["value"] if o["device_id"] == "dev-10482-win"]) == 1


def test_device_action_results_track_the_queue_for_polling(c):
    op = cmd(c, "dev-10482-win", "remoteLock").get_json()
    recs = c.get("/v1.0/deviceManagement/managedDevices/dev-10482-win?$select=deviceActionResults").get_json()
    rec = recs["deviceActionResults"][-1]
    assert rec["actionName"] == "remoteLock" and rec["actionState"] == "pending"
    assert rec["startDateTime"] and rec["lastUpdatedDateTime"]
    c.post("/api/intune/devices/dev-10482-win/checkin")
    rec = c.get("/v1.0/deviceManagement/managedDevices/dev-10482-win").get_json()["deviceActionResults"][-1]
    assert rec["actionState"] == "done" and rec["operationId"] == op["operation_id"]
    # an already-retired device that goes offline cannot receive a later queued command: it fails at check-in
    cmd(c, "dev-10482-ios", "retire")
    c.post("/api/intune/devices/dev-10482-ios/toggle_online", json={"onlineStatus": "offline"})
    op2 = cmd(c, "dev-10482-ios", "remoteLock").get_json()
    c.post("/api/intune/devices/dev-10482-ios/checkin")
    assert c.get(f"/v1/operations/{op2['operation_id']}").get_json()["status"] == "FAILED"
    rec = c.get("/v1.0/deviceManagement/managedDevices/dev-10482-ios").get_json()["deviceActionResults"][-1]
    assert rec["actionState"] == "failed"


def test_callback_is_labelled_simulator_convenience(c, monkeypatch):
    monkeypatch.setattr(c.sim, "_send_callback", lambda op: None)
    op = c.post("/v1/intune/devices/dev-10482-win/commands",
                json={"command": "remoteLock", "callbackUrl": "http://orch.test/cb"}).get_json()
    assert op["callbackMode"] == "SIMULATOR_CONVENIENCE" and "deviceActionResults" in op["callbackNote"]
    assert "callbackMode" not in cmd(c, "dev-10482-win", "syncDevice").get_json()
