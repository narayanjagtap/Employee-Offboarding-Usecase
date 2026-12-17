"""Intune device-command completion: the callback is only trusted after an independent read of the operation."""
from __future__ import annotations

import os

os.environ["ORCH_NO_APP"] = "1"
os.environ.setdefault("ORCH_SMTP_ENABLED", "false")

import httpx  # noqa: E402

from app.clients import Systems  # noqa: E402
from app.config import Settings, set_settings  # noqa: E402
from app.stages import handle_intune_callback  # noqa: E402
from app.store import Store  # noqa: E402

OP = "intune-op-abc123"


def setup(op_status: str):
    s = Settings()
    s.smtp_enabled, s.api_token, s.intune_url, s.sn_url = False, "t" * 40, "http://intune.test", ""
    set_settings(s)
    reads = []

    def route(req: httpx.Request) -> httpx.Response:
        reads.append(req.url.path)
        if req.url.path == f"/v1/operations/{OP}":
            return httpx.Response(200, json={"operation_id": OP, "status": op_status, "message": "Applied upon device check-in"})
        return httpx.Response(404, json={})

    store = Store(":memory:")
    store.create_case("OFF-10482-T", "EMP-10482", "Rahul Mehta", "exit-2026-482", "python",
                      {"Employee_ID": "EMP-10482", "Intune_Ops": {OP: {"device": "CORP-LAP-10482", "device_id": "dev-10482-win",
                                                                       "action": "remoteLock", "status": "PENDING"}}})
    return store, Systems(transport=httpx.MockTransport(route)), reads


def test_callback_is_verified_by_reading_the_operation():
    store, sysm, reads = setup("COMPLETED")
    r = handle_intune_callback(store, sysm, {"operation_id": OP, "state": "COMPLETED", "event_id": "cb-1"})
    assert r == {"accepted": True, "case_id": "OFF-10482-T", "verified_status": "COMPLETED"}
    assert reads == [f"/v1/operations/{OP}"]
    assert store.case("OFF-10482-T")["context"]["Intune_Ops"][OP]["status"] == "COMPLETED"
    ev = [e for e in store.events("OFF-10482-T") if e["step"].startswith("Intune callback")]
    assert len(ev) == 1 and ev[0]["status"] == "SUCCESS" and "verified by reading operation" in ev[0]["detail"]
    # a repeated callback is acknowledged but not recorded twice
    assert handle_intune_callback(store, sysm, {"operation_id": OP, "state": "COMPLETED"})["duplicate"] is True
    assert len([e for e in store.events("OFF-10482-T") if e["step"].startswith("Intune callback")]) == 1


def test_callback_claiming_success_is_not_believed_without_read_back():
    store, sysm, _ = setup("PENDING")  # the callback says COMPLETED, Intune itself still says PENDING
    r = handle_intune_callback(store, sysm, {"operation_id": OP, "state": "COMPLETED"})
    assert r["verified_status"] == "PENDING"
    assert store.case("OFF-10482-T")["context"]["Intune_Ops"][OP]["status"] == "PENDING"


def test_unknown_operation_is_rejected_without_any_call():
    store, sysm, reads = setup("COMPLETED")
    assert handle_intune_callback(store, sysm, {"operation_id": "intune-op-forged"}) == {
        "accepted": False, "reason": "UNKNOWN_OPERATION"}
    assert reads == []


def test_callback_base_defaults_to_public_url_and_can_be_overridden():
    s = Settings()
    s.public_url, s.callback_base_url = "http://127.0.0.1:8000/", ""
    assert s.callback_base == "http://127.0.0.1:8000"
    s.callback_base_url = "http://supportflo-orchestrator:8000"
    assert s.callback_base == "http://supportflo-orchestrator:8000"
    assert s.public_url == "http://127.0.0.1:8000/"  # AE (P_Orchestrator_BaseURL) still gets the laptop URL
