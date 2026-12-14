"""DEV-04 & DEV-07 tests: account disablement, session cutoff, unknown sessions, B2B guest containment, delayed propagation, and faults."""

from datetime import timedelta

from fastapi.testclient import TestClient

from app.core import database as core_database
from app.domains.fixture_service import (
    DECOY_ACCOUNT_ID,
    DEFAULT_CLOCK_NOW,
    GUEST_ACCOUNT_ID,
    RAHUL_ACCOUNT_ID,
    TENANT_CONTOSO_ID,
    seed_base_tenants_and_identities,
)
from app.models.foundation import FaultRule, ScenarioClock


def _auth_headers(client: TestClient) -> dict[str, str]:
    tok = client.post(
        "/v1/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "sf-contoso-client",
            "client_secret": "simsec-contoso-dev-001",
        },
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_disable_member_idempotency_owner_guard_and_decoy_safety(client: TestClient) -> None:
    """Verify ACT-04 Member disablement, idempotency replay/conflict, wrong-employee guard, and decoy safety."""
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    headers = _auth_headers(client)

    # Attempting to disable Decoy using Rahul's worker_id fails cleanly (409) and leaves Decoy untouched.
    bad_decoy = client.post(
        f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/disable",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "task-disable-member",
            "execution_id": "exec-01",
            "idempotency_key": "idem-decoy-guard-1",
            "expected_owner": "rahul.mehta2@contoso.sim",
            "exit_authority_ref": "wd-exit-10482",
            "expected_worker_id": "EMP-10482",
        },
    )
    assert bad_decoy.status_code == 409
    assert bad_decoy.json()["message_code"] == "EXPECTED_WORKER_ID_MISMATCH"
    assert client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is True

    # Valid Member disable on Rahul Mehta (ACT-04).
    payload = {
        "case_id": "OFF-2026-00482",
        "task_id": "task-disable-member",
        "execution_id": "exec-02",
        "idempotency_key": "idem-disable-rahul-1",
        "expected_owner": "rahul.mehta@contoso.sim",
        "exit_authority_ref": "wd-exit-10482",
        "expected_worker_id": "EMP-10482",
    }
    r_dis = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable", headers=headers, json=payload)
    assert r_dis.status_code == 200
    dis_body = r_dis.json()
    assert dis_body["status"] == "COMPLETED"
    assert dis_body["message_code"] == "ACCOUNT_DISABLED"
    assert any("Active Directory" in lim for lim in dis_body["limitations"])

    # Independent read verifies sign_in_allowed=False while Decoy remains True.
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is False
    assert client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is True

    # Identical idempotency_key replays exact operation_id cleanly.
    r_replay = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable", headers=headers, json=payload)
    assert r_replay.status_code == 200
    assert r_replay.json()["operation_id"] == dis_body["operation_id"]
    assert r_replay.json()["status"] == "COMPLETED"

    # Reused idempotency_key with changed body -> 409 IDEMPOTENCY_KEY_CONFLICT.
    conflict_payload = {**payload, "exit_authority_ref": "wd-exit-DIFFERENT"}
    r_conf = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable", headers=headers, json=conflict_payload)
    assert r_conf.status_code == 409
    assert r_conf.json()["message_code"] == "IDEMPOTENCY_KEY_CONFLICT"

    # Distinct key when already disabled -> ALREADY_IN_DESIRED_STATE.
    second_payload = {**payload, "idempotency_key": "idem-disable-rahul-2", "execution_id": "exec-03"}
    r_already = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable", headers=headers, json=second_payload)
    assert r_already.status_code == 200
    assert r_already.json()["status"] == "ALREADY_IN_DESIRED_STATE"


def test_session_revocation_unknown_inspection_and_guest_containment(client: TestClient) -> None:
    """Verify ACT-05 cutoff watermark, ACT-06 observable=False unknown sessions, and ACT-17 non-destructive guest block."""
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    headers = _auth_headers(client)

    before_detail = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()
    before_cutoff = before_detail["sign_in_sessions_valid_from"]

    # ACT-05: Revoke supported sessions.
    r_rev = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/revoke-sessions",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "task-revoke-sessions",
            "execution_id": "exec-04",
            "idempotency_key": "idem-revoke-rahul-1",
            "expected_owner": "rahul.mehta@contoso.sim",
            "expected_worker_id": "EMP-10482",
        },
    )
    assert r_rev.status_code == 200
    assert r_rev.json()["status"] == "COMPLETED"
    lims = r_rev.json()["limitations"]
    assert any("60-90 minute" in lim and "75 minutes" in lim for lim in lims)
    assert any("Continuous Access Evaluation (CAE)" in lim for lim in lims)
    assert any("propagation delay" in lim.lower() for lim in lims)

    # ACT-06: Inspect sessions -> observable=False, live_sessions_status='unknown', watermark updated.
    r_sess = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sessions", headers=headers)
    assert r_sess.status_code == 200
    s_json = r_sess.json()
    assert s_json["observable"] is False
    assert s_json["live_sessions_status"] == "unknown"
    assert s_json["sessions"] == []
    assert s_json["sign_in_sessions_valid_from"] != before_cutoff

    # ACT-17: Non-destructive Guest containment leaves lifecycle_state='active' and reports home-tenant boundary.
    r_guest = client.post(
        f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}/disable",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "task-contain-guest",
            "execution_id": "exec-05",
            "idempotency_key": "idem-disable-guest-1",
            "expected_owner": "rahul.mehta_partner.com#EXT#@contoso.sim",
            "exit_authority_ref": "wd-exit-10482",
            "expected_worker_id": "EMP-10482",
        },
    )
    assert r_guest.status_code == 200
    assert r_guest.json()["status"] == "COMPLETED"
    assert any("partner.com" in lim for lim in r_guest.json()["limitations"])
    g_after = client.get(f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}", headers=headers).json()
    assert g_after["sign_in_allowed"] is False
    assert g_after["lifecycle_state"] == "active"

    # S4 deletion route is intentionally excluded from confirmed P0 runtime endpoints.
    assert client.delete(f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}", headers=headers).status_code == 405


def test_delayed_propagation_success_no_mutation_and_timeout_recovery(client: TestClient) -> None:
    """Verify DELAY_PROPAGATION, SUCCESS_NO_MUTATION detection, and TIMEOUT_AFTER_MUTATION safe replay."""
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    headers = _auth_headers(client)

    def _seed_faults(db):
        db.add_all(
            [
                FaultRule(
                    tenant_id=TENANT_CONTOSO_ID,
                    operation_name="disableAccount",
                    target_account_id=RAHUL_ACCOUNT_ID,
                    occurrence_no=1,
                    fault_mode="DELAY_PROPAGATION",
                    delay_seconds=300,
                    is_active=True,
                ),
                FaultRule(
                    tenant_id=TENANT_CONTOSO_ID,
                    operation_name="revokeAccountSessions",
                    target_account_id=RAHUL_ACCOUNT_ID,
                    occurrence_no=1,
                    fault_mode="SUCCESS_NO_MUTATION",
                    is_active=True,
                ),
                FaultRule(
                    tenant_id=TENANT_CONTOSO_ID,
                    operation_name="disableAccount",
                    target_account_id=GUEST_ACCOUNT_ID,
                    occurrence_no=1,
                    fault_mode="TIMEOUT_AFTER_MUTATION",
                    is_active=True,
                ),
            ]
        )

    core_database.run_in_immediate_tx(core_database.SessionLocal, _seed_faults)

    # 1. DELAY_PROPAGATION on Rahul disable -> 202 ACCEPTED, stale read True until clock +300s.
    r_delay = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "task-delay",
            "execution_id": "exec-d1",
            "idempotency_key": "idem-delay-1",
            "expected_owner": "rahul.mehta@contoso.sim",
            "exit_authority_ref": "wd-exit-10482",
        },
    )
    assert r_delay.status_code == 202
    op_id = r_delay.json()["operation_id"]
    assert r_delay.json()["status"] == "ACCEPTED"
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is True
    assert client.get(f"/v1/operations/{op_id}", headers=headers).json()["status"] == "ACCEPTED"

    def _advance(db):
        clk = db.get(ScenarioClock, TENANT_CONTOSO_ID)
        clk.logical_now = DEFAULT_CLOCK_NOW + timedelta(seconds=301)

    core_database.run_in_immediate_tx(core_database.SessionLocal, _advance)
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is False
    assert client.get(f"/v1/operations/{op_id}", headers=headers).json()["status"] == "COMPLETED"

    # 2. SUCCESS_NO_MUTATION returns 200 COMPLETED yet independent GET catches unchanged cutoff.
    before_wm = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sessions", headers=headers).json()[
        "sign_in_sessions_valid_from"
    ]
    r_fake = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/revoke-sessions",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "task-fake",
            "execution_id": "exec-f1",
            "idempotency_key": "idem-fake-1",
            "expected_owner": "rahul.mehta@contoso.sim",
        },
    )
    assert r_fake.status_code == 200
    assert r_fake.json()["message_code"] == "SIMULATED_SUCCESS_NO_MUTATION"
    after_wm = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sessions", headers=headers).json()[
        "sign_in_sessions_valid_from"
    ]
    assert after_wm == before_wm

    # 3. TIMEOUT_AFTER_MUTATION returns 504 UNKNOWN_OUTCOME, yet retry with same idempotency_key returns committed 200!
    guest_req = {
        "case_id": "OFF-2026-00482",
        "task_id": "task-timeout-guest",
        "execution_id": "exec-t1",
        "idempotency_key": "idem-timeout-guest-1",
        "expected_owner": "rahul.mehta_partner.com#EXT#@contoso.sim",
        "exit_authority_ref": "wd-exit-10482",
    }
    r_t1 = client.post(f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}/disable", headers=headers, json=guest_req)
    assert r_t1.status_code == 504
    assert r_t1.json()["status"] == "UNKNOWN_OUTCOME"

    r_t2 = client.post(f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}/disable", headers=headers, json=guest_req)
    assert r_t2.status_code == 200
    assert r_t2.json()["status"] == "COMPLETED"
    assert client.get(f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is False
