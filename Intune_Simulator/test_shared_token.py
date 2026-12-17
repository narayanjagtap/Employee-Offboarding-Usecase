"""SupportFlo Demo V1: optional shared demo token on the Intune simulator (run: python -m pytest test_shared_token.py)."""
import intune_rest_server as srv

SHARED = "sf-demo-shared-token-for-tests-0123456789"
PATH = "/v1.0/deviceManagement/managedDevices"


def test_disabled_by_default(monkeypatch):
    monkeypatch.setattr(srv, "SHARED_DEMO_TOKEN", "")
    c = srv.app.test_client()
    assert c.get(PATH, headers={"Authorization": "Bearer anything"}).status_code == 200


def test_enforced_only_when_header_sent(monkeypatch):
    monkeypatch.setattr(srv, "SHARED_DEMO_TOKEN", SHARED)
    c = srv.app.test_client()
    assert c.get(PATH).status_code == 200  # portal / existing scripts unchanged
    assert c.get(PATH, headers={"Authorization": f"Bearer {SHARED}"}).status_code == 200
    assert c.get(PATH, headers={"Authorization": "Bearer wrong-token"}).status_code == 401
    assert c.get(PATH, headers={"Authorization": "Basic abc"}).status_code == 401
