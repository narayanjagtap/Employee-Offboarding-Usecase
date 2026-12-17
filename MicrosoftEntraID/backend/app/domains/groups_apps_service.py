"""Group membership removal, enterprise-app SSO assignment removal, and sponsor management.

Behaviour mirrors real Microsoft Graph v1.0:
- DELETE /groups/{id}/members/{id}/$ref       (dynamic-membership groups reject manual member removal)
- DELETE /users/{id}/appRoleAssignments/{id}  (removes the SSO assignment only; target-app account untouched)
- POST/DELETE /users/{id}/sponsors/$ref       (max 5 sponsors)
"""

from datetime import datetime, timedelta
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_scenario_now
from app.core.errors import CanonicalSimulatorError
from app.core.logging import correlation_id_var
from app.domains.identity_service import resolve_account_in_tenant, to_account_summary
from app.domains.operation_service import MutationOutcome
from app.domains.session_service import _owner_matches
from app.models.groups_apps import (
    AppRoleAssignment,
    DirectoryGroup,
    EnterpriseApplication,
    GroupMembership,
    UserSponsor,
)
from app.models.identity import GuestIdentityMetadata, UserAccount
from app.schemas.auth import TenantContext
from app.schemas.groups_apps import (
    APP_ASSIGNMENT_REMOVAL_NOTE,
    AppAssignmentItem,
    AppAssignmentListResponse,
    AppAssignmentOperationResponse,
    AppAssignmentRemoveRequest,
    GroupMembershipItem,
    GroupMembershipListResponse,
    GroupMembershipRemoveRequest,
    SponsoredGuestItem,
    SponsoredGuestListResponse,
    SponsorItem,
    SponsorListResponse,
    SponsorUpdateRequest,
)
from app.schemas.operations import OperationResponseEnvelope

MAX_SPONSORS = 5


def _req_id() -> str:
    return correlation_id_var.get() or "req-local"


def _is_effectively_removed(status_val: str, effective_at: datetime, scenario_now: datetime) -> bool:
    return status_val == "Removed" and scenario_now >= effective_at


def _is_dynamic(group: DirectoryGroup) -> bool:
    return "DynamicMembership" in (group.group_types or [])


def _group_kind(group: DirectoryGroup) -> str:
    return "Microsoft365" if "Unified" in (group.group_types or []) else "Security"


def _identity_guard(
    db: Session,
    ctx: TenantContext,
    account: UserAccount,
    *,
    expected_owner: str | None,
    expected_worker_id: str | None,
    execution_id: str,
    op_id: str,
    scenario_now: datetime,
) -> MutationOutcome | None:
    """Same ownership / worker-id verification as disable & revoke-sessions (409 CONFLICT, no change)."""
    if expected_worker_id is not None and account.worker_id != expected_worker_id:
        return _conflict(
            account,
            execution_id,
            op_id,
            scenario_now,
            "EXPECTED_WORKER_ID_MISMATCH",
            f"Account worker_id '{account.worker_id}' does not match expected_worker_id '{expected_worker_id}'.",
        )
    if expected_owner is not None and not _owner_matches(db, ctx.tenant_id, account, expected_owner):
        return _conflict(
            account,
            execution_id,
            op_id,
            scenario_now,
            "EXPECTED_OWNER_MISMATCH",
            f"Account '{account.user_principal_name}' does not match expected_owner '{expected_owner}'.",
        )
    return None


def _conflict(account: UserAccount, execution_id: str, op_id: str, now: datetime, code: str, detail: str) -> MutationOutcome:
    return MutationOutcome(
        http_status=status.HTTP_409_CONFLICT,
        target_account_id=account.account_id,
        envelope=OperationResponseEnvelope(
            execution_id=execution_id,
            operation_id=op_id,
            status="CONFLICT",
            outcome="exception",
            request_id=_req_id(),
            observed_at=now,
            message_code=code,
            detail=detail,
            error_provenance="SF-POLICY",
        ),
    )


# --------------------------------------------------------------------------- Groups


def list_group_memberships_for_tenant(db: Session, ctx: TenantContext, identifier: str) -> GroupMembershipListResponse:
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    rows = db.execute(
        select(GroupMembership, DirectoryGroup)
        .join(
            DirectoryGroup,
            (DirectoryGroup.tenant_id == GroupMembership.tenant_id) & (DirectoryGroup.group_id == GroupMembership.group_id),
        )
        .where(GroupMembership.tenant_id == ctx.tenant_id, GroupMembership.account_id == account.account_id)
        .order_by(DirectoryGroup.display_name.asc())
    ).all()
    items: list[GroupMembershipItem] = []
    for m, g in rows:
        if _is_effectively_removed(m.status, m.effective_at, scenario_now):
            continue
        dynamic = _is_dynamic(g)
        items.append(
            GroupMembershipItem(
                group_id=g.group_id,
                display_name=g.display_name,
                description=g.description,
                group_kind=_group_kind(g),  # type: ignore[arg-type]
                group_types=list(g.group_types or []),
                security_enabled=g.security_enabled,
                mail_enabled=g.mail_enabled,
                membership_type="Dynamic" if dynamic else "Assigned",
                membership_rule=g.membership_rule,
                removable=not dynamic,
            )
        )
    return GroupMembershipListResponse(
        account_id=account.account_id, items=items, observed_at=scenario_now, request_id=_req_id()
    )


def remove_group_membership_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    group_id: str,
    body: GroupMembershipRemoveRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Remove a direct member from an assigned-membership group (Graph DELETE /groups/{id}/members/{id}/$ref)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)
    guard = _identity_guard(
        db,
        ctx,
        account,
        expected_owner=body.expected_owner,
        expected_worker_id=body.expected_worker_id,
        execution_id=body.execution_id,
        op_id=op_id,
        scenario_now=scenario_now,
    )
    if guard is not None:
        return guard

    group = db.scalar(
        select(DirectoryGroup).where(DirectoryGroup.tenant_id == ctx.tenant_id, DirectoryGroup.group_id == group_id)
    )
    if group is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="GROUP_NOT_FOUND",
            detail=f"Group '{group_id}' was not found in tenant context.",
            execution_id=body.execution_id,
        )
    membership = db.scalar(
        select(GroupMembership).where(
            GroupMembership.tenant_id == ctx.tenant_id,
            GroupMembership.group_id == group.group_id,
            GroupMembership.account_id == account.account_id,
        )
    )
    if membership is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="GROUP_MEMBERSHIP_NOT_FOUND",
            detail=f"Account '{account.user_principal_name}' is not a member of group '{group.display_name}'.",
            execution_id=body.execution_id,
        )

    if _is_dynamic(group):
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="POLICY_BLOCKED",
                outcome="unsupported",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="DYNAMIC_MEMBERSHIP",
                detail=(
                    f"Group '{group.display_name}' uses dynamic membership; members cannot be added or removed "
                    "manually. Membership follows the rule and changes only when the user's attributes change."
                ),
                error_provenance="MSFT-REF-BEHAVIOR",
                limitations=[f"Membership rule: {group.membership_rule}"],
            ),
        )

    if membership.status == "Removed":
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
                message_code="GROUP_MEMBERSHIP_ALREADY_REMOVED",
                detail=f"Account is no longer a member of group '{group.display_name}'.",
            ),
        )

    eff_at = scenario_now + timedelta(seconds=delay_seconds) if delay_seconds > 0 else scenario_now
    membership.status = "Removed"
    membership.removed_at = scenario_now
    membership.effective_at = eff_at
    db.flush()

    limitations: list[str] = []
    if _group_kind(group) == "Microsoft365":
        limitations.append(
            "Microsoft 365 group: Teams/SharePoint/Outlook access derived from this group is removed as the "
            "membership change propagates; content the user owns is not transferred."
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
                message_code="GROUP_MEMBERSHIP_REMOVAL_ACCEPTED",
                detail=f"Removal from group '{group.display_name}' accepted; propagation pending.",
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
            message_code="GROUP_MEMBERSHIP_REMOVED",
            detail=f"Removed '{account.user_principal_name}' from group '{group.display_name}'.",
            limitations=limitations,
        ),
    )


# --------------------------------------------------------------------------- App role assignments


def list_app_assignments_for_tenant(db: Session, ctx: TenantContext, identifier: str) -> AppAssignmentListResponse:
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    rows = db.execute(
        select(AppRoleAssignment, EnterpriseApplication)
        .join(
            EnterpriseApplication,
            (EnterpriseApplication.tenant_id == AppRoleAssignment.tenant_id)
            & (EnterpriseApplication.service_principal_id == AppRoleAssignment.service_principal_id),
        )
        .where(AppRoleAssignment.tenant_id == ctx.tenant_id, AppRoleAssignment.account_id == account.account_id)
        .order_by(EnterpriseApplication.display_name.asc())
    ).all()
    items = [
        AppAssignmentItem(
            assignment_id=a.assignment_id,
            account_id=a.account_id,
            resource_id=app.service_principal_id,
            resource_display_name=app.display_name,
            app_role_id=a.app_role_id,
            app_role_display_name=a.app_role_display_name,
            created_at=a.created_at,
        )
        for a, app in rows
        if not _is_effectively_removed(a.status, a.effective_at, scenario_now)
    ]
    return AppAssignmentListResponse(account_id=account.account_id, items=items, observed_at=scenario_now, request_id=_req_id())


def remove_app_assignment_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    assignment_id: str,
    body: AppAssignmentRemoveRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Remove an enterprise-app SSO assignment (Graph DELETE /users/{id}/appRoleAssignments/{id})."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)
    guard = _identity_guard(
        db,
        ctx,
        account,
        expected_owner=body.expected_owner,
        expected_worker_id=body.expected_worker_id,
        execution_id=body.execution_id,
        op_id=op_id,
        scenario_now=scenario_now,
    )
    if guard is not None:
        return guard

    assignment = db.scalar(
        select(AppRoleAssignment).where(
            AppRoleAssignment.tenant_id == ctx.tenant_id,
            AppRoleAssignment.account_id == account.account_id,
            AppRoleAssignment.assignment_id == assignment_id,
        )
    )
    if assignment is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="APP_ASSIGNMENT_NOT_FOUND",
            detail=f"App role assignment '{assignment_id}' was not found on account '{account.account_id}'.",
            execution_id=body.execution_id,
        )
    app = db.get(EnterpriseApplication, assignment.service_principal_id)
    app_name = app.display_name if app else assignment.service_principal_id
    limitations = [
        APP_ASSIGNMENT_REMOVAL_NOTE + f" ('{app_name}'): deactivate or delete the user inside the application "
        "itself (or via its provisioning connector) to remove local accounts, API keys and data access.",
        "Existing application sessions/tokens issued before removal may remain valid until they expire in the target application.",
    ]

    def _env(**kw) -> AppAssignmentOperationResponse:
        return AppAssignmentOperationResponse(
            execution_id=body.execution_id,
            operation_id=op_id,
            request_id=_req_id(),
            observed_at=scenario_now,
            limitations=limitations,
            **kw,
        )

    if assignment.status == "Removed":
        return MutationOutcome(
            http_status=status.HTTP_200_OK,
            target_account_id=account.account_id,
            envelope=_env(
                status="ALREADY_IN_DESIRED_STATE",
                outcome="none",
                message_code="APP_ASSIGNMENT_ALREADY_REMOVED",
                detail=f"SSO assignment to '{app_name}' was already removed.",
            ),
        )

    eff_at = scenario_now + timedelta(seconds=delay_seconds) if delay_seconds > 0 else scenario_now
    assignment.status = "Removed"
    assignment.removed_at = scenario_now
    assignment.effective_at = eff_at
    db.flush()

    if delay_seconds > 0:
        return MutationOutcome(
            http_status=status.HTTP_202_ACCEPTED,
            target_account_id=account.account_id,
            effective_at=eff_at,
            envelope=_env(
                status="ACCEPTED",
                outcome="none",
                message_code="APP_ASSIGNMENT_REMOVAL_ACCEPTED",
                detail=f"Removal of SSO assignment to '{app_name}' accepted; propagation pending.",
            ),
        )
    return MutationOutcome(
        http_status=status.HTTP_200_OK,
        target_account_id=account.account_id,
        effective_at=eff_at,
        envelope=_env(
            status="COMPLETED",
            outcome="none",
            message_code="APP_ASSIGNMENT_REMOVED",
            detail=f"Removed SSO assignment of '{account.user_principal_name}' to '{app_name}'.",
        ),
    )


# --------------------------------------------------------------------------- Sponsors


def _active_sponsor_rows(db: Session, tenant_id: str, account_id: str) -> list[tuple[UserSponsor, UserAccount]]:
    return list(
        db.execute(
            select(UserSponsor, UserAccount)
            .join(
                UserAccount,
                (UserAccount.tenant_id == UserSponsor.tenant_id) & (UserAccount.account_id == UserSponsor.sponsor_account_id),
            )
            .where(
                UserSponsor.tenant_id == tenant_id,
                UserSponsor.account_id == account_id,
                UserSponsor.status == "Active",
            )
            .order_by(UserSponsor.added_at.asc(), UserSponsor.sponsor_link_id.asc())
        ).all()
    )


def list_sponsors_for_tenant(db: Session, ctx: TenantContext, identifier: str) -> SponsorListResponse:
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    items = [
        SponsorItem(
            account_id=sp.account_id,
            worker_id=sp.worker_id,
            user_principal_name=sp.user_principal_name,
            display_name=sp.display_name,
            added_at=link.added_at,
        )
        for link, sp in _active_sponsor_rows(db, ctx.tenant_id, account.account_id)
    ]
    return SponsorListResponse(
        account_id=account.account_id, items=items, max_sponsors=MAX_SPONSORS, observed_at=scenario_now, request_id=_req_id()
    )


def sponsored_account_ids_for_worker(db: Session, tenant_id: str, sponsor_worker_id: str):
    """Subquery of account_ids whose active sponsors include any account with this worker_id."""
    sponsor_ids = select(UserAccount.account_id).where(
        UserAccount.tenant_id == tenant_id, UserAccount.worker_id == sponsor_worker_id
    )
    return select(UserSponsor.account_id).where(
        UserSponsor.tenant_id == tenant_id,
        UserSponsor.status == "Active",
        UserSponsor.sponsor_account_id.in_(sponsor_ids),
    )


def list_sponsored_guests_for_tenant(db: Session, ctx: TenantContext, identifier: str) -> SponsoredGuestListResponse:
    sponsor = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    rows = db.execute(
        select(UserSponsor, UserAccount)
        .join(
            UserAccount,
            (UserAccount.tenant_id == UserSponsor.tenant_id) & (UserAccount.account_id == UserSponsor.account_id),
        )
        .where(
            UserSponsor.tenant_id == ctx.tenant_id,
            UserSponsor.sponsor_account_id == sponsor.account_id,
            UserSponsor.status == "Active",
            UserAccount.lifecycle_state == "active",
        )
        .order_by(UserAccount.display_name.asc())
    ).all()
    items: list[SponsoredGuestItem] = []
    for link, guest in rows:
        meta = db.get(GuestIdentityMetadata, guest.account_id)
        items.append(
            SponsoredGuestItem(
                **to_account_summary(guest, scenario_now).model_dump(),
                external_user_state=meta.external_user_state if meta else None,
                home_tenant_domain=meta.home_tenant_domain if meta else None,
                sponsored_since=link.added_at,
            )
        )
    return SponsoredGuestListResponse(
        sponsor_account_id=sponsor.account_id,
        sponsor_worker_id=sponsor.worker_id,
        items=items,
        observed_at=scenario_now,
        request_id=_req_id(),
    )


def update_sponsors_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    body: SponsorUpdateRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Add successor sponsor and optionally remove the leaving sponsor (immediate; no propagation window)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)
    guard = _identity_guard(
        db,
        ctx,
        account,
        expected_owner=None,
        expected_worker_id=body.expected_worker_id,
        execution_id=body.execution_id,
        op_id=op_id,
        scenario_now=scenario_now,
    )
    if guard is not None:
        return guard

    candidates = list(
        db.scalars(
            select(UserAccount).where(
                UserAccount.tenant_id == ctx.tenant_id,
                UserAccount.worker_id == body.successor_worker_id,
                UserAccount.user_type == "Member",
                UserAccount.lifecycle_state == "active",
            )
        )
    )
    if not candidates:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="SPONSOR_NOT_FOUND",
            detail=f"No active member account with worker_id '{body.successor_worker_id}' exists in tenant context.",
            execution_id=body.execution_id,
        )
    if len(candidates) > 1:
        return _conflict(
            account,
            body.execution_id,
            op_id,
            scenario_now,
            "SPONSOR_AMBIGUOUS",
            f"worker_id '{body.successor_worker_id}' matches {len(candidates)} member accounts; resolve manually.",
        )
    successor = candidates[0]
    if successor.account_id == account.account_id:
        return _conflict(account, body.execution_id, op_id, scenario_now, "SPONSOR_SELF", "A user cannot sponsor itself.")

    active = _active_sponsor_rows(db, ctx.tenant_id, account.account_id)
    already = any(sp.account_id == successor.account_id for _l, sp in active)
    to_remove = (
        [link for link, sp in active if sp.worker_id == body.replace_sponsor_worker_id]
        if body.replace_sponsor_worker_id
        else []
    )

    if already and not to_remove:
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
                message_code="SPONSORS_ALREADY_SET",
                detail=f"'{successor.display_name}' is already a sponsor"
                + (f" and '{body.replace_sponsor_worker_id}' is not a sponsor." if body.replace_sponsor_worker_id else "."),
            ),
        )

    final_count = len(active) + (0 if already else 1) - len(to_remove)
    if final_count > MAX_SPONSORS:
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
                message_code="SPONSOR_LIMIT_EXCEEDED",
                detail=f"A user can have at most {MAX_SPONSORS} sponsors; supply replace_sponsor_worker_id to swap one.",
                error_provenance="MSFT-REF-BEHAVIOR",
            ),
        )

    if not already:
        db.add(
            UserSponsor(
                sponsor_link_id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                account_id=account.account_id,
                sponsor_account_id=successor.account_id,
                status="Active",
                added_at=scenario_now,
            )
        )
    for link in to_remove:
        link.status = "Removed"
        link.removed_at = scenario_now
    db.flush()

    remaining = _active_sponsor_rows(db, ctx.tenant_id, account.account_id)
    meta = db.get(GuestIdentityMetadata, account.account_id)
    if meta is not None:
        meta.sponsor_worker_id = remaining[0][1].worker_id if remaining else None
        db.flush()

    limitations: list[str] = []
    if body.replace_sponsor_worker_id and not to_remove:
        limitations.append(f"'{body.replace_sponsor_worker_id}' was not a current sponsor; nothing was removed.")
    if delay_seconds > 0:
        limitations.append("Sponsor changes are applied immediately; DELAY_PROPAGATION is not modelled for sponsors.")
    detail = f"Sponsors now: {', '.join(sp.display_name for _l, sp in remaining) or 'none'}."
    return MutationOutcome(
        http_status=status.HTTP_200_OK,
        target_account_id=account.account_id,
        effective_at=scenario_now,
        envelope=OperationResponseEnvelope(
            execution_id=body.execution_id,
            operation_id=op_id,
            status="COMPLETED",
            outcome="none",
            request_id=_req_id(),
            observed_at=scenario_now,
            message_code="SPONSORS_UPDATED",
            detail=detail,
            limitations=limitations,
        ),
    )
