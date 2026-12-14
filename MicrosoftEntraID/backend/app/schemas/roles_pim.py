"""Pydantic schemas for Directory Roles & Limited P0 PIM entitlements."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.operations import ExecutionEnvelopeRequest

AssignmentKind = Literal[
    "standing_directory_role",
    "active_pim_directory_role",
    "eligible_pim_directory_role",
]


class EntitlementItem(BaseModel):
    """Canonical directory role or PIM entitlement entry."""

    model_config = ConfigDict(extra="forbid")

    entitlement_id: str
    account_id: str
    role_definition_id: str
    role_display_name: str
    assignment_kind: AssignmentKind
    assignment_type: Literal["Assigned", "Activated", "Eligible"]
    directory_scope_id: str
    member_type: Literal["Direct", "Group"]
    start_at: datetime | None = None
    end_at: datetime | None = None
    status: Literal["Active", "Eligible", "Revoked"]


class EntitlementListResponse(BaseModel):
    """Response envelope for GET /v1/apps/entra/accounts/{account_id}/entitlements."""

    model_config = ConfigDict(extra="forbid")

    items: list[EntitlementItem]
    observed_at: datetime
    request_id: str


class EntitlementRemoveRequest(ExecutionEnvelopeRequest):
    """Canonical removal payload decoupled from Graph scheduleInfo schema ambiguity (DEC-06)."""

    expected_assignment_kind: AssignmentKind | None = None
    justification: str | None = None
