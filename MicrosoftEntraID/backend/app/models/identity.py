"""Tier 2 identity ORM models (user_accounts, user_aliases, guest_identity_metadata)."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserAccount(Base):
    """Cloud/hybrid Member or B2B Guest Entra account with versioned optimistic concurrency."""

    __tablename__ = "user_accounts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "account_id", name="uq_user_accounts_tenant_account"),
        Index(
            "uq_user_accounts_active_upn",
            "tenant_id",
            "user_principal_name",
            unique=True,
            sqlite_where=text("lifecycle_state = 'active'"),
            postgresql_where=text("lifecycle_state = 'active'"),
        ),
        Index("ix_user_accounts_tenant_worker", "tenant_id", "worker_id"),
        Index("ix_user_accounts_tenant_type_lifecycle", "tenant_id", "user_type", "lifecycle_state"),
    )

    account_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_principal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mail: Mapped[str | None] = mapped_column(String(255), nullable=True)
    user_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Member")
    on_premises_sync_enabled: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    on_premises_immutable_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sign_in_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sign_in_effective_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    sign_in_sessions_valid_from: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    sessions_effective_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    lifecycle_state: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class UserAlias(Base):
    """Indexed alias correlation values supporting ACT-02 disambiguation."""

    __tablename__ = "user_aliases"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_user_aliases_tenant_account",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "account_id", "alias_type", "alias_value", name="uq_user_aliases_unique"),
        Index("ix_user_aliases_tenant_value", "tenant_id", "alias_value"),
    )

    alias_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    alias_type: Mapped[str] = mapped_column(String(32), nullable=False)
    alias_value: Mapped[str] = mapped_column(String(255), nullable=False)


class GuestIdentityMetadata(Base):
    """Resource-tenant B2B guest metadata (never stores home-tenant credentials or sessions)."""

    __tablename__ = "guest_identity_metadata"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_guest_meta_tenant_account",
            ondelete="CASCADE",
        ),
        Index("ix_guest_meta_tenant_sponsor", "tenant_id", "sponsor_worker_id"),
    )

    account_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    creation_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Invitation")
    external_user_state: Mapped[str] = mapped_column(String(24), nullable=False, default="Accepted")
    external_state_changed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    sponsor_worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    home_tenant_domain: Mapped[str] = mapped_column(String(128), nullable=False)
