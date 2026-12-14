"""Tier 3 audit_events and sign_in_telemetry_events ORM models."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuditEvent(Base):
    """Append-only Entra simulator directory audit event table."""

    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_tenant_scenario_ts", "tenant_id", "scenario_timestamp"),)

    audit_event_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    actor_client_id: Mapped[str | None] = mapped_column(String(96), nullable=True)
    case_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    operation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    activity_name: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    result: Mapped[str] = mapped_column(String(32), nullable=False)
    result_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    policy_decision_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_provenance: Mapped[str | None] = mapped_column(String(48), nullable=True)
    before_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    scenario_timestamp: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)


class SignInTelemetryEvent(Base):
    """Historical sign-in telemetry records gated by DEC-03 sign_in_telemetry flag."""

    __tablename__ = "sign_in_telemetry_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_sign_ins_tenant_account",
            ondelete="CASCADE",
        ),
        Index("ix_sign_ins_tenant_account_ts", "tenant_id", "account_id", "created_at"),
    )

    signin_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    principal_name_logged: Mapped[str] = mapped_column(String(255), nullable=False)
    app_display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False)
    status_error_code: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
