"""Tests for UI BFF cookie authentication, double-submit CSRF, safe aggregations, and Admin/QA isolation."""

from app.core.config import get_settings
from app.domains.fixture_service import RAHUL_ACCOUNT_ID, TENANT_CONTOSO_ID

ADMIN_KEY = get_settings().entra_admin_api_key
CONTOSO_SECRET = "simsec-contoso-dev-001"
FABRIKAM_SECRET = "simsec-fabrikam-dev-002"


def _seed(client):
    r = client.post(
        "/_admin/scenarios/seed",
        headers={"X-Admin-Api-Key": ADMIN_KEY},
        json={"scenario_id": "default", "force": True},
    )
    assert r.status_code == 200, r.text


def test_runtime_ui_cookie_login_csrf_mutation_and_logout_revocation(client):
    _seed(client)

    bad = client.post("/_ui-auth/login", json={"client_id": "sf-contoso-client", "client_secret": "wrong"})
    assert bad.status_code == 401
    assert bad.json()["error"] == "invalid_client"

    login = client.post(
        "/_ui-auth/login",
        json={"client_id": "sf-contoso-client", "client_secret": CONTOSO_SECRET},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["authenticated"] is True
    assert body["tenant_id"] == TENANT_CONTOSO_ID
    assert "access_token" not in body
    assert "simtok_" not in login.text

    session_cookie = login.cookies.get("entra_ui_session")
    csrf_cookie = login.cookies.get("entra_ui_csrf")
    assert session_cookie and session_cookie.startswith("simtok_")
    assert csrf_cookie

    sess_res = client.get("/_ui-auth/session")
    assert sess_res.status_code == 200
    assert sess_res.json()["client_id"] == "sf-contoso-client"

    # Cookie read works across canonical & BFF endpoints without exposing hidden oracle field
    mfa = client.get("/_ui/auth-methods")
    assert mfa.status_code == 200
    assert len(mfa.json()["items"]) >= 5
    for item in mfa.json()["items"]:
        assert "is_default_azure_mfa" not in item

    ov = client.get("/_ui/overview")
    assert ov.status_code == 200
    assert ov.json()["counts"]["active_accounts"] >= 3

    # Mutating canonical endpoint via cookie without CSRF must be rejected (403)
    no_csrf = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
        json={
            "case_id": "CASE-UI-1",
            "task_id": "TASK-UI-1",
            "execution_id": "EXEC-UI-1",
            "idempotency_key": "IDEMP-UI-NO-CSRF",
            "expected_owner": "rahul.mehta@contoso.sim",
            "expected_worker_id": "EMP-10482",
            "exit_authority_ref": "HR-AUTH-1",
        },
    )
    assert no_csrf.status_code == 403
    assert no_csrf.json()["message_code"] == "CSRF_VALIDATION_FAILED"

    # Mutating with matching X-CSRF-Token succeeds
    with_csrf = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "case_id": "CASE-UI-1",
            "task_id": "TASK-UI-1",
            "execution_id": "EXEC-UI-2",
            "idempotency_key": "IDEMP-UI-WITH-CSRF",
            "expected_owner": "rahul.mehta@contoso.sim",
            "expected_worker_id": "EMP-10482",
            "exit_authority_ref": "HR-AUTH-1",
        },
    )
    assert with_csrf.status_code == 200, with_csrf.text
    assert with_csrf.json()["status"] == "COMPLETED"

    # Logout without CSRF blocked; with CSRF revokes DB token
    bad_out = client.post("/_ui-auth/logout")
    assert bad_out.status_code == 403

    out = client.post("/_ui-auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    assert out.status_code == 200
    assert out.json()["revoked"] is True

    # Even if an old token is replayed via Bearer header after UI logout, it was revoked in DB
    replay = client.get(
        "/_ui-auth/session",
        headers={"Authorization": f"Bearer {session_cookie}"},
    )
    assert replay.status_code == 401
    assert replay.json()["message_code"] == "UNAUTHORIZED_TOKEN"


def test_runtime_ui_vs_admin_ui_and_qa_strict_isolation(client):
    _seed(client)

    # Log in as Contoso Runtime UI
    rt_login = client.post(
        "/_ui-auth/login",
        json={"client_id": "sf-contoso-client", "client_secret": CONTOSO_SECRET},
    )
    assert rt_login.status_code == 200
    rt_csrf = rt_login.cookies.get("entra_ui_csrf")

    # Runtime UI cannot access Admin or QA planes
    assert client.get("/_admin/state").status_code == 401
    assert client.get("/_admin-ui-auth/session").status_code == 401
    assert client.get(f"/_qa/accounts/{RAHUL_ACCOUNT_ID}/truth").status_code == 401

    # Invalid Admin login rejected
    bad_admin = client.post("/_admin-ui-auth/login", json={"admin_api_key": "wrong-admin-key"})
    assert bad_admin.status_code == 401

    # Valid Admin login issues separate cookie without exposing key
    adm_login = client.post("/_admin-ui-auth/login", json={"admin_api_key": ADMIN_KEY})
    assert adm_login.status_code == 200
    assert ADMIN_KEY not in adm_login.text
    assert adm_login.cookies.get("entra_admin_session") != ADMIN_KEY
    adm_csrf = adm_login.cookies.get("entra_admin_csrf")
    assert adm_csrf

    # Admin state readable with Admin cookie
    state = client.get("/_admin/state")
    assert state.status_code == 200
    assert len(state.json()["tenants"]) >= 2

    # Admin mutation requires X-CSRF-Token
    no_csrf_cap = client.put(
        "/_admin/capabilities",
        json={"tenant_id": TENANT_CONTOSO_ID, "sign_in_telemetry": False},
    )
    assert no_csrf_cap.status_code == 403

    disable_tel = client.put(
        "/_admin/capabilities",
        headers={"X-CSRF-Token": adm_csrf},
        json={"tenant_id": TENANT_CONTOSO_ID, "sign_in_telemetry": False, "pim_directory_roles": False},
    )
    assert disable_tel.status_code == 200

    # Admin UI STILL cannot read QA Oracle!
    assert client.get(f"/_qa/accounts/{RAHUL_ACCOUNT_ID}/truth").status_code == 401

    # Runtime UI sees capability gating cleanly
    tel_res = client.get("/_ui/sign-ins")
    assert tel_res.status_code == 403
    assert tel_res.json()["message_code"] == "CAPABILITY_DISABLED"

    pim_res = client.get("/_ui/roles?assignment_kind=active_pim_directory_role")
    assert pim_res.status_code == 403
    assert pim_res.json()["message_code"] == "CAPABILITY_DISABLED"

    # Bearer token calls without cookies remain completely unaffected by CSRF
    tok = client.post(
        "/v1/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "sf-fabrikam-client",
            "client_secret": FABRIKAM_SECRET,
        },
    ).json()["access_token"]
    client.cookies.clear()
    fab_res = client.get("/_ui/overview", headers={"Authorization": f"Bearer {tok}"})
    assert fab_res.status_code == 200
    assert fab_res.json()["tenant_slug"] == "fabrikam-isolated"

    # Admin reconcile-drift enforces tenant/account ownership cleanly (404 rather than 500 IntegrityError)
    bad_drift = client.post(
        "/_admin/scenarios/reconcile-drift",
        headers={"X-Admin-Api-Key": ADMIN_KEY},
        json={
            "tenant_id": "22222222-2222-2222-2222-222222222222",
            "account_id": RAHUL_ACCOUNT_ID,
            "mode": "post_t0_signin",
        },
    )
    assert bad_drift.status_code == 404
    assert bad_drift.json()["message_code"] == "ACCOUNT_NOT_FOUND"
    assert rt_csrf
