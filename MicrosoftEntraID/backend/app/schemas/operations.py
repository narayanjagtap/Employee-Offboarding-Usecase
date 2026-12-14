"""Pydantic schemas for SupportFlo §11.1/11.2 operations, containment, and sessions."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ResultStatus = Literal[
    "COMPLETED",
    "ACCEPTED",
    "ALREADY_IN_DESIRED_STATE",
    "RETRYABLE_ERROR",
    "PERMISSION_DENIED",
    "NOT_FOUND",
    "CONFLICT",
    "POLICY_BLOCKED",
    "UNKNOWN_OUTCOME",
]

SubOutcome = Literal["none", "unknown", "unsupported", "partial", "exception"]

ErrorProvenance = Literal[
    "SF-CANONICAL",
    "SF-POLICY",
    "SIM-FAULT",
    "AE-TRANSPORT",
    "MSFT-REF-BEHAVIOR",
]


class ExecutionEnvelopeRequest(BaseModel):
    """Base SupportFlo §11.2 request envelope for all mutating endpoints."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: str | None = None
    case_id: str
    task_id: str
    plan_revision: int = 1
    execution_id: str
    idempotency_key: str = Field(max_length=160)
    policy_decision_ref: str | None = None


class DisableAccountRequest(ExecutionEnvelopeRequest):
    """Canonical payload for POST /v1/apps/entra/accounts/{account_id}/disable (ACT-04, ACT-17)."""

    expected_owner: str
    exit_authority_ref: str
    expected_worker_id: str | None = None


class RevokeSessionsRequest(ExecutionEnvelopeRequest):
    """Canonical payload for POST /v1/apps/entra/accounts/{account_id}/revoke-sessions (ACT-05)."""

    expected_owner: str
    expected_worker_id: str | None = None


class OperationResponseEnvelope(BaseModel):
    """Standardized SupportFlo §11.2 response envelope."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    operation_id: str
    status: ResultStatus
    outcome: SubOutcome = "none"
    request_id: str
    observed_at: datetime
    message_code: str
    detail: str | None = None
    error_provenance: str | None = None
    exception_record_id: str | None = None
    limitations: list[str] = Field(default_factory=list)


class SessionInspectionResponse(BaseModel):
    """Honest session watermark response where individual live sessions are unobservable (ACT-06, DEC-06)."""

    model_config = ConfigDict(extra="forbid")

    account_id: str
    observable: Literal[False] = False
    live_sessions_status: Literal["unknown"] = "unknown"
    sessions: list[dict] = Field(default_factory=list, max_length=0)
    sign_in_sessions_valid_from: datetime
    propagation_pending: bool = False
    limitations: list[str] = Field(default_factory=list)
    observed_at: datetime
    request_id: str
