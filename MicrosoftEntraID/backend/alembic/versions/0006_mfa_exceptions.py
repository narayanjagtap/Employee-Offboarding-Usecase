"""DEV-06 authentication_methods and exception_records tables.

Revision ID: 0006_mfa_exceptions
Revises: 0005_roles_pim
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_mfa_exceptions"
down_revision: Union[str, None] = "0005_roles_pim"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "authentication_methods",
        sa.Column("method_row_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("method_id", sa.String(length=128), nullable=False),
        sa.Column("method_type", sa.String(length=48), nullable=False),
        sa.Column("phone_type", sa.String(length=24), nullable=True),
        sa.Column("phone_number", sa.String(length=48), nullable=True),
        sa.Column("display_name", sa.String(length=128), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("is_default_azure_mfa", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_auth_methods_tenant_account",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("method_row_id", name=op.f("pk_authentication_methods")),
    )
    op.create_index(
        "uq_auth_methods_registered",
        "authentication_methods",
        ["tenant_id", "account_id", "method_id"],
        unique=True,
        sqlite_where=sa.text("status = 'Registered'"),
        postgresql_where=sa.text("status = 'Registered'"),
    )
    op.create_index(
        "ix_auth_methods_lookup",
        "authentication_methods",
        ["tenant_id", "account_id", "method_type", "status"],
        unique=False,
    )

    op.create_table(
        "exception_records",
        sa.Column("exception_id", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("operation_id", sa.String(length=64), nullable=False),
        sa.Column("exception_code", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_exceptions_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "operation_id"],
            ["operations.tenant_id", "operations.operation_id"],
            name="fk_exceptions_tenant_op",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("exception_id", name=op.f("pk_exception_records")),
    )
    op.create_index("ix_exceptions_tenant_account", "exception_methods" if False else "exception_records", ["tenant_id", "account_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_exceptions_tenant_account", table_name="exception_records")
    op.drop_table("exception_records")
    op.drop_index("ix_auth_methods_lookup", table_name="authentication_methods")
    op.drop_index("uq_auth_methods_registered", table_name="authentication_methods")
    op.drop_table("authentication_methods")
