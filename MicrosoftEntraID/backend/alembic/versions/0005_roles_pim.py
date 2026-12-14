"""DEV-05 directory role definitions, standing assignments, active PIM, and eligible PIM tables.

Revision ID: 0005_roles_pim
Revises: 0004_operations_sessions
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_roles_pim"
down_revision: Union[str, None] = "0004_operations_sessions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "directory_role_definitions",
        sa.Column("role_definition_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("template_id", sa.String(length=36), nullable=False),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("is_privileged", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.tenant_id"],
            name=op.f("fk_directory_role_definitions_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("role_definition_id", name=op.f("pk_directory_role_definitions")),
        sa.UniqueConstraint("tenant_id", "display_name", name="uq_role_defs_tenant_name"),
        sa.UniqueConstraint("tenant_id", "role_definition_id", name="uq_role_defs_tenant_def"),
    )

    op.create_table(
        "standing_role_assignments",
        sa.Column("assignment_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("role_definition_id", sa.String(length=36), nullable=False),
        sa.Column("directory_scope_id", sa.String(length=128), nullable=False),
        sa.Column("member_type", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_standing_roles_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "role_definition_id"],
            ["directory_role_definitions.tenant_id", "directory_role_definitions.role_definition_id"],
            name="fk_standing_roles_tenant_def",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("assignment_id", name=op.f("pk_standing_role_assignments")),
        sa.UniqueConstraint("tenant_id", "assignment_id", name="uq_standing_roles_tenant_id"),
    )
    op.create_index("ix_standing_roles_lookup", "standing_role_assignments", ["tenant_id", "account_id", "status"], unique=False)

    op.create_table(
        "active_pim_assignments",
        sa.Column("active_assignment_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("role_definition_id", sa.String(length=36), nullable=False),
        sa.Column("directory_scope_id", sa.String(length=128), nullable=False),
        sa.Column("assignment_type", sa.String(length=16), nullable=False),
        sa.Column("member_type", sa.String(length=16), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("revocation_justification", sa.Text(), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_active_pim_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "role_definition_id"],
            ["directory_role_definitions.tenant_id", "directory_role_definitions.role_definition_id"],
            name="fk_active_pim_tenant_def",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("active_assignment_id", name=op.f("pk_active_pim_assignments")),
        sa.UniqueConstraint("tenant_id", "active_assignment_id", name="uq_active_pim_tenant_id"),
    )
    op.create_index("ix_active_pim_lookup", "active_pim_assignments", ["tenant_id", "account_id", "status"], unique=False)

    op.create_table(
        "eligible_pim_assignments",
        sa.Column("eligible_assignment_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("role_definition_id", sa.String(length=36), nullable=False),
        sa.Column("directory_scope_id", sa.String(length=128), nullable=False),
        sa.Column("member_type", sa.String(length=16), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("revocation_justification", sa.Text(), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_eligible_pim_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "role_definition_id"],
            ["directory_role_definitions.tenant_id", "directory_role_definitions.role_definition_id"],
            name="fk_eligible_pim_tenant_def",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("eligible_assignment_id", name=op.f("pk_eligible_pim_assignments")),
        sa.UniqueConstraint("tenant_id", "eligible_assignment_id", name="uq_eligible_pim_tenant_id"),
    )
    op.create_index("ix_eligible_pim_lookup", "eligible_pim_assignments", ["tenant_id", "account_id", "status"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_eligible_pim_lookup", table_name="eligible_pim_assignments")
    op.drop_table("eligible_pim_assignments")
    op.drop_index("ix_active_pim_lookup", table_name="active_pim_assignments")
    op.drop_table("active_pim_assignments")
    op.drop_index("ix_standing_roles_lookup", table_name="standing_role_assignments")
    op.drop_table("standing_role_assignments")
    op.drop_table("directory_role_definitions")
