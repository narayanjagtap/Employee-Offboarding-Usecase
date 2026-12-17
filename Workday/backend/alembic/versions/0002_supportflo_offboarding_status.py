"""SupportFlo Demo V1: additive offboarding status table

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'supportflo_offboarding_status',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('tenant_id', sa.BigInteger(), nullable=False),
        sa.Column('exit_id', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=24), nullable=False),
        sa.Column('ticket_number', sa.String(length=64), nullable=True),
        sa.Column('note', sa.String(length=500), nullable=True),
        sa.Column('updated_by', sa.String(length=128), nullable=False),
        sa.Column('logical_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('recorded_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tenant_id', 'exit_id'),
    )
    op.create_index('ix_supportflo_offboarding_status_tenant_id', 'supportflo_offboarding_status', ['tenant_id'])


def downgrade() -> None:
    op.drop_index('ix_supportflo_offboarding_status_tenant_id', table_name='supportflo_offboarding_status')
    op.drop_table('supportflo_offboarding_status')
