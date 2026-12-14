"""Pydantic schemas for Entra Account Summary, Detail, Aliases, and List responses."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AliasItem(BaseModel):
    """Account alias correlation entry."""

    model_config = ConfigDict(extra="forbid")

    alias_type: str
    alias_value: str


class AccountSummary(BaseModel):
    """Canonical account summary returned by GET /v1/apps/entra/accounts."""

    model_config = ConfigDict(extra="forbid")

    account_id: str
    tenant_id: str
    worker_id: str | None = None
    user_principal_name: str
    display_name: str
    mail: str | None = None
    user_type: Literal["Member", "Guest"]
    on_premises_sync_enabled: bool | None = None
    sign_in_allowed: bool
    lifecycle_state: Literal["active", "soft_deleted"]


class AccountDetail(AccountSummary):
    """Canonical account detail returned by GET /v1/apps/entra/accounts/{account_id}."""

    aliases: list[AliasItem]
    external_user_state: Literal["PendingAcceptance", "Accepted"] | None = None
    external_home_authority_managed: bool = False
    on_premises_immutable_id: str | None = None
    sign_in_sessions_valid_from: datetime
    deleted_at: datetime | None = None
    observed_at: datetime
    request_id: str


class AccountListResponse(BaseModel):
    """Paginated account discovery response."""

    model_config = ConfigDict(extra="forbid")

    items: list[AccountSummary]
    next_cursor: str | None = None
    total_count: int
    observed_at: datetime
    request_id: str
