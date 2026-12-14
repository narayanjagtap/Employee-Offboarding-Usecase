"""DEV-06 tests: MFA discovery rules, phone dependency order, Path A/B, unsupported methods, and DEC-02 default phone refusal."""

from fastapi.testclient import TestClient

from app.core import database as core_database
from app.domains.fixture_service import (
    DECOY_ACCOUNT_ID,
    EMAIL_METHOD_ID,
    FIDO2_METHOD_ID,
    MS_AUTH_METHOD_ID,
    PASSWORD_METHOD_ID,
    PHONE_ALT_MOBILE_METHOD_ID,
    PHONE_MOBILE_METHOD_ID,
    RAHUL_ACCOUNT_ID,
    seed_base_tenants_and_identities,
    seed_mfa_fixtures,
)
from app.models.mfa import ExceptionRecord


def _seed_all() -> None:
    def _op(db):
        seed_base_tenants_and_identities(db)
        seed_mfa_fixtures(db)

    core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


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


def test_mfa_discovery_query_rejection_and_hidden_default_flag(client: TestClient) -> None:
    """Verify ACT-13 omits is_default_azure_mfa and rejects any query parameters."""
    _seed_all()
    headers = _auth_headers(client)

    bad_q = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods?$filter=x", headers=headers)
    assert bad_q.status_code == 400
    assert bad_q.json()["outcome"] == "unsupported"

    r_list = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods", headers=headers)
    assert r_list.status_code == 200
    items = r_list.json()["items"]
    assert len(items) == 6
    for item in items:
        assert "is_default_azure_mfa" not in item


def test_phone_dependency_order_path_a_patch_and_dec02_default_phone_exception(client: TestClient) -> None:
    """Verify alternateMobile-before-mobile enforcement, Path A PATCH, unsupported method refusal, and DEC-02 exception persistence."""
    _seed_all()
    headers = _auth_headers(client)

    # 1. Deleting mobile while alternateMobile exists is rejected (ALTERNATE_MOBILE_DEPENDENCY).
    r_dep = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods/{PHONE_MOBILE_METHOD_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-mfa-1",
            "execution_id": "exec-m1",
            "idempotency_key": "idem-mfa-dep-1",
            "method_type": "phone",
        },
    )
    assert r_dep.status_code == 409
    assert r_dep.json()["message_code"] == "ALTERNATE_MOBILE_DEPENDENCY"

    # 2. Remove non-default factors cleanly: alternateMobile, email, fido2, microsoftAuthenticator.
    for mid, mtype in [
        (PHONE_ALT_MOBILE_METHOD_ID, "phone"),
        (EMAIL_METHOD_ID, "email"),
        (FIDO2_METHOD_ID, "fido2"),
        (MS_AUTH_METHOD_ID, "microsoftAuthenticator"),
    ]:
        r_del = client.post(
            f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods/{mid}/remove",
            headers=headers,
            json={
                "case_id": "OFF-2026-00482",
                "task_id": f"t-del-{mid}",
                "execution_id": f"exec-{mid}",
                "idempotency_key": f"idem-del-{mid}",
                "method_type": mtype,
            },
        )
        assert r_del.status_code == 200
        assert r_del.json()["status"] == "COMPLETED"

    # 3. Attempting to remove default Azure MFA mobile -> 409 POLICY_BLOCKED (exception) & ExceptionRecord persisted (DEC-02)!
    r_def = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods/{PHONE_MOBILE_METHOD_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-mfa-default",
            "execution_id": "exec-m2",
            "idempotency_key": "idem-mfa-default-1",
            "method_type": "phone",
        },
    )
    assert r_def.status_code == 409
    def_body = r_def.json()
    assert def_body["status"] == "POLICY_BLOCKED"
    assert def_body["outcome"] == "exception"
    assert def_body["message_code"] == "DEFAULT_MFA_PHONE_PROTECTED"
    assert def_body["exception_record_id"] is not None

    with core_database.SessionLocal() as db:
        exc_row = db.get(ExceptionRecord, def_body["exception_record_id"])
        assert exc_row is not None
        assert exc_row.account_id == RAHUL_ACCOUNT_ID
        assert exc_row.exception_code == "DEFAULT_MFA_PHONE_PROTECTED"

    # 4. Unsupported method removal (password, externalAuthenticationMethod, qrCodePin) -> 400 unsupported.
    for mtype, mid in [("password", PASSWORD_METHOD_ID), ("externalAuthenticationMethod", "ext-1"), ("qrCodePin", "qr-1")]:
        r_unsup = client.post(
            f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods/{mid}/remove",
            headers=headers,
            json={
                "case_id": "OFF-2026-00482",
                "task_id": "t-unsup",
                "execution_id": f"exec-u-{mtype}",
                "idempotency_key": f"idem-u-{mtype}",
                "method_type": mtype,
            },
        )
        assert r_unsup.status_code == 400
        assert r_unsup.json()["outcome"] == "unsupported"

    # 5. Independent verification (ACT-15): default mobile + password remain intact on Rahul (partial state!).
    rem = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods", headers=headers).json()["items"]
    assert {x["method_id"] for x in rem} == {PHONE_MOBILE_METHOD_ID, PASSWORD_METHOD_ID}

    # 6. Non-default phone Path A & B on Decoy succeeds completely once alternateMobile removed first!
    r_patch = client.patch(
        f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods/{PHONE_MOBILE_METHOD_ID}",
        headers=headers,
        json={
            "case_id": "OFF-DECOY-1",
            "task_id": "t-patch",
            "execution_id": "exec-d0",
            "idempotency_key": "idem-d0",
            "method_type": "phone",
            "phone_type": "mobile",
            "phone_number": "+91 9820010489",
        },
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["message_code"] == "MOBILE_PHONE_UPDATED"

    for mid in [PHONE_ALT_MOBILE_METHOD_ID, PHONE_MOBILE_METHOD_ID]:
        assert (
            client.post(
                f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods/{mid}/remove",
                headers=headers,
                json={
                    "case_id": "OFF-DECOY-1",
                    "task_id": f"t-d-{mid}",
                    "execution_id": f"exec-d-{mid}",
                    "idempotency_key": f"idem-d-{mid}",
                    "method_type": "phone",
                },
            ).status_code
            == 200
        )
    assert client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/auth-methods", headers=headers).json()["items"] == []
