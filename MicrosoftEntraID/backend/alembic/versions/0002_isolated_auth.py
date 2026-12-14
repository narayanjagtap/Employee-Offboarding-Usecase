"""DEV-02 isolated authentication tables (simulator_clients, oauth_access_tokens).

Revision ID: 0002_isolated_auth
Revises: 0001_initial_foundation
Create Date: 2026-12-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_isolated_auth"
down_revision: Union[str, None] = "0001_initial_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "simulator_clients",
        sa.Column("client_pk", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("client_id", sa.String(length=96), nullable=False),
        sa.Column("secret_hash", sa.String(length=255), nullable=False),
        sa.Column("allowed_scopes", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.tenant_id"],
            name=op.f("fk_simulator_clients_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("client_pk", name=op.f("pk_simulator_clients")),
        sa.UniqueConstraint("client_id", name="uq_sim_clients_client_id"),
        sa.UniqueConstraint("tenant_id", "client_pk", name="uq_sim_clients_tenant_client_pk"),
    )
    op.create_index("ix_sim_clients_tenant_status", "simulator_clients", ["tenant_id", "status"], unique=False)

    op.create_table(
        "oauth_access_tokens",
        sa.Column("token_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("client_pk", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("granted_scopes", sa.JSON(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "client_pk"],
            ["simulator_clients.tenant_id", "simulator_clients.client_pk"],
            name="fk_oauth_tokens_tenant_client",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("token_id", name=op.f("pk_oauth_access_tokens")),
        sa.UniqueConstraint("token_hash", name="uq_oauth_tokens_hash"),
    )
    op.create_index("ix_oauth_tokens_tenant_expires", "oauth_access_tokens", ["tenant_id", "expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_oauth_tokens_tenant_expires", table_name="oauth_access_tokens")
    op.drop_table("oauth_access_tokens")
    op.drop_index("ix_sim_clients_tenant_status", table_name="simulator_clients")
    op.drop_table("simulator_clients")
