"""ORM model registry."""

from app.models.audit import AuditEvent, SignInTelemetryEvent
from app.models.auth import OAuthAccessToken, SimulatorClient
from app.models.foundation import (
    FaultRule,
    ScenarioClock,
    ScenarioFixture,
    Tenant,
    TenantCapabilityProfile,
)
from app.models.groups_apps import (
    AppRoleAssignment,
    DirectoryGroup,
    EnterpriseApplication,
    GroupMembership,
    UserSponsor,
)
from app.models.identity import GuestIdentityMetadata, UserAccount, UserAlias
from app.models.mfa import AuthenticationMethod, ExceptionRecord
from app.models.operations import IdempotencyRecord, Operation, SessionRevocationWatermark
from app.models.roles_pim import (
    ActivePimAssignment,
    DirectoryRoleDefinition,
    EligiblePimAssignment,
    StandingRoleAssignment,
)

__all__ = [
    "ActivePimAssignment",
    "AppRoleAssignment",
    "AuditEvent",
    "AuthenticationMethod",
    "DirectoryRoleDefinition",
    "DirectoryGroup",
    "EligiblePimAssignment",
    "EnterpriseApplication",
    "ExceptionRecord",
    "FaultRule",
    "GroupMembership",
    "GuestIdentityMetadata",
    "IdempotencyRecord",
    "OAuthAccessToken",
    "Operation",
    "ScenarioClock",
    "ScenarioFixture",
    "SessionRevocationWatermark",
    "SignInTelemetryEvent",
    "SimulatorClient",
    "StandingRoleAssignment",
    "Tenant",
    "TenantCapabilityProfile",
    "UserAccount",
    "UserAlias",
    "UserSponsor",
]
