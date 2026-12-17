"""Group memberships, enterprise-app role assignments (SSO), and user sponsors.

Additive only: creates 5 new tables. If the database already holds the seeded Contoso scenario
(Rahul EMP-10482 present), the same deterministic fixture rows that admin seed/reset creates are
inserted, and the 5 new runtime scopes are appended to the seeded simulator clients. No existing
row is updated except the allowed_scopes list of sf-contoso-client / sf-fabrikam-client.

Revision ID: 0008_groups_apps_sponsors
Revises: 0007_audit_telemetry
Create Date: 2026-12-15
"""

import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_groups_apps_sponsors"
down_revision: Union[str, None] = "0007_audit_telemetry"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEEDED_CLIENT_IDS = ("sf-contoso-client", "sf-fabrikam-client")


def _create_tables() -> None:
    op.create_table(
        "directory_groups",
        sa.Column("group_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("group_types", sa.JSON(), nullable=False),
        sa.Column("security_enabled", sa.Boolean(), nullable=False),
        sa.Column("mail_enabled", sa.Boolean(), nullable=False),
        sa.Column("membership_rule", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.tenant_id"], name=op.f("fk_directory_groups_tenant_id_tenants"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("group_id", name=op.f("pk_directory_groups")),
        sa.UniqueConstraint("tenant_id", "group_id", name="uq_directory_groups_tenant_group"),
        sa.UniqueConstraint("tenant_id", "display_name", name="uq_directory_groups_tenant_name"),
    )

    op.create_table(
        "group_memberships",
        sa.Column("membership_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("group_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_group_members_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "group_id"],
            ["directory_groups.tenant_id", "directory_groups.group_id"],
            name="fk_group_members_tenant_group",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("membership_id", name=op.f("pk_group_memberships")),
        sa.UniqueConstraint("tenant_id", "group_id", "account_id", name="uq_group_members_tenant_group_account"),
    )
    op.create_index("ix_group_members_lookup", "group_memberships", ["tenant_id", "account_id", "status"], unique=False)

    op.create_table(
        "enterprise_applications",
        sa.Column("service_principal_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("app_id", sa.String(length=36), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("sso_mode", sa.String(length=32), nullable=False),
        sa.Column("provisioning_enabled", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.tenant_id"],
            name=op.f("fk_enterprise_applications_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("service_principal_id", name=op.f("pk_enterprise_applications")),
        sa.UniqueConstraint("tenant_id", "service_principal_id", name="uq_enterprise_apps_tenant_sp"),
    )

    op.create_table(
        "app_role_assignments",
        sa.Column("assignment_id", sa.String(length=64), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("service_principal_id", sa.String(length=36), nullable=False),
        sa.Column("app_role_id", sa.String(length=36), nullable=False),
        sa.Column("app_role_display_name", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_app_assign_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "service_principal_id"],
            ["enterprise_applications.tenant_id", "enterprise_applications.service_principal_id"],
            name="fk_app_assign_tenant_sp",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("assignment_id", name=op.f("pk_app_role_assignments")),
        sa.UniqueConstraint("tenant_id", "assignment_id", name="uq_app_assign_tenant_id"),
    )
    op.create_index("ix_app_assign_lookup", "app_role_assignments", ["tenant_id", "account_id", "status"], unique=False)

    op.create_table(
        "user_sponsors",
        sa.Column("sponsor_link_id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("account_id", sa.String(length=36), nullable=False),
        sa.Column("sponsor_account_id", sa.String(length=36), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_user_sponsors_tenant_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "sponsor_account_id"],
            ["user_accounts.tenant_id", "user_accounts.account_id"],
            name="fk_user_sponsors_tenant_sponsor",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("sponsor_link_id", name=op.f("pk_user_sponsors")),
    )
    op.create_index("ix_user_sponsors_account", "user_sponsors", ["tenant_id", "account_id", "status"], unique=False)
    op.create_index("ix_user_sponsors_sponsor", "user_sponsors", ["tenant_id", "sponsor_account_id", "status"], unique=False)


def _table(name: str, rows: list[dict]) -> sa.TableClause:
    """Lightweight Core table clause typed from the fixture dict keys (datetimes/JSON bound correctly)."""
    sample = rows[0]
    cols = []
    for key, val in sample.items():
        if key in ("group_types",):
            cols.append(sa.column(key, sa.JSON()))
        elif key.endswith("_at") or key.endswith("_from"):
            cols.append(sa.column(key, sa.DateTime(timezone=True)))
        else:
            cols.append(sa.column(key))
    return sa.table(name, *cols)


def _insert_missing(bind, name: str, pk: str, rows: list[dict]) -> None:
    tbl = _table(name, rows)
    for row in rows:
        exists = bind.execute(sa.text(f"SELECT 1 FROM {name} WHERE {pk} = :pk"), {"pk": row[pk]}).first()
        if exists is None:
            bind.execute(tbl.insert().values(**row))


def _seed_existing_scenario() -> None:
    from app.domains import fixture_groups_apps as fx

    bind = op.get_bind()
    rahul = bind.execute(
        sa.text("SELECT 1 FROM user_accounts WHERE account_id = :a AND tenant_id = :t"),
        {"a": fx.RAHUL_ACCOUNT_ID, "t": fx.TENANT_CONTOSO_ID},
    ).first()
    if rahul is not None:
        upn_taken = {
            r[0].lower()
            for r in bind.execute(
                sa.text("SELECT user_principal_name FROM user_accounts WHERE tenant_id = :t AND lifecycle_state = 'active'"),
                {"t": fx.TENANT_CONTOSO_ID},
            )
        }
        new_accounts = [
            a
            for a in fx.ACCOUNT_ROWS
            if a["user_principal_name"].lower() not in upn_taken
        ]
        if new_accounts:
            _insert_missing(bind, "user_accounts", "account_id", new_accounts)
        account_ids = {
            r[0] for r in bind.execute(sa.text("SELECT account_id FROM user_accounts WHERE tenant_id = :t"), {"t": fx.TENANT_CONTOSO_ID})
        }
        _insert_missing(bind, "user_aliases", "alias_id", [r for r in fx.ALIAS_ROWS if r["account_id"] in account_ids])
        _insert_missing(
            bind, "guest_identity_metadata", "account_id", [r for r in fx.GUEST_META_ROWS if r["account_id"] in account_ids]
        )
        _insert_missing(bind, "directory_groups", "group_id", fx.GROUP_ROWS)
        _insert_missing(bind, "enterprise_applications", "service_principal_id", fx.APP_ROWS)
        _insert_missing(
            bind, "group_memberships", "membership_id", [r for r in fx.MEMBERSHIP_ROWS if r["account_id"] in account_ids]
        )
        _insert_missing(
            bind, "app_role_assignments", "assignment_id", [r for r in fx.APP_ASSIGNMENT_ROWS if r["account_id"] in account_ids]
        )
        _insert_missing(
            bind,
            "user_sponsors",
            "sponsor_link_id",
            [r for r in fx.SPONSOR_ROWS if r["account_id"] in account_ids and r["sponsor_account_id"] in account_ids],
        )

    # Grant the new runtime scopes to the seeded clients so existing credentials / the shared demo token work.
    for client_pk, raw_scopes in bind.execute(
        sa.text("SELECT client_pk, allowed_scopes FROM simulator_clients WHERE client_id IN :ids").bindparams(
            sa.bindparam("ids", expanding=True)
        ),
        {"ids": list(SEEDED_CLIENT_IDS)},
    ):
        scopes = json.loads(raw_scopes) if isinstance(raw_scopes, str) else list(raw_scopes or [])
        merged = scopes + [s for s in fx.NEW_RUNTIME_SCOPES if s not in scopes]
        if merged != scopes:
            bind.execute(
                sa.text("UPDATE simulator_clients SET allowed_scopes = :s WHERE client_pk = :pk"),
                {"s": json.dumps(merged), "pk": client_pk},
            )


def upgrade() -> None:
    _create_tables()
    _seed_existing_scenario()


def downgrade() -> None:
    from app.domains import fixture_groups_apps as fx

    op.drop_index("ix_user_sponsors_sponsor", table_name="user_sponsors")
    op.drop_index("ix_user_sponsors_account", table_name="user_sponsors")
    op.drop_table("user_sponsors")
    op.drop_index("ix_app_assign_lookup", table_name="app_role_assignments")
    op.drop_table("app_role_assignments")
    op.drop_table("enterprise_applications")
    op.drop_index("ix_group_members_lookup", table_name="group_memberships")
    op.drop_table("group_memberships")
    op.drop_table("directory_groups")

    bind = op.get_bind()
    ids = [a["account_id"] for a in fx.ACCOUNT_ROWS]
    for acc_id in ids:
        bind.execute(sa.text("DELETE FROM guest_identity_metadata WHERE account_id = :a"), {"a": acc_id})
        bind.execute(sa.text("DELETE FROM user_aliases WHERE account_id = :a"), {"a": acc_id})
        bind.execute(sa.text("DELETE FROM user_accounts WHERE account_id = :a"), {"a": acc_id})
    for client_pk, raw_scopes in bind.execute(sa.text("SELECT client_pk, allowed_scopes FROM simulator_clients")).fetchall():
        scopes = json.loads(raw_scopes) if isinstance(raw_scopes, str) else list(raw_scopes or [])
        kept = [s for s in scopes if s not in fx.NEW_RUNTIME_SCOPES]
        if kept != scopes:
            bind.execute(
                sa.text("UPDATE simulator_clients SET allowed_scopes = :s WHERE client_pk = :pk"),
                {"s": json.dumps(kept), "pk": client_pk},
            )
