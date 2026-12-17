"""Isolated OAuth 2.0 Client Credentials issuance, validation, rotation, and revocation."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import CanonicalSimulatorError
from app.core.security import (
    constant_time_equals,
    generate_opaque_token,
    hash_client_secret,
    hash_token,
    verify_client_secret,
)
from app.models.auth import OAuthAccessToken, SimulatorClient
from app.models.foundation import Tenant, TenantCapabilityProfile
from app.schemas.auth import CapabilityFlags, OAuthTokenResponse, TenantContext


class OAuthTokenError(Exception):
    """Standard OAuth 2.0 token endpoint error (decoupled from §11.2 operations envelope)."""

    def __init__(self, http_status: int, error: str, description: str) -> None:
        super().__init__(description)
        self.http_status = http_status
        self.error = error
        self.description = description


def register_client(
    db: Session,
    *,
    tenant_id: str,
    client_id: str,
    raw_secret: str,
    allowed_scopes: list[str],
) -> SimulatorClient:
    """Register a synthetic tenant-bound service client with Argon2id secret hashing."""
    client = SimulatorClient(
        client_pk=str(uuid.uuid4()),
        tenant_id=tenant_id,
        client_id=client_id,
        secret_hash=hash_client_secret(raw_secret),
        allowed_scopes=list(allowed_scopes),
        status="active",
    )
    db.add(client)
    db.flush()
    return client


def rotate_client_secret(db: Session, *, tenant_id: str, client_id: str, new_raw_secret: str) -> None:
    """Rotate client secret hash cleanly inside active tenant."""
    client = db.scalar(
        select(SimulatorClient).where(
            SimulatorClient.tenant_id == tenant_id,
            SimulatorClient.client_id == client_id,
            SimulatorClient.status == "active",
        )
    )
    if client is None:
        raise ValueError(f"Unknown active client_id {client_id}")
    client.secret_hash = hash_client_secret(new_raw_secret)
    db.flush()


def revoke_access_token(db: Session, *, tenant_id: str, token_id: str) -> bool:
    """Immediately revoke an issued opaque access token by token_id."""
    tok = db.scalar(
        select(OAuthAccessToken).where(
            OAuthAccessToken.tenant_id == tenant_id,
            OAuthAccessToken.token_id == token_id,
        )
    )
    if tok is None:
        return False
    tok.revoked_at = datetime.now(timezone.utc)
    db.flush()
    return True


def issue_client_credentials_token(
    db: Session,
    *,
    grant_type: str | None,
    client_id: str | None,
    client_secret: str | None,
    scope: str | None,
    ttl_seconds: int,
) -> OAuthTokenResponse:
    """Validate client credentials and mint an opaque SHA-256-hashed Bearer token."""
    if grant_type != "client_credentials":
        raise OAuthTokenError(400, "unsupported_grant_type", "Only grant_type=client_credentials is supported.")
    if not client_id or not client_secret:
        raise OAuthTokenError(401, "invalid_client", "Missing client_id or client_secret.")

    client = db.scalar(select(SimulatorClient).where(SimulatorClient.client_id == client_id))
    if client is None or client.status != "active":
        raise OAuthTokenError(401, "invalid_client", "Invalid or inactive simulator client.")

    tenant = db.get(Tenant, client.tenant_id)
    if tenant is None or tenant.status != "active":
        raise OAuthTokenError(401, "invalid_client", "Associated tenant is inactive.")

    if not verify_client_secret(client_secret, client.secret_hash):
        raise OAuthTokenError(401, "invalid_client", "Client authentication failed.")

    allowed = set(client.allowed_scopes)
    if scope is None or not scope.strip():
        granted = sorted(allowed)
    else:
        requested = [s.strip() for s in scope.split() if s.strip()]
        invalid = [s for s in requested if s not in allowed]
        if invalid:
            raise OAuthTokenError(400, "invalid_scope", f"Requested scope(s) not permitted: {', '.join(invalid)}")
        granted = requested

    raw_token, token_digest = generate_opaque_token()
    now = datetime.now(timezone.utc)
    token_row = OAuthAccessToken(
        token_id=str(uuid.uuid4()),
        tenant_id=client.tenant_id,
        client_pk=client.client_pk,
        token_hash=token_digest,
        granted_scopes=granted,
        issued_at=now,
        expires_at=now + timedelta(seconds=ttl_seconds),
        revoked_at=None,
    )
    db.add(token_row)
    db.flush()
    return OAuthTokenResponse(token_type="Bearer", expires_in=ttl_seconds, access_token=raw_token)


def resolve_bearer_context(db: Session, raw_token: str) -> TenantContext:
    """Resolve authenticated TenantContext strictly from SHA-256 hashed DB token."""
    shared = _shared_demo_context(db, raw_token)
    if shared is not None:
        return shared
    digest = hash_token(raw_token)
    row = db.scalar(select(OAuthAccessToken).where(OAuthAccessToken.token_hash == digest))
    if row is None or row.revoked_at is not None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_401_UNAUTHORIZED,
            canonical_status="PERMISSION_DENIED",
            message_code="UNAUTHORIZED_TOKEN",
            detail="Invalid or revoked simulator Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    now = datetime.now(timezone.utc)
    if row.expires_at <= now:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_401_UNAUTHORIZED,
            canonical_status="PERMISSION_DENIED",
            message_code="EXPIRED_TOKEN",
            detail="Simulator Bearer token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    client = db.get(SimulatorClient, row.client_pk)
    tenant = db.get(Tenant, row.tenant_id)
    if client is None or client.status != "active" or tenant is None or tenant.status != "active":
        raise CanonicalSimulatorError(
            http_status=status.HTTP_401_UNAUTHORIZED,
            canonical_status="PERMISSION_DENIED",
            message_code="UNAUTHORIZED_CLIENT",
            detail="Simulator client or tenant is disabled.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    cap = db.get(TenantCapabilityProfile, tenant.tenant_id)
    caps = CapabilityFlags(
        pim_directory_roles=cap.pim_directory_roles if cap else True,
        sign_in_telemetry=cap.sign_in_telemetry if cap else True,
        audit_read=cap.audit_read if cap else True,
        deleted_account_read=cap.deleted_account_read if cap else True,
    )
    return TenantContext(
        tenant_id=tenant.tenant_id,
        tenant_slug=tenant.slug,
        client_pk=client.client_pk,
        client_id=client.client_id,
        token_id=row.token_id,
        scopes=frozenset(row.granted_scopes),
        capabilities=caps,
    )


SHARED_DEMO_TOKEN_ID = "shared-demo-token"


def _shared_demo_context(db: Session, raw_token: str) -> TenantContext | None:
    """SupportFlo Demo V1 shared token (SIM_SHARED_DEMO_TOKEN): alias of an existing simulator client.

    Disabled when empty or shorter than 24 chars. Grants only that client's allowed scopes. Not revocable via the
    UI session endpoints (token_id is a fixed marker, not a DB token row).
    """
    from app.core.config import get_settings

    cfg = get_settings()
    if not cfg.sim_shared_demo_token or len(cfg.sim_shared_demo_token) < 24:
        return None
    if not constant_time_equals(raw_token, cfg.sim_shared_demo_token):
        return None
    client = db.scalar(select(SimulatorClient).where(SimulatorClient.client_id == cfg.sim_shared_demo_client_id))
    if client is None or client.status != "active":
        return None
    tenant = db.get(Tenant, client.tenant_id)
    if tenant is None or tenant.status != "active":
        return None
    cap = db.get(TenantCapabilityProfile, tenant.tenant_id)
    caps = CapabilityFlags(
        pim_directory_roles=cap.pim_directory_roles if cap else True,
        sign_in_telemetry=cap.sign_in_telemetry if cap else True,
        audit_read=cap.audit_read if cap else True,
        deleted_account_read=cap.deleted_account_read if cap else True,
    )
    return TenantContext(
        tenant_id=tenant.tenant_id,
        tenant_slug=tenant.slug,
        client_pk=client.client_pk,
        client_id=client.client_id,
        token_id=SHARED_DEMO_TOKEN_ID,
        scopes=frozenset(client.allowed_scopes),
        capabilities=caps,
    )
