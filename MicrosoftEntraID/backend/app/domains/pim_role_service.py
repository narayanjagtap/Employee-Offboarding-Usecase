"""Directory Role & Limited P0 PIM discovery, removal, group-inherited guards, and DEC-03 capability gating."""

from datetime import datetime, timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_scenario_now
from app.core.errors import CanonicalSimulatorError
from app.core.logging import correlation_id_var
from app.domains.identity_service import resolve_account_in_tenant
from app.domains.operation_service import MutationOutcome
from app.models.roles_pim import (
    ActivePimAssignment,
    DirectoryRoleDefinition,
    EligiblePimAssignment,
    StandingRoleAssignment,
)
from app.schemas.auth import TenantContext
from app.schemas.operations import OperationResponseEnvelope
from app.schemas.roles_pim import (
    AssignmentKind,
    EntitlementItem,
    EntitlementListResponse,
    EntitlementRemoveRequest,
)


def _req_id() -> str:
    return correlation_id_var.get() or "req-local"


def _is_effectively_revoked(status_val: str, effective_at: datetime, scenario_now: datetime) -> bool:
    return status_val == "Revoked" and scenario_now >= effective_at


def list_entitlements_for_tenant(
    db: Session,
    ctx: TenantContext,
    identifier: str,
    *,
    assignment_kind: AssignmentKind | None = None,
) -> EntitlementListResponse:
    """List standing, active PIM, and eligible PIM directory role entitlements (ACT-07, ACT-08, ACT-12)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    scenario_now = get_scenario_now(db, ctx.tenant_id)

    if assignment_kind in ("active_pim_directory_role", "eligible_pim_directory_role") and not ctx.capabilities.pim_directory_roles:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'pim_directory_roles' is disabled for PIM discovery (DEC-03).",
            error_provenance="SF-CANONICAL",
        )

    role_defs = {
        r.role_definition_id: r
        for r in db.scalars(
            select(DirectoryRoleDefinition).where(DirectoryRoleDefinition.tenant_id == ctx.tenant_id)
        )
    }

    items: list[EntitlementItem] = []

    if assignment_kind in (None, "standing_directory_role"):
        standing_rows = list(
            db.scalars(
                select(StandingRoleAssignment)
                .where(
                    StandingRoleAssignment.tenant_id == ctx.tenant_id,
                    StandingRoleAssignment.account_id == account.account_id,
                )
                .order_by(StandingRoleAssignment.assignment_id.asc())
            )
        )
        for row in standing_rows:
            if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
                continue
            rdef = role_defs[row.role_definition_id]
            items.append(
                EntitlementItem(
                    entitlement_id=row.assignment_id,
                    account_id=row.account_id,
                    role_definition_id=row.role_definition_id,
                    role_display_name=rdef.display_name,
                    assignment_kind="standing_directory_role",
                    assignment_type="Assigned",
                    directory_scope_id=row.directory_scope_id,
                    member_type=row.member_type,  # type: ignore[arg-type]
                    start_at=None,
                    end_at=None,
                    status="Active",
                )
            )

    if ctx.capabilities.pim_directory_roles and assignment_kind in (None, "active_pim_directory_role"):
        active_pim_rows = list(
            db.scalars(
                select(ActivePimAssignment)
                .where(
                    ActivePimAssignment.tenant_id == ctx.tenant_id,
                    ActivePimAssignment.account_id == account.account_id,
                )
                .order_by(ActivePimAssignment.active_assignment_id.asc())
            )
        )
        for row in active_pim_rows:
            if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
                continue
            rdef = role_defs[row.role_definition_id]
            items.append(
                EntitlementItem(
                    entitlement_id=row.active_assignment_id,
                    account_id=row.account_id,
                    role_definition_id=row.role_definition_id,
                    role_display_name=rdef.display_name,
                    assignment_kind="active_pim_directory_role",
                    assignment_type=row.assignment_type,  # type: ignore[arg-type]
                    directory_scope_id=row.directory_scope_id,
                    member_type=row.member_type,  # type: ignore[arg-type]
                    start_at=row.start_at,
                    end_at=row.end_at,
                    status="Active",
                )
            )

    if ctx.capabilities.pim_directory_roles and assignment_kind in (None, "eligible_pim_directory_role"):
        elig_rows = list(
            db.scalars(
                select(EligiblePimAssignment)
                .where(
                    EligiblePimAssignment.tenant_id == ctx.tenant_id,
                    EligiblePimAssignment.account_id == account.account_id,
                )
                .order_by(EligiblePimAssignment.eligible_assignment_id.asc())
            )
        )
        for row in elig_rows:
            if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
                continue
            rdef = role_defs[row.role_definition_id]
            items.append(
                EntitlementItem(
                    entitlement_id=row.eligible_assignment_id,
                    account_id=row.account_id,
                    role_definition_id=row.role_definition_id,
                    role_display_name=rdef.display_name,
                    assignment_kind="eligible_pim_directory_role",
                    assignment_type="Eligible",
                    directory_scope_id=row.directory_scope_id,
                    member_type=row.member_type,  # type: ignore[arg-type]
                    start_at=row.start_at,
                    end_at=row.end_at,
                    status="Eligible",
                )
            )

    return EntitlementListResponse(items=items, observed_at=scenario_now, request_id=_req_id())


def _find_entitlement(
    db: Session, tenant_id: str, account_id: str, entitlement_id: str
) -> tuple[AssignmentKind, StandingRoleAssignment | ActivePimAssignment | EligiblePimAssignment] | None:
    st = db.scalar(
        select(StandingRoleAssignment).where(
            StandingRoleAssignment.tenant_id == tenant_id,
            StandingRoleAssignment.account_id == account_id,
            StandingRoleAssignment.assignment_id == entitlement_id,
        )
    )
    if st is not None:
        return "standing_directory_role", st

    ap = db.scalar(
        select(ActivePimAssignment).where(
            ActivePimAssignment.tenant_id == tenant_id,
            ActivePimAssignment.account_id == account_id,
            ActivePimAssignment.active_assignment_id == entitlement_id,
        )
    )
    if ap is not None:
        return "active_pim_directory_role", ap

    el = db.scalar(
        select(EligiblePimAssignment).where(
            EligiblePimAssignment.tenant_id == tenant_id,
            EligiblePimAssignment.account_id == account_id,
            EligiblePimAssignment.eligible_assignment_id == entitlement_id,
        )
    )
    if el is not None:
        return "eligible_pim_directory_role", el

    return None


def remove_entitlement_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    entitlement_id: str,
    body: EntitlementRemoveRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Revoke standing, active PIM, or eligible PIM directory role (ACT-09, ACT-10, ACT-11)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)
    found = _find_entitlement(db, ctx.tenant_id, account.account_id, entitlement_id)
    if found is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="ENTITLEMENT_NOT_FOUND",
            detail=f"Entitlement '{entitlement_id}' was not found on account '{account.account_id}'.",
            execution_id=body.execution_id,
            error_provenance="SF-CANONICAL",
        )

    kind, row = found

    if kind in ("active_pim_directory_role", "eligible_pim_directory_role") and not ctx.capabilities.pim_directory_roles:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'pim_directory_roles' is disabled for PIM removals (DEC-03).",
            execution_id=body.execution_id,
            error_provenance="SF-CANONICAL",
        )

    if body.expected_assignment_kind is not None and body.expected_assignment_kind != kind:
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
                message_code="ASSIGNMENT_KIND_MISMATCH",
                detail=f"Entitlement '{entitlement_id}' is '{kind}', not '{body.expected_assignment_kind}'.",
                error_provenance="SF-CANONICAL",
            ),
        )

    if row.member_type == "Group":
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
                message_code="GROUP_INHERITED_ROLE_IMMUTABLE",
                detail=(
                    "Group-inherited directory role assignment cannot be removed from the user endpoint; "
                    "PIM for Groups and cross-profile group ownership remain outside confirmed P0 (DEC-03/04)."
                ),
                error_provenance="MSFT-REF-BEHAVIOR",
            ),
        )

    if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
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
                message_code="ENTITLEMENT_ALREADY_REVOKED",
                detail=f"Entitlement '{entitlement_id}' ({kind}) is already revoked.",
            ),
        )

    eff_at = scenario_now + timedelta(seconds=delay_seconds) if delay_seconds > 0 else scenario_now
    row.status = "Revoked"
    row.revoked_at = scenario_now
    row.effective_at = eff_at
    if isinstance(row, (ActivePimAssignment, EligiblePimAssignment)):
        row.revocation_justification = body.justification
    db.flush()

    limitations: list[str] = []
    if kind == "active_pim_directory_role":
        limitations.append(
            "Canonical P0 active-PIM removal executed cleanly without Graph scheduleInfo dependency; "
            "original Graph adminRemove wire schema remains PARTIALLY VERIFIED (DEC-06)."
        )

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
                message_code="ENTITLEMENT_REMOVAL_ACCEPTED",
                detail=f"Removal of {kind} accepted; propagation pending.",
                limitations=limitations,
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
            message_code="ENTITLEMENT_REVOKED",
            detail=f"Revoked {kind} entitlement '{entitlement_id}'.",
            limitations=limitations,
        ),
    )
