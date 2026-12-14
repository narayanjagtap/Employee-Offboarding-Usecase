"""DEV-08 audit_events and sign_in_telemetry_events tables.

Revision ID: 0007_audit_telemetry
Revises: 0006_mfa_exceptions
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_audit_telemetry"
down_revision: Union[str, None] = "0006_mfa_exceptions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_events",
        sa.Column("audit_event_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("actor_client_id", sa.String(length=96), nullable=True),
        sa.Column("case_id", sa.String(length=128), nullable=True),
        sa.Column("execution_id", sa.String(length=128), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("operation_id", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("activity_name", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=48), nullable=False),
        sa.Column("target_id", sa.String(length=64), nullable=False),
        sa.Column("result", sa.String(length=32), nullable=False),
        sa.Column("result_reason", sa.Text(), nullable=True),
        sa.Column("policy_decision_ref", sa.String(length=128), nullable=True),
        sa.Column("error_provenance", sa.String(length=48), nullable=True),
        sa.Column("before_state", sa.JSON(), nullable=True),
        sa.Column("after_state", sa.JSON(), nullable=True),
        sa.Column("scenario_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.tenant_id"],
            name=op.f("fk_audit_events_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("audit_event_id", name=op.f("pk_audit_events")),
    )
    op.create_index("ix_audit_events_tenant_scenario_ts", "audit_events", ["tenant_id", "scenario_timestamp"], unique=False)

    op.create_table(
        "sign_in_telemetry_events",
        sa.Column("signin_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("principal_name_logged", sa.String(length=255), nullable=False),
        sa.Column("app_display_name", sa.String(length=128), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=False),
        sa.Column("status_error_code", sa.Integer(), nullable=False),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_sign_ins_tenant_account",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("signin_id", name=op.f("pk_sign_in_telemetry_events")),
    )
    op.create_index(
        "ix_sign_ins_tenant_account_ts",
        "sign_in_telemetry_events",
        ["tenant_id", "account_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_sign_ins_tenant_account_ts", table_name="sign_in_telemetry_events")
    op.drop_table("sign_in_telemetry_events")
    op.drop_index("ix_audit_events_tenant_scenario_ts", table_name="audit_events")
    op.drop_table("audit_events")
