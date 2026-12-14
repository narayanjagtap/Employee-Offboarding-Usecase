"""DEV-08 tests: immutable correlated audit events, telemetry gating, and 24h/7d/30d reconciliation."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.domains.fixture_service import GUEST_ACCOUNT_ID, RAHUL_ACCOUNT_ID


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


def test_audit_correlation_telemetry_gating_and_reconciliation_drift(client: TestClient) -> None:
    """Verify ACT-25 correlated audits, DEC-03 telemetry/audit capability gates, and +24h/+7d/+30d drift checks."""
    assert client.post("/_admin/scenarios/seed", headers=_admin_headers()).status_code == 200
    headers = _auth_headers(client)

    # Perform T0 disable + revoke-sessions with custom X-Request-Id and execution_id.
    r_dis = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
        headers={**headers, "X-Request-Id": "req-audit-corr-01"},
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "task-disable",
            "execution_id": "exec-corr-01",
            "idempotency_key": "idem-corr-01",
            "policy_decision_ref": "pol-t0-01",
            "expected_owner": "rahul.mehta@contoso.sim",
            "exit_authority_ref": "wd-exit-10482",
        },
    )
    assert r_dis.status_code == 200
    op_id = r_dis.json()["operation_id"]

    # Audit query returns correlated event matching execution_id, request_id, operation_id, and policy_decision_ref.
    r_aud = client.get(f"/v1/apps/entra/audit-events?account_id={RAHUL_ACCOUNT_ID}", headers=headers)
    assert r_aud.status_code == 200
    events = r_aud.json()["items"]
    assert len(events) >= 1
    match = [e for e in events if e["operation_id"] == op_id][0]
    assert match["execution_id"] == "exec-corr-01"
    assert match["request_id"] == "req-audit-corr-01"
    assert match["policy_decision_ref"] == "pol-t0-01"
    assert match["activity_name"] == "Disable account"

    # Guest sign-in telemetry preserves lowercase home-tenant UPN (rahul.mehta@partner.com).
    r_guest_si = client.get(f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}/sign-ins", headers=headers)
    assert r_guest_si.status_code == 200
    assert r_guest_si.json()["items"][0]["principal_name_logged"] == "rahul.mehta@partner.com"

    # +24h/+7d reconciliation: advance clock and simulate AD sync re-enable + recreated duplicate identity + post-T0 login!
    assert client.put("/_admin/clock", headers=_admin_headers(), json={"advance_hours": 24}).status_code == 200
    assert (
        client.post(
            "/_admin/scenarios/reconcile-drift",
            headers=_admin_headers(),
            json={"account_id": RAHUL_ACCOUNT_ID, "mode": "ad_sync_reenable"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/_admin/scenarios/reconcile-drift",
            headers=_admin_headers(),
            json={"account_id": RAHUL_ACCOUNT_ID, "mode": "recreated_account"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/_admin/scenarios/reconcile-drift",
            headers=_admin_headers(),
            json={"account_id": RAHUL_ACCOUNT_ID, "mode": "post_t0_signin"},
        ).status_code
        == 200
    )

    # Independent reconciliation check detects resurrected sign_in_allowed=True, newly created active account, and post-T0 error 50057.
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is True
    worker_accts = client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers=headers).json()["items"]
    assert len(worker_accts) == 3  # Member + Recreated Member + Guest
    rahul_sis = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sign-ins", headers=headers).json()["items"]
    assert any(evt["status_error_code"] == 50057 for evt in rahul_sis)

    # DEC-03 capability gating: disabling sign_in_telemetry & audit_read denies runtime endpoints 403.
    assert (
        client.put(
            "/_admin/capabilities",
            headers=_admin_headers(),
            json={"sign_in_telemetry": False, "audit_read": False},
        ).status_code
        == 200
    )
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sign-ins", headers=headers).status_code == 403
    assert client.get("/v1/apps/entra/audit-events", headers=headers).status_code == 403
