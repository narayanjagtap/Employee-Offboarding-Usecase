"""Account disablement, session cutoff revocation, B2B guest containment, and honest session inspection."""

from datetime import datetime, timedelta
import uuid

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import get_scenario_now
from app.core.logging import correlation_id_var
from app.domains.identity_service import (
    effective_sessions_valid_from,
    effective_sign_in_allowed,
    resolve_account_in_tenant,
)
from app.domains.operation_service import MutationOutcome
from app.models.identity import GuestIdentityMetadata, UserAccount, UserAlias
from app.models.operations import SessionRevocationWatermark
from app.schemas.auth import TenantContext
from app.schemas.operations import (
    DisableAccountRequest,
    OperationResponseEnvelope,
    RevokeSessionsRequest,
    SessionInspectionResponse,
)


def _req_id() -> str:
    return correlation_id_var.get() or "req-local"


def _owner_matches(db: Session, tenant_id: str, account: UserAccount, expected_owner: str) -> bool:
    norm = expected_owner.strip().lower()
    if account.user_principal_name.lower() == norm:
        return True
    if account.mail and account.mail.lower() == norm:
        return True
    aliases = list(
        db.scalars(
            select(UserAlias.alias_value).where(
                UserAlias.tenant_id == tenant_id,
                UserAlias.account_id == account.account_id,
            )
        )
    )
    return any(a.lower() == norm for a in aliases)


def disable_account_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    body: DisableAccountRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Block cloud sign-in (ACT-04 Member / ACT-17 non-destructive B2B Guest containment)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)

    if body.expected_worker_id is not None and account.worker_id != body.expected_worker_id:
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="CONFLICT",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="EXPECTED_WORKER_ID_MISMATCH",
                detail=(
                    f"Account worker_id '{account.worker_id}' does not match "
                    f"expected_worker_id '{body.expected_worker_id}'."
                ),
                error_provenance="SF-POLICY",
            ),
        )

    if not _owner_matches(db, ctx.tenant_id, account, body.expected_owner):
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="CONFLICT",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="EXPECTED_OWNER_MISMATCH",
                detail=f"Account '{account.user_principal_name}' does not match expected_owner '{body.expected_owner}'.",
                error_provenance="SF-POLICY",
            ),
        )

    limitations: list[str] = []
    if account.user_type == "Guest":
        guest_meta = db.get(GuestIdentityMetadata, account.account_id)
        home_domain = guest_meta.home_tenant_domain if guest_meta else "external-home-tenant"
        limitations.append(
            f"Non-destructive resource-tenant B2B guest containment only; home tenant '{home_domain}' "
            "identity, credentials, and external sessions are unaffected."
        )
    if account.on_premises_sync_enabled:
        limitations.append(
            "Hybrid identity (on_premises_sync_enabled=True): cloud signIn blocked; Active Directory "
            "synchronization may re-enable unless on-premises AD account is also disabled."
        )

    if not effective_sign_in_allowed(account, scenario_now):
        return MutationOutcome(
            http_status=status.HTTP_200_OK,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="ALREADY_IN_DESIRED_STATE",
                outcome="none",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="ACCOUNT_ALREADY_DISABLED",
                detail=f"Account '{account.user_principal_name}' already has sign_in_allowed=False.",
                limitations=limitations,
            ),
        )

    account.sign_in_allowed = False
    account.version += 1

    if delay_seconds > 0:
        eff_at = scenario_now + timedelta(seconds=delay_seconds)
        account.sign_in_effective_at = eff_at
        db.flush()
        return MutationOutcome(
            http_status=status.HTTP_202_ACCEPTED,
            target_account_id=account.account_id,
            effective_at=eff_at,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="ACCEPTED",
                outcome="none",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="ACCOUNT_DISABLE_ACCEPTED",
                detail="Account disable accepted; propagation pending until effective window elapses.",
                limitations=limitations,
            ),
        )

    account.sign_in_effective_at = scenario_now
    db.flush()
    return MutationOutcome(
        http_status=status.HTTP_200_OK,
        target_account_id=account.account_id,
        effective_at=scenario_now,
        envelope=OperationResponseEnvelope(
            execution_id=body.execution_id,
            operation_id=op_id,
            status="COMPLETED",
            outcome="none",
            request_id=_req_id(),
            observed_at=scenario_now,
            message_code="ACCOUNT_DISABLED",
            detail=f"Account '{account.user_principal_name}' sign_in_allowed set to False.",
            limitations=limitations,
        ),
    )


def revoke_sessions_domain(
    db: Session,
    ctx: TenantContext,
    account_id: str,
    body: RevokeSessionsRequest,
    scenario_now: datetime,
    op_id: str,
    delay_seconds: int,
) -> MutationOutcome:
    """Reset sign_in_sessions_valid_from cutoff watermark (ACT-05)."""
    account = resolve_account_in_tenant(db, ctx.tenant_id, account_id, include_soft_deleted=False)

    if body.expected_worker_id is not None and account.worker_id != body.expected_worker_id:
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="CONFLICT",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="EXPECTED_WORKER_ID_MISMATCH",
                detail=(
                    f"Account worker_id '{account.worker_id}' does not match "
                    f"expected_worker_id '{body.expected_worker_id}'."
                ),
                error_provenance="SF-POLICY",
            ),
        )

    if not _owner_matches(db, ctx.tenant_id, account, body.expected_owner):
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="CONFLICT",
                outcome="exception",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="EXPECTED_OWNER_MISMATCH",
                detail=f"Account '{account.user_principal_name}' does not match expected_owner '{body.expected_owner}'.",
                error_provenance="SF-POLICY",
            ),
        )

    if account.user_type == "Guest":
        # Real Graph: revokeSignInSessions does not apply to external users (they sign in via their home tenant).
        return MutationOutcome(
            http_status=status.HTTP_409_CONFLICT,
            target_account_id=account.account_id,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="POLICY_BLOCKED",
                outcome="unsupported",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="NOT_SUPPORTED_FOR_EXTERNAL_USERS",
                detail=(
                    "revokeSignInSessions is not supported for external (B2B guest) users; they authenticate in "
                    "their home tenant. Contain the guest with block sign-in (POST .../disable) instead."
                ),
                error_provenance="MSFT-REF-BEHAVIOR",
                limitations=["No session watermark was changed for this guest account."],
            ),
        )

    prev_cutoff = account.sign_in_sessions_valid_from
    eff_at = scenario_now + timedelta(seconds=delay_seconds) if delay_seconds > 0 else scenario_now
    is_guest = account.user_type == "Guest"

    account.sign_in_sessions_valid_from = scenario_now
    account.sessions_effective_at = eff_at
    account.version += 1

    wm = SessionRevocationWatermark(
        watermark_id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        account_id=account.account_id,
        operation_id=op_id,
        previous_cutoff_timestamp=prev_cutoff,
        cutoff_timestamp=scenario_now,
        requested_at=scenario_now,
        effective_at=eff_at,
        non_cae_residual_minutes=75,
        b2b_home_unaffected=is_guest,
    )
    db.add(wm)
    db.flush()

    limitations = [
        "Microsoft Graph v1.0 revokeSignInSessions resets signInSessionsValidFromDateTime only; "
        "revocation propagation delay may take several minutes (distinct from access-token lifetime).",
        "Non-CAE access tokens carry a variable 60-90 minute lifetime (averaging ~75 minutes, not a guaranteed limit) "
        "and remain valid until expiry.",
        "Continuous Access Evaluation (CAE) long-lived tokens are handled separately and rely on real-time CAE event enforcement.",
        "Individual live session enumeration is unavailable via Graph v1.0 (reported as unknown).",
    ]
    if is_guest:
        limitations.append("B2B Guest external home-tenant sessions are outside resource-tenant revocation control.")

    if delay_seconds > 0:
        return MutationOutcome(
            http_status=status.HTTP_202_ACCEPTED,
            target_account_id=account.account_id,
            effective_at=eff_at,
            envelope=OperationResponseEnvelope(
                execution_id=body.execution_id,
                operation_id=op_id,
                status="ACCEPTED",
                outcome="none",
                request_id=_req_id(),
                observed_at=scenario_now,
                message_code="SESSIONS_REVOCATION_ACCEPTED",
                detail="Session cutoff revocation accepted; propagation pending until effective window elapses.",
                limitations=limitations,
            ),
        )

    return MutationOutcome(
        http_status=status.HTTP_200_OK,
        target_account_id=account.account_id,
        effective_at=scenario_now,
        envelope=OperationResponseEnvelope(
            execution_id=body.execution_id,
            operation_id=op_id,
            status="COMPLETED",
            outcome="none",
            request_id=_req_id(),
            observed_at=scenario_now,
            message_code="SESSIONS_REVOKED",
            detail="Supported resource-tenant refresh/session watermark reset to current logical timestamp.",
            limitations=limitations,
        ),
    )


def inspect_sessions_for_tenant(db: Session, ctx: TenantContext, identifier: str) -> SessionInspectionResponse:
    """Return honest session cutoff inspection where live individual sessions are unknown (ACT-06, DEC-06)."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    account = resolve_account_in_tenant(db, ctx.tenant_id, identifier, include_soft_deleted=False)
    propagation_pending = bool(
        account.sessions_effective_at is not None and scenario_now < account.sessions_effective_at
    )
    limitations = [
        "Individual live Entra session enumeration is unsupported in Microsoft Graph v1.0 (observable=false, status=unknown).",
        "Revocation watermark signInSessionsValidFromDateTime may take several minutes to propagate (separate from token TTL).",
        "Non-CAE access tokens have a variable 60-90 minute lifetime (averaging ~75 minutes); CAE long-lived tokens are modeled separately.",
    ]
    if account.user_type == "Guest":
        limitations.append("B2B Guest home-tenant sessions cannot be inspected or revoked by the resource tenant.")

    return SessionInspectionResponse(
        account_id=account.account_id,
        observable=False,
        live_sessions_status="unknown",
        sessions=[],
        sign_in_sessions_valid_from=effective_sessions_valid_from(db, account, scenario_now),
        propagation_pending=propagation_pending,
        limitations=limitations,
        observed_at=scenario_now,
        request_id=_req_id(),
    )
