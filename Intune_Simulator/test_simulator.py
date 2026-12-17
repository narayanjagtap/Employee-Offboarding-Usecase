import requests

BASE = "http://127.0.0.1:5001"


def main():
    print("Running Microsoft Intune Simulator test suite...")

    # Reset demo seed cleanly
    r = requests.post(f"{BASE}/api/intune/reset_test_data", timeout=5)
    assert r.status_code == 200, r.text

    # 1. Portal & health & catalog
    r = requests.get(f"{BASE}/", timeout=5)
    assert r.status_code == 200 and "Microsoft Intune Simulator" in r.text

    r = requests.get(f"{BASE}/api/intune/health", timeout=5)
    assert r.status_code == 200 and r.json()["status"] == "UP"

    r = requests.get(f"{BASE}/api/intune/catalog", timeout=5)
    assert r.status_code == 200 and r.json()["count"] == 770

    # 2. Managed devices + OData $filter/$select/$top/$count
    r = requests.get(
        f"{BASE}/v1.0/deviceManagement/managedDevices",
        params={"$filter": "operatingSystem eq 'Windows'", "$select": "id,deviceName,onlineStatus", "$top": "3", "$count": "true"},
        timeout=5,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["value"]) == 3 and body["@odata.count"] >= 5

    # 3. User devices lookup (by workerId and UPN)
    r = requests.get(f"{BASE}/v1.0/users/EMP-10482/managedDevices", timeout=5)
    assert r.status_code == 200 and len(r.json()["value"]) == 3  # laptop, BYOD iPhone, corporate phone
    r = requests.get(f"{BASE}/v1.0/users/rahul.mehta@bank.corp/managedDevices", timeout=5)
    assert r.status_code == 200 and len(r.json()["value"]) == 3

    # 4. Offline corporate device remoteLock -> PENDING -> check-in -> COMPLETED
    r = requests.post(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-10482-win/remoteLock", json={}, timeout=5)
    assert r.status_code == 202
    op_id = r.json()["operation_id"]
    assert r.json()["status"] == "PENDING"

    r = requests.get(f"{BASE}/v1.0/operations/{op_id}", timeout=5)
    assert r.status_code == 200 and r.json()["status"] == "PENDING"

    r = requests.post(f"{BASE}/api/intune/devices/dev-10482-win/checkin", timeout=5)
    assert r.status_code == 200 and r.json()["device"]["isLocked"] is True

    r = requests.get(f"{BASE}/v1.0/operations/{op_id}", timeout=5)
    assert r.status_code == 200 and r.json()["status"] == "COMPLETED"

    # 5. BYOD wipe protection vs retire
    r = requests.post(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-10482-ios/wipe", json={}, timeout=5)
    assert r.status_code == 403 and r.json()["error"]["code"] == "PolicyBlocked"

    r = requests.post(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-10482-ios/retire", json={}, timeout=5)
    assert r.status_code == 202 and r.json()["status"] == "COMPLETED"
    r = requests.get(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-10482-ios", timeout=5)
    assert r.json()["managementState"] == "retired"

    # 6. Online device resetPasscode, syncDevice, and canonical /v1/intune command
    r = requests.post(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-101-win/resetPasscode", json={}, timeout=5)
    assert r.status_code == 202 and "Temporary PIN" in r.json()["message"]

    r = requests.post(f"{BASE}/v1/intune/devices/dev-101-win/commands", json={"command": "syncDevice"}, timeout=5)
    assert r.status_code == 202 and r.json()["status"] == "COMPLETED"

    # 7. Fault injection (HTTP_503 and HTTP_429)
    requests.post(f"{BASE}/api/intune/devices/dev-101-win/fault", json={"faultMode": "HTTP_503"}, timeout=5)
    r = requests.post(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-101-win/remoteLock", json={}, timeout=5)
    assert r.status_code == 503

    requests.post(f"{BASE}/api/intune/devices/dev-101-win/fault", json={"faultMode": "HTTP_429"}, timeout=5)
    r = requests.post(f"{BASE}/v1.0/deviceManagement/managedDevices/dev-101-win/remoteLock", json={}, timeout=5)
    assert r.status_code == 429
    requests.post(f"{BASE}/api/intune/devices/dev-101-win/fault", json={"faultMode": "NONE"}, timeout=5)

    # 8. Device CRUD (POST -> PATCH -> DELETE)
    r = requests.post(
        f"{BASE}/v1.0/deviceManagement/managedDevices",
        json={"deviceName": "TEST-DEV-01", "userPrincipalName": "test.user@bank.corp", "operatingSystem": "Windows"},
        timeout=5,
    )
    assert r.status_code == 201
    new_id = r.json()["id"]
    r = requests.patch(f"{BASE}/v1.0/deviceManagement/managedDevices/{new_id}", json={"complianceState": "noncompliant"}, timeout=5)
    assert r.status_code == 200 and r.json()["complianceState"] == "noncompliant"
    r = requests.delete(f"{BASE}/v1.0/deviceManagement/managedDevices/{new_id}", timeout=5)
    assert r.status_code == 204

    # 9. Compliance, Configuration, Apps, Autopilot, Roles, Overview, Audit
    for path in [
        "/v1.0/deviceManagement/managedDeviceOverview",
        "/v1.0/deviceManagement/deviceCompliancePolicies",
        "/v1.0/deviceManagement/deviceCompliancePolicies/pol-win11-baseline/deviceStatuses",
        "/v1.0/deviceManagement/deviceCompliancePolicySettingStateSummaries",
        "/v1.0/deviceManagement/deviceConfigurations",
        "/v1.0/deviceManagement/detectedApps",
        "/v1.0/deviceManagement/managedDevices/dev-101-win/detectedApps",
        "/v1.0/deviceAppManagement/mobileApps",
        "/v1.0/deviceManagement/windowsAutopilotDeviceIdentities",
        "/v1.0/deviceManagement/roleDefinitions",
        "/v1.0/deviceManagement/auditEvents",
    ]:
        r = requests.get(f"{BASE}{path}", timeout=5)
        assert r.status_code == 200, f"{path} -> {r.status_code}"

    # Re-seed clean state after tests
    requests.post(f"{BASE}/api/intune/reset_test_data", timeout=5)
    print("ALL INTUNE SIMULATOR TESTS PASSED!")


if __name__ == "__main__":
    main()
