"""DEV-03 identity domain tables (user_accounts, user_aliases, guest_identity_metadata).

Revision ID: 0003_identity_domain
Revises: 0002_isolated_auth
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_identity_domain"
down_revision: Union[str, None] = "0002_isolated_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_accounts",
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("worker_id", sa.String(length=64), nullable=True),
        sa.Column("user_principal_name", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("mail", sa.String(length=255), nullable=True),
        sa.Column("user_type", sa.String(length=16), nullable=False),
        sa.Column("on_premises_sync_enabled", sa.Boolean(), nullable=True),
        sa.Column("on_premises_immutable_id", sa.String(length=128), nullable=True),
        sa.Column("sign_in_allowed", sa.Boolean(), nullable=False),
        sa.Column("sign_in_effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sign_in_sessions_valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sessions_effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lifecycle_state", sa.String(length=24), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.tenant_id"],
            name=op.f("fk_user_accounts_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_user_accounts")),
        sa.UniqueConstraint("tenant_id", "account_id", name="uq_user_accounts_tenant_account"),
    )
    op.create_index(
        "uq_user_accounts_active_upn",
        "user_accounts",
        ["tenant_id", "user_principal_name"],
        unique=True,
        sqlite_where=sa.text("lifecycle_state = 'active'"),
        postgresql_where=sa.text("lifecycle_state = 'active'"),
    )
    op.create_index("ix_user_accounts_tenant_worker", "user_accounts", ["tenant_id", "worker_id"], unique=False)
    op.create_index(
        "ix_user_accounts_tenant_type_lifecycle",
        "user_accounts",
        ["tenant_id", "user_type", "lifecycle_state"],
        unique=False,
    )

    op.create_table(
        "user_aliases",
        sa.Column("alias_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("alias_type", sa.String(length=32), nullable=False),
        sa.Column("alias_value", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_user_aliases_tenant_account",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("alias_id", name=op.f("pk_user_aliases")),
        sa.UniqueConstraint("tenant_id", "account_id", "alias_type", "alias_value", name="uq_user_aliases_unique"),
    )
    op.create_index("ix_user_aliases_tenant_value", "user_aliases", ["tenant_id", "alias_value"], unique=False)

    op.create_table(
        "guest_identity_metadata",
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("creation_type", sa.String(length=32), nullable=False),
        sa.Column("external_user_state", sa.String(length=24), nullable=False),
        sa.Column("external_state_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sponsor_worker_id", sa.String(length=64), nullable=True),
        sa.Column("home_tenant_domain", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_guest_meta_tenant_account",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_guest_identity_metadata")),
    )
    op.create_index("ix_guest_meta_tenant_sponsor", "guest_identity_metadata", ["tenant_id", "sponsor_worker_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_guest_meta_tenant_sponsor", table_name="guest_identity_metadata")
    op.drop_table("guest_identity_metadata")
    op.drop_index("ix_user_aliases_tenant_value", table_name="user_aliases")
    op.drop_table("user_aliases")
    op.drop_index("ix_user_accounts_tenant_type_lifecycle", table_name="user_accounts")
    op.drop_index("ix_user_accounts_tenant_worker", table_name="user_accounts")
    op.drop_index("uq_user_accounts_active_upn", table_name="user_accounts")
    op.drop_table("user_accounts")
