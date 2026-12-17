"""OAuth 2.0 client-credentials token issuance (simulator-specific) and bearer validation."""

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.errors import DomainError, DENIED
from app.core.security import hash_secret, new_token, sha256_hex, verify_secret
from app.models import AccessToken, ApiClient, Tenant
from app.services.common import Principal, audit

ALL_SCOPES = {
    "finance.clearance.read", "finance.clearance.write", "finance.approvals.read", "finance.approvals.decide",
    "finance.obligations.write", "finance.callbacks.write", "finance.hr_events.write", "finance.reports.read",
}


class OAuthError(Exception):
    def __init__(self, status: int, error: str, description: str) -> None:
        self.status, self.error, self.description = status, error, description


def issue_token(db: Session, grant_type: str | None, client_id: str | None, client_secret: str | None,
                scope: str | None) -> dict:
    if grant_type != "client_credentials":
        raise OAuthError(400, "unsupported_grant_type", "Only grant_type=client_credentials is supported.")
    if not client_id or not client_secret:
        raise OAuthError(400, "invalid_request", "client_id and client_secret are required.")
    client = db.execute(select(ApiClient).where(ApiClient.client_id == client_id)).scalar_one_or_none()
    if client is None or not client.active or not verify_secret(client_secret, client.secret_hash):
        audit(db, tenant_id=client.tenant_id if client else None, actor=client_id[:64], actor_type="CLIENT",
              action="oauth.token", result="REJECTED", error_code="invalid_client")
        raise OAuthError(401, "invalid_client", "Client authentication failed.")
    granted = set(client.scopes.split())
    if scope:
        requested = set(scope.split())
        if not requested <= granted:
            raise OAuthError(400, "invalid_scope", "Requested scope exceeds the client's registered scopes.")
        granted = requested
    raw, digest = new_token()
    ttl = get_settings().token_ttl_seconds
    db.execute(delete(AccessToken).where(AccessToken.expires_at < clock.real_now()))
    db.add(AccessToken(token_hash=digest, client_pk=client.id, tenant_id=client.tenant_id,
                       scopes=" ".join(sorted(granted)), expires_at=clock.real_now() + timedelta(seconds=ttl)))
    audit(db, tenant_id=client.tenant_id, actor=client.client_id, actor_type="CLIENT", action="oauth.token",
          detail={"scopes": sorted(granted)})
    return {"access_token": raw, "token_type": "Bearer", "expires_in": ttl, "scope": " ".join(sorted(granted))}


def authenticate_bearer(db: Session, authorization: str | None) -> Principal:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise DomainError(401, DENIED, "UNAUTHENTICATED", "Missing bearer token.",
                          headers={"WWW-Authenticate": "Bearer"})
    raw = authorization.split(" ", 1)[1].strip()
    shared = _shared_demo_principal(db, raw)
    if shared is not None:
        return shared
    tok = db.get(AccessToken, sha256_hex(raw))
    if tok is None or tok.expires_at <= clock.real_now():
        raise DomainError(401, DENIED, "INVALID_TOKEN", "Bearer token is invalid or expired.",
                          headers={"WWW-Authenticate": 'Bearer error="invalid_token"'})
    client = db.get(ApiClient, tok.client_pk)
    if client is None or not client.active:
        raise DomainError(401, DENIED, "INVALID_TOKEN", "Client is disabled.")
    tenant = db.get(Tenant, tok.tenant_id)
    return Principal(tenant_id=tenant.id, tenant_slug=tenant.slug, actor_id=client.client_id, actor_type="CLIENT",
                     scopes=set(tok.scopes.split()), source_code=client.source_code)


def require_scope(p: Principal, scope: str) -> None:
    if scope not in p.scopes:
        raise DomainError(403, DENIED, "INSUFFICIENT_SCOPE", f"Token lacks required scope '{scope}'.")


def upsert_client(db: Session, tenant_id: str, client_id: str, secret: str, name: str, scopes: set[str],
                  source_code: str | None = None) -> ApiClient:
    from app.services.common import new_id
    client = db.execute(select(ApiClient).where(ApiClient.client_id == client_id)).scalar_one_or_none()
    if client is None:
        client = ApiClient(id=new_id("CLI"), tenant_id=tenant_id, client_id=client_id, secret_hash=hash_secret(secret),
                           display_name=name, scopes=" ".join(sorted(scopes)), source_code=source_code)
        db.add(client)
    else:
        client.tenant_id = tenant_id
        if not verify_secret(secret, client.secret_hash):
            client.secret_hash = hash_secret(secret)
        client.scopes = " ".join(sorted(scopes))
        client.source_code = source_code
        client.active = True
    return client


def _shared_demo_principal(db: Session, raw: str) -> Principal | None:
    """SupportFlo Demo V1 shared token (SIM_SHARED_DEMO_TOKEN): alias of an existing API client, same scopes."""
    import hmac
    from app.core.config import get_settings
    cfg = get_settings()
    if not cfg.sim_shared_demo_token or len(cfg.sim_shared_demo_token) < 24:
        return None
    if not hmac.compare_digest(raw.encode(), cfg.sim_shared_demo_token.encode()):
        return None
    client = db.execute(select(ApiClient).where(ApiClient.client_id == cfg.sim_shared_demo_client_id)).scalar_one_or_none()
    if client is None or not client.active:
        return None
    tenant = db.get(Tenant, client.tenant_id)
    if tenant is None:
        return None
    return Principal(tenant_id=tenant.id, tenant_slug=tenant.slug, actor_id=client.client_id, actor_type="CLIENT",
                     scopes=set(client.scopes.split()), source_code=client.source_code)
