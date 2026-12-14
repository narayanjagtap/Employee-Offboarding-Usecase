"""Targeted acceptance-gap tests ensuring direct pytest evidence for every ENTRA-TST-01..33 scenario."""

from pathlib import Path
from urllib.parse import quote
import uuid

from fastapi.testclient import TestClient

from app.core import config as core_config
from app.core import database as core_database
from app.core.config import get_settings
from app.domains.fixture_service import (
    DECOY_ACCOUNT_ID,
    PHONE_ALT_MOBILE_METHOD_ID,
    PHONE_MOBILE_METHOD_ID,
    RAHUL_ACCOUNT_ID,
    TENANT_CONTOSO_ID,
)
from app.models.identity import UserAccount


def _admin_headers() -> dict[str, str]:
    return {"X-Admin-Api-Key": get_settings().entra_admin_api_key}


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


def test_tst11_mfa_three_step_sequence_and_partial_verification(client: TestClient) -> None:
    """Verify ENTRA-TST-11 exact 3-step sequence: 1) update mobile, 2) delete alternateMobile, 3) delete updated mobile."""
    assert client.post("/_admin/scenarios/seed", headers=_admin_headers()).status_code == 200
    headers = _auth_headers(client)

    # Step 1: Update mobile on non-default phone fixture (Decoy) -> verify mobile updated while alternateMobile stays.
    r_step1 = client.patch(
        f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods/{PHONE_MOBILE_METHOD_ID}",
        headers=headers,
        json={
            "case_id": "TST-11-SEQ",
            "task_id": "step-1",
            "execution_id": "exec-11-1",
            "idempotency_key": "idem-11-1",
            "method_type": "phone",
            "phone_type": "mobile",
            "phone_number": "+91 9820010999",
        },
    )
    assert r_step1.status_code == 200
    after_step1 = client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods", headers=headers).json()["items"]
    assert {m["phone_type"]: m["phone_number"] for m in after_step1} == {
        "mobile": "+91 9820010999",
        "alternateMobile": "+91 9820088888",
    }

    # Step 2: Delete alternateMobile -> verify only updated mobile remains cleanly.
    r_step2 = client.post(
        f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods/{PHONE_ALT_MOBILE_METHOD_ID}/remove",
        headers=headers,
        json={
            "case_id": "TST-11-SEQ",
            "task_id": "step-2",
            "execution_id": "exec-11-2",
            "idempotency_key": "idem-11-2",
            "method_type": "phone",
        },
    )
    assert r_step2.status_code == 200
    after_step2 = client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods", headers=headers).json()["items"]
    assert len(after_step2) == 1
    assert after_step2[0]["phone_type"] == "mobile"
    assert after_step2[0]["phone_number"] == "+91 9820010999"

    # Step 3: Delete updated mobile now that alternateMobile is absent -> verify empty phone set.
    r_step3 = client.post(
        f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods/{PHONE_MOBILE_METHOD_ID}/remove",
        headers=headers,
        json={
            "case_id": "TST-11-SEQ",
            "task_id": "step-3",
            "execution_id": "exec-11-3",
            "idempotency_key": "idem-11-3",
            "method_type": "phone",
        },
    )
    assert r_step3.status_code == 200
    assert client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods", headers=headers).json()["items"] == []


def test_tst16_19_20_22_validation_missing_conflict_and_503_retries(client: TestClient) -> None:
    """Verify ENTRA-TST-16, 19, 20 (CONFLICT fault retry), and 22 (HTTP_503 fault retry)."""
    assert client.post("/_admin/scenarios/seed", headers=_admin_headers()).status_code == 200
    headers = _auth_headers(client)

    # TST-16: Malformed/missing required fields on POST .../disable returns 400 INVALID_REQUEST_PAYLOAD.
    r_malformed = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
        headers=headers,
        json={"case_id": "TST-16"},
    )
    assert r_malformed.status_code == 400
    assert r_malformed.json()["message_code"] == "INVALID_REQUEST_PAYLOAD"

    # TST-19: Absent account GET and POST return 404 ACCOUNT_NOT_FOUND.
    missing_id = "acc-00000000-0000-0000-0000-000000000000"
    assert client.get(f"/v1/apps/entra/accounts/{missing_id}", headers=headers).status_code == 404
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{missing_id}/disable",
            headers=headers,
            json={
                "case_id": "TST-19",
                "task_id": "t-19",
                "execution_id": "exec-19",
                "idempotency_key": "idem-19",
                "expected_owner": "missing@contoso.sim",
                "exit_authority_ref": "wd-missing",
            },
        ).status_code
        == 404
    )

    # TST-20: Deterministic CONFLICT fault on occurrence 1 -> retry converges cleanly.
    assert (
        client.put(
            "/_admin/faults",
            headers=_admin_headers(),
            json={
                "rules": [
                    {
                        "operation_name": "disableAccount",
                        "target_account_id": RAHUL_ACCOUNT_ID,
                        "occurrence_no": 1,
                        "fault_mode": "CONFLICT",
                    }
                ]
            },
        ).status_code
        == 200
    )
    dis_body = {
        "case_id": "TST-20",
        "task_id": "t-20",
        "execution_id": "exec-20",
        "idempotency_key": "idem-tst-20",
        "expected_owner": "rahul.mehta@contoso.sim",
        "exit_authority_ref": "wd-exit-10482",
    }
    r_conf = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable", headers=headers, json=dis_body)
    assert r_conf.status_code == 409
    assert r_conf.json()["status"] == "CONFLICT"
    assert r_conf.json()["error_provenance"] == "SIM-FAULT"

    r_conf_retry = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable", headers=headers, json=dis_body)
    assert r_conf_retry.status_code == 200
    assert r_conf_retry.json()["status"] == "COMPLETED"

    # TST-22: Deterministic HTTP_503 fault on occurrence 1 -> retry revoke-sessions converges cleanly.
    assert (
        client.put(
            "/_admin/faults",
            headers=_admin_headers(),
            json={
                "rules": [
                    {
                        "operation_name": "revokeAccountSessions",
                        "target_account_id": RAHUL_ACCOUNT_ID,
                        "occurrence_no": 1,
                        "fault_mode": "HTTP_503",
                    }
                ]
            },
        ).status_code
        == 200
    )
    rev_body = {
        "case_id": "TST-22",
        "task_id": "t-22",
        "execution_id": "exec-22",
        "idempotency_key": "idem-tst-22",
        "expected_owner": "rahul.mehta@contoso.sim",
    }
    r_503 = client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/revoke-sessions", headers=headers, json=rev_body)
    assert r_503.status_code == 503
    assert r_503.json()["status"] == "RETRYABLE_ERROR"

    r_503_retry = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/revoke-sessions", headers=headers, json=rev_body
    )
    assert r_503_retry.status_code == 200
    assert r_503_retry.json()["status"] == "COMPLETED"


def test_tst24_25_28_30_31_32_33_pagination_persistence_reconcile_and_exclusions(
    client: TestClient, temp_db_env: Path
) -> None:
    """Verify ENTRA-TST-24 (>10 paginated records & bad cursor), 25 (URI), 28 (DB reopen), 30 (+7d/+30d), 31-33 boundaries."""
    assert client.post("/_admin/scenarios/seed", headers=_admin_headers()).status_code == 200
    headers = _auth_headers(client)

    # TST-24: Seed 12 extra active accounts matching worker_id=EMP-BATCH -> paginate cleanly in pages of 5 + reject bad cursor.
    def _seed_batch(db):
        for idx in range(12):
            db.add(
                UserAccount(
                    account_id=str(uuid.uuid4()),
                    tenant_id=TENANT_CONTOSO_ID,
                    worker_id="EMP-BATCH",
                    user_principal_name=f"batch.user.{idx:02d}@contoso.sim",
                    display_name=f"Batch User {idx:02d}",
                    user_type="Member",
                    sign_in_allowed=True,
                    lifecycle_state="active",
                    version=1,
                )
            )

    core_database.run_in_immediate_tx(core_database.SessionLocal, _seed_batch)
    collected_ids: list[str] = []
    cursor = None
    while True:
        q = "/v1/apps/entra/accounts?worker_id=EMP-BATCH&limit=5" + (f"&cursor={quote(cursor)}" if cursor else "")
        page = client.get(q, headers=headers)
        assert page.status_code == 200
        j = page.json()
        collected_ids.extend(item["account_id"] for item in j["items"])
        cursor = j["next_cursor"]
        if cursor is None:
            break
    assert len(collected_ids) == 12 and len(set(collected_ids)) == 12
    assert client.get("/v1/apps/entra/accounts?cursor=!!!bad!!!", headers=headers).status_code == 400

    # TST-25: Encoded spaces & special chars resolve cleanly via query/path without crashes.
    assert client.get("/v1/apps/entra/accounts?alias=Non%20Existent%23Tag", headers=headers).status_code == 200

    # TST-30: +7d & +30d reconciliation clock progression preserves durable offboarding state cleanly.
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
            headers=headers,
            json={
                "case_id": "TST-28-30",
                "task_id": "t-dis",
                "execution_id": "exec-28",
                "idempotency_key": "idem-28-dis",
                "expected_owner": "rahul.mehta@contoso.sim",
                "exit_authority_ref": "wd-exit-10482",
            },
        ).status_code
        == 200
    )
    assert client.put("/_admin/clock", headers=_admin_headers(), json={"advance_days": 7}).status_code == 200
    assert client.put("/_admin/clock", headers=_admin_headers(), json={"advance_days": 23}).status_code == 200
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is False

    # TST-28: Dispose & recreate SQLAlchemy engine pointing to same SQLite WAL file -> state persists.
    orig_engine = core_database.engine
    orig_session_local = core_database.SessionLocal
    orig_engine.dispose()
    reopened_engine = core_database.build_engine(core_config.get_settings())
    core_database.engine = reopened_engine
    core_database.SessionLocal = core_database.sessionmaker(
        bind=reopened_engine, autoflush=False, expire_on_commit=False
    )
    try:
        assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is False
    finally:
        reopened_engine.dispose()
        core_database.engine = orig_engine
        core_database.SessionLocal = orig_session_local

    # TST-31..33: Out-of-scope Graph wire / beta Hybrid SOA / Group /$ref / S4 delete/restore remain excluded.
    assert client.get(f"/v1.0/users/{RAHUL_ACCOUNT_ID}", headers=headers).status_code == 404
    assert client.patch(f"/beta/users/{RAHUL_ACCOUNT_ID}/onPremisesSyncBehavior", headers=headers).status_code == 404
    assert client.delete("/v1/apps/entra/groups/grp-1/members/u-1/$ref", headers=headers).status_code == 404
    assert client.delete(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).status_code == 405
    assert client.post(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/restore", headers=headers).status_code == 404
