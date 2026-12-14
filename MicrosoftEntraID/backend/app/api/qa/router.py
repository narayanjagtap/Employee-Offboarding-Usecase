"""Isolated QA Oracle inspection endpoints (/_qa/*)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import require_qa_key
from app.core.clock import get_scenario_now
from app.core.database import get_db
from app.domains.fixture_service import TENANT_CONTOSO_ID
from app.domains.identity_service import (
    effective_sessions_valid_from,
    effective_sign_in_allowed,
    resolve_account_in_tenant,
)
from app.models.audit import AuditEvent, SignInTelemetryEvent
from app.models.mfa import AuthenticationMethod, ExceptionRecord
from app.models.roles_pim import (
    ActivePimAssignment,
    EligiblePimAssignment,
    StandingRoleAssignment,
)

router = APIRouter(prefix="/_qa", tags=["AdminAndQA"])


@router.get("/accounts/{account_id}/truth", operation_id="qaInspectAccountTruth")
def qa_inspect_account_truth(
    account_id: str,
    tenant_id: str = Query(default=TENANT_CONTOSO_ID),
    _qa: str = Depends(require_qa_key),
    db: Session = Depends(get_db),
) -> dict:
    """Return internal ground-truth state including hidden is_default_azure_mfa oracle (strictly X-QA-Oracle-Key)."""
    account = resolve_account_in_tenant(db, tenant_id, account_id, include_soft_deleted=True)
    scenario_now = get_scenario_now(db, tenant_id)

    standing = list(
        db.scalars(
            select(StandingRoleAssignment).where(
                StandingRoleAssignment.tenant_id == tenant_id,
                StandingRoleAssignment.account_id == account.account_id,
            )
        )
    )
    active_pim = list(
        db.scalars(
            select(ActivePimAssignment).where(
                ActivePimAssignment.tenant_id == tenant_id,
                ActivePimAssignment.account_id == account.account_id,
            )
        )
    )
    eligible_pim = list(
        db.scalars(
            select(EligiblePimAssignment).where(
                EligiblePimAssignment.tenant_id == tenant_id,
                EligiblePimAssignment.account_id == account.account_id,
            )
        )
    )
    auth_methods = list(
        db.scalars(
            select(AuthenticationMethod).where(
                AuthenticationMethod.tenant_id == tenant_id,
                AuthenticationMethod.account_id == account.account_id,
            )
        )
    )
    exceptions = list(
        db.scalars(
            select(ExceptionRecord).where(
                ExceptionRecord.tenant_id == tenant_id,
                ExceptionRecord.account_id == account.account_id,
            )
        )
    )
    audit_count = db.scalar(
        select(func.count()).select_from(AuditEvent).where(
            AuditEvent.tenant_id == tenant_id,
            AuditEvent.target_id == account.account_id,
        )
    )
    signin_count = db.scalar(
        select(func.count()).select_from(SignInTelemetryEvent).where(
            SignInTelemetryEvent.tenant_id == tenant_id,
            SignInTelemetryEvent.account_id == account.account_id,
        )
    )

    return {
        "account_id": account.account_id,
        "tenant_id": account.tenant_id,
        "worker_id": account.worker_id,
        "user_principal_name": account.user_principal_name,
        "user_type": account.user_type,
        "lifecycle_state": account.lifecycle_state,
        "raw_sign_in_allowed": account.sign_in_allowed,
        "effective_sign_in_allowed": effective_sign_in_allowed(account, scenario_now),
        "raw_sign_in_sessions_valid_from": account.sign_in_sessions_valid_from.isoformat(),
        "effective_sign_in_sessions_valid_from": effective_sessions_valid_from(db, account, scenario_now).isoformat(),
        "version": account.version,
        "standing_roles": [{"id": r.assignment_id, "member_type": r.member_type, "status": r.status} for r in standing],
        "active_pim_roles": [{"id": r.active_assignment_id, "status": r.status} for r in active_pim],
        "eligible_pim_roles": [{"id": r.eligible_assignment_id, "status": r.status} for r in eligible_pim],
        "auth_methods_oracle": [
            {
                "method_id": m.method_id,
                "method_type": m.method_type,
                "phone_type": m.phone_type,
                "is_default_azure_mfa": m.is_default_azure_mfa,
                "status": m.status,
            }
            for m in auth_methods
        ],
        "exceptions": [{"exception_id": e.exception_id, "exception_code": e.exception_code} for e in exceptions],
        "audit_events_count": audit_count or 0,
        "sign_in_telemetry_count": signin_count or 0,
        "scenario_now": scenario_now.isoformat(),
    }
