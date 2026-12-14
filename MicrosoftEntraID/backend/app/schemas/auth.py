"""Pydantic v2 schemas and immutable TenantContext for isolated OAuth authentication."""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel


class OAuthTokenResponse(BaseModel):
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    access_token: str


class OAuthErrorResponse(BaseModel):
    error: Literal["invalid_client", "unsupported_grant_type", "invalid_scope", "invalid_request"]
    error_description: str


@dataclass(frozen=True)
class CapabilityFlags:
    pim_directory_roles: bool
    sign_in_telemetry: bool
    audit_read: bool
    deleted_account_read: bool


@dataclass(frozen=True)
class TenantContext:
    """Immutable authenticated caller context derived purely from DB-verified token."""

    tenant_id: str
    tenant_slug: str
    client_pk: str
    client_id: str
    token_id: str
    scopes: frozenset[str]
    capabilities: CapabilityFlags
