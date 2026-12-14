"""MFA Authentication Methods domain service (ACT-13..15, DEC-02, GAP-06)."""

from datetime import datetime, timedelta
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_scenario_now
from app.core.errors import CanonicalSimulatorError
from app.core.logging import correlation_id_var
from app.domains.identity_service import resolve_account_in_tenant
from app.domains.operation_service import MutationOutcome
from app.models.mfa import AuthenticationMethod, ExceptionRecord
from app.schemas.auth import TenantContext
from app.schemas.mfa import (
    AuthMethodItem,
    AuthMethodListResponse,
    AuthMethodPhonePatchRequest,
    AuthMethodRemoveRequest,
)
from app.schemas.operations import OperationResponseEnvelope

UNSUPPORTED_DELETE_TYPES = frozenset(
    {
        "password",
        "external",
        "externalAuthenticationMethod",
        "qrCodePin",
        "securityQuestions",
    }
)


def _req_id() -> str:
    return correlation_id_var.get() or "req-local"


def _is_effectively_removed(row: AuthenticationMethod, scenario_now: datetime) -> bool:
    return row.status == "Removed" and scenario_now >= row.effective_at


def list_auth_methods_for_tenant(
    db: Session,
    ctx: TenantContext,
    identifier: str,
) -> AuthMethodListResponse:
    """List registered authentication methods while deliberately hiding is_default_azure_mfa (ACT-13, ACT-15)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    scenario_now = get_scenario_now(db, ctx.tenant_id)

    rows = list(
        db.scalars(
            select(AuthenticationMethod)
            .where(
                AuthenticationMethod.tenant_id == ctx.tenant_id,
                AuthenticationMethod.account_id == account.account_id,
            )
            .order_by(AuthenticationMethod.created_at.asc(), AuthenticationMethod.method_id.asc())
        )
    )
    items: list[AuthMethodItem] = []
    for r in rows:
        if _is_effectively_removed(r, scenario_now):
            continue
        items.append(
            AuthMethodItem(
                method_id=r.method_id,
                method_type=r.method_type,  # type: ignore[arg-type]
                phone_type=r.phone_type,  # type: ignore[arg-type]
                phone_number=r.phone_number,
                display_name=r.display_name,
                model=r.model,
                created_at=r.created_at,
            )
        )
    return AuthMethodListResponse(items=items, observed_at=scenario_now, request_id=_req_id())


def patch_mobile_phone_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    method_id: str,
    body: AuthMethodPhonePatchRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Update mobile phone number cleanly (ACT-14 Path A prerequisite before removing alternateMobile)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)
    row = db.scalar(
        select(AuthenticationMethod).where(
            AuthenticationMethod.tenant_id == ctx.tenant_id,
            AuthenticationMethod.account_id == account.account_id,
            AuthenticationMethod.method_id == method_id,
            AuthenticationMethod.status == "Registered",
        )
    )
    if row is None or _is_effectively_removed(row, scenario_now):
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="AUTH_METHOD_NOT_FOUND",
            detail=f"Active phone method '{method_id}' not found on account '{account.account_id}'.",
            execution_id=body.execution_id,
            error_provenance="SF-CANONICAL",
        )
    if row.method_type != "phone" or row.phone_type != "mobile":
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="CONFLICT",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="INVALID_PHONE_PATCH_TARGET",
                detail="Only registered mobile phone methods can be patched via mobile update path.",
                error_provenance="MSFT-REF-BEHAVIOR",
            ),
        )

    eff_at = scenario_now + timedelta(seconds=delay_seconds) if delay_seconds > 0 else scenario_now
    row.phone_number = body.phone_number
    row.effective_at = eff_at
    db.flush()

    return MutationOutcome(
        http_status=status.HTTP_202_ACCEPTED if delay_seconds > 0 else status.HTTP_200_OK,
        target_account_id=account.account_id,
        effective_at=eff_at,
        envelope=OperationResponseEnvelope(
            execution_id=body.execution_id,
            operation_id=op_id,
            status="ACCEPTED" if delay_seconds > 0 else "COMPLETED",
            outcome="none",
            request_id=_req_id(),
            observed_at=scenario_now,
            message_code="MOBILE_PHONE_UPDATED",
            detail=f"Updated mobile phone method '{method_id}'.",
        ),
    )


def remove_auth_method_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    method_id: str,
    body: AuthMethodRemoveRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Remove MFA factor enforcing unsupported types, alternateMobile dependency, and DEC-02 default MFA refusal."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)

    if body.method_type in UNSUPPORTED_DELETE_TYPES:
        return MutationOutcome(
            http_status=status.HTTP_400_BAD_REQUEST,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="POLICY_BLOCKED",
                outcome="unsupported",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="UNSUPPORTED_AUTH_METHOD_TYPE",
                detail=f"Authentication method type '{body.method_type}' cannot be deleted via Graph v1.0 / canonical runtime.",
                error_provenance="MSFT-REF-BEHAVIOR",
            ),
        )

    row = db.scalar(
        select(AuthenticationMethod).where(
            AuthenticationMethod.tenant_id == ctx.tenant_id,
            AuthenticationMethod.account_id == account.account_id,
            AuthenticationMethod.method_id == method_id,
        )
    )
    if row is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="AUTH_METHOD_NOT_FOUND",
            detail=f"Authentication method '{method_id}' not found on account '{account.account_id}'.",
            execution_id=body.execution_id,
            error_provenance="SF-CANONICAL",
        )

    if row.method_type != body.method_type:
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="CONFLICT",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="AUTH_METHOD_TYPE_MISMATCH",
                detail=f"Method '{method_id}' is '{row.method_type}', not '{body.method_type}'.",
                error_provenance="SF-CANONICAL",
            ),
        )

    if _is_effectively_removed(row, scenario_now):
        return MutationOutcome(
            http_status=status.HTTP_200_OK,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="ALREADY_IN_DESIRED_STATE",
                outcome="none",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="AUTH_METHOD_ALREADY_REMOVED",
                detail=f"Authentication method '{method_id}' is already removed.",
            ),
        )

    # Phone deletion dependency: cannot remove mobile while alternateMobile remains registered!
    if row.method_type == "phone" and row.phone_type == "mobile":
        alt_rows = list(
            db.scalars(
                select(AuthenticationMethod).where(
                    AuthenticationMethod.tenant_id == ctx.tenant_id,
                    AuthenticationMethod.account_id == account.account_id,
                    AuthenticationMethod.method_type == "phone",
                    AuthenticationMethod.phone_type == "alternateMobile",
                )
            )
        )
        if any(not _is_effectively_removed(alt, scenario_now) for alt in alt_rows):
            return MutationOutcome(
                http_status=status.HTTP_409_CONFLICT,
                target_account_id=account.account_id,
                envelope=OperationResponseEnvelope(
                    execution_id=body.execution_id,
                    operation_id=op_id,
                    status="POLICY_BLOCKED",
                    outcome="exception",
                    request_id=_req_id(),
                    observed_at=scenario_now,
                    message_code="ALTERNATE_MOBILE_DEPENDENCY",
                    detail="Cannot remove mobile phone method while alternateMobile phone method remains registered.",
                    error_provenance="MSFT-REF-BEHAVIOR",
                ),
            )

    # DEC-02: Default Azure MFA phone refusal -> preserve method, create ExceptionRecord, return 409 POLICY_BLOCKED!
    if row.is_default_azure_mfa:
        exc_id = f"exc-{uuid.uuid4().hex[:12]}"
        exc_row = ExceptionRecord(
            exception_id=exc_id,
            tenant_id=ctx.tenant_id,
            account_id=account.account_id,
            operation_id=op_id,
            exception_code="DEFAULT_MFA_PHONE_PROTECTED",
            severity="high",
            detail=(
                f"Refused deletion of default Azure MFA phone method '{row.method_id}' ({row.phone_type}) per DEC-02; "
                "other independently safe containment tasks may proceed with overall partial exception state."
            ),
            created_at=scenario_now,
        )
        db.add(exc_row)
        db.flush()
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="POLICY_BLOCKED",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="DEFAULT_MFA_PHONE_PROTECTED",
                detail=(
                    "Default Azure MFA phone method cannot be deleted via Graph v1.0 / canonical endpoint "
                    "(DEC-02); factor preserved and exception recorded."
                ),
                error_provenance="SF-POLICY",
                exception_record_id=exc_id,
                limitations=[
                    "Microsoft documents refusal of deleting a default Azure MFA phone method without guaranteeing "
                    "exact HTTP status 409/POLICY_BLOCKED; this envelope follows project DEC-02 canonical contract."
                ],
            ),
        )

    eff_at = scenario_now + timedelta(seconds=delay_seconds) if delay_seconds > 0 else scenario_now
    row.status = "Removed"
    row.removed_at = scenario_now
    row.effective_at = eff_at
    db.flush()

    if delay_seconds > 0:
        return MutationOutcome(
            http_status=status.HTTP_202_ACCEPTED,
            target_account_id=account.account_id,
            effective_at=eff_at,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="ACCEPTED",
                outcome="none",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="AUTH_METHOD_REMOVAL_ACCEPTED",
                detail=f"Removal of {row.method_type} '{row.method_id}' accepted; propagation pending.",
            ),
        )

    return MutationOutcome(
        http_status=status.HTTP_200_OK,
        target_account_id=account.account_id,
        effective_at=eff_at,
        envelope=OperationResponseEnvelope(
            execution_id=body.execution_id,
            operation_id=op_id,
            status="COMPLETED",
            outcome="none",
            request_id=_req_id(),
            observed_at=scenario_now,
            message_code="AUTH_METHOD_REMOVED",
            detail=f"Removed {row.method_type} authentication method '{row.method_id}'.",
        ),
    )
