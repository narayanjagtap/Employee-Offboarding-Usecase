"""Runtime API endpoints for Entra account discovery and detail (ACT-01, ACT-02, ACT-03, ACT-16)."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.faults import evaluate_and_consume_fault
from app.domains.identity_service import get_account_detail_for_tenant, list_accounts_for_tenant
from app.schemas.auth import TenantContext
from app.schemas.identity import AccountDetail, AccountListResponse

router = APIRouter(prefix="/v1/apps/entra", tags=["Accounts"])


@router.get(
    "/accounts",
    operation_id="listAccounts",
    response_model=AccountListResponse,
)
def list_accounts(
    worker_id: str | None = Query(default=None),
    alias: str | None = Query(default=None),
    account_type: Literal["Member", "Guest"] | None = Query(default=None),
    lifecycle_state: Literal["active", "soft_deleted"] = Query(default="active"),
    sponsor_worker_id: str | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> AccountListResponse:
    """Discover Entra accounts by worker_id, alias, type, sponsor_worker_id (sponsored guests), or soft-deleted lifecycle."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAccounts")
    return list_accounts_for_tenant(
        db,
        ctx,
        worker_id=worker_id,
        alias=alias,
        account_type=account_type,
        lifecycle_state=lifecycle_state,
        sponsor_worker_id=sponsor_worker_id,
        cursor=cursor,
        limit=limit,
    )


@router.get(
    "/accounts/{account_id}",
    operation_id="getAccountDetail",
    response_model=AccountDetail,
)
def get_account_detail(
    account_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> AccountDetail:
    """Independent read of Entra account state and session cutoff watermark."""
    evaluate_and_consume_fault(ctx.tenant_id, "getAccountDetail", target_account_id=account_id)
    return get_account_detail_for_tenant(db, ctx, account_id)
