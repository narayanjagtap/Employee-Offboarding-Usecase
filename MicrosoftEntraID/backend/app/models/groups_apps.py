"""Tier 4 ORM models: group memberships, enterprise-app role assignments, and user sponsors.

Each maps to a real Microsoft Graph v1.0 capability:
- group + members            -> GET /users/{id}/memberOf, DELETE /groups/{id}/members/{id}/$ref
- appRoleAssignment          -> GET/DELETE /users/{id}/appRoleAssignments/{id}
- sponsors                   -> GET/POST /users/{id}/sponsors/$ref, DELETE /users/{id}/sponsors/{id}/$ref
"""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    JSON,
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


class DirectoryGroup(Base):
    """Entra security or Microsoft 365 group (static 'Assigned' or rule-based 'Dynamic' membership)."""

    __tablename__ = "directory_groups"
    __table_args__ = (
        UniqueConstraint("tenant_id", "group_id", name="uq_directory_groups_tenant_group"),
        UniqueConstraint("tenant_id", "display_name", name="uq_directory_groups_tenant_name"),
    )

    group_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    group_types: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    security_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    mail_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    membership_rule: Mapped[str | None] = mapped_column(Text, nullable=True)


class GroupMembership(Base):
    """Direct user membership of a group; removal flips status to Removed (never hard-deleted, for audit)."""

    __tablename__ = "group_memberships"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_group_members_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "group_id"],
            ["directory_groups.tenant_id", "directory_groups.group_id"],
            name="fk_group_members_tenant_group",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "group_id", "account_id", name="uq_group_members_tenant_group_account"),
        Index("ix_group_members_lookup", "tenant_id", "account_id", "status"),
    )

    membership_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    group_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Active")
    added_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class EnterpriseApplication(Base):
    """Enterprise application (service principal) that users can be assigned to for SSO."""

    __tablename__ = "enterprise_applications"
    __table_args__ = (
        UniqueConstraint("tenant_id", "service_principal_id", name="uq_enterprise_apps_tenant_sp"),
    )

    service_principal_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    app_id: Mapped[str] = mapped_column(String(36), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sso_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="saml")
    provisioning_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AppRoleAssignment(Base):
    """User -> enterprise-app role assignment (appRoleAssignment). Removal removes SSO assignment only."""

    __tablename__ = "app_role_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_app_assign_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "service_principal_id"],
            ["enterprise_applications.tenant_id", "enterprise_applications.service_principal_id"],
            name="fk_app_assign_tenant_sp",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "assignment_id", name="uq_app_assign_tenant_id"),
        Index("ix_app_assign_lookup", "tenant_id", "account_id", "status"),
    )

    assignment_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    service_principal_id: Mapped[str] = mapped_column(String(36), nullable=False)
    app_role_id: Mapped[str] = mapped_column(String(36), nullable=False)
    app_role_display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="User")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Active")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    effective_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class UserSponsor(Base):
    """Sponsor link (user.sponsors). Graph allows at most 5 sponsors per user."""

    __tablename__ = "user_sponsors"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_user_sponsors_tenant_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "sponsor_account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_user_sponsors_tenant_sponsor",
            ondelete="CASCADE",
        ),
        Index("ix_user_sponsors_account", "tenant_id", "account_id", "status"),
        Index("ix_user_sponsors_sponsor", "tenant_id", "sponsor_account_id", "status"),
    )

    sponsor_link_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    sponsor_account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Active")
    added_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
