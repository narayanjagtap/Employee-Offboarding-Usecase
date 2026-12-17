"""Deterministic fixtures for group memberships, enterprise-app SSO assignments, and guest sponsors.

The data is kept as plain dictionaries so that both the ORM seeder (admin seed/reset) and the
0008 Alembic data migration (upgrade of an already-seeded running database) insert identical rows.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.groups_apps import (
    AppRoleAssignment,
    DirectoryGroup,
    EnterpriseApplication,
    GroupMembership,
    UserSponsor,
)
from app.models.identity import GuestIdentityMetadata, UserAccount, UserAlias

# Re-declared literals (not imported from fixture_service) so the migration has no circular import.
TENANT_CONTOSO_ID = "11111111-1111-1111-1111-111111111111"
RAHUL_ACCOUNT_ID = "87d349ed-0001-4000-8000-000000010482"
DECOY_ACCOUNT_ID = "87d349ed-0002-4000-8000-000000010483"
FIXTURE_CLOCK_NOW = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc)

NEW_RUNTIME_SCOPES = [
    "entra.groups.read",
    "entra.groups.write",
    "entra.app_assignments.read",
    "entra.app_assignments.write",
    "entra.sponsors.write",
]

PRIYA_ACCOUNT_ID = "87d349ed-0005-4000-8000-000000020002"
VENDOR_GUEST_ACCOUNT_ID = "87d349ed-0006-4000-8000-000000040001"

GROUP_IT_OPS_ADMINS_ID = "40000001-0001-4000-8000-000000000001"
GROUP_VPN_USERS_ID = "40000001-0002-4000-8000-000000000002"
GROUP_ITOPS_ALL_ID = "40000001-0003-4000-8000-000000000003"
GROUP_ALL_EMPLOYEES_DYNAMIC_ID = "40000001-0004-4000-8000-000000000004"

SP_SALESFORCE_ID = "50000001-0001-4000-8000-000000000001"
SP_AWS_ID = "50000001-0002-4000-8000-000000000002"
SP_SERVICENOW_ID = "50000001-0003-4000-8000-000000000003"

ASSIGN_RAHUL_SALESFORCE_ID = "ara-10482-salesforce"
ASSIGN_RAHUL_AWS_ID = "ara-10482-aws-identity-center"
ASSIGN_RAHUL_SERVICENOW_ID = "ara-10482-servicenow"
ASSIGN_DECOY_SERVICENOW_ID = "ara-10483-servicenow"

SPONSOR_LINK_VENDOR_RAHUL_ID = "60000001-0001-4000-8000-000000000001"

DEFAULT_ACCESS_ROLE_ID = "00000000-0000-0000-0000-000000000000"

_created = FIXTURE_CLOCK_NOW - timedelta(days=200)
_baseline_cutoff = FIXTURE_CLOCK_NOW - timedelta(days=5)

ACCOUNT_ROWS: list[dict] = [
    {
        "account_id": PRIYA_ACCOUNT_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "worker_id": "EMP-20002",
        "user_principal_name": "priya.nair@contoso.sim",
        "display_name": "Priya Nair",
        "mail": "priya.nair@contoso.sim",
        "user_type": "Member",
        "on_premises_sync_enabled": True,
        "on_premises_immutable_id": "imm-emp-20002-ad-guid==",
        "sign_in_allowed": True,
        "sign_in_sessions_valid_from": _baseline_cutoff,
        "lifecycle_state": "active",
        "version": 1,
    },
    {
        "account_id": VENDOR_GUEST_ACCOUNT_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "worker_id": "EXT-VENDOR-01",
        "user_principal_name": "vendor.consultant_fabrikam.com#EXT#@contoso.sim",
        "display_name": "Vendor Consultant (Fabrikam)",
        "mail": "vendor.consultant@fabrikam.com",
        "user_type": "Guest",
        "on_premises_sync_enabled": False,
        "on_premises_immutable_id": None,
        "sign_in_allowed": True,
        "sign_in_sessions_valid_from": _baseline_cutoff,
        "lifecycle_state": "active",
        "version": 1,
    },
]

ALIAS_ROWS: list[dict] = [
    {
        "alias_id": "70000001-0001-4000-8000-000000000001",
        "tenant_id": TENANT_CONTOSO_ID,
        "account_id": PRIYA_ACCOUNT_ID,
        "alias_type": "samAccountName",
        "alias_value": "pnair",
    },
    {
        "alias_id": "70000001-0002-4000-8000-000000000002",
        "tenant_id": TENANT_CONTOSO_ID,
        "account_id": VENDOR_GUEST_ACCOUNT_ID,
        "alias_type": "homeMail",
        "alias_value": "vendor.consultant@fabrikam.com",
    },
]

GUEST_META_ROWS: list[dict] = [
    {
        "account_id": VENDOR_GUEST_ACCOUNT_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "creation_type": "Invitation",
        "external_user_state": "Accepted",
        "external_state_changed_at": FIXTURE_CLOCK_NOW - timedelta(days=60),
        "sponsor_worker_id": "EMP-10482",
        "home_tenant_domain": "fabrikam.com",
    },
]

GROUP_ROWS: list[dict] = [
    {
        "group_id": GROUP_IT_OPS_ADMINS_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "display_name": "IT-Ops-Admins",
        "description": "Privileged IT Operations administrators (security group, assigned membership).",
        "group_types": [],
        "security_enabled": True,
        "mail_enabled": False,
        "membership_rule": None,
    },
    {
        "group_id": GROUP_VPN_USERS_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "display_name": "VPN-Users",
        "description": "Users allowed to connect to the corporate VPN (security group, assigned membership).",
        "group_types": [],
        "security_enabled": True,
        "mail_enabled": False,
        "membership_rule": None,
    },
    {
        "group_id": GROUP_ITOPS_ALL_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "display_name": "ITOps-All",
        "description": "IT Operations team Microsoft 365 group (Teams/SharePoint/mailbox).",
        "group_types": ["Unified"],
        "security_enabled": False,
        "mail_enabled": True,
        "membership_rule": None,
    },
    {
        "group_id": GROUP_ALL_EMPLOYEES_DYNAMIC_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "display_name": "All-Employees-Dynamic",
        "description": "Dynamic security group of all member employees.",
        "group_types": ["DynamicMembership"],
        "security_enabled": True,
        "mail_enabled": False,
        "membership_rule": '(user.userType -eq "Member") -and (user.employeeId -startsWith "EMP-")',
    },
]

_m_added = FIXTURE_CLOCK_NOW - timedelta(days=180)

MEMBERSHIP_ROWS: list[dict] = [
    {"membership_id": "41000001-0001-4000-8000-000000000001", "group_id": GROUP_IT_OPS_ADMINS_ID, "account_id": RAHUL_ACCOUNT_ID},
    {"membership_id": "41000001-0002-4000-8000-000000000002", "group_id": GROUP_VPN_USERS_ID, "account_id": RAHUL_ACCOUNT_ID},
    {"membership_id": "41000001-0003-4000-8000-000000000003", "group_id": GROUP_ITOPS_ALL_ID, "account_id": RAHUL_ACCOUNT_ID},
    {"membership_id": "41000001-0004-4000-8000-000000000004", "group_id": GROUP_ALL_EMPLOYEES_DYNAMIC_ID, "account_id": RAHUL_ACCOUNT_ID},
    {"membership_id": "41000002-0001-4000-8000-000000000001", "group_id": GROUP_VPN_USERS_ID, "account_id": DECOY_ACCOUNT_ID},
    {"membership_id": "41000002-0002-4000-8000-000000000002", "group_id": GROUP_ALL_EMPLOYEES_DYNAMIC_ID, "account_id": DECOY_ACCOUNT_ID},
    {"membership_id": "41000003-0001-4000-8000-000000000001", "group_id": GROUP_ITOPS_ALL_ID, "account_id": PRIYA_ACCOUNT_ID},
    {"membership_id": "41000003-0002-4000-8000-000000000002", "group_id": GROUP_ALL_EMPLOYEES_DYNAMIC_ID, "account_id": PRIYA_ACCOUNT_ID},
]
for _m in MEMBERSHIP_ROWS:
    _m.update(
        {
            "tenant_id": TENANT_CONTOSO_ID,
            "status": "Active",
            "added_at": _m_added,
            "effective_at": _m_added,
            "removed_at": None,
        }
    )

APP_ROWS: list[dict] = [
    {
        "service_principal_id": SP_SALESFORCE_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "app_id": "5f0a1b2c-0001-4000-8000-0000000005fd",
        "display_name": "Salesforce (SSO)",
        "sso_mode": "saml",
        "provisioning_enabled": False,
    },
    {
        "service_principal_id": SP_AWS_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "app_id": "5f0a1b2c-0002-4000-8000-0000000000a5",
        "display_name": "AWS IAM Identity Center (SSO)",
        "sso_mode": "saml",
        "provisioning_enabled": False,
    },
    {
        "service_principal_id": SP_SERVICENOW_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "app_id": "5f0a1b2c-0003-4000-8000-0000000000e0",
        "display_name": "ServiceNow (SSO)",
        "sso_mode": "saml",
        "provisioning_enabled": False,
    },
]

APP_ASSIGNMENT_ROWS: list[dict] = [
    {"assignment_id": ASSIGN_RAHUL_SALESFORCE_ID, "account_id": RAHUL_ACCOUNT_ID, "service_principal_id": SP_SALESFORCE_ID},
    {"assignment_id": ASSIGN_RAHUL_AWS_ID, "account_id": RAHUL_ACCOUNT_ID, "service_principal_id": SP_AWS_ID},
    {"assignment_id": ASSIGN_RAHUL_SERVICENOW_ID, "account_id": RAHUL_ACCOUNT_ID, "service_principal_id": SP_SERVICENOW_ID},
    {"assignment_id": ASSIGN_DECOY_SERVICENOW_ID, "account_id": DECOY_ACCOUNT_ID, "service_principal_id": SP_SERVICENOW_ID},
]
for _a in APP_ASSIGNMENT_ROWS:
    _a.update(
        {
            "tenant_id": TENANT_CONTOSO_ID,
            "app_role_id": DEFAULT_ACCESS_ROLE_ID,
            "app_role_display_name": "Default Access",
            "status": "Active",
            "created_at": _created,
            "effective_at": _created,
            "removed_at": None,
        }
    )

SPONSOR_ROWS: list[dict] = [
    {
        "sponsor_link_id": SPONSOR_LINK_VENDOR_RAHUL_ID,
        "tenant_id": TENANT_CONTOSO_ID,
        "account_id": VENDOR_GUEST_ACCOUNT_ID,
        "sponsor_account_id": RAHUL_ACCOUNT_ID,
        "status": "Active",
        "added_at": FIXTURE_CLOCK_NOW - timedelta(days=60),
        "removed_at": None,
    },
]


def seed_groups_apps_sponsors_fixtures(db: Session) -> dict[str, object]:
    """Seed Priya (successor), vendor guest sponsored by Rahul, groups, memberships, and SSO app assignments."""
    db.add_all([UserAccount(**row) for row in ACCOUNT_ROWS])
    db.flush()
    db.add_all([UserAlias(**row) for row in ALIAS_ROWS])
    db.add_all([GuestIdentityMetadata(**row) for row in GUEST_META_ROWS])
    db.add_all([DirectoryGroup(**row) for row in GROUP_ROWS])
    db.add_all([EnterpriseApplication(**row) for row in APP_ROWS])
    db.flush()
    db.add_all([GroupMembership(**row) for row in MEMBERSHIP_ROWS])
    db.add_all([AppRoleAssignment(**row) for row in APP_ASSIGNMENT_ROWS])
    db.add_all([UserSponsor(**row) for row in SPONSOR_ROWS])
    db.flush()
    return {
        "successor_account_id": PRIYA_ACCOUNT_ID,
        "vendor_guest_account_id": VENDOR_GUEST_ACCOUNT_ID,
        "groups": {g["display_name"]: g["group_id"] for g in GROUP_ROWS},
        "app_assignments": [a["assignment_id"] for a in APP_ASSIGNMENT_ROWS],
    }
