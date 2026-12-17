"""Immutable audit event emission and DEC-03 capability-gated telemetry/audit queries (ACT-25)."""

import base64
from datetime import datetime, timezone
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_scenario_now
from app.core.errors import CanonicalSimulatorError
from app.core.logging import correlation_id_var
from app.domains.identity_service import resolve_account_in_tenant
from app.models.audit import AuditEvent, SignInTelemetryEvent
from app.schemas.auth import TenantContext

_ACTIVITY_CATEGORY = {
    "disableAccount": ("UserManagement", "Disable account"),
    "revokeAccountSessions": ("UserManagement", "Invalidate all refresh tokens"),
    "removeAccountEntitlement": ("RoleManagement", "Remove directory role assignment/schedule"),
    "updateMobileAuthMethod": ("AuthenticationMethods", "Update mobile authentication method"),
    "removeAccountAuthMethod": ("AuthenticationMethods", "Delete authentication method"),
    "removeAccountGroupMembership": ("GroupManagement", "Remove member from group"),
    "removeAccountAppAssignment": ("UserManagement", "Remove app role assignment from user"),
    "updateAccountSponsors": ("UserManagement", "Update user sponsors"),
}


def _req_id() -> str:
    return correlation_id_var.get() or "req-local"


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def record_operation_audit(
    db: Session,
    *,
    tenant_id: str,
    actor_client_id: str,
    case_id: str | None,
    execution_id: str | None,
    request_id: str | None,
    operation_id: str,
    operation_name: str,
    target_id: str,
    result_status: str,
    result_reason: str | None,
    policy_decision_ref: str | None,
    error_provenance: str | None,
    scenario_timestamp: datetime,
) -> AuditEvent:
    """Append an immutable correlated AuditEvent atomically within caller transaction."""
    category, activity_name = _ACTIVITY_CATEGORY.get(operation_name, ("DirectoryOperation", operation_name))
    mapped_result = {
        "COMPLETED": "success",
        "ALREADY_IN_DESIRED_STATE": "success",
        "ACCEPTED": "accepted",
        "POLICY_BLOCKED": "policy_blocked",
        "CONFLICT": "failure",
    }.get(result_status, "failure")

    evt = AuditEvent(
        audit_event_id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        actor_client_id=actor_client_id,
        case_id=case_id,
        execution_id=execution_id,
        request_id=request_id,
        operation_id=operation_id,
        category=category,
        activity_name=activity_name,
        target_type="UserAccount",
        target_id=target_id,
        result=mapped_result,
        result_reason=result_reason,
        policy_decision_ref=policy_decision_ref,
        error_provenance=error_provenance,
        scenario_timestamp=scenario_timestamp,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(evt)
    db.flush()
    return evt


def list_audit_events_for_tenant(
    db: Session,
    ctx: TenantContext,
    *,
    account_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    cursor: str | None = None,
    limit: int = 50,
) -> dict:
    """Query immutable correlated audit events (requires DEC-03 audit_read capability)."""
    if not ctx.capabilities.audit_read:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'audit_read' is disabled (DEC-03).",
            error_provenance="SF-CANONICAL",
        )

    offset = 0
    if cursor:
        try:
            offset = int(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8"))
        except Exception as exc:
            raise CanonicalSimulatorError(
                http_status=status.HTTP_400_BAD_REQUEST,
                canonical_status="POLICY_BLOCKED",
                message_code="INVALID_CURSOR",
                detail="Invalid audit pagination cursor.",
            ) from exc

    stmt = select(AuditEvent).where(AuditEvent.tenant_id == ctx.tenant_id)
    if account_id:
        stmt = stmt.where(AuditEvent.target_id == account_id)
    if since:
        stmt = stmt.where(AuditEvent.scenario_timestamp >= _ensure_utc(since))
    if until:
        stmt = stmt.where(AuditEvent.scenario_timestamp <= _ensure_utc(until))
    stmt = stmt.order_by(AuditEvent.scenario_timestamp.desc(), AuditEvent.audit_event_id.desc())

    all_rows = list(db.scalars(stmt))
    page = all_rows[offset : offset + limit]
    next_cursor = (
        base64.urlsafe_b64encode(str(offset + limit).encode("utf-8")).decode("ascii")
        if (offset + limit) < len(all_rows)
        else None
    )
    scenario_now = get_scenario_now(db, ctx.tenant_id)

    return {
        "items": [
            {
                "audit_event_id": r.audit_event_id,
                "tenant_id": r.tenant_id,
                "actor_client_id": r.actor_client_id,
                "case_id": r.case_id,
                "execution_id": r.execution_id,
                "request_id": r.request_id,
                "operation_id": r.operation_id,
                "category": r.category,
                "activity_name": r.activity_name,
                "target_type": r.target_type,
                "target_id": r.target_id,
                "result": r.result,
                "result_reason": r.result_reason,
                "policy_decision_ref": r.policy_decision_ref,
                "error_provenance": r.error_provenance,
                "scenario_timestamp": r.scenario_timestamp.isoformat(),
                "recorded_at": r.recorded_at.isoformat(),
            }
            for r in page
        ],
        "next_cursor": next_cursor,
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }


def list_sign_ins_for_tenant(
    db: Session,
    ctx: TenantContext,
    identifier: str,
    *,
    since: datetime | None = None,
    until: datetime | None = None,
) -> dict:
    """Query historical sign-in telemetry for reconciliation (requires DEC-03 sign_in_telemetry capability)."""
    if not ctx.capabilities.sign_in_telemetry:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'sign_in_telemetry' is disabled (DEC-03).",
            error_provenance="SF-CANONICAL",
        )

    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=True)
    scenario_now = get_scenario_now(db, ctx.tenant_id)

    stmt = select(SignInTelemetryEvent).where(
        SignInTelemetryEvent.tenant_id == ctx.tenant_id,
        SignInTelemetryEvent.account_id == account.account_id,
    )
    if since:
        stmt = stmt.where(SignInTelemetryEvent.created_at >= _ensure_utc(since))
    if until:
        stmt = stmt.where(SignInTelemetryEvent.created_at <= _ensure_utc(until))
    stmt = stmt.order_by(SignInTelemetryEvent.created_at.desc(), SignInTelemetryEvent.signin_id.desc())

    rows = list(db.scalars(stmt))
    return {
        "items": [
            {
                "signin_id": r.signin_id,
                "account_id": r.account_id,
                "principal_name_logged": r.principal_name_logged,
                "app_display_name": r.app_display_name,
                "ip_address": r.ip_address,
                "status_error_code": r.status_error_code,
                "failure_reason": r.failure_reason,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }
