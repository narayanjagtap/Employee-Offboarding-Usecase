"""DEV-02 tests: isolated OAuth 2.0 Client Credentials, SHA-256 token digests, scopes, and plane separation."""

import base64
from datetime import datetime, timedelta, timezone

from fastapi import Depends
from fastapi.testclient import TestClient

from app.api.dependencies import (
    enforce_tenant_body_match,
    get_runtime_context,
    require_admin_key,
    require_qa_key,
    require_scopes,
)
from app.core import database as core_database
from app.core.errors import CanonicalSimulatorError
from app.core.security import hash_token
from app.domains.auth_service import (
    register_client,
    revoke_access_token,
    rotate_client_secret,
)
from app.models.auth import OAuthAccessToken, SimulatorClient
from app.models.foundation import Tenant, TenantCapabilityProfile
from app.schemas.auth import TenantContext


def _seed_tenant_and_client(
    tenant_id: str = "11111111-1111-1111-1111-111111111111",
    slug: str = "contoso",
    domain: str = "contoso.sim",
    client_id: str = "sf-runtime-a",
    raw_secret: str = "sec-alpha-987654321",
    scopes: list[str] | None = None,
) -> tuple[str, str]:
    scopes = scopes or ["entra.accounts.read", "entra.accounts.disable"]

    def _op(db):
        db.add(Tenant(tenant_id=tenant_id, slug=slug, display_name=f"{slug} Inc", primary_domain=domain, status="active"))
        db.flush()
        db.add(TenantCapabilityProfile(tenant_id=tenant_id))
        register_client(db, tenant_id=tenant_id, client_id=client_id, raw_secret=raw_secret, allowed_scopes=scopes)
        return tenant_id, client_id

    return core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


def test_oauth_token_issuance_form_and_basic_auth_with_digest_storage(client: TestClient) -> None:
    """Verify POST /v1/oauth/token via form and Basic auth stores only Argon2id/SHA-256 digests."""
    tenant_id, client_id = _seed_tenant_and_client()
    raw_secret = "sec-alpha-987654321"

    resp_form = client.post(
        "/v1/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": raw_secret,
            "scope": "entra.accounts.read",
        },
    )
    assert resp_form.status_code == 200
    body_form = resp_form.json()
    assert body_form["token_type"] == "Bearer"
    assert body_form["expires_in"] == 3600
    tok_form = body_form["access_token"]
    assert tok_form.startswith("simtok_")

    basic_val = base64.b64encode(f"{client_id}:{raw_secret}".encode("utf-8")).decode("ascii")
    resp_basic = client.post(
        "/v1/oauth/token",
        headers={"Authorization": f"Basic {basic_val}"},
        data={"grant_type": "client_credentials"},
    )
    assert resp_basic.status_code == 200
    tok_basic = resp_basic.json()["access_token"]
    assert tok_basic != tok_form

    with core_database.SessionLocal() as db:
        client_row = db.query(SimulatorClient).filter_by(client_id=client_id).one()
        assert raw_secret not in client_row.secret_hash
        assert client_row.secret_hash.startswith("$argon2")

        token_row = db.query(OAuthAccessToken).filter_by(token_hash=hash_token(tok_form)).one()
        assert token_row.tenant_id == tenant_id
        assert token_row.granted_scopes == ["entra.accounts.read"]
        assert db.query(OAuthAccessToken).filter_by(token_hash=tok_form).first() is None


def test_oauth_error_paths(client: TestClient) -> None:
    """Verify unsupported grant_type, bad credentials, inactive tenant, and invalid scope responses."""
    tenant_id, client_id = _seed_tenant_and_client()

    bad_grant = client.post(
        "/v1/oauth/token",
        data={"grant_type": "password", "client_id": client_id, "client_secret": "sec-alpha-987654321"},
    )
    assert bad_grant.status_code == 400
    assert bad_grant.json()["error"] == "unsupported_grant_type"

    bad_secret = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": "wrong"},
    )
    assert bad_secret.status_code == 401
    assert bad_secret.json()["error"] == "invalid_client"

    bad_scope = client.post(
        "/v1/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": "sec-alpha-987654321",
            "scope": "entra.pim_roles.revoke",
        },
    )
    assert bad_scope.status_code == 400
    assert bad_scope.json()["error"] == "invalid_scope"

    def _disable_tenant(db):
        t = db.get(Tenant, tenant_id)
        t.status = "disabled"

    core_database.run_in_immediate_tx(core_database.SessionLocal, _disable_tenant)
    disabled_resp = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": "sec-alpha-987654321"},
    )
    assert disabled_resp.status_code == 401
    assert disabled_resp.json()["error"] == "invalid_client"


def test_bearer_validation_scopes_expiry_revocation_rotation_and_plane_isolation(client: TestClient) -> None:
    """Verify Bearer auth resolution, scope gate, expiry/revocation, secret rotation, and Admin/QA separation."""
    tenant_a, client_a = _seed_tenant_and_client(scopes=["entra.accounts.read"])
    tenant_b, _ = _seed_tenant_and_client(
        tenant_id="22222222-2222-2222-2222-222222222222",
        slug="fabrikam",
        domain="fabrikam.sim",
        client_id="sf-runtime-b",
        raw_secret="sec-beta-987654321",
        scopes=["entra.accounts.read"],
    )

    @client.app.get("/_test/protected-read")
    def _protected_read(ctx: TenantContext = Depends(require_scopes("entra.accounts.read"))):
        return {"tenant_id": ctx.tenant_id, "client_id": ctx.client_id}

    @client.app.get("/_test/protected-disable")
    def _protected_disable(ctx: TenantContext = Depends(require_scopes("entra.accounts.disable"))):
        return {"tenant_id": ctx.tenant_id}

    @client.app.get("/_test/admin-only")
    def _admin_only(actor: str = Depends(require_admin_key)):
        return {"actor": actor}

    @client.app.get("/_test/qa-only")
    def _qa_only(actor: str = Depends(require_qa_key)):
        return {"actor": actor}

    assert client.get("/_test/protected-read").status_code == 401
    assert client.get("/_test/protected-read", headers={"Authorization": "Bearer bogus"}).status_code == 401

    tok = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": client_a, "client_secret": "sec-alpha-987654321"},
    ).json()["access_token"]

    ok_resp = client.get("/_test/protected-read", headers={"Authorization": f"Bearer {tok}"})
    assert ok_resp.status_code == 200
    assert ok_resp.json() == {"tenant_id": tenant_a, "client_id": client_a}

    forbidden_scope = client.get("/_test/protected-disable", headers={"Authorization": f"Bearer {tok}"})
    assert forbidden_scope.status_code == 403
    assert forbidden_scope.json()["message_code"] == "INSUFFICIENT_SCOPE"

    # Runtime Bearer token cannot access Admin or QA planes; Admin/QA keys cannot act as Bearer tokens.
    from app.core.config import get_settings

    cfg = get_settings()
    assert client.get("/_test/admin-only", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    assert client.get("/_test/qa-only", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    assert client.get("/_test/protected-read", headers={"X-Admin-Api-Key": cfg.entra_admin_api_key}).status_code == 401
    assert client.get("/_test/admin-only", headers={"X-Admin-Api-Key": cfg.entra_admin_api_key}).status_code == 200
    assert client.get("/_test/qa-only", headers={"X-QA-Oracle-Key": cfg.entra_qa_oracle_key}).status_code == 200

    # Cross-tenant body mismatch rejected.
    with core_database.SessionLocal() as db:
        ctx = get_runtime_context(authorization=f"Bearer {tok}", db=db)
        try:
            enforce_tenant_body_match(ctx, tenant_b)
            raise AssertionError("Expected CROSS_TENANT_FORBIDDEN")
        except CanonicalSimulatorError as exc:
            assert exc.http_status == 403
            assert exc.message_code == "CROSS_TENANT_FORBIDDEN"

    # Token revocation takes immediate effect.
    def _revoke(db):
        trow = db.query(OAuthAccessToken).filter_by(token_hash=hash_token(tok)).one()
        assert revoke_access_token(db, tenant_id=tenant_a, token_id=trow.token_id) is True

    core_database.run_in_immediate_tx(core_database.SessionLocal, _revoke)
    revoked_resp = client.get("/_test/protected-read", headers={"Authorization": f"Bearer {tok}"})
    assert revoked_resp.status_code == 401
    assert revoked_resp.json()["message_code"] == "UNAUTHORIZED_TOKEN"

    # Expired token rejected cleanly.
    tok2 = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": client_a, "client_secret": "sec-alpha-987654321"},
    ).json()["access_token"]

    def _expire(db):
        trow = db.query(OAuthAccessToken).filter_by(token_hash=hash_token(tok2)).one()
        trow.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)

    core_database.run_in_immediate_tx(core_database.SessionLocal, _expire)
    expired_resp = client.get("/_test/protected-read", headers={"Authorization": f"Bearer {tok2}"})
    assert expired_resp.status_code == 401
    assert expired_resp.json()["message_code"] == "EXPIRED_TOKEN"

    # Secret rotation invalidates old secret and accepts new secret.
    core_database.run_in_immediate_tx(
        core_database.SessionLocal,
        lambda db: rotate_client_secret(db, tenant_id=tenant_a, client_id=client_a, new_raw_secret="sec-rotated-123"),
    )
    assert (
        client.post(
            "/v1/oauth/token",
            data={"grant_type": "client_credentials", "client_id": client_a, "client_secret": "sec-alpha-987654321"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/v1/oauth/token",
            data={"grant_type": "client_credentials", "client_id": client_a, "client_secret": "sec-rotated-123"},
        ).status_code
        == 200
    )
