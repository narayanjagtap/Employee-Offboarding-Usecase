"""Runtime API endpoints for account disablement, session revocation, and session inspection (ACT-04..06, ACT-17)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.faults import evaluate_and_consume_fault
from app.domains.operation_service import execute_idempotent_operation
from app.domains.session_service import (
    disable_account_domain,
    inspect_sessions_for_tenant,
    revoke_sessions_domain,
)
from app.schemas.auth import TenantContext
from app.schemas.operations import (
    DisableAccountRequest,
    OperationResponseEnvelope,
    RevokeSessionsRequest,
    SessionInspectionResponse,
)

router = APIRouter(prefix="/v1/apps/entra/accounts", tags=["Containment", "Sessions"])


@router.post(
    "/{account_id}/disable",
    operation_id="disableAccount",
    response_model=OperationResponseEnvelope,
)
def disable_account(
    account_id: str,
    body: DisableAccountRequest,
    ctx: TenantContext = Depends(require_scopes("entra.accounts.disable")),
):
    """Block Entra cloud sign-in for Member or non-destructively contain B2B Guest (ACT-04, ACT-17)."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="disableAccount",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/disable",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: disable_account_domain(
            db, ctx, account_id, body, now, op_id, delay
        ),
    )


@router.post(
    "/{account_id}/revoke-sessions",
    operation_id="revokeAccountSessions",
    response_model=OperationResponseEnvelope,
)
def revoke_sessions(
    account_id: str,
    body: RevokeSessionsRequest,
    ctx: TenantContext = Depends(require_scopes("entra.sessions.revoke")),
):
    """Reset session validity watermark (sign_in_sessions_valid_from) without inventing session IDs (ACT-05)."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="revokeAccountSessions",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/revoke-sessions",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: revoke_sessions_domain(
            db, ctx, account_id, body, now, op_id, delay
        ),
    )


@router.get(
    "/{account_id}/sessions",
    operation_id="inspectAccountSessions",
    response_model=SessionInspectionResponse,
)
def inspect_sessions(
    account_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> SessionInspectionResponse:
    """Honest session watermark inspection: observable=False, live_sessions_status='unknown' (ACT-06, DEC-06)."""
    evaluate_and_consume_fault(ctx.tenant_id, "inspectAccountSessions", target_account_id=account_id)
    return inspect_sessions_for_tenant(db, ctx, account_id)
