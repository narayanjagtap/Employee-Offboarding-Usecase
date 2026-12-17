"""Runtime API: group memberships, enterprise-app SSO assignments, and sponsors (design §7 activities 11, 19, 64)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_scopes
from app.core.database import get_db
from app.core.faults import evaluate_and_consume_fault
from app.domains.groups_apps_service import (
    list_app_assignments_for_tenant,
    list_group_memberships_for_tenant,
    list_sponsored_guests_for_tenant,
    list_sponsors_for_tenant,
    remove_app_assignment_domain,
    remove_group_membership_domain,
    update_sponsors_domain,
)
from app.domains.operation_service import execute_idempotent_operation
from app.schemas.auth import TenantContext
from app.schemas.groups_apps import (
    AppAssignmentListResponse,
    AppAssignmentOperationResponse,
    AppAssignmentRemoveRequest,
    GroupMembershipListResponse,
    GroupMembershipRemoveRequest,
    SponsoredGuestListResponse,
    SponsorListResponse,
    SponsorUpdateRequest,
)
from app.schemas.operations import OperationResponseEnvelope

router = APIRouter(prefix="/v1/apps/entra/accounts", tags=["GroupsAppsSponsors"])


@router.get(
    "/{account_id}/groups",
    operation_id="listAccountGroups",
    response_model=GroupMembershipListResponse,
)
def list_account_groups(
    account_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.groups.read")),
    db: Session = Depends(get_db),
) -> GroupMembershipListResponse:
    """Direct group memberships (security, Microsoft 365, dynamic). Graph: GET /users/{id}/memberOf."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAccountGroups", target_account_id=account_id)
    return list_group_memberships_for_tenant(db, ctx, account_id)


@router.post(
    "/{account_id}/groups/{group_id}/remove",
    operation_id="removeAccountGroupMembership",
    response_model=OperationResponseEnvelope,
)
def remove_account_group_membership(
    account_id: str,
    group_id: str,
    body: GroupMembershipRemoveRequest,
    ctx: TenantContext = Depends(require_scopes("entra.groups.write")),
):
    """Remove member from an assigned group. Graph: DELETE /groups/{id}/members/{id}/$ref. Dynamic groups -> POLICY_BLOCKED."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="removeAccountGroupMembership",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/groups/{group_id}/remove",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: remove_group_membership_domain(
            db, ctx, account_id, group_id, body, now, op_id, delay
        ),
    )


@router.get(
    "/{account_id}/app-assignments",
    operation_id="listAccountAppAssignments",
    response_model=AppAssignmentListResponse,
)
def list_account_app_assignments(
    account_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.app_assignments.read")),
    db: Session = Depends(get_db),
) -> AppAssignmentListResponse:
    """Enterprise-app (SSO) role assignments. Graph: GET /users/{id}/appRoleAssignments."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAccountAppAssignments", target_account_id=account_id)
    return list_app_assignments_for_tenant(db, ctx, account_id)


@router.post(
    "/{account_id}/app-assignments/{assignment_id}/remove",
    operation_id="removeAccountAppAssignment",
    response_model=AppAssignmentOperationResponse,
)
def remove_account_app_assignment(
    account_id: str,
    assignment_id: str,
    body: AppAssignmentRemoveRequest,
    ctx: TenantContext = Depends(require_scopes("entra.app_assignments.write")),
):
    """Remove SSO assignment only (Graph DELETE /users/{id}/appRoleAssignments/{id}); target-app account is NOT deactivated."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="removeAccountAppAssignment",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/app-assignments/{assignment_id}/remove",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: remove_app_assignment_domain(
            db, ctx, account_id, assignment_id, body, now, op_id, delay
        ),
    )


@router.get(
    "/{account_id}/sponsors",
    operation_id="listAccountSponsors",
    response_model=SponsorListResponse,
)
def list_account_sponsors(
    account_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> SponsorListResponse:
    """Sponsors of a (guest) user. Graph: GET /users/{id}/sponsors."""
    evaluate_and_consume_fault(ctx.tenant_id, "listAccountSponsors", target_account_id=account_id)
    return list_sponsors_for_tenant(db, ctx, account_id)


@router.post(
    "/{account_id}/sponsors",
    operation_id="updateAccountSponsors",
    response_model=OperationResponseEnvelope,
)
def update_account_sponsors(
    account_id: str,
    body: SponsorUpdateRequest,
    ctx: TenantContext = Depends(require_scopes("entra.sponsors.write")),
):
    """Add successor sponsor (+ optionally remove leaver). Graph: POST /users/{id}/sponsors/$ref, DELETE .../sponsors/{id}/$ref."""
    return execute_idempotent_operation(
        ctx=ctx,
        operation_name="updateAccountSponsors",
        http_method="POST",
        route_path=f"/v1/apps/entra/accounts/{account_id}/sponsors",
        request_model=body,
        target_account_hint=account_id,
        domain_handler=lambda db, now, op_id, delay: update_sponsors_domain(db, ctx, account_id, body, now, op_id, delay),
    )


@router.get(
    "/{account_id}/sponsored-guests",
    operation_id="listSponsoredGuests",
    response_model=SponsoredGuestListResponse,
)
def list_sponsored_guests(
    account_id: str,
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> SponsoredGuestListResponse:
    """Users (typically B2B guests) whose sponsors include this account."""
    evaluate_and_consume_fault(ctx.tenant_id, "listSponsoredGuests", target_account_id=account_id)
    return list_sponsored_guests_for_tenant(db, ctx, account_id)
