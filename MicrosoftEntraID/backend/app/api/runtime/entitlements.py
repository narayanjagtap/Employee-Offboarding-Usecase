"""Runtime API endpoints for Directory Roles & Limited P0 PIM entitlements (ACT-07..12)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.faults import evaluate_and_consume_fault
from app.domains.operation_service import execute_idempotent_operation
from app.domains.pim_role_service import list_entitlements_for_tenant, remove_entitlement_domain
from app.schemas.auth import TenantContext
from app.schemas.operations import OperationResponseEnvelope
from app.schemas.roles_pim import (
    AssignmentKind,
    EntitlementListResponse,
    EntitlementRemoveRequest,
)

router = APIRouter(prefix="/v1/apps/entra/accounts", tags=["DirectoryRolesAndPIM"])


@router.get(
    "/{account_id}/entitlements",
    operation_id="listAccountEntitlements",
    response_model=EntitlementListResponse,
)
def list_account_entitlements(
    account_id: str,
    assignment_kind: AssignmentKind | None = Query(default=None),
    ctx: TenantContext = Depends(require_scopes("entra.entitlements.read")),
    db: Session = Depends(get_db),
) -> EntitlementListResponse:
    """List standing, active PIM, and eligible PIM directory role entitlements (ACT-07, ACT-08, ACT-12)."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAccountEntitlements", target_account_id=account_id)
    return list_entitlements_for_tenant(db, ctx, account_id, assignment_kind=assignment_kind)


@router.post(
    "/{account_id}/entitlements/{entitlement_id}/remove",
    operation_id="removeAccountEntitlement",
    response_model=OperationResponseEnvelope,
)
def remove_account_entitlement(
    account_id: str,
    entitlement_id: str,
    body: EntitlementRemoveRequest,
    ctx: TenantContext = Depends(require_scopes("entra.pim_roles.revoke")),
):
    """Revoke standing, active PIM, or eligible PIM directory role (ACT-09, ACT-10, ACT-11)."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="removeAccountEntitlement",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/entitlements/{entitlement_id}/remove",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: remove_entitlement_domain(
            db, ctx, account_id, entitlement_id, body, now, op_id, delay
        ),
    )
