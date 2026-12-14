"""Runtime API endpoints for MFA Authentication Methods (ACT-13..15, DEC-02)."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.errors import CanonicalSimulatorError
from app.core.faults import evaluate_and_consume_fault
from app.domains.mfa_service import (
    list_auth_methods_for_tenant,
    patch_mobile_phone_domain,
    remove_auth_method_domain,
)
from app.domains.operation_service import execute_idempotent_operation
from app.schemas.auth import TenantContext
from app.schemas.mfa import (
    AuthMethodListResponse,
    AuthMethodPhonePatchRequest,
    AuthMethodRemoveRequest,
)
from app.schemas.operations import OperationResponseEnvelope

router = APIRouter(prefix="/v1/apps/entra/accounts", tags=["AuthMethodsMFA"])


@router.get(
    "/{account_id}/auth-methods",
    operation_id="listAccountAuthMethods",
    response_model=AuthMethodListResponse,
)
def list_account_auth_methods(
    account_id: str,
    request: Request,
    ctx: TenantContext = Depends(require_scopes("entra.auth_methods.read")),
    db: Session = Depends(get_db),
) -> AuthMethodListResponse:
    """List registered authentication methods; rejects unsupported query params per MSFT Graph v1.0."""
    if request.query_params:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_400_BAD_REQUEST,
            canonical_status="POLICY_BLOCKED",
            message_code="UNSUPPORTED_QUERY_PARAMETER",
            detail="Query parameters ($filter/$select) are unsupported on authentication methods discovery.",
            outcome="unsupported",
            error_provenance="MSFT-REF-BEHAVIOR",
        )
    evaluate_and_consume_fault(ctx.tenant_id, "listAccountAuthMethods", target_account_id=account_id)
    return list_auth_methods_for_tenant(db, ctx, account_id)


@router.patch(
    "/{account_id}/auth-methods/{method_id}",
    operation_id="updateMobileAuthMethod",
    response_model=OperationResponseEnvelope,
)
def update_mobile_auth_method(
    account_id: str,
    method_id: str,
    body: AuthMethodPhonePatchRequest,
    ctx: TenantContext = Depends(require_scopes("entra.auth_methods.delete")),
):
    """Update mobile phone number prior to alternateMobile deletion (ACT-14 Path A)."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="updateMobileAuthMethod",
        http_method="PATCH",
        route_path=f"/v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: patch_mobile_phone_domain(
            db, ctx, account_id, method_id, body, now, op_id, delay
        ),
    )


@router.post(
    "/{account_id}/auth-methods/{method_id}/remove",
    operation_id="removeAccountAuthMethod",
    response_model=OperationResponseEnvelope,
)
def remove_account_auth_method(
    account_id: str,
    method_id: str,
    body: AuthMethodRemoveRequest,
    ctx: TenantContext = Depends(require_scopes("entra.auth_methods.delete")),
):
    """Remove MFA method enforcing alternateMobile ordering and default Azure MFA refusal (DEC-02)."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="removeAccountAuthMethod",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/auth-methods/{method_id}/remove",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: remove_auth_method_domain(
            db, ctx, account_id, method_id, body, now, op_id, delay
        ),
    )
