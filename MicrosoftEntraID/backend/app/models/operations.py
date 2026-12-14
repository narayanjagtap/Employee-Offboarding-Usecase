"""Tier 3 operations, idempotency, and session watermark ORM models."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Operation(Base):
    """Tracks synchronous and delayed canonical offboarding operations (§11.2)."""

    __tablename__ = "operations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "operation_id", name="uq_operations_tenant_op"),
        Index("ix_operations_tenant_case", "tenant_id", "case_id"),
    )

    operation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    execution_id: Mapped[str] = mapped_column(String(128), nullable=False)
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    task_id: Mapped[str] = mapped_column(String(128), nullable=False)
    target_account_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False, default="none")
    message_code: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_provenance: Mapped[str | None] = mapped_column(String(48), nullable=True)
    error_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    limitations: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    effective_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)


class IdempotencyRecord(Base):
    """Atomic idempotency replay cache preventing duplicate mutations and payload conflicts."""

    __tablename__ = "idempotency_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "operation_id"],
            ["operations.tenant_id", "operations.operation_id"],
            name="fk_idempotency_tenant_op",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "tenant_id",
            "idempotency_key",
            "http_method",
            "route_path",
            name="uq_idempotency_scope",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    operation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    http_method: Mapped[str] = mapped_column(String(16), nullable=False)
    route_path: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict] = mapped_column(JSON, nullable=False)


class SessionRevocationWatermark(Base):
    """Append-only watermark history; individual live sessions remain unknown (DEC-06)."""

    __tablename__ = "session_revocation_watermarks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_watermark_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "operation_id"],
            ["operations.tenant_id", "operations.operation_id"],
            name="fk_watermark_tenant_op",
            ondelete="CASCADE",
        ),
        Index("ix_watermarks_tenant_account_req", "tenant_id", "account_id", "requested_at"),
    )

    watermark_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    operation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_cutoff_timestamp: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    cutoff_timestamp: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    non_cae_residual_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=75)
    b2b_home_unaffected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
