"""Request contracts for the SIMULATOR_SPECIFIC canonical finance API (strict: unknown fields rejected)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Ref = Field(min_length=1, max_length=64)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class InitiateClearance(Strict):
    worker_id: str = Ref
    employment_id: str = Ref
    authority_ref: str = Ref
    termination_ref: str | None = Field(default=None, max_length=64)
    termination_version: int | None = Field(default=None, ge=1)
    supportflo_case_id: str | None = Field(default=None, max_length=64)
    execution_id: str | None = Field(default=None, max_length=64)
    tenant_id: str | None = Field(default=None, max_length=64)
    idempotency_key: str | None = Field(default=None, max_length=200)
    # Optional subscriber for the outbound completion webhook (CLEARED / EXCEPTION / CANCELLED). Notification only.
    callback_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://[^\s]+$")


class WriteBase(Strict):
    execution_id: str | None = Field(default=None, max_length=64)
    idempotency_key: str | None = Field(default=None, max_length=200)


class FinalPayRequest(WriteBase):
    requested_mode: Literal["NATIVE_ON_DEMAND", "EXTERNAL_PROVIDER"] | None = None


class Revalidate(WriteBase):
    termination_version: int = Field(ge=1)


class Reason(WriteBase):
    reason: str = Field(min_length=1, max_length=250)


class EndDatePatch(WriteBase):
    proposed_end_date: date
    reason: str = Field(min_length=1, max_length=250)


class Decision(WriteBase):
    decision: Literal["APPROVE", "REJECT", "REQUEST_INFO"]
    reviewer_id: str | None = Field(default=None, max_length=64)
    comment: str | None = Field(default=None, max_length=1000)


class Resubmit(WriteBase):
    comment: str = Field(min_length=1, max_length=1000)


class ObligationCreate(WriteBase):
    obligation_ref: str | None = Field(default=None, max_length=64)
    obligation_type: Literal["ADVANCE", "LOAN", "EXPENSE_CLAIM", "REIMBURSEMENT", "RECOVERABLE_DUE",
                             "CORPORATE_CARD", "STATUTORY_REFERENCE", "BENEFITS_REFERENCE", "OTHER"]
    direction: Literal["PAYABLE_TO_EMPLOYEE", "RECOVERABLE_FROM_EMPLOYEE", "REFERENCE_ONLY"]
    description: str = Field(min_length=1, max_length=250)
    amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    amount_basis: Literal["SYNTHETIC", "EXTERNALLY_SUPPLIED"] | None = None
    mandatory: bool = True
    source: str | None = Field(default=None, max_length=64)


class Assign(WriteBase):
    reviewer_id: str | None = Field(default=None, max_length=64)


class Adjust(WriteBase):
    reviewer_id: str | None = Field(default=None, max_length=64)
    new_amount: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    reason: str = Field(min_length=1, max_length=250)


class Resolve(WriteBase):
    reviewer_id: str | None = Field(default=None, max_length=64)
    resolution_type: Literal["RECOVERED_IN_FINAL_PAY", "PAID_IN_FINAL_PAY", "SETTLED_SEPARATELY", "WAIVED",
                             "CONFIRMED_REFERENCE"]
    resolution_ref: str | None = Field(default=None, max_length=64)
    comment: str | None = Field(default=None, max_length=1000)


class Callback(Strict):
    event_id: str = Ref
    tenant_id: str = Ref
    operation_id: str = Ref
    execution_id: str | None = Field(default=None, max_length=64)
    clearance_id: str = Ref
    worker_id: str = Ref
    employment_id: str = Ref
    external_reference: str | None = Field(default=None, max_length=64)
    state: Literal["PROCESSING", "COMPLETED", "FAILED", "CANCELLED"]
    event_version: int = Field(ge=1)
    occurred_at: datetime
    result_reference: str | None = Field(default=None, max_length=64)
    settlement_reference: str | None = Field(default=None, max_length=64)
    failure_reason: str | None = Field(default=None, max_length=250)
    synthetic_amounts: dict | None = None


class HrEventIn(Strict):
    event_id: str = Ref
    event_type: Literal["TERMINATION_APPROVED", "TERMINATION_CHANGED", "TERMINATION_RESCINDED"]
    termination_ref: str = Ref
    authority_ref: str | None = Field(default=None, max_length=64)
    worker_id: str = Ref
    employment_id: str = Ref
    version: int = Field(ge=1)
    termination_type: str | None = Field(default=None, max_length=64)
    termination_date: date | None = None
    last_day_of_work: date | None = None
    pay_through_date: date | None = None


class FaultIn(Strict):
    operation: Literal["provider.submit", "provider.list_inputs", "provider.get_status", "provider.cancel",
                       "clearance.initiate", "final_pay.submit", "webhook.outbound"]
    mode: str = Ref
    match_ref: str | None = Field(default=None, max_length=64)
    remaining: int = Field(default=1, ge=1, le=100)


class AdvanceIn(Strict):
    state: Literal["PROCESSING", "COMPLETED", "FAILED"]
    deliver_callback: bool = False
    failure_reason: str | None = Field(default=None, max_length=250)


class ClockIn(Strict):
    advance_seconds: float | None = None
    reset: bool = False


class UiLogin(Strict):
    tenant: str = Field(default="demo-enterprise", max_length=64)
    reviewer_id: str = Ref
    password: str = Field(min_length=1, max_length=200)
