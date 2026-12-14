"""DEV-04 operations, idempotency_records, and session_revocation_watermarks tables.

Revision ID: 0004_operations_sessions
Revises: 0003_identity_domain
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_operations_sessions"
down_revision: Union[str, None] = "0003_identity_domain"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "operations",
        sa.Column("operation_id", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("execution_id", sa.String(length=128), nullable=False),
        sa.Column("case_id", sa.String(length=128), nullable=False),
        sa.Column("task_id", sa.String(length=128), nullable=False),
        sa.Column("target_account_id", sa.String(length=36), nullable=True),
        sa.Column("operation_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("message_code", sa.String(length=64), nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("error_provenance", sa.String(length=48), nullable=True),
        sa.Column("error_payload", sa.JSON(), nullable=True),
        sa.Column("limitations", sa.JSON(), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.tenant_id"],
            name=op.f("fk_operations_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("operation_id", name=op.f("pk_operations")),
        sa.UniqueConstraint("tenant_id", "operation_id", name="uq_operations_tenant_op"),
    )
    op.create_index("ix_operations_tenant_case", "operations", ["tenant_id", "case_id"], unique=False)

    op.create_table(
        "idempotency_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("operation_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("http_method", sa.String(length=16), nullable=False),
        sa.Column("route_path", sa.String(length=255), nullable=False),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("response_status_code", sa.Integer(), nullable=False),
        sa.Column("response_body", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "operation_id"],
            ["operations.tenant_id", "operations.operation_id"],
            name="fk_idempotency_tenant_op",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_idempotency_records")),
        sa.UniqueConstraint(
            "tenant_id",
            "idempotency_key",
            "http_method",
            "route_path",
            name="uq_idempotency_scope",
        ),
    )

    op.create_table(
        "session_revocation_watermarks",
        sa.Column("watermark_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("operation_id", sa.String(length=64), nullable=False),
        sa.Column("previous_cutoff_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cutoff_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("non_cae_residual_minutes", sa.Integer(), nullable=False),
        sa.Column("b2b_home_unaffected", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_watermark_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "operation_id"],
            ["operations.tenant_id", "operations.operation_id"],
            name="fk_watermark_tenant_op",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("watermark_id", name=op.f("pk_session_revocation_watermarks")),
    )
    op.create_index(
        "ix_watermarks_tenant_account_req",
        "session_revocation_watermarks",
        ["tenant_id", "account_id", "requested_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_watermarks_tenant_account_req", table_name="session_revocation_watermarks")
    op.drop_table("session_revocation_watermarks")
    op.drop_table("idempotency_records")
    op.drop_index("ix_operations_tenant_case", table_name="operations")
    op.drop_table("operations")
