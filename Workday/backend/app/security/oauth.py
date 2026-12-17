"""OAuth 2.0 client-credentials token service (API-AUTH-01). Tokens are opaque; only SHA-256 is stored."""
import base64
import hmac
import binascii
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models import IntegrationSystemUser, OAuthClient, OAuthToken, SecurityGroup, Tenant
from app.security import principal as psvc
from app.security.hashing import sha256, verify_secret
from app.services import audit, profile as profile_svc


class OAuthError(Exception):
    def __init__(self, status: int, error: str, description: str | None = None, headers: dict | None = None):
        self.status, self.error, self.description, self.headers = status, error, description, headers or {}


def _client_auth(header: str | None, form: dict) -> tuple[str | None, str | None, str]:
    if header:
        scheme, _, b64 = header.partition(" ")
        if scheme not in ("ID", "Basic") or not b64:
            raise OAuthError(401, "invalid_client")
        try:
            cid, _, sec = base64.b64decode(b64.strip(), validate=True).decode("utf-8").partition(":")
        except (binascii.Error, UnicodeDecodeError):
            raise OAuthError(401, "invalid_client")
        return cid, sec, scheme
    if form.get("client_id"):
        return form.get("client_id"), form.get("client_secret") or "", "BODY"
    raise OAuthError(401, "invalid_client")


def issue(db, auth_header: str | None, form: dict, request_id: str) -> dict:
    if form.get("grant_type") != "client_credentials":
        raise OAuthError(400, "unsupported_grant_type" if form.get("grant_type") else "invalid_request")
    cid, secret, scheme = _client_auth(auth_header, form)
    client = db.execute(select(OAuthClient).where(OAuthClient.client_id == cid)).scalar_one_or_none() if cid else None
    ok = verify_secret(client.secret_hash if client else None, secret or "")
    tenant = db.get(Tenant, client.tenant_id) if client else None
    if not ok or client is None or client.disabled or tenant is None or tenant.status != "ACTIVE":
        audit.record_independent(tenant_id=client.tenant_id if client else None, actor_type="OAUTH_CLIENT", actor_ref=(cid or "?")[:64],
                                 surface="AUTH", action="TOKEN_DENIED", outcome="DENIED", request_id=request_id)
        raise OAuthError(401, "invalid_client")
    _, prof = profile_svc.active(db, tenant.id)
    if (scheme == "Basic" and not prof.oauth.accept_basic_client_auth) or (scheme == "BODY" and not prof.oauth.accept_body_client_auth):
        raise OAuthError(401, "invalid_client")
    if form.get("tenant_alias") and form["tenant_alias"] != tenant.tenant_alias:
        raise OAuthError(400, "invalid_request", "tenant_alias does not match the client")
    isu = db.get(IntegrationSystemUser, client.isu_id)
    if isu is None or isu.disabled:
        raise OAuthError(401, "invalid_client")
    granted = set(client.scopes)
    if form.get("scope"):
        req = set(form["scope"].split())
        if not req <= granted:
            raise OAuthError(400, "invalid_scope")
        granted = req
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.add(OAuthToken(tenant_id=tenant.id, token_sha256=sha256(token), client_pk=client.id, isu_id=isu.id, scopes=sorted(granted),
                      issued_at=now, expires_at=now + timedelta(seconds=client.token_ttl_seconds)))
    audit.write(db, tenant_id=tenant.id, logical_at=now, actor_type="OAUTH_CLIENT", actor_ref=client.client_id, surface="AUTH",
                action="TOKEN_ISSUED", target_type="OAUTH_CLIENT", target_ref=client.client_id, outcome="SUCCESS", request_id=request_id,
                after={"scopes": sorted(granted), "expires_in": client.token_ttl_seconds})
    db.commit()
    return {"access_token": token, "token_type": "Bearer", "expires_in": client.token_ttl_seconds, "scope": " ".join(sorted(granted))}


def load_isu(db, isu_id: int) -> IntegrationSystemUser:
    return db.execute(select(IntegrationSystemUser).where(IntegrationSystemUser.id == isu_id)
                      .options(selectinload(IntegrationSystemUser.groups).selectinload(SecurityGroup.domain_permissions),
                               selectinload(IntegrationSystemUser.groups).selectinload(SecurityGroup.bp_permissions))).scalar_one()


def authenticate_bearer(db, header: str | None) -> tuple[Tenant, psvc.RuntimePrincipal] | None:
    if not header or not header.startswith("Bearer "):
        return None
    tok = header[7:].strip()
    if not tok or len(tok) > 200:
        return None
    shared = _shared_demo_principal(db, tok)
    if shared is not None:
        return shared
    row =db.execute(select(OAuthToken).where(OAuthToken.token_sha256 == sha256(tok))).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        return None
    client = db.get(OAuthClient, row.client_pk)
    tenant = db.get(Tenant, row.tenant_id)
    isu = load_isu(db, row.isu_id)
    if client is None or client.disabled or isu.disabled or tenant is None or tenant.status != "ACTIVE":
        return None
    return tenant, psvc.build(isu, client, set(row.scopes))


def _shared_demo_principal(db, tok: str) -> tuple[Tenant, psvc.RuntimePrincipal] | None:
    """SupportFlo Demo V1 shared token (WD_SIM_SHARED_DEMO_TOKEN): alias of an existing OAuth client.

    Disabled when empty or in production-like mode. Grants only that client's own scopes and ISU permissions.
    """
    cfg = get_settings()
    if not cfg.shared_demo_token or cfg.production_like or len(cfg.shared_demo_token) < 24:
        return None
    if not hmac.compare_digest(tok.encode(), cfg.shared_demo_token.encode()):
        return None
    client = db.execute(select(OAuthClient).where(OAuthClient.client_id == cfg.shared_demo_client_id)).scalar_one_or_none()
    if client is None or client.disabled:
        return None
    tenant = db.get(Tenant, client.tenant_id)
    isu = load_isu(db, client.isu_id)
    if isu.disabled or tenant is None or tenant.status != "ACTIVE":
        return None
    return tenant, psvc.build(isu, client, set(client.scopes))
