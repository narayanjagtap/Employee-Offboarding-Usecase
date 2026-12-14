"""Tier 3 MFA authentication methods and DEC-02 exception record ORM models."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuthenticationMethod(Base):
    """Registered Entra authentication method (is_default_azure_mfa hidden from runtime GET per GAP-06)."""

    __tablename__ = "authentication_methods"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_auth_methods_tenant_account",
            ondelete="CASCADE",
        ),
        Index(
            "uq_auth_methods_registered",
            "tenant_id",
            "account_id",
            "method_id",
            unique=True,
            sqlite_where=text("status = 'Registered'"),
            postgresql_where=text("status = 'Registered'"),
        ),
        Index("ix_auth_methods_lookup", "tenant_id", "account_id", "method_type", "status"),
    )

    method_row_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    method_id: Mapped[str] = mapped_column(String(128), nullable=False)
    method_type: Mapped[str] = mapped_column(String(48), nullable=False)
    phone_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(48), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_default_azure_mfa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Registered")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ExceptionRecord(Base):
    """Durable offboarding exception evidence (DEC-02 default MFA phone refusal)."""

    __tablename__ = "exception_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_exceptions_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "operation_id"],
            ["operations.tenant_id", "operations.operation_id"],
            name="fk_exceptions_tenant_op",
            ondelete="CASCADE",
        ),
        Index("ix_exceptions_tenant_account", "tenant_id", "account_id"),
    )

    exception_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    operation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    exception_code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="high")
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
