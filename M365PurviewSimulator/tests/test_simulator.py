"""End-to-end behaviour tests for the M365 + Purview simulator (planned-manager-v1)."""
import os
import tempfile

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db".replace("\\", "/")
os.environ["M365_PRESERVE_SECONDS"] = "2"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

S = get_settings()
ADMIN = {"X-Admin-Key": S.admin_api_key}
RAHUL, DECOY, PRIYA = "EMP-10482", "EMP-10483", "EMP-20002"


@pytest.fixture()
def c():
    with TestClient(app) as client:
        client.post("/_admin/reset", headers=ADMIN).raise_for_status()
        tok = client.post("/v1/oauth/token", data={"grant_type": "client_credentials",
                                                   "client_id": S.runtime_client_id,
                                                   "client_secret": S.runtime_client_secret}).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {tok}"
        yield client


def test_auth_required():
    with TestClient(app) as client:
        assert client.get(f"/v1/m365/workers/{RAHUL}/footprint").status_code == 401
        bad = client.post("/v1/oauth/token", data={"grant_type": "client_credentials", "client_id": "x",
                                                   "client_secret": "y"})
        assert bad.status_code == 401


def test_footprint_discovers_rahul_only(c):
    fp = c.get(f"/v1/m365/workers/{RAHUL}/footprint").json()
    ids = {r["resource_id"] for r in fp["resources"]}
    assert {"mbx-10482", "od-10482", "team-itops-monitoring", "site-itops-cab"} <= ids
    assert "mbx-10483" not in ids
    assert fp["coverage"] == "COMPLETE" and fp["counts"]["licenses_assigned"] == 2


def test_hold_and_license_retained(c):
    h = c.get(f"/v1/purview/workers/{RAHUL}/holds").json()
    assert h["has_active_hold"] and "RETAIN_LICENSE" in h["restrictions"]
    r = c.post("/v1/m365/licenses/lic-10482-e5/reclaim", json={"expected_worker_id": RAHUL})
    assert r.status_code == 409 and r.json()["result_code"] == "POLICY_BLOCKED"
    assert r.json()["reason"] == "LEGAL_HOLD_ACTIVE"


def test_preserve_is_async_and_verifiable(c):
    r = c.post("/v1/m365/resources/mbx-10482/preserve", json={"expected_worker_id": RAHUL, "policy_ref": "ret-mail-7y"},
               headers={"Idempotency-Key": "k-pres-1"})
    assert r.status_code == 202 and r.json()["result_code"] == "ACCEPTED"
    op_id = r.json()["operation_id"]
    assert c.get(f"/v1/operations/{op_id}").json()["state"] in ("ACCEPTED", "RUNNING")
    assert c.get("/v1/m365/resources/mbx-10482").json()["preservation_state"] == "PRESERVING"
    # replay returns the same operation, no duplicate
    r2 = c.post("/v1/m365/resources/mbx-10482/preserve", json={"expected_worker_id": RAHUL, "policy_ref": "ret-mail-7y"},
                headers={"Idempotency-Key": "k-pres-1"})
    assert r2.json()["operation_id"] == op_id and r2.json()["idempotent_replay"]
    c.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    assert c.get(f"/v1/operations/{op_id}").json()["state"] == "COMPLETED"
    assert c.get("/v1/m365/resources/mbx-10482").json()["preservation_state"] == "VERIFIED"


def test_success_no_mutation_fault_is_detectable(c):
    c.post("/_admin/faults", json={"operation": "preserve", "mode": "SUCCESS_NO_MUTATION"}, headers=ADMIN)
    op = c.post("/v1/m365/resources/od-10482/preserve", json={"expected_worker_id": RAHUL}).json()["operation_id"]
    c.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    assert c.get(f"/v1/operations/{op}").json()["state"] == "COMPLETED"
    assert c.get("/v1/m365/resources/od-10482").json()["preservation_state"] != "VERIFIED"


def test_503_fault_then_retry_succeeds(c):
    c.post("/_admin/faults", json={"operation": "remove_delegation", "mode": "HTTP_503"}, headers=ADMIN)
    r = c.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL})
    assert r.status_code == 503 and r.json()["result_code"] == "RETRYABLE_ERROR"
    r = c.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL})
    assert r.status_code == 200 and r.json()["result_code"] == "COMPLETED"
    mb = c.get("/v1/m365/resources/mbx-10482").json()
    assert mb["attributes"]["delegates"] == [] and mb["attributes"]["forwarding_address"] is None
    again = c.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL})
    assert again.json()["result_code"] == "ALREADY_IN_DESIRED_STATE"


def test_identity_mismatch_blocks_decoy(c):
    r = c.post("/v1/m365/mailboxes/mbx-10483/remove-delegation", json={"expected_worker_id": RAHUL})
    assert r.status_code == 409 and r.json()["reason"] == "IDENTITY_MISMATCH"


def test_transfer_team_requires_approval_and_moves_owner(c):
    r = c.post("/v1/m365/resources/team-itops-monitoring/transfer",
               json={"expected_worker_id": RAHUL, "successor_worker_id": PRIYA})
    assert r.status_code == 400
    r = c.post("/v1/m365/resources/team-itops-monitoring/transfer",
               json={"expected_worker_id": RAHUL, "successor_worker_id": PRIYA, "approval_ref": "APR-1"})
    assert r.json()["result_code"] == "COMPLETED"
    assert c.get("/v1/m365/resources/team-itops-monitoring").json()["owners"] == [PRIYA]


def test_reclaim_allowed_after_hold_released_and_preserved(c):
    c.post("/_admin/holds", json={"hold_id": "hold-lit-2026-017", "worker_id": RAHUL, "case_name": "x",
                                  "active": False}, headers=ADMIN)
    r = c.post("/v1/m365/licenses/lic-10482-visio/reclaim", json={"expected_worker_id": RAHUL})
    assert r.json()["reason"] == "PRESERVATION_NOT_VERIFIED"
    for rid in ("mbx-10482", "od-10482"):
        c.post(f"/v1/m365/resources/{rid}/preserve", json={"expected_worker_id": RAHUL})
    c.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    r = c.post("/v1/m365/licenses/lic-10482-visio/reclaim", json={"expected_worker_id": RAHUL})
    assert r.status_code == 200 and r.json()["license"]["state"] == "REMOVED"


def test_ui_requires_session_and_csrf_header():
    with TestClient(app) as client:
        assert client.get("/_ui/state").status_code == 401
        assert client.post("/_ui/login", json={"password": S.ui_demo_password}).status_code == 403
        ok = client.post("/_ui/login", json={"password": S.ui_demo_password}, headers={"X-Requested-With": "m365sim-ui"})
        assert ok.status_code == 200
        assert client.get("/_ui/state").json()["scenario_id"] == "planned-manager-v1"


def test_shared_demo_token(monkeypatch):
    import dataclasses
    import app.core as core
    shared = "sf-demo-shared-token-for-tests-0123456789"
    with TestClient(app) as client:
        hdr = {"Authorization": f"Bearer {shared}"}
        assert client.get(f"/v1/purview/workers/{RAHUL}/holds", headers=hdr).status_code == 401  # disabled by default
        monkeypatch.setattr(core, "settings", dataclasses.replace(core.settings, shared_demo_token=shared))
        assert client.get(f"/v1/purview/workers/{RAHUL}/holds", headers=hdr).status_code == 200
        assert client.get(f"/v1/purview/workers/{RAHUL}/holds",
                          headers={"Authorization": "Bearer wrong-wrong-wrong-wrong-wrong"}).status_code == 401
