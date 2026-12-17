"""Deterministic fixture seeding for Contoso enterprise offboarding scenarios."""

from datetime import datetime, timedelta, timezone
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.domains.auth_service import register_client
from app.domains.fixture_groups_apps import NEW_RUNTIME_SCOPES, seed_groups_apps_sponsors_fixtures
from app.models.audit import AuditEvent, SignInTelemetryEvent
from app.models.foundation import (
    ScenarioClock,
    ScenarioFixture,
    Tenant,
    TenantCapabilityProfile,
)
from app.models.identity import GuestIdentityMetadata, UserAccount, UserAlias
from app.models.mfa import AuthenticationMethod
from app.models.roles_pim import (
    ActivePimAssignment,
    DirectoryRoleDefinition,
    EligiblePimAssignment,
    StandingRoleAssignment,
)

ALL_RUNTIME_SCOPES = [
    "entra.accounts.read",
    "entra.accounts.disable",
    "entra.sessions.revoke",
    "entra.entitlements.read",
    "entra.pim_roles.revoke",
    "entra.auth_methods.read",
    "entra.auth_methods.delete",
    "entra.audit.read",
    "entra.signins.read",
    "entra.operations.read",
    # Added by 0008 (groups, enterprise-app SSO assignments, sponsors).
    *NEW_RUNTIME_SCOPES,
]

TENANT_CONTOSO_ID = "11111111-1111-1111-1111-111111111111"
TENANT_FABRIKAM_ID = "22222222-2222-2222-2222-222222222222"

RAHUL_ACCOUNT_ID = "87d349ed-0001-4000-8000-000000010482"
DECOY_ACCOUNT_ID = "87d349ed-0002-4000-8000-000000010483"
GUEST_ACCOUNT_ID = "87d349ed-0003-4000-8000-000000020482"
SOFT_DELETED_ACCOUNT_ID = "87d349ed-0004-4000-8000-000000030999"
FABRIKAM_ACCOUNT_ID = "99d349ed-0001-4000-8000-000000090001"

DEFAULT_CLOCK_NOW = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc)


def seed_base_tenants_and_identities(db: Session, *, scenario_id: str = "default") -> dict[str, object]:
    """Reset synthetic tenants & seed deterministic Contoso + Fabrikam identity fixtures."""
    # Clear existing seeded tenants cleanly via cascade.
    db.execute(delete(Tenant).where(Tenant.tenant_id.in_([TENANT_CONTOSO_ID, TENANT_FABRIKAM_ID])))
    db.flush()

    contoso = Tenant(
        tenant_id=TENANT_CONTOSO_ID,
        slug="demo-enterprise",
        display_name="Contoso Enterprise Demo",
        primary_domain="contoso.sim",
        status="active",
    )
    fabrikam = Tenant(
        tenant_id=TENANT_FABRIKAM_ID,
        slug="fabrikam-isolated",
        display_name="Fabrikam Isolated Tenant",
        primary_domain="fabrikam.sim",
        status="active",
    )
    db.add_all([contoso, fabrikam])
    db.flush()

    db.add_all(
        [
            TenantCapabilityProfile(
                tenant_id=TENANT_CONTOSO_ID,
                pim_directory_roles=True,
                sign_in_telemetry=True,
                audit_read=True,
                deleted_account_read=True,
            ),
            TenantCapabilityProfile(
                tenant_id=TENANT_FABRIKAM_ID,
                pim_directory_roles=True,
                sign_in_telemetry=True,
                audit_read=True,
                deleted_account_read=True,
            ),
            ScenarioClock(
                tenant_id=TENANT_CONTOSO_ID,
                scenario_id=scenario_id,
                clock_mode="scenario",
                logical_now=DEFAULT_CLOCK_NOW,
            ),
            ScenarioClock(
                tenant_id=TENANT_FABRIKAM_ID,
                scenario_id=scenario_id,
                clock_mode="scenario",
                logical_now=DEFAULT_CLOCK_NOW,
            ),
            ScenarioFixture(
                fixture_id=str(uuid.uuid4()),
                tenant_id=TENANT_CONTOSO_ID,
                scenario_id=scenario_id,
                seed_version="rahul-mehta-v1",
                active_lock=False,
                metadata_json={"flagship_worker_id": "EMP-10482", "decoy_worker_id": "EMP-10483"},
            ),
        ]
    )

    register_client(
        db,
        tenant_id=TENANT_CONTOSO_ID,
        client_id="sf-contoso-client",
        raw_secret="simsec-contoso-dev-001",
        allowed_scopes=ALL_RUNTIME_SCOPES,
    )
    register_client(
        db,
        tenant_id=TENANT_FABRIKAM_ID,
        client_id="sf-fabrikam-client",
        raw_secret="simsec-fabrikam-dev-002",
        allowed_scopes=ALL_RUNTIME_SCOPES,
    )

    baseline_cutoff = DEFAULT_CLOCK_NOW - timedelta(days=5)

    rahul = UserAccount(
        account_id=RAHUL_ACCOUNT_ID,
        tenant_id=TENANT_CONTOSO_ID,
        worker_id="EMP-10482",
        user_principal_name="rahul.mehta@contoso.sim",
        display_name="Rahul Mehta",
        mail="rahul.mehta@contoso.sim",
        user_type="Member",
        on_premises_sync_enabled=True,
        on_premises_immutable_id="imm-emp-10482-ad-guid==",
        sign_in_allowed=True,
        sign_in_sessions_valid_from=baseline_cutoff,
        lifecycle_state="active",
        version=1,
    )
    decoy = UserAccount(
        account_id=DECOY_ACCOUNT_ID,
        tenant_id=TENANT_CONTOSO_ID,
        worker_id="EMP-10483",
        user_principal_name="rahul.mehta2@contoso.sim",
        display_name="Rahul S. Mehta",
        mail="rahul.s.mehta@contoso.sim",
        user_type="Member",
        on_premises_sync_enabled=False,
        on_premises_immutable_id=None,
        sign_in_allowed=True,
        sign_in_sessions_valid_from=baseline_cutoff,
        lifecycle_state="active",
        version=1,
    )
    guest = UserAccount(
        account_id=GUEST_ACCOUNT_ID,
        tenant_id=TENANT_CONTOSO_ID,
        worker_id="EMP-10482",
        user_principal_name="rahul.mehta_partner.com#EXT#@contoso.sim",
        display_name="Rahul Mehta (External Partner)",
        mail="rahul.mehta@partner.com",
        user_type="Guest",
        on_premises_sync_enabled=False,
        on_premises_immutable_id=None,
        sign_in_allowed=True,
        sign_in_sessions_valid_from=baseline_cutoff,
        lifecycle_state="active",
        version=1,
    )
    soft_deleted = UserAccount(
        account_id=SOFT_DELETED_ACCOUNT_ID,
        tenant_id=TENANT_CONTOSO_ID,
        worker_id="EMP-10999",
        user_principal_name="former.contractor@contoso.sim",
        display_name="Former Contractor",
        mail="former.contractor@contoso.sim",
        user_type="Member",
        on_premises_sync_enabled=False,
        on_premises_immutable_id=None,
        sign_in_allowed=False,
        sign_in_sessions_valid_from=baseline_cutoff,
        lifecycle_state="soft_deleted",
        deleted_at=DEFAULT_CLOCK_NOW - timedelta(days=3),
        version=2,
    )
    fabrikam_user = UserAccount(
        account_id=FABRIKAM_ACCOUNT_ID,
        tenant_id=TENANT_FABRIKAM_ID,
        worker_id="EMP-10482",
        user_principal_name="rahul.mehta@fabrikam.sim",
        display_name="Rahul Mehta (Fabrikam)",
        mail="rahul.mehta@fabrikam.sim",
        user_type="Member",
        on_premises_sync_enabled=False,
        sign_in_allowed=True,
        sign_in_sessions_valid_from=baseline_cutoff,
        lifecycle_state="active",
        version=1,
    )

    db.add_all([rahul, decoy, guest, soft_deleted, fabrikam_user])
    db.flush()

    db.add_all(
        [
            UserAlias(tenant_id=TENANT_CONTOSO_ID, account_id=RAHUL_ACCOUNT_ID, alias_type="samAccountName", alias_value="rmehta"),
            UserAlias(tenant_id=TENANT_CONTOSO_ID, account_id=RAHUL_ACCOUNT_ID, alias_type="altMail", alias_value="r.mehta@contoso.sim"),
            UserAlias(tenant_id=TENANT_CONTOSO_ID, account_id=DECOY_ACCOUNT_ID, alias_type="samAccountName", alias_value="rsmehta"),
            UserAlias(tenant_id=TENANT_CONTOSO_ID, account_id=GUEST_ACCOUNT_ID, alias_type="homeMail", alias_value="rahul.mehta@partner.com"),
            GuestIdentityMetadata(
                account_id=GUEST_ACCOUNT_ID,
                tenant_id=TENANT_CONTOSO_ID,
                creation_type="Invitation",
                external_user_state="Accepted",
                external_state_changed_at=DEFAULT_CLOCK_NOW - timedelta(days=90),
                sponsor_worker_id="EMP-10482",
                home_tenant_domain="partner.com",
            ),
        ]
    )
    db.flush()

    return {
        "contoso_tenant_id": TENANT_CONTOSO_ID,
        "fabrikam_tenant_id": TENANT_FABRIKAM_ID,
        "rahul_account_id": RAHUL_ACCOUNT_ID,
        "decoy_account_id": DECOY_ACCOUNT_ID,
        "guest_account_id": GUEST_ACCOUNT_ID,
        "soft_deleted_account_id": SOFT_DELETED_ACCOUNT_ID,
        "fabrikam_account_id": FABRIKAM_ACCOUNT_ID,
    }


ROLE_USER_ADMIN_ID = "fe930be7-5e62-47db-91af-98c3a49a38b1"
ROLE_GLOBAL_ADMIN_ID = "62e90394-69f5-4237-9190-012177145e10"
ROLE_SEC_ADMIN_ID = "194ae4cb-b126-40b2-bd5b-6091b380977d"
ROLE_PRIV_ROLE_ADMIN_ID = "e8611ab8-c189-46e8-94e1-60213ab1f814"

STANDING_USER_ADMIN_ID = "10000001-0001-4000-8000-000000000001"
STANDING_GROUP_PRIV_ID = "10000001-0002-4000-8000-000000000002"
ACTIVE_PIM_SEC_ADMIN_ID = "20000001-0001-4000-8000-000000000001"
ELIGIBLE_PIM_GLOBAL_ADMIN_ID = "30000001-0001-4000-8000-000000000001"
DECOY_STANDING_ROLE_ID = "10000002-0001-4000-8000-000000000001"


def seed_roles_and_pim_fixtures(db: Session) -> dict[str, str]:
    """Seed Contoso built-in directory roles + Rahul Member direct, group, active PIM, and eligible PIM grants."""
    db.add_all(
        [
            DirectoryRoleDefinition(
                role_definition_id=ROLE_USER_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                display_name="User Administrator",
                template_id="fe930be7-5e62-47db-91af-98c3a49a38b1",
                is_builtin=True,
                is_enabled=True,
                is_privileged=True,
            ),
            DirectoryRoleDefinition(
                role_definition_id=ROLE_GLOBAL_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                display_name="Global Administrator",
                template_id="62e90394-69f5-4237-9190-012177145e10",
                is_builtin=True,
                is_enabled=True,
                is_privileged=True,
            ),
            DirectoryRoleDefinition(
                role_definition_id=ROLE_SEC_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                display_name="Security Administrator",
                template_id="194ae4cb-b126-40b2-bd5b-6091b380977d",
                is_builtin=True,
                is_enabled=True,
                is_privileged=True,
            ),
            DirectoryRoleDefinition(
                role_definition_id=ROLE_PRIV_ROLE_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                display_name="Privileged Role Administrator",
                template_id="e8611ab8-c189-46e8-94e1-60213ab1f814",
                is_builtin=True,
                is_enabled=True,
                is_privileged=True,
            ),
        ]
    )
    db.flush()

    start_past = DEFAULT_CLOCK_NOW - timedelta(days=30)
    end_future = DEFAULT_CLOCK_NOW + timedelta(days=180)
    active_end = DEFAULT_CLOCK_NOW + timedelta(hours=4)

    db.add_all(
        [
            StandingRoleAssignment(
                assignment_id=STANDING_USER_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                role_definition_id=ROLE_USER_ADMIN_ID,
                directory_scope_id="/",
                member_type="Direct",
                status="Active",
                effective_at=start_past,
            ),
            StandingRoleAssignment(
                assignment_id=STANDING_GROUP_PRIV_ID,
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                role_definition_id=ROLE_PRIV_ROLE_ADMIN_ID,
                directory_scope_id="/",
                member_type="Group",
                status="Active",
                effective_at=start_past,
            ),
            StandingRoleAssignment(
                assignment_id=DECOY_STANDING_ROLE_ID,
                tenant_id=TENANT_CONTOSO_ID,
                account_id=DECOY_ACCOUNT_ID,
                role_definition_id=ROLE_USER_ADMIN_ID,
                directory_scope_id="/",
                member_type="Direct",
                status="Active",
                effective_at=start_past,
            ),
            ActivePimAssignment(
                active_assignment_id=ACTIVE_PIM_SEC_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                role_definition_id=ROLE_SEC_ADMIN_ID,
                directory_scope_id="/",
                assignment_type="Activated",
                member_type="Direct",
                start_at=DEFAULT_CLOCK_NOW - timedelta(hours=2),
                end_at=active_end,
                status="Active",
                effective_at=start_past,
            ),
            EligiblePimAssignment(
                eligible_assignment_id=ELIGIBLE_PIM_GLOBAL_ADMIN_ID,
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                role_definition_id=ROLE_GLOBAL_ADMIN_ID,
                directory_scope_id="/",
                member_type="Direct",
                start_at=start_past,
                end_at=end_future,
                status="Eligible",
                effective_at=start_past,
            ),
        ]
    )
    db.flush()

    return {
        "standing_direct": STANDING_USER_ADMIN_ID,
        "standing_group": STANDING_GROUP_PRIV_ID,
        "active_pim": ACTIVE_PIM_SEC_ADMIN_ID,
        "eligible_pim": ELIGIBLE_PIM_GLOBAL_ADMIN_ID,
        "decoy_standing": DECOY_STANDING_ROLE_ID,
    }


PHONE_MOBILE_METHOD_ID = "3179e48a-750b-4051-897c-87b9720928f7"
PHONE_ALT_MOBILE_METHOD_ID = "b6332ec1-7057-4abe-9331-3d72feddfe41"
PHONE_OFFICE_METHOD_ID = "e37fc753-ff3b-4958-9484-eaa9425c82bc"
EMAIL_METHOD_ID = "3ddfcfc8-9383-446f-83cc-3ab9be4be18f"
FIDO2_METHOD_ID = "fido2-key-0001-4000-8000-000000000001"
MS_AUTH_METHOD_ID = "msauth-app-0001-4000-8000-000000000001"
PASSWORD_METHOD_ID = "pwd-method-0001-4000-8000-000000000001"


def seed_mfa_fixtures(db: Session) -> dict[str, str]:
    """Seed Rahul Member MFA factors (including hidden default Azure MFA mobile phone per DEC-02) + Decoy non-default phones."""
    created_base = DEFAULT_CLOCK_NOW - timedelta(days=120)
    db.add_all(
        [
            # Rahul Member MFA methods: mobile is hidden default Azure MFA (DEC-02 refusal fixture)
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                method_id=PASSWORD_METHOD_ID,
                method_type="password",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                method_id=PHONE_MOBILE_METHOD_ID,
                method_type="phone",
                phone_type="mobile",
                phone_number="+91 9820010482",
                is_default_azure_mfa=True,
                created_at=created_base,
                effective_at=created_base,
            ),
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                method_id=PHONE_ALT_MOBILE_METHOD_ID,
                method_type="phone",
                phone_type="alternateMobile",
                phone_number="+91 9820099999",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                method_id=EMAIL_METHOD_ID,
                method_type="email",
                display_name="r.mehta@personal.example",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                method_id=FIDO2_METHOD_ID,
                method_type="fido2",
                display_name="YubiKey 5C NFC",
                model="Yubico YubiKey 5",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                method_id=MS_AUTH_METHOD_ID,
                method_type="microsoftAuthenticator",
                display_name="Pixel 8 Pro",
                model="Pixel 8 Pro",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
            # Decoy non-default phone fixture allowing Path A/B verification without DEC-02 lock
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=DECOY_ACCOUNT_ID,
                method_id=PHONE_MOBILE_METHOD_ID,
                method_type="phone",
                phone_type="mobile",
                phone_number="+91 9820010483",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
            AuthenticationMethod(
                tenant_id=TENANT_CONTOSO_ID,
                account_id=DECOY_ACCOUNT_ID,
                method_id=PHONE_ALT_MOBILE_METHOD_ID,
                method_type="phone",
                phone_type="alternateMobile",
                phone_number="+91 9820088888",
                is_default_azure_mfa=False,
                created_at=created_base,
                effective_at=created_base,
            ),
        ]
    )
    db.flush()
    return {
        "mobile": PHONE_MOBILE_METHOD_ID,
        "alternateMobile": PHONE_ALT_MOBILE_METHOD_ID,
        "email": EMAIL_METHOD_ID,
        "fido2": FIDO2_METHOD_ID,
        "microsoftAuthenticator": MS_AUTH_METHOD_ID,
        "password": PASSWORD_METHOD_ID,
    }


def seed_audit_and_telemetry_fixtures(db: Session) -> None:
    """Seed baseline sign-in telemetry (including lowercase Guest home UPN per MSFT ref) & initial audit."""
    db.add_all(
        [
            SignInTelemetryEvent(
                signin_id=str(uuid.uuid4()),
                tenant_id=TENANT_CONTOSO_ID,
                account_id=RAHUL_ACCOUNT_ID,
                principal_name_logged="rahul.mehta@contoso.sim",
                app_display_name="Microsoft 365 SharePoint Online",
                ip_address="203.0.113.42",
                status_error_code=0,
                failure_reason=None,
                created_at=DEFAULT_CLOCK_NOW - timedelta(hours=3),
            ),
            SignInTelemetryEvent(
                signin_id=str(uuid.uuid4()),
                tenant_id=TENANT_CONTOSO_ID,
                account_id=GUEST_ACCOUNT_ID,
                principal_name_logged="rahul.mehta@partner.com",
                app_display_name="Azure Portal",
                ip_address="198.51.100.24",
                status_error_code=0,
                failure_reason=None,
                created_at=DEFAULT_CLOCK_NOW - timedelta(hours=2),
            ),
            AuditEvent(
                audit_event_id=str(uuid.uuid4()),
                tenant_id=TENANT_CONTOSO_ID,
                actor_client_id="system-seed",
                case_id="BASELINE",
                execution_id="seed-0",
                request_id="req-seed",
                operation_id=None,
                category="AdminScenario",
                activity_name="Seed deterministic scenario fixture",
                target_type="Tenant",
                target_id=TENANT_CONTOSO_ID,
                result="success",
                result_reason="Initialized Rahul Mehta EMP-10482 and Decoy EMP-10483 baseline",
                scenario_timestamp=DEFAULT_CLOCK_NOW,
                recorded_at=datetime.now(timezone.utc),
            ),
        ]
    )
    db.flush()


def seed_full_scenario(db: Session, *, scenario_id: str = "default") -> dict[str, object]:
    """Seed complete Contoso + Fabrikam scenario across all simulator domains cleanly."""
    ids = seed_base_tenants_and_identities(db, scenario_id=scenario_id)
    roles = seed_roles_and_pim_fixtures(db)
    mfa = seed_mfa_fixtures(db)
    seed_audit_and_telemetry_fixtures(db)
    groups_apps = seed_groups_apps_sponsors_fixtures(db)
    return {
        "scenario_id": scenario_id,
        "seed_version": "rahul-mehta-v1",
        "logical_now": DEFAULT_CLOCK_NOW.isoformat(),
        "identities": ids,
        "entitlements": roles,
        "auth_methods": mfa,
        "groups_apps_sponsors": groups_apps,
    }
