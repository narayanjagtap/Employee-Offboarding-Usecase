"""Identity discovery, alias correlation, guest metadata, and propagation-aware reads."""

import base64
from datetime import datetime, timedelta
from urllib.parse import unquote

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.clock import get_scenario_now
from app.core.errors import CanonicalSimulatorError
from app.core.logging import correlation_id_var
from app.models.identity import GuestIdentityMetadata, UserAccount, UserAlias
from app.models.operations import SessionRevocationWatermark
from app.schemas.auth import TenantContext
from app.schemas.identity import AccountDetail, AccountListResponse, AccountSummary, AliasItem

SOFT_DELETE_RETENTION_DAYS = 30


def effective_sign_in_allowed(account: UserAccount, scenario_now: datetime) -> bool:
    """Return effective sign_in_allowed honoring delayed propagation windows."""
    if account.sign_in_effective_at is not None and scenario_now < account.sign_in_effective_at:
        return True
    return account.sign_in_allowed


def effective_sessions_valid_from(db: Session, account: UserAccount, scenario_now: datetime) -> datetime:
    """Return effective session cutoff watermark honoring delayed propagation windows."""
    if account.sessions_effective_at is not None and scenario_now < account.sessions_effective_at:
        latest_wm = db.scalar(
            select(SessionRevocationWatermark)
            .where(
                SessionRevocationWatermark.tenant_id == account.tenant_id,
                SessionRevocationWatermark.account_id == account.account_id,
            )
            .order_by(SessionRevocationWatermark.requested_at.desc())
        )
        if latest_wm is not None:
            return latest_wm.previous_cutoff_timestamp
    return account.sign_in_sessions_valid_from


def _decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        val = int(raw)
        if val < 0:
            raise ValueError("negative cursor")
        return val
    except Exception as exc:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_400_BAD_REQUEST,
            canonical_status="INVALID_REQUEST",
            message_code="INVALID_CURSOR",
            detail="Invalid pagination cursor.",
        ) from exc


def _encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(str(offset).encode("utf-8")).decode("ascii")


def to_account_summary(account: UserAccount, scenario_now: datetime) -> AccountSummary:
    """Project ORM UserAccount into canonical AccountSummary."""
    return AccountSummary(
        account_id=account.account_id,
        tenant_id=account.tenant_id,
        worker_id=account.worker_id,
        user_principal_name=account.user_principal_name,
        display_name=account.display_name,
        mail=account.mail,
        user_type=account.user_type,  # type: ignore[arg-type]
        on_premises_sync_enabled=account.on_premises_sync_enabled,
        sign_in_allowed=effective_sign_in_allowed(account, scenario_now),
        lifecycle_state=account.lifecycle_state,  # type: ignore[arg-type]
    )


def resolve_account_in_tenant(
    db: Session,
    tenant_id: str,
    identifier: str,
    *,
    include_soft_deleted: bool = False,
) -> UserAccount:
    """Resolve active (or soft-deleted if requested) account by UUID or URL-decoded UPN."""
    decoded = unquote(identifier).strip()
    stmt = select(UserAccount).where(
        UserAccount.tenant_id == tenant_id,
        or_(
            UserAccount.account_id == decoded,
            func.lower(UserAccount.user_principal_name) == decoded.lower(),
        ),
    )
    if not include_soft_deleted:
        stmt = stmt.where(UserAccount.lifecycle_state == "active")
    account = db.scalar(stmt)
    if account is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="ACCOUNT_NOT_FOUND",
            detail=f"Account '{decoded}' was not found in tenant context.",
            error_provenance="SF-CANONICAL",
        )
    return account


def list_accounts_for_tenant(
    db: Session,
    ctx: TenantContext,
    *,
    worker_id: str | None = None,
    alias: str | None = None,
    account_type: str | None = None,
    lifecycle_state: str = "active",
    sponsor_worker_id: str | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> AccountListResponse:
    """Search and correlate Entra accounts strictly scoped to ctx.tenant_id."""
    if lifecycle_state == "soft_deleted" and not ctx.capabilities.deleted_account_read:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'deleted_account_read' is disabled for soft-deleted directory reads.",
            error_provenance="SF-CANONICAL",
        )

    scenario_now = get_scenario_now(db, ctx.tenant_id)
    offset = _decode_cursor(cursor)

    stmt = select(UserAccount).where(
        UserAccount.tenant_id == ctx.tenant_id,
        UserAccount.lifecycle_state == lifecycle_state,
    )
    if lifecycle_state == "soft_deleted":
        cutoff = scenario_now - timedelta(days=SOFT_DELETE_RETENTION_DAYS)
        stmt = stmt.where(UserAccount.deleted_at.is_not(None), UserAccount.deleted_at >= cutoff)
    if worker_id is not None:
        stmt = stmt.where(UserAccount.worker_id == worker_id)
    if account_type is not None:
        stmt = stmt.where(UserAccount.user_type == account_type)
    if sponsor_worker_id is not None:
        from app.domains.groups_apps_service import sponsored_account_ids_for_worker

        stmt = stmt.where(
            UserAccount.account_id.in_(sponsored_account_ids_for_worker(db, ctx.tenant_id, sponsor_worker_id))
        )
    if alias is not None:
        alias_norm = unquote(alias).strip().lower()
        alias_subq = select(UserAlias.account_id).where(
            UserAlias.tenant_id == ctx.tenant_id,
            func.lower(UserAlias.alias_value) == alias_norm,
        )
        stmt = stmt.where(
            or_(
                func.lower(UserAccount.user_principal_name) == alias_norm,
                func.lower(UserAccount.mail) == alias_norm,
                UserAccount.account_id.in_(alias_subq),
            )
        )

    stmt = stmt.order_by(UserAccount.display_name.asc(), UserAccount.account_id.asc())
    all_matches = list(db.scalars(stmt))
    total_count = len(all_matches)
    page_rows = all_matches[offset : offset + limit]
    next_cursor = _encode_cursor(offset + limit) if (offset + limit) < total_count else None

    return AccountListResponse(
        items=[to_account_summary(row, scenario_now) for row in page_rows],
        next_cursor=next_cursor,
        total_count=total_count,
        observed_at=scenario_now,
        request_id=correlation_id_var.get() or "req-local",
    )


def get_account_detail_for_tenant(db: Session, ctx: TenantContext, identifier: str) -> AccountDetail:
    """Return authoritative AccountDetail including aliases and B2B guest metadata."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    include_deleted = ctx.capabilities.deleted_account_read
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=include_deleted)

    alias_rows = list(
        db.scalars(
            select(UserAlias)
            .where(UserAlias.tenant_id == ctx.tenant_id, UserAlias.account_id == account.account_id)
            .order_by(UserAlias.alias_type.asc(), UserAlias.alias_value.asc())
        )
    )
    guest_meta = db.get(GuestIdentityMetadata, account.account_id)

    summary = to_account_summary(account, scenario_now)
    return AccountDetail(
        **summary.model_dump(),
        aliases=[AliasItem(alias_type=a.alias_type, alias_value=a.alias_value) for a in alias_rows],
        external_user_state=guest_meta.external_user_state if guest_meta else None,  # type: ignore[arg-type]
        external_home_authority_managed=False,
        on_premises_immutable_id=account.on_premises_immutable_id,
        sign_in_sessions_valid_from=effective_sessions_valid_from(db, account, scenario_now),
        deleted_at=account.deleted_at,
        observed_at=scenario_now,
        request_id=correlation_id_var.get() or "req-local",
    )
