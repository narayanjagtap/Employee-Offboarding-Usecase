"""Pydantic schemas for MFA Authentication Methods (ACT-13..15, DEC-02)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.operations import ExecutionEnvelopeRequest


class AuthMethodItem(BaseModel):
    """Canonical authentication method item (intentionally omits hidden is_default_azure_mfa flag)."""

    model_config = ConfigDict(extra="forbid")

    method_id: str
    method_type: Literal[
        "password",
        "phone",
        "microsoftAuthenticator",
        "fido2",
        "softwareOath",
        "email",
        "windowsHelloForBusiness",
        "temporaryAccessPass",
        "platformCredential",
    ]
    phone_type: Literal["mobile", "alternateMobile", "office"] | None = None
    phone_number: str | None = None
    display_name: str | None = None
    model: str | None = None
    created_at: datetime


class AuthMethodListResponse(BaseModel):
    """Response envelope for GET /v1/apps/entra/accounts/{account_id}/auth-methods."""

    model_config = ConfigDict(extra="forbid")

    items: list[AuthMethodItem]
    observed_at: datetime
    request_id: str


class AuthMethodPhonePatchRequest(ExecutionEnvelopeRequest):
    """Update mobile phone number prior to alternateMobile removal (ACT-14 Path A)."""

    method_type: Literal["phone"]
    phone_type: Literal["mobile"]
    phone_number: str


class AuthMethodRemoveRequest(ExecutionEnvelopeRequest):
    """Method-typed MFA removal request (unsupported types reject cleanly per DEC-06)."""

    method_type: str
