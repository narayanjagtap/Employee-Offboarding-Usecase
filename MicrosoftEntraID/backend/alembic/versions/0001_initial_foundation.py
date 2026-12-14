"""DEV-01 initial Tier 0 foundation tables (tenants, capability_profiles, clocks, fixtures, faults).

Revision ID: 0001_initial_foundation
Revises:
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_foundation"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("primary_domain", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", name=op.f("pk_tenants")),
        sa.UniqueConstraint("primary_domain", name=op.f("uq_tenants_primary_domain")),
        sa.UniqueConstraint("slug", name=op.f("uq_tenants_slug")),
    )
    op.create_table(
        "tenant_capability_profiles",
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("pim_directory_roles", sa.Boolean(), nullable=False),
        sa.Column("sign_in_telemetry", sa.Boolean(), nullable=False),
        sa.Column("audit_read", sa.Boolean(), nullable=False),
        sa.Column("deleted_account_read", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_tenant_capability_profiles_tenant_id_tenants"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("tenant_id", name=op.f("pk_tenant_capability_profiles")),
    )
    op.create_table(
        "scenario_clocks",
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_id", sa.String(length=64), nullable=False),
        sa.Column("clock_mode", sa.String(length=16), nullable=False),
        sa.Column("logical_now", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_scenario_clocks_tenant_id_tenants"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("tenant_id", name=op.f("pk_scenario_clocks")),
    )
    op.create_table(
        "scenario_fixtures",
        sa.Column("fixture_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_id", sa.String(length=64), nullable=False),
        sa.Column("seed_version", sa.String(length=64), nullable=False),
        sa.Column("seeded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("active_lock", sa.Boolean(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_scenario_fixtures_tenant_id_tenants"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("fixture_id", name=op.f("pk_scenario_fixtures")),
        sa.UniqueConstraint("tenant_id", "scenario_id", name="uq_scenario_fixtures_tenant_scen"),
    )
    op.create_table(
        "fault_rules",
        sa.Column("rule_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("scenario_id", sa.String(length=64), nullable=False),
        sa.Column("operation_name", sa.String(length=64), nullable=False),
        sa.Column("target_account_id", sa.String(length=36), nullable=True),
        sa.Column("occurrence_no", sa.Integer(), nullable=False),
        sa.Column("trigger_count", sa.Integer(), nullable=False),
        sa.Column("fault_mode", sa.String(length=48), nullable=False),
        sa.Column("retry_after_seconds", sa.Integer(), nullable=True),
        sa.Column("delay_seconds", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_fault_rules_tenant_id_tenants"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("rule_id", name=op.f("pk_fault_rules")),
    )
    op.create_index("ix_fault_rules_lookup", "fault_rules", ["tenant_id", "operation_name", "is_active"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_fault_rules_lookup", table_name="fault_rules")
    op.drop_table("fault_rules")
    op.drop_table("scenario_fixtures")
    op.drop_table("scenario_clocks")
    op.drop_table("tenant_capability_profiles")
    op.drop_table("tenants")
