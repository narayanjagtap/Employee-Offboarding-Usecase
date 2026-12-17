"""Relational model of the Workday Payroll & Finance Clearance Simulator.

Every business table carries ``tenant_id``; business keys are unique per tenant; all
relationships use foreign keys. Monetary columns hold SYNTHETIC or EXTERNALLY_SUPPLIED
reference values only (``amount_basis``) - nothing is calculated and nothing is paid.
"""

from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow

S = String(64)
M = String(255)


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    slug: Mapped[str] = mapped_column(S, unique=True)
    name: Mapped[str] = mapped_column(M)


class ApiClient(Base):
    __tablename__ = "api_clients"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    client_id: Mapped[str] = mapped_column(S, unique=True)
    secret_hash: Mapped[str] = mapped_column(M)
    display_name: Mapped[str] = mapped_column(M)
    scopes: Mapped[str] = mapped_column(Text)
    source_code: Mapped[str | None] = mapped_column(S, nullable=True)  # callback source identity
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AccessToken(Base):
    __tablename__ = "access_tokens"
    token_hash: Mapped[str] = mapped_column(S, primary_key=True)
    client_pk: Mapped[str] = mapped_column(ForeignKey("api_clients.id", ondelete="CASCADE"), index=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    scopes: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Reviewer(Base):
    __tablename__ = "reviewers"
    __table_args__ = (UniqueConstraint("tenant_id", "reviewer_id"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    reviewer_id: Mapped[str] = mapped_column(S)
    display_name: Mapped[str] = mapped_column(M)
    roles: Mapped[str] = mapped_column(M)  # csv: PAYROLL_REVIEWER, FINANCE_APPROVER, HR_APPROVER, SIM_ADMIN
    worker_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    ui_password_hash: Mapped[str | None] = mapped_column(M, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class PayrollProfile(Base):
    __tablename__ = "payroll_profiles"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    code: Mapped[str] = mapped_column(S)
    country: Mapped[str] = mapped_column(String(2))
    payroll_model: Mapped[str] = mapped_column(S)  # NATIVE_WORKDAY | EXTERNAL_PARTNER
    provider_code: Mapped[str | None] = mapped_column(S, nullable=True)
    native_end_inputs: Mapped[bool] = mapped_column(Boolean)
    end_inputs_autocomplete: Mapped[bool] = mapped_column(Boolean, default=False)
    end_date_rule: Mapped[str] = mapped_column(S)  # LATER_OF_PAY_THROUGH_AND_LAST_COMPLETED_PERIOD | TERMINATION_DATE
    final_pay_modes: Mapped[str] = mapped_column(M)  # csv NATIVE_ON_DEMAND | EXTERNAL_PROVIDER
    required_approvals: Mapped[str] = mapped_column(M)  # csv PAYROLL_CLEARANCE,FINANCE_CLEARANCE,HR_CLEARANCE
    final_pay_review_role: Mapped[str] = mapped_column(S, default="PAYROLL_REVIEWER")
    notes: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[str] = mapped_column(Text, default="")


class Worker(Base):
    __tablename__ = "workers"
    __table_args__ = (UniqueConstraint("tenant_id", "worker_id"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    worker_id: Mapped[str] = mapped_column(S)
    display_name: Mapped[str] = mapped_column(M)
    department: Mapped[str] = mapped_column(S)
    manager_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True)


class Employment(Base):
    __tablename__ = "employments"
    __table_args__ = (UniqueConstraint("tenant_id", "employment_id"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    worker_pk: Mapped[str] = mapped_column(ForeignKey("workers.id"), index=True)
    employment_id: Mapped[str] = mapped_column(S)
    country: Mapped[str] = mapped_column(String(2))
    payroll_profile_code: Mapped[str | None] = mapped_column(S, nullable=True)
    status: Mapped[str] = mapped_column(S)  # ACTIVE | TERMINATION_PENDING | TERMINATED
    pay_group: Mapped[str] = mapped_column(S)
    currency: Mapped[str] = mapped_column(String(3))
    current_period_start: Mapped[date] = mapped_column(Date)
    current_period_end: Mapped[date] = mapped_column(Date)
    last_completed_period_end: Mapped[date] = mapped_column(Date)
    synthetic_final_pay_json: Mapped[str] = mapped_column(Text, default="{}")


class Termination(Base):
    __tablename__ = "terminations"
    __table_args__ = (UniqueConstraint("tenant_id", "termination_ref"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    employment_pk: Mapped[str] = mapped_column(ForeignKey("employments.id"), index=True)
    termination_ref: Mapped[str] = mapped_column(S)
    authority_ref: Mapped[str] = mapped_column(S)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(S)  # APPROVED | RESCINDED
    termination_type: Mapped[str] = mapped_column(S)
    termination_date: Mapped[date] = mapped_column(Date)
    last_day_of_work: Mapped[date] = mapped_column(Date)
    pay_through_date: Mapped[date] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class HrEvent(Base):
    __tablename__ = "hr_events"
    __table_args__ = (UniqueConstraint("tenant_id", "event_id"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    event_id: Mapped[str] = mapped_column(S)
    termination_pk: Mapped[str | None] = mapped_column(ForeignKey("terminations.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(S)
    version: Mapped[int] = mapped_column(Integer)
    payload_hash: Mapped[str] = mapped_column(S)
    outcome: Mapped[str] = mapped_column(S)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class PayrollInput(Base):
    __tablename__ = "payroll_inputs"
    __table_args__ = (UniqueConstraint("tenant_id", "input_ref"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    employment_pk: Mapped[str] = mapped_column(ForeignKey("employments.id"), index=True)
    input_ref: Mapped[str] = mapped_column(S)
    source: Mapped[str] = mapped_column(S)  # WORKDAY_NATIVE | EXTERNAL_PROVIDER
    input_type: Mapped[str] = mapped_column(S)  # ONGOING | ONE_TIME
    pay_component: Mapped[str] = mapped_column(M)
    category: Mapped[str] = mapped_column(S)  # EARNING | DEDUCTION
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3))
    amount_basis: Mapped[str] = mapped_column(S, default="SYNTHETIC")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(S, default="ACTIVE")  # ACTIVE | ENDED


class PayResult(Base):
    """Native Workday payroll result reference (synthetic). Truth for native read-back."""
    __tablename__ = "pay_results"
    __table_args__ = (UniqueConstraint("tenant_id", "result_ref"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    employment_pk: Mapped[str] = mapped_column(ForeignKey("employments.id"), index=True)
    result_ref: Mapped[str] = mapped_column(S)
    result_type: Mapped[str] = mapped_column(S)  # REGULAR | ON_DEMAND
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(S)  # COMPLETED | IN_PROGRESS | REQUIRES_RECALCULATION | RECALCULATED
    gross_amount: Mapped[float] = mapped_column(Numeric(14, 2))
    net_amount: Mapped[float] = mapped_column(Numeric(14, 2))
    currency: Mapped[str] = mapped_column(String(3))
    amount_basis: Mapped[str] = mapped_column(S, default="SYNTHETIC_FIXTURE")
    settlement_status: Mapped[str] = mapped_column(S, default="NOT_SETTLED")  # NOT_SETTLED | SETTLED
    settlement_reference: Mapped[str | None] = mapped_column(S, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ClearanceCase(Base):
    __tablename__ = "clearance_cases"
    __table_args__ = (UniqueConstraint("tenant_id", "termination_pk", name="uq_case_per_termination"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    worker_pk: Mapped[str] = mapped_column(ForeignKey("workers.id"))
    employment_pk: Mapped[str] = mapped_column(ForeignKey("employments.id"), index=True)
    termination_pk: Mapped[str] = mapped_column(ForeignKey("terminations.id"))
    termination_version: Mapped[int] = mapped_column(Integer)
    profile_code: Mapped[str] = mapped_column(S)
    payroll_model: Mapped[str] = mapped_column(S)
    status: Mapped[str] = mapped_column(S, index=True)
    discovery_status: Mapped[str] = mapped_column(S, default="NOT_STARTED")
    discovery_detail: Mapped[str] = mapped_column(Text, default="")
    hold_reason: Mapped[str | None] = mapped_column(S, nullable=True)
    revalidation_required: Mapped[bool] = mapped_column(Boolean, default=False)
    cancel_reason: Mapped[str | None] = mapped_column(M, nullable=True)
    residual_actions_json: Mapped[str] = mapped_column(Text, default="[]")
    supportflo_case_id: Mapped[str | None] = mapped_column(S, nullable=True)
    execution_id: Mapped[str | None] = mapped_column(S, nullable=True)
    # 0002: optional subscriber URL for the outbound completion webhook (polling stays the source of truth)
    callback_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    settlement_reference: Mapped[str | None] = mapped_column(S, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_by: Mapped[str] = mapped_column(S)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    row_version: Mapped[int] = mapped_column(Integer, default=1)


class InputEndRequest(Base):
    __tablename__ = "input_end_requests"
    __table_args__ = (Index("ix_ier_case", "case_pk"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    case_pk: Mapped[str] = mapped_column(ForeignKey("clearance_cases.id"))
    input_pk: Mapped[str] = mapped_column(ForeignKey("payroll_inputs.id"))
    handling: Mapped[str] = mapped_column(S)  # NATIVE_END_PAYROLL_INPUTS | EXTERNAL_PROVIDER
    proposed_end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(S)
    # PROPOSED|SUBMITTED|INFO_REQUESTED|REJECTED|APPLIED|SUPERSEDED|REVERSAL_REQUIRED|EXTERNAL_PENDING|EXTERNAL_CONFIRMED
    approval_pk: Mapped[str | None] = mapped_column(ForeignKey("approval_requests.id"), nullable=True)
    eligibility_reason: Mapped[str] = mapped_column(M)
    termination_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class FinancialObligation(Base):
    __tablename__ = "financial_obligations"
    __table_args__ = (UniqueConstraint("tenant_id", "obligation_ref"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    employment_pk: Mapped[str] = mapped_column(ForeignKey("employments.id"), index=True)
    obligation_ref: Mapped[str] = mapped_column(S)
    obligation_type: Mapped[str] = mapped_column(S)
    direction: Mapped[str] = mapped_column(S)  # PAYABLE_TO_EMPLOYEE | RECOVERABLE_FROM_EMPLOYEE | REFERENCE_ONLY
    description: Mapped[str] = mapped_column(M)
    amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    amount_basis: Mapped[str] = mapped_column(S, default="SYNTHETIC")  # SYNTHETIC | EXTERNALLY_SUPPLIED
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(S, default="OPEN")  # OPEN | UNDER_REVIEW | RESOLVED | WAIVED
    assigned_reviewer: Mapped[str | None] = mapped_column(S, nullable=True)
    resolution_type: Mapped[str | None] = mapped_column(S, nullable=True)
    resolution_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(S, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    source: Mapped[str] = mapped_column(S)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ObligationAdjustment(Base):
    __tablename__ = "obligation_adjustments"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    obligation_pk: Mapped[str] = mapped_column(ForeignKey("financial_obligations.id"), index=True)
    previous_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    new_amount: Mapped[float] = mapped_column(Numeric(14, 2))
    reason: Mapped[str] = mapped_column(M)
    reviewer_id: Mapped[str] = mapped_column(S)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    __table_args__ = (Index("ix_appr_case", "case_pk"), Index("ix_appr_status", "tenant_id", "status"))
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    case_pk: Mapped[str] = mapped_column(ForeignKey("clearance_cases.id"))
    approval_type: Mapped[str] = mapped_column(S)
    required_role: Mapped[str] = mapped_column(S)
    status: Mapped[str] = mapped_column(S)  # PENDING | APPROVED | REJECTED | INFO_REQUESTED | SUPERSEDED
    subject_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    workday_step: Mapped[str] = mapped_column(M, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    approval_pk: Mapped[str] = mapped_column(ForeignKey("approval_requests.id"), index=True)
    decision: Mapped[str] = mapped_column(S)  # APPROVE | REJECT | REQUEST_INFO | RESUBMIT
    actor_id: Mapped[str] = mapped_column(S)
    actor_role: Mapped[str] = mapped_column(S)
    via_client: Mapped[str] = mapped_column(S)
    comment: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ProcessingRequest(Base):
    """Payroll processing reference: native On Demand final pay or external provider request."""
    __tablename__ = "processing_requests"
    __table_args__ = (Index("ix_proc_case", "case_pk"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)  # also the operation_id used in callbacks
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    case_pk: Mapped[str] = mapped_column(ForeignKey("clearance_cases.id"))
    mode: Mapped[str] = mapped_column(S)  # NATIVE_ON_DEMAND | EXTERNAL_PROVIDER
    source_code: Mapped[str] = mapped_column(S)  # who may report completion
    status: Mapped[str] = mapped_column(S)
    # NATIVE: AWAITING_RESULT_REVIEW|RESULT_DENIED|AWAITING_SETTLEMENT|COMPLETION_REPORTED|VERIFIED
    # EXTERNAL: SUBMITTED|ACCEPTED|PROCESSING|COMPLETION_REPORTED|VERIFIED
    # BOTH: FAILED|UNKNOWN_OUTCOME|SUPERSEDED|CANCELLED
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    termination_version: Mapped[int] = mapped_column(Integer)
    external_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    pay_result_pk: Mapped[str | None] = mapped_column(ForeignKey("pay_results.id"), nullable=True)
    result_reference: Mapped[str | None] = mapped_column(S, nullable=True)
    settlement_reference: Mapped[str | None] = mapped_column(S, nullable=True)
    last_event_version: Mapped[int] = mapped_column(Integer, default=0)
    failure_reason: Mapped[str | None] = mapped_column(M, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ProviderJob(Base):
    """External payroll provider's own record (partner-side truth used for independent read-back)."""
    __tablename__ = "provider_jobs"
    __table_args__ = (UniqueConstraint("provider_code", "client_request_ref"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    provider_code: Mapped[str] = mapped_column(S)
    job_ref: Mapped[str] = mapped_column(S, unique=True)
    client_request_ref: Mapped[str] = mapped_column(S)
    worker_id: Mapped[str] = mapped_column(S)
    employment_id: Mapped[str] = mapped_column(S)
    status: Mapped[str] = mapped_column(S)  # ACCEPTED | PROCESSING | COMPLETED | FAILED | CANCELLED
    inputs_to_stop_json: Mapped[str] = mapped_column(Text, default="[]")
    result_reference: Mapped[str | None] = mapped_column(S, nullable=True)
    settlement_reference: Mapped[str | None] = mapped_column(S, nullable=True)
    synthetic_amounts_json: Mapped[str] = mapped_column(Text, default="{}")
    failure_reason: Mapped[str | None] = mapped_column(M, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class CallbackEvent(Base):
    __tablename__ = "callback_events"
    __table_args__ = (UniqueConstraint("tenant_id", "source_code", "event_id"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    source_code: Mapped[str] = mapped_column(S)
    event_id: Mapped[str] = mapped_column(S)
    processing_pk: Mapped[str | None] = mapped_column(ForeignKey("processing_requests.id"), nullable=True)
    case_pk: Mapped[str | None] = mapped_column(ForeignKey("clearance_cases.id"), nullable=True)
    state: Mapped[str] = mapped_column(S)
    event_version: Mapped[int] = mapped_column(Integer)
    payload_hash: Mapped[str] = mapped_column(S)
    payload_json: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(S)  # APPLIED | DUPLICATE_IGNORED | STALE_IGNORED | RECORDED_ONLY
    reason: Mapped[str] = mapped_column(M, default="")
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class RejectedCallback(Base):
    """Unauthenticated / invalid callbacks are recorded here (never linked to a case as applied)."""
    __tablename__ = "rejected_callbacks"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str | None] = mapped_column(S, nullable=True)
    source_hint: Mapped[str | None] = mapped_column(S, nullable=True)
    event_id: Mapped[str | None] = mapped_column(S, nullable=True)
    reason_code: Mapped[str] = mapped_column(S)
    detail: Mapped[str] = mapped_column(M)
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class VerificationRecord(Base):
    __tablename__ = "verification_records"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    case_pk: Mapped[str] = mapped_column(ForeignKey("clearance_cases.id"), index=True)
    outcome: Mapped[str] = mapped_column(S)  # PASS | FAIL | UNKNOWN
    checks_json: Mapped[str] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(S)
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_case", "tenant_id", "case_ref"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, index=True)
    tenant_id: Mapped[str | None] = mapped_column(S, nullable=True)
    actor: Mapped[str] = mapped_column(S)
    actor_type: Mapped[str] = mapped_column(S)  # CLIENT | REVIEWER | ADMIN | SYSTEM
    action: Mapped[str] = mapped_column(S)
    case_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    target_ref: Mapped[str | None] = mapped_column(S, nullable=True)
    prev_state: Mapped[str | None] = mapped_column(S, nullable=True)
    new_state: Mapped[str | None] = mapped_column(S, nullable=True)
    correlation_id: Mapped[str] = mapped_column(S)
    result: Mapped[str] = mapped_column(S)  # SUCCESS | REJECTED | ERROR
    error_code: Mapped[str | None] = mapped_column(S, nullable=True)
    detail_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # 0002: copied from the case so the audit trail can be filtered by the SupportFlo case id
    supportflo_case_id: Mapped[str | None] = mapped_column(S, nullable=True, index=True)


class OutboundWebhookEvent(Base):
    """0002: settlement-completion notification for the subscriber's callback_url (one row per event).
    Delivery is best effort; GET /v1/operations/{id} and GET /v1/finance/clearances/{id} stay the source of truth."""
    __tablename__ = "outbound_webhook_events"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    case_pk: Mapped[str] = mapped_column(ForeignKey("clearance_cases.id"), index=True)
    event_id: Mapped[str] = mapped_column(S, unique=True)
    event_version: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(S)  # finance_state: CLEARED | EXCEPTION | CANCELLED
    case_status: Mapped[str] = mapped_column(S)
    callback_url: Mapped[str] = mapped_column(String(500))
    payload_json: Mapped[str] = mapped_column(Text)
    signature_status: Mapped[str] = mapped_column(S)  # signed | unsigned
    delivery_status: Mapped[str] = mapped_column(S, default="PENDING")  # PENDING | DELIVERED | FAILED | DROPPED
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class OutboundWebhookAttempt(Base):
    __tablename__ = "outbound_webhook_attempts"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    event_pk: Mapped[str] = mapped_column(ForeignKey("outbound_webhook_events.id"), index=True)
    attempt_no: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(S)  # DELIVERED | HTTP_ERROR | NETWORK_ERROR | DROPPED_BY_FAULT
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(M, nullable=True)
    fault_mode: Mapped[str | None] = mapped_column(S, nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("tenant_id", "client_id", "idem_key"),)
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    client_id: Mapped[str] = mapped_column(S)
    idem_key: Mapped[str] = mapped_column(M)
    endpoint: Mapped[str] = mapped_column(M)
    request_hash: Mapped[str] = mapped_column(S)
    status_code: Mapped[int] = mapped_column(Integer)
    response_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class FaultRule(Base):
    __tablename__ = "fault_rules"
    id: Mapped[str] = mapped_column(S, primary_key=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    operation: Mapped[str] = mapped_column(S)  # provider.submit | provider.list_inputs | provider.get_status
    match_ref: Mapped[str | None] = mapped_column(S, nullable=True)  # employment_id
    mode: Mapped[str] = mapped_column(S)
    remaining: Mapped[int] = mapped_column(Integer, default=1)
    fired: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class SimState(Base):
    __tablename__ = "sim_state"
    key: Mapped[str] = mapped_column(S, primary_key=True)
    value: Mapped[str] = mapped_column(Text)
