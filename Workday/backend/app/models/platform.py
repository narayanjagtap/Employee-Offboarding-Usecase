"""Security (runtime/console/QA), integration (outbox, webhooks, imports), and operations models."""
from datetime import datetime

from sqlalchemy import (BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text,
                        UniqueConstraint)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, created_at, pk, tenant_fk, updated_at


# ---------------------------------------------------------------- runtime security plane
class SecurityGroup(Base):
    __tablename__ = "security_groups"
    __table_args__ = (UniqueConstraint("tenant_id", "name"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    group_type: Mapped[str] = mapped_column(String(24), nullable=False)
    constrained_org_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False, default=list)
    domain_permissions: Mapped[list["DomainPermission"]] = relationship(cascade="all, delete-orphan", order_by="DomainPermission.domain_name")
    bp_permissions: Mapped[list["BpPolicyPermission"]] = relationship(cascade="all, delete-orphan", order_by="BpPolicyPermission.id")


class IntegrationSystemUser(Base):
    __tablename__ = "integration_system_users"
    __table_args__ = (UniqueConstraint("tenant_id", "user_name"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    user_name: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(200))
    disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    failed_logins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    groups: Mapped[list[SecurityGroup]] = relationship(secondary="isu_security_groups", order_by="SecurityGroup.name")


class IsuSecurityGroup(Base):
    __tablename__ = "isu_security_groups"
    isu_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("integration_system_users.id", ondelete="CASCADE"), primary_key=True)
    group_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("security_groups.id", ondelete="CASCADE"), primary_key=True)


class DomainPermission(Base):
    __tablename__ = "domain_permissions"
    __table_args__ = (UniqueConstraint("group_id", "domain_name"),)
    id: Mapped[int] = pk()
    group_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("security_groups.id", ondelete="CASCADE"), nullable=False)
    domain_name: Mapped[str] = mapped_column(String(100), nullable=False)
    rest_view: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rest_modify: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    soap_get: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    soap_put: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class BpPolicyPermission(Base):
    __tablename__ = "bp_policy_permissions"
    __table_args__ = (UniqueConstraint("group_id", "bp_type", "action"),)
    id: Mapped[int] = pk()
    group_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("security_groups.id", ondelete="CASCADE"), nullable=False)
    bp_type: Mapped[str] = mapped_column(String(48), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)


class OAuthClient(Base):
    __tablename__ = "oauth_clients"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    client_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    secret_rotated_at: Mapped[datetime] = created_at()
    isu_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("integration_system_users.id", ondelete="CASCADE"), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(64)), nullable=False, default=list)
    token_ttl_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=3600)
    disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = created_at()
    isu: Mapped[IntegrationSystemUser] = relationship()


class OAuthToken(Base):
    __tablename__ = "oauth_tokens"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    token_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    client_pk: Mapped[int] = mapped_column(BigInteger, ForeignKey("oauth_clients.id", ondelete="CASCADE"), nullable=False)
    isu_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("integration_system_users.id", ondelete="CASCADE"), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(64)), nullable=False, default=list)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------------------------------------------------------------- console / QA planes
class ConsoleUser(Base):
    __tablename__ = "console_users"
    id: Mapped[int] = pk()
    username: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    roles: Mapped[list[str]] = mapped_column(ARRAY(String(32)), nullable=False, default=list)
    tenant_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False, default=list)
    worker_number: Mapped[str | None] = mapped_column(String(64))  # maps the user to a worker for BP task assignment
    disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    failed_logins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()


class ConsoleSession(Base):
    __tablename__ = "console_sessions"
    id: Mapped[int] = pk()
    session_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    csrf_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("console_users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = created_at()
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user: Mapped[ConsoleUser] = relationship()


class QaApiKey(Base):
    __tablename__ = "qa_api_keys"
    id: Mapped[int] = pk()
    key_prefix: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    key_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(32)), nullable=False, default=list)
    tenant_ids: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), nullable=False, default=list)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = created_at()


# ---------------------------------------------------------------- imports
class ImportProcess(Base):
    __tablename__ = "import_processes"
    __table_args__ = (UniqueConstraint("tenant_id", "wid"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    header_wid: Mapped[str] = mapped_column(String(32), nullable=False)
    background_process_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(48), nullable=False, default="IMPORT_TERMINATE_EMPLOYEE")
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="QUEUED")
    total_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processed_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_items: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    consecutive_systemic_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    validate_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    submitted_by: Mapped[str] = mapped_column(String(128), nullable=False)
    submitted_logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_logical_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pause_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()


class ImportItem(Base):
    __tablename__ = "import_items"
    __table_args__ = (UniqueConstraint("import_id", "seq"), Index("ix_import_items_status", "import_id", "status"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    import_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("import_processes.id", ondelete="CASCADE"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    worker_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    request_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="PENDING")
    bp_event_pk: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("bp_events.id", ondelete="SET NULL"))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error_code: Mapped[str | None] = mapped_column(String(64))


class ImportMessage(Base):
    __tablename__ = "import_messages"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    wid: Mapped[str] = mapped_column(String(32), nullable=False)
    import_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("import_processes.id", ondelete="CASCADE"), nullable=False, index=True)
    item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("import_items.id", ondelete="CASCADE"))
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    line_number: Mapped[int | None] = mapped_column(Integer)
    logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------- events / webhooks
class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (UniqueConstraint("tenant_id", "event_id"), UniqueConstraint("tenant_id", "sequence"),
                      Index("ix_outbox_available", "tenant_id", "available_at"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    exit_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    worker_number: Mapped[str] = mapped_column(String(64), nullable=False)
    employment_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_version: Mapped[int] = mapped_column(Integer, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    occurred_logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = created_at()


class WebhookSubscription(Base):
    __tablename__ = "webhook_subscriptions"
    __table_args__ = (UniqueConstraint("tenant_id", "name"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    event_types: Mapped[list[str]] = mapped_column(ARRAY(String(32)), nullable=False)
    secret_ciphertext: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    previous_secret_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    previous_secret_valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    secret_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    backoff_seconds: Mapped[list[int]] = mapped_column(ARRAY(Integer), nullable=False, default=lambda: [5, 15, 45, 120, 300])
    created_at: Mapped[datetime] = created_at()


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (UniqueConstraint("outbox_event_id", "subscription_id", "attempt"),
                      Index("ix_webhook_deliveries_due", "status", "next_attempt_at"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    outbox_event_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("outbox_events.id", ondelete="CASCADE"), nullable=False)
    subscription_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("webhook_subscriptions.id", ondelete="CASCADE"), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="PENDING")
    http_status: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    subscription: Mapped[WebhookSubscription] = relationship()


# ---------------------------------------------------------------- operations
class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("tenant_id", "principal_ref", "operation", "idem_key"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    principal_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    idem_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(12), nullable=False, default="IN_PROGRESS")
    response_status: Mapped[int | None] = mapped_column(Integer)
    response_body: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class Job(Base):
    """Durable background job queue (claimed with FOR UPDATE SKIP LOCKED)."""
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_claim", "queue", "status", "run_at"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("tenants.id", ondelete="CASCADE"))
    queue: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    locked_by: Mapped[str | None] = mapped_column(String(64))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_tenant_time", "tenant_id", "id"), Index("ix_audit_target", "tenant_id", "target_ref"))
    id: Mapped[int] = pk()
    tenant_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("tenants.id", ondelete="CASCADE"))
    occurred_logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = created_at()
    actor_type: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    surface: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(32))
    target_ref: Mapped[str | None] = mapped_column(String(128))
    outcome: Mapped[str] = mapped_column(String(8), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(128))
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)


class ReconciliationRun(Base):
    __tablename__ = "reconciliation_runs"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    run_type: Mapped[str] = mapped_column(String(24), nullable=False)
    scope: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="QUEUED")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    requested_by: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = created_at()


class ReconciliationFinding(Base):
    __tablename__ = "reconciliation_findings"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    run_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    finding_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(8), nullable=False)
    expected: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    observed: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)


class FaultRule(Base):
    __tablename__ = "fault_rules"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    scenario_key: Mapped[str | None] = mapped_column(String(64))
    surface: Mapped[str] = mapped_column(String(16), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    target_match: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    occurrence: Mapped[int | None] = mapped_column(Integer)
    every: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    params: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    match_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fired_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = created_at()


class FaultInjectionLog(Base):
    __tablename__ = "fault_injection_log"
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    rule_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("fault_rules.id", ondelete="CASCADE"), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = created_at()
