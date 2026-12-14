"""Runtime API endpoints for immutable audit events and historical sign-in telemetry (ACT-25)."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.faults import evaluate_and_consume_fault
from app.domains.audit_service import list_audit_events_for_tenant, list_sign_ins_for_tenant
from app.schemas.auth import TenantContext

router = APIRouter(prefix="/v1/apps/entra", tags=["AuditAndTelemetry"])


@router.get("/audit-events", operation_id="listAuditEvents")
def list_audit_events(
    account_id: str | None = Query(default=None),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    ctx: TenantContext = Depends(require_scopes("entra.audit.read")),
    db: Session = Depends(get_db),
) -> dict:
    """Query immutable Entra simulator audit events (ACT-25, DEC-03 audit_read)."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAuditEvents", target_account_id=account_id)
    return list_audit_events_for_tenant(
        db,
        ctx,
        account_id=account_id,
        since=since,
        until=until,
        cursor=cursor,
        limit=limit,
    )


@router.get("/accounts/{account_id}/sign-ins", operation_id="listAccountSignIns")
def list_account_sign_ins(
    account_id: str,
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    ctx: TenantContext = Depends(require_scopes("entra.signins.read")),
    db: Session = Depends(get_db),
) -> dict:
    """Query historical sign-in telemetry for reconciliation (ACT-25, DEC-03 sign_in_telemetry)."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAccountSignIns", target_account_id=account_id)
    return list_sign_ins_for_tenant(db, ctx, account_id, since=since, until=until)
