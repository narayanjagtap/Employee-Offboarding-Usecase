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
    "AuditEvent",
    "AuthenticationMethod",
    "DirectoryRoleDefinition",
    "EligiblePimAssignment",
    "ExceptionRecord",
    "FaultRule",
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
]
