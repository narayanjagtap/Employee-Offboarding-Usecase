"""Tenancy, organisation, worker, job, account, termination and business-process models."""
from datetime import date, datetime

from sqlalchemy import (BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, created_at, pk, tenant_fk, updated_at


# ---------------------------------------------------------------- tenancy / scenario
class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[int] = pk()
    tenant_alias: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = created_at()


class TenantCounter(Base):
    """Per-tenant monotonic counters (outbox sequence, exit/event numbers, audit chain head)."""
    __tablename__ = "tenant_counters"
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("tenants.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    text_value: Mapped[str | None] = mapped_column(String(128))


class TenantProfile(Base):
    __tablename__ = "tenant_profiles"
    __table_args__ = (UniqueConstraint("tenant_id", "version"),
                      Index("uq_tenant_profiles_active", "tenant_id", unique=True, postgresql_where=text("is_active")))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    profile: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False, default="system")
    created_at: Mapped[datetime] = created_at()


class ScenarioClock(Base):
    __tablename__ = "scenario_clocks"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("tenants.id", ondelete="CASCADE"), unique=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(8), nullable=False, default="REAL")
    offset_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    __table_args__ = (CheckConstraint("mode in ('REAL','OFFSET','FROZEN')", name="mode"),)


class ClockChange(Base):
    __tablename__ = "clock_changes"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    from_logical: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    to_logical: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    mode: Mapped[str] = mapped_column(String(8), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_at: Mapped[datetime] = created_at()


class ScenarioRun(Base):
    __tablename__ = "scenario_runs"
    __table_args__ = (UniqueConstraint("tenant_id", "run_key"),
                      Index("uq_scenario_runs_active", "tenant_id", unique=True, postgresql_where=text("status = 'ACTIVE'")))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    run_key: Mapped[str] = mapped_column(String(64), nullable=False)
    fixture_id: Mapped[str] = mapped_column(String(64), nullable=False)
    fixture_version: Mapped[str] = mapped_column(String(16), nullable=False)
    fixture_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="ACTIVE")
    started_at: Mapped[datetime] = created_at()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------------------------------------------------------------- organisation
class Location(Base):
    __tablename__ = "locations"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), UniqueConstraint("tenant_id", "location_id"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    location_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False)
    country_name: Mapped[str] = mapped_column(String(100), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)


class SupervisoryOrganization(Base):
    __tablename__ = "supervisory_organizations"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), UniqueConstraint("tenant_id", "org_ref_id"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    org_ref_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("supervisory_organizations.id", ondelete="RESTRICT"))
    manager_worker_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="SET NULL", use_alter=True), index=True)
    updated_at: Mapped[datetime] = updated_at()


# ---------------------------------------------------------------- workers and jobs
class Worker(Base):
    __tablename__ = "workers"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), UniqueConstraint("tenant_id", "worker_number"),
                      Index("ix_workers_tenant_active", "tenant_id", "active"),
                      CheckConstraint("worker_type in ('EMPLOYEE','CONTINGENT_WORKER')", name="worker_type"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    person_wid: Mapped[str] = mapped_column(String(32), nullable=False)
    worker_number: Mapped[str] = mapped_column(String(64), nullable=False)
    worker_type: Mapped[str] = mapped_column(String(24), nullable=False)
    legal_first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    legal_last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    preferred_name: Mapped[str | None] = mapped_column(String(200))
    work_email: Mapped[str | None] = mapped_column(String(254))
    work_phone: Mapped[str | None] = mapped_column(String(40))
    timezone_override: Mapped[str | None] = mapped_column(String(64))
    original_hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    # materialised (recomputed by WorkerService; reads always recompute)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status_computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()

    jobs: Mapped[list["WorkerJob"]] = relationship(back_populates="worker", order_by="WorkerJob.id")

    @property
    def display_name(self) -> str:
        return self.preferred_name or f"{self.legal_first_name} {self.legal_last_name}"


class WorkerIdentifier(Base):
    __tablename__ = "worker_identifiers"
    __table_args__ = (UniqueConstraint("tenant_id", "id_type", "value"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    id_type: Mapped[str] = mapped_column(String(32), nullable=False)
    value: Mapped[str] = mapped_column(String(128), nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)


class WorkerRole(Base):
    """Organisational/BP routing roles held by a worker (HR_PARTNER etc.)."""
    __tablename__ = "worker_roles"
    __table_args__ = (UniqueConstraint("tenant_id", "worker_id", "role_name"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    role_name: Mapped[str] = mapped_column(String(32), nullable=False)


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), UniqueConstraint("tenant_id", "position_id"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    position_id: Mapped[str] = mapped_column(String(64), nullable=False)
    job_profile_id: Mapped[str] = mapped_column(String(64), nullable=False)
    job_profile_name: Mapped[str] = mapped_column(String(200), nullable=False)
    business_title: Mapped[str] = mapped_column(String(200), nullable=False)
    job_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Regular")
    company_name: Mapped[str] = mapped_column(String(200), nullable=False, default="Demo Enterprise Ltd")
    cost_center: Mapped[str] = mapped_column(String(64), nullable=False, default="CC-0000")
    location_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False)
    sup_org_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("supervisory_organizations.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="FILLED")

    location: Mapped[Location] = relationship()
    sup_org: Mapped[SupervisoryOrganization] = relationship()


class WorkerJob(Base):
    """A job assignment (primary or additional). employment_id is the SupportFlo alias (SIMULATOR_SPECIFIC)."""
    __tablename__ = "worker_jobs"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), UniqueConstraint("tenant_id", "employment_id"),
                      Index("ix_worker_jobs_worker_status", "tenant_id", "worker_id", "status"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    position_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("positions.id", ondelete="RESTRICT"), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)  # Workday date-only termination date for this job
    end_effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # native instant the job ends
    ended_by_termination_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("terminations.id", ondelete="SET NULL", use_alter=True))
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="ACTIVE")  # materialised
    employment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = created_at()

    worker: Mapped[Worker] = relationship(back_populates="jobs")
    position: Mapped[Position] = relationship()


class WorkdayAccount(Base):
    __tablename__ = "workday_accounts"
    __table_args__ = (UniqueConstraint("tenant_id", "user_name"), UniqueConstraint("tenant_id", "wid"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, unique=True)
    user_name: Mapped[str] = mapped_column(String(128), nullable=False)
    account_disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    account_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_changed_by_event_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("bp_events.id", ondelete="SET NULL", use_alter=True))
    prior_state: Mapped[dict | None] = mapped_column(JSONB)  # state before the last BP service-step change (for rescind)
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = updated_at()


# ---------------------------------------------------------------- terminations
class TerminationReason(Base):
    __tablename__ = "termination_reasons"
    __table_args__ = (UniqueConstraint("tenant_id", "reason_ref_id"), UniqueConstraint("tenant_id", "wid"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_ref_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    exit_type: Mapped[str] = mapped_column(String(32), nullable=False)
    applies_to: Mapped[str] = mapped_column(String(24), nullable=False, default="BOTH")
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Termination(Base):
    """Canonical exit aggregate (one per BP event that ends a job)."""
    __tablename__ = "terminations"
    __table_args__ = (UniqueConstraint("tenant_id", "exit_id"), UniqueConstraint("tenant_id", "approval_ref"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    exit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    worker_job_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("worker_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    bp_event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_events.id", ondelete="CASCADE", use_alter=True), nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    termination_date: Mapped[date] = mapped_column(Date, nullable=False)
    last_day_of_work: Mapped[date | None] = mapped_column(Date)
    exact_effective_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    effective_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    primary_reason_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("termination_reasons.id", ondelete="RESTRICT"), nullable=False)
    secondary_reason_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False, default=list)
    involuntary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    urgency: Mapped[str] = mapped_column(String(12), nullable=False, default="STANDARD")
    risk_flag: Mapped[str] = mapped_column(String(12), nullable=False, default="STANDARD")
    confidentiality: Mapped[str] = mapped_column(String(12), nullable=False, default="STANDARD")
    regrettable: Mapped[bool | None] = mapped_column(Boolean)
    eligible_for_rehire: Mapped[bool | None] = mapped_column(Boolean)
    close_position: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notification_date: Mapped[date | None] = mapped_column(Date)
    resignation_date: Mapped[date | None] = mapped_column(Date)
    pay_through_date: Mapped[date | None] = mapped_column(Date)
    approval_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    rescinded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = created_at()

    worker: Mapped[Worker] = relationship(foreign_keys=[worker_id])
    job: Mapped[WorkerJob] = relationship(foreign_keys=[worker_job_id])
    reason: Mapped[TerminationReason] = relationship()
    bp_event: Mapped["BpEvent"] = relationship(foreign_keys=[bp_event_id])


class TerminationVersion(Base):
    __tablename__ = "termination_versions"
    __table_args__ = (UniqueConstraint("termination_id", "version"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    termination_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("terminations.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    change_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    changed_by: Mapped[str] = mapped_column(String(128), nullable=False)
    logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = created_at()


# ---------------------------------------------------------------- business processes
class BpDefinition(Base):
    __tablename__ = "bp_definitions"
    __table_args__ = (UniqueConstraint("tenant_id", "bp_type", "version"),
                      Index("uq_bp_definitions_active", "tenant_id", "bp_type", unique=True, postgresql_where=text("is_active")))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    bp_type: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rescind_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cancel_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    auto_complete_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = created_at()
    steps: Mapped[list["BpDefinitionStep"]] = relationship(order_by="BpDefinitionStep.step_order", cascade="all, delete-orphan")


class BpDefinitionStep(Base):
    __tablename__ = "bp_definition_steps"
    __table_args__ = (UniqueConstraint("definition_id", "step_order"),)
    id: Mapped[int] = pk()
    definition_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_definitions.id", ondelete="CASCADE"), nullable=False)
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    step_order: Mapped[str] = mapped_column(String(8), nullable=False)
    step_type: Mapped[str] = mapped_column(String(12), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    assignee_rule: Mapped[str | None] = mapped_column(String(64))
    service_action: Mapped[str | None] = mapped_column(String(48))
    due_days: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    is_participation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class BpEvent(Base):
    __tablename__ = "bp_events"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), UniqueConstraint("tenant_id", "event_id"),
                      Index("ix_bp_events_subject_status", "tenant_id", "subject_worker_id", "status"),
                      CheckConstraint("status in ('IN_PROGRESS','SUCCESSFULLY_COMPLETED','DENIED','CANCELED','RESCINDED')", name="status"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    definition_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_definitions.id", ondelete="RESTRICT"), nullable=False)
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    subject_worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)
    initiator_type: Mapped[str] = mapped_column(String(16), nullable=False)
    initiator_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    creation_logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_logical_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_date: Mapped[date | None] = mapped_column(Date)
    import_item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("import_items.id", ondelete="SET NULL", use_alter=True))
    correlation_id: Mapped[str | None] = mapped_column(String(128))
    external_request_id: Mapped[str | None] = mapped_column(String(128))
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = created_at()

    definition: Mapped[BpDefinition] = relationship()
    subject: Mapped[Worker] = relationship()
    steps: Mapped[list["BpEventStep"]] = relationship(order_by="BpEventStep.step_order", back_populates="event")


class BpEventStep(Base):
    __tablename__ = "bp_event_steps"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"), Index("ix_bp_event_steps_status", "tenant_id", "status"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_events.id", ondelete="CASCADE"), nullable=False, index=True)
    definition_step_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_definition_steps.id", ondelete="RESTRICT"), nullable=False)
    step_order: Mapped[str] = mapped_column(String(8), nullable=False)
    step_type: Mapped[str] = mapped_column(String(12), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="NOT_STARTED")
    due_date: Mapped[date | None] = mapped_column(Date)
    created_logical_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_logical_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_by_ref: Mapped[str | None] = mapped_column(String(128))
    comment: Mapped[str | None] = mapped_column(Text)
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    event: Mapped[BpEvent] = relationship(back_populates="steps")
    definition_step: Mapped[BpDefinitionStep] = relationship()
    assignees: Mapped[list["BpStepAssignee"]] = relationship(back_populates="step", order_by="BpStepAssignee.id")


class BpStepAssignee(Base):
    __tablename__ = "bp_step_assignees"
    __table_args__ = (Index("uq_bp_step_assignees_active", "step_id", "assignee_worker_id", unique=True, postgresql_where=text("active")),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    step_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_event_steps.id", ondelete="CASCADE"), nullable=False, index=True)
    assignee_worker_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    added_by: Mapped[str] = mapped_column(String(128), nullable=False)
    added_at: Mapped[datetime] = created_at()
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(Text)

    step: Mapped[BpEventStep] = relationship(back_populates="assignees")
    worker: Mapped[Worker] = relationship()


class BpEventHistory(Base):
    __tablename__ = "bp_event_history"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("bp_events.id", ondelete="CASCADE"), nullable=False, index=True)
    step_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("bp_event_steps.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str | None] = mapped_column(String(24))
    comment: Mapped[str | None] = mapped_column(Text)
    logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = created_at()
