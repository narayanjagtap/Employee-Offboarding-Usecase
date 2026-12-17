"""outbound completion webhook + SupportFlo case id on audit (additive only)

Adds nullable columns and new tables; no existing column or row is changed, so a populated
database upgrades in place.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15 10:00:00
"""
from alembic import op
import sqlalchemy as sa
import app.core.database


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # plain ALTER TABLE ... ADD COLUMN (no table rebuild): safe on a populated SQLite / PostgreSQL database
    op.add_column('clearance_cases', sa.Column('callback_url', sa.String(length=500), nullable=True))
    op.add_column('audit_events', sa.Column('supportflo_case_id', sa.String(length=64), nullable=True))
    op.create_index('ix_audit_events_supportflo_case_id', 'audit_events', ['supportflo_case_id'], unique=False)

    op.create_table('outbound_webhook_events',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('tenant_id', sa.String(length=64), nullable=False),
    sa.Column('case_pk', sa.String(length=64), nullable=False),
    sa.Column('event_id', sa.String(length=64), nullable=False),
    sa.Column('event_version', sa.Integer(), nullable=False),
    sa.Column('state', sa.String(length=64), nullable=False),
    sa.Column('case_status', sa.String(length=64), nullable=False),
    sa.Column('callback_url', sa.String(length=500), nullable=False),
    sa.Column('payload_json', sa.Text(), nullable=False),
    sa.Column('signature_status', sa.String(length=64), nullable=False),
    sa.Column('delivery_status', sa.String(length=64), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('last_http_status', sa.Integer(), nullable=True),
    sa.Column('created_at', app.core.database.UTCDateTime(), nullable=False),
    sa.Column('last_attempt_at', app.core.database.UTCDateTime(), nullable=True),
    sa.ForeignKeyConstraint(['case_pk'], ['clearance_cases.id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('event_id')
    )
    with op.batch_alter_table('outbound_webhook_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_outbound_webhook_events_case_pk'), ['case_pk'], unique=False)
        batch_op.create_index(batch_op.f('ix_outbound_webhook_events_tenant_id'), ['tenant_id'], unique=False)

    op.create_table('outbound_webhook_attempts',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('tenant_id', sa.String(length=64), nullable=False),
    sa.Column('event_pk', sa.String(length=64), nullable=False),
    sa.Column('attempt_no', sa.Integer(), nullable=False),
    sa.Column('outcome', sa.String(length=64), nullable=False),
    sa.Column('http_status', sa.Integer(), nullable=True),
    sa.Column('error', sa.String(length=255), nullable=True),
    sa.Column('fault_mode', sa.String(length=64), nullable=True),
    sa.Column('attempted_at', app.core.database.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['event_pk'], ['outbound_webhook_events.id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('outbound_webhook_attempts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_outbound_webhook_attempts_event_pk'), ['event_pk'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('outbound_webhook_attempts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_outbound_webhook_attempts_event_pk'))
    op.drop_table('outbound_webhook_attempts')
    with op.batch_alter_table('outbound_webhook_events', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_outbound_webhook_events_tenant_id'))
        batch_op.drop_index(batch_op.f('ix_outbound_webhook_events_case_pk'))
    op.drop_table('outbound_webhook_events')
    with op.batch_alter_table('audit_events', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_audit_events_supportflo_case_id'))
        batch_op.drop_column('supportflo_case_id')
    with op.batch_alter_table('clearance_cases', schema=None) as batch_op:
        batch_op.drop_column('callback_url')
