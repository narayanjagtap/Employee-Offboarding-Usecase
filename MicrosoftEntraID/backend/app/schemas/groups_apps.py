"""Pydantic schemas for group memberships, enterprise-app SSO assignments, and user sponsors."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.identity import AccountSummary
from app.schemas.operations import ExecutionEnvelopeRequest, OperationResponseEnvelope

APP_ASSIGNMENT_REMOVAL_NOTE = (
    "Removes the SSO assignment in Entra only; the account inside the target application is not deactivated"
)


class GroupMembershipItem(BaseModel):
    """One group the account is a member of (Graph: user memberOf / group members)."""

    model_config = ConfigDict(extra="forbid")

    group_id: str
    display_name: str
    description: str | None = None
    group_kind: Literal["Security", "Microsoft365"]
    group_types: list[str]
    security_enabled: bool
    mail_enabled: bool
    membership_type: Literal["Assigned", "Dynamic"]
    membership_rule: str | None = None
    removable: bool
    status: Literal["Active"] = "Active"


class GroupMembershipListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    items: list[GroupMembershipItem]
    observed_at: datetime
    request_id: str


class GroupMembershipRemoveRequest(ExecutionEnvelopeRequest):
    """POST /v1/apps/entra/accounts/{account_id}/groups/{group_id}/remove."""

    expected_owner: str | None = None
    expected_worker_id: str | None = None
    justification: str | None = None


class AppAssignmentItem(BaseModel):
    """Enterprise-app role assignment (Graph appRoleAssignment) granting SSO access."""

    model_config = ConfigDict(extra="forbid")

    assignment_id: str
    account_id: str
    resource_id: str
    resource_display_name: str
    app_role_id: str
    app_role_display_name: str
    created_at: datetime
    status: Literal["Active"] = "Active"


class AppAssignmentListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    items: list[AppAssignmentItem]
    note: str = APP_ASSIGNMENT_REMOVAL_NOTE
    observed_at: datetime
    request_id: str


class AppAssignmentRemoveRequest(ExecutionEnvelopeRequest):
    """POST /v1/apps/entra/accounts/{account_id}/app-assignments/{assignment_id}/remove."""

    expected_owner: str | None = None
    expected_worker_id: str | None = None
    justification: str | None = None


class AppAssignmentOperationResponse(OperationResponseEnvelope):
    """Operation envelope plus the mandatory honesty note for SSO-assignment removal."""

    note: str = APP_ASSIGNMENT_REMOVAL_NOTE


class SponsorItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    worker_id: str | None = None
    user_principal_name: str
    display_name: str
    added_at: datetime


class SponsorListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    items: list[SponsorItem]
    max_sponsors: int = 5
    observed_at: datetime
    request_id: str


class SponsoredGuestItem(AccountSummary):
    external_user_state: str | None = None
    home_tenant_domain: str | None = None
    sponsored_since: datetime


class SponsoredGuestListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sponsor_account_id: str
    sponsor_worker_id: str | None = None
    items: list[SponsoredGuestItem]
    observed_at: datetime
    request_id: str


class SponsorUpdateRequest(ExecutionEnvelopeRequest):
    """POST /v1/apps/entra/accounts/{account_id}/sponsors: add successor, optionally remove the leaver.

    Maps to Graph POST /users/{id}/sponsors/$ref (+ DELETE /users/{id}/sponsors/{id}/$ref).
    """

    successor_worker_id: str = Field(min_length=1)
    replace_sponsor_worker_id: str | None = None
    expected_worker_id: str | None = None
