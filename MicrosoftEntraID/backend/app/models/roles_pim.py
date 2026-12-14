"""Tier 3 directory roles and limited P0 PIM ORM models (standing, active PIM, eligible PIM)."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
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


class DirectoryRoleDefinition(Base):
    """Built-in Entra directory role definition within tenant."""

    __tablename__ = "directory_role_definitions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "role_definition_id", name="uq_role_defs_tenant_def"),
        UniqueConstraint("tenant_id", "display_name", name="uq_role_defs_tenant_name"),
    )

    role_definition_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    template_id: Mapped[str] = mapped_column(String(36), nullable=False)
    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_privileged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class StandingRoleAssignment(Base):
    """Direct or group-inherited standing directory role assignment (ACT-07, ACT-09)."""

    __tablename__ = "standing_role_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_standing_roles_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "role_definition_id"],
            ["directory_role_definitions.tenant_id", "directory_role_definitions.role_definition_id"],
            name="fk_standing_roles_tenant_def",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "assignment_id", name="uq_standing_roles_tenant_id"),
        Index("ix_standing_roles_lookup", "tenant_id", "account_id", "status"),
    )

    assignment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    role_definition_id: Mapped[str] = mapped_column(String(36), nullable=False)
    directory_scope_id: Mapped[str] = mapped_column(String(128), nullable=False, default="/")
    member_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Direct")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Active")
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class ActivePimAssignment(Base):
    """Active or JIT-activated PIM directory role schedule (ACT-07, ACT-10, DEC-03/06)."""

    __tablename__ = "active_pim_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_active_pim_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "role_definition_id"],
            ["directory_role_definitions.tenant_id", "directory_role_definitions.role_definition_id"],
            name="fk_active_pim_tenant_def",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "active_assignment_id", name="uq_active_pim_tenant_id"),
        Index("ix_active_pim_lookup", "tenant_id", "account_id", "status"),
    )

    active_assignment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    role_definition_id: Mapped[str] = mapped_column(String(36), nullable=False)
    directory_scope_id: Mapped[str] = mapped_column(String(128), nullable=False, default="/")
    assignment_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Activated")
    member_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Direct")
    start_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Active")
    revocation_justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class EligiblePimAssignment(Base):
    """Eligible PIM directory role schedule (ACT-08, ACT-11, DEC-03)."""

    __tablename__ = "eligible_pim_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_eligible_pim_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "role_definition_id"],
            ["directory_role_definitions.tenant_id", "directory_role_definitions.role_definition_id"],
            name="fk_eligible_pim_tenant_def",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "eligible_assignment_id", name="uq_eligible_pim_tenant_id"),
        Index("ix_eligible_pim_lookup", "tenant_id", "account_id", "status"),
    )

    eligible_assignment_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    role_definition_id: Mapped[str] = mapped_column(String(36), nullable=False)
    directory_scope_id: Mapped[str] = mapped_column(String(128), nullable=False, default="/")
    member_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Direct")
    start_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    end_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Eligible")
    revocation_justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
