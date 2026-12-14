"""Backend-for-Frontend (BFF) cookie authentication and safe tenant-scoped read aggregations for the Entra UI."""

from dataclasses import asdict
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import (
    ADMIN_CSRF_COOKIE,
    ADMIN_SESSION_COOKIE,
    UI_CSRF_COOKIE,
    UI_SESSION_COOKIE,
    get_runtime_context,
    require_admin_key,
    require_scopes,
)
from app.core import database as core_database
from app.core.clock import get_scenario_now
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import CanonicalSimulatorError
from app.core.logging import correlation_id_var
from app.core.security import (
    constant_time_equals,
    generate_csrf_token,
    sign_admin_session_token,
)
from app.domains.auth_service import (
    OAuthTokenError,
    issue_client_credentials_token,
    resolve_bearer_context,
    revoke_access_token,
)
from app.domains.identity_service import effective_sign_in_allowed
from app.domains.mfa_service import _is_effectively_removed
from app.domains.pim_role_service import _is_effectively_revoked
from app.models.audit import SignInTelemetryEvent
from app.models.foundation import ScenarioClock, ScenarioFixture
from app.models.identity import UserAccount
from app.models.mfa import AuthenticationMethod, ExceptionRecord
from app.models.operations import Operation
from app.models.roles_pim import (
    ActivePimAssignment,
    DirectoryRoleDefinition,
    EligiblePimAssignment,
    StandingRoleAssignment,
)
from app.schemas.auth import TenantContext

ui_auth_router = APIRouter(prefix="/_ui-auth", tags=["UIBFFAuth"], include_in_schema=False)
admin_ui_auth_router = APIRouter(prefix="/_admin-ui-auth", tags=["UIBFFAdminAuth"], include_in_schema=False)
ui_data_router = APIRouter(prefix="/_ui", tags=["UIBFFData"], include_in_schema=False)


class UILoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: str
    client_secret: str
    scope: str | None = None


class AdminUILoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_api_key: str


def _req_id() -> str:
    return correlation_id_var.get() or "req-local"


@ui_auth_router.post("/login", response_model=None)
def ui_login(body: UILoginRequest, response: Response):
    """Exchange synthetic client credentials inside the BFF and issue HttpOnly session + CSRF cookies."""
    cfg = get_settings()

    def _op(db: Session):
        token_resp = issue_client_credentials_token(
            db,
            grant_type="client_credentials",
            client_id=body.client_id,
            client_secret=body.client_secret,
            scope=body.scope,
            ttl_seconds=cfg.sim_token_ttl_seconds,
        )
        ctx = resolve_bearer_context(db, token_resp.access_token)
        clk = db.get(ScenarioClock, ctx.tenant_id)
        return token_resp, ctx, (clk.logical_now.isoformat() if clk else None)

    try:
        token_resp, ctx, logical_now = core_database.run_in_immediate_tx(core_database.SessionLocal, _op)
    except OAuthTokenError as exc:
        return JSONResponse(
            status_code=exc.http_status,
            content={"error": exc.error, "error_description": exc.description},
        )

    csrf_token = generate_csrf_token()
    response.set_cookie(
        key=UI_SESSION_COOKIE,
        value=token_resp.access_token,
        max_age=token_resp.expires_in,
        httponly=True,
        samesite="lax",
        secure=cfg.sim_cookie_secure,
        path="/",
    )
    response.set_cookie(
        key=UI_CSRF_COOKIE,
        value=csrf_token,
        max_age=token_resp.expires_in,
        httponly=False,
        samesite="lax",
        secure=cfg.sim_cookie_secure,
        path="/",
    )
    return {
        "authenticated": True,
        "tenant_id": ctx.tenant_id,
        "tenant_slug": ctx.tenant_slug,
        "client_id": ctx.client_id,
        "token_id": ctx.token_id,
        "expires_in": token_resp.expires_in,
        "scopes": sorted(ctx.scopes),
        "capabilities": asdict(ctx.capabilities),
        "logical_now": logical_now,
    }


@ui_auth_router.get("/session")
def ui_session(
    ctx: TenantContext = Depends(get_runtime_context),
    db: Session = Depends(get_db),
) -> dict:
    """Return current authenticated UI session metadata without ever revealing tokens or secrets."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    return {
        "authenticated": True,
        "tenant_id": ctx.tenant_id,
        "tenant_slug": ctx.tenant_slug,
        "client_id": ctx.client_id,
        "token_id": ctx.token_id,
        "scopes": sorted(ctx.scopes),
        "capabilities": asdict(ctx.capabilities),
        "logical_now": scenario_now.isoformat(),
    }


@ui_auth_router.post("/logout")
def ui_logout(
    response: Response,
    ctx: TenantContext = Depends(get_runtime_context),
) -> dict:
    """Revoke underlying DB session token and clear BFF session cookies."""
    revoked = core_database.run_in_immediate_tx(
        core_database.SessionLocal,
        lambda db: revoke_access_token(db, tenant_id=ctx.tenant_id, token_id=ctx.token_id),
    )
    response.delete_cookie(key=UI_SESSION_COOKIE, path="/")
    response.delete_cookie(key=UI_CSRF_COOKIE, path="/")
    return {"authenticated": False, "revoked": revoked}


@admin_ui_auth_router.post("/login")
def admin_ui_login(body: AdminUILoginRequest, response: Response) -> dict:
    """Validate Admin API key server-side and mint separate HMAC-signed Admin UI HttpOnly cookie."""
    cfg = get_settings()
    if not constant_time_equals(body.admin_api_key, cfg.entra_admin_api_key):
        raise CanonicalSimulatorError(
            http_status=status.HTTP_401_UNAUTHORIZED,
            canonical_status="PERMISSION_DENIED",
            message_code="UNAUTHORIZED_ADMIN_PLANE",
            detail="Valid Admin API key required to access the Demo Scenario Admin Console.",
        )
    signed_cookie = sign_admin_session_token(cfg.entra_admin_api_key, cfg.admin_session_ttl_seconds)
    csrf_token = generate_csrf_token()
    response.set_cookie(
        key=ADMIN_SESSION_COOKIE,
        value=signed_cookie,
        max_age=cfg.admin_session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=cfg.sim_cookie_secure,
        path="/",
    )
    response.set_cookie(
        key=ADMIN_CSRF_COOKIE,
        value=csrf_token,
        max_age=cfg.admin_session_ttl_seconds,
        httponly=False,
        samesite="lax",
        secure=cfg.sim_cookie_secure,
        path="/",
    )
    return {"authenticated": True, "role": "admin", "expires_in": cfg.admin_session_ttl_seconds}


@admin_ui_auth_router.get("/session")
def admin_ui_session(_admin: str = Depends(require_admin_key)) -> dict:
    """Verify active Admin UI session without exposing the Admin API key."""
    return {"authenticated": True, "role": "admin"}


@admin_ui_auth_router.post("/logout")
def admin_ui_logout(
    response: Response,
    _admin: str = Depends(require_admin_key),
) -> dict:
    """Clear Admin UI session and CSRF cookies."""
    response.delete_cookie(key=ADMIN_SESSION_COOKIE, path="/")
    response.delete_cookie(key=ADMIN_CSRF_COOKIE, path="/")
    return {"authenticated": False}


@ui_data_router.get("/overview")
def ui_overview(
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> dict:
    """Return real database-backed summary telemetry for the Entra Overview dashboard."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    clk = db.get(ScenarioClock, ctx.tenant_id)
    fix = db.scalar(
        select(ScenarioFixture)
        .where(ScenarioFixture.tenant_id == ctx.tenant_id)
        .order_by(ScenarioFixture.seeded_at.desc())
    )

    accounts = list(db.scalars(select(UserAccount).where(UserAccount.tenant_id == ctx.tenant_id)))
    active_accounts = [a for a in accounts if a.lifecycle_state == "active"]
    soft_deleted_count = (
        sum(1 for a in accounts if a.lifecycle_state == "soft_deleted")
        if ctx.capabilities.deleted_account_read
        else None
    )

    standing_rows = list(
        db.scalars(select(StandingRoleAssignment).where(StandingRoleAssignment.tenant_id == ctx.tenant_id))
    )
    standing_active = sum(1 for r in standing_rows if not _is_effectively_revoked(r.status, r.effective_at, scenario_now))

    active_pim_count: int | None = None
    eligible_pim_count: int | None = None
    if ctx.capabilities.pim_directory_roles:
        active_pim_rows = list(
            db.scalars(select(ActivePimAssignment).where(ActivePimAssignment.tenant_id == ctx.tenant_id))
        )
        elig_pim_rows = list(
            db.scalars(select(EligiblePimAssignment).where(EligiblePimAssignment.tenant_id == ctx.tenant_id))
        )
        active_pim_count = sum(
            1 for r in active_pim_rows if not _is_effectively_revoked(r.status, r.effective_at, scenario_now)
        )
        eligible_pim_count = sum(
            1 for r in elig_pim_rows if not _is_effectively_revoked(r.status, r.effective_at, scenario_now)
        )

    active_account_ids = {a.account_id for a in active_accounts}
    mfa_rows = list(
        db.scalars(select(AuthenticationMethod).where(AuthenticationMethod.tenant_id == ctx.tenant_id))
    )
    registered_mfa_count = sum(
        1
        for m in mfa_rows
        if m.account_id in active_account_ids and not _is_effectively_removed(m, scenario_now)
    )

    open_exceptions = sum(
        1
        for e in db.scalars(select(ExceptionRecord).where(ExceptionRecord.tenant_id == ctx.tenant_id))
        if e.resolved_at is None
    )
    ops_count = len(list(db.scalars(select(Operation.operation_id).where(Operation.tenant_id == ctx.tenant_id))))

    return {
        "tenant_id": ctx.tenant_id,
        "tenant_slug": ctx.tenant_slug,
        "logical_now": scenario_now.isoformat(),
        "clock_mode": clk.clock_mode if clk else "scenario",
        "seed_version": fix.seed_version if fix else None,
        "capabilities": asdict(ctx.capabilities),
        "counts": {
            "active_accounts": len(active_accounts),
            "soft_deleted_accounts": soft_deleted_count,
            "disabled_accounts": sum(1 for a in active_accounts if not effective_sign_in_allowed(a, scenario_now)),
            "member_accounts": sum(1 for a in active_accounts if a.user_type == "Member"),
            "guest_accounts": sum(1 for a in active_accounts if a.user_type == "Guest"),
            "hybrid_accounts": sum(1 for a in active_accounts if a.on_premises_sync_enabled is True),
            "standing_roles": standing_active,
            "active_pim_roles": active_pim_count,
            "eligible_pim_roles": eligible_pim_count,
            "registered_auth_methods": registered_mfa_count,
            "open_exceptions": open_exceptions,
            "total_operations": ops_count,
        },
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }


@ui_data_router.get("/roles")
def ui_roles(
    assignment_kind: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_scopes("entra.entitlements.read")),
    db: Session = Depends(get_db),
) -> dict:
    """Tenant-wide directory roles and PIM entitlements aggregation honoring DEC-03 pim_directory_roles."""
    if assignment_kind in ("active_pim_directory_role", "eligible_pim_directory_role") and not ctx.capabilities.pim_directory_roles:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'pim_directory_roles' is disabled for PIM discovery (DEC-03).",
            error_provenance="SF-CANONICAL",
        )

    scenario_now = get_scenario_now(db, ctx.tenant_id)
    accounts = {
        a.account_id: a
        for a in db.scalars(
            select(UserAccount).where(
                UserAccount.tenant_id == ctx.tenant_id,
                UserAccount.lifecycle_state == "active",
            )
        )
    }
    role_defs = {
        r.role_definition_id: r
        for r in db.scalars(select(DirectoryRoleDefinition).where(DirectoryRoleDefinition.tenant_id == ctx.tenant_id))
    }

    items: list[dict] = []

    if assignment_kind in (None, "standing_directory_role"):
        stmt = select(StandingRoleAssignment).where(StandingRoleAssignment.tenant_id == ctx.tenant_id)
        if account_id:
            stmt = stmt.where(StandingRoleAssignment.account_id == account_id)
        for row in db.scalars(stmt.order_by(StandingRoleAssignment.assignment_id.asc())):
            if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
                continue
            acc = accounts.get(row.account_id)
            if not acc:
                continue
            rdef = role_defs[row.role_definition_id]
            items.append(
                {
                    "entitlement_id": row.assignment_id,
                    "account_id": row.account_id,
                    "display_name": acc.display_name,
                    "user_principal_name": acc.user_principal_name,
                    "worker_id": acc.worker_id,
                    "role_definition_id": row.role_definition_id,
                    "role_display_name": rdef.display_name,
                    "assignment_kind": "standing_directory_role",
                    "assignment_type": "Assigned",
                    "directory_scope_id": row.directory_scope_id,
                    "member_type": row.member_type,
                    "start_at": None,
                    "end_at": None,
                    "status": "Active",
                }
            )

    if ctx.capabilities.pim_directory_roles and assignment_kind in (None, "active_pim_directory_role"):
        stmt = select(ActivePimAssignment).where(ActivePimAssignment.tenant_id == ctx.tenant_id)
        if account_id:
            stmt = stmt.where(ActivePimAssignment.account_id == account_id)
        for row in db.scalars(stmt.order_by(ActivePimAssignment.active_assignment_id.asc())):
            if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
                continue
            acc = accounts.get(row.account_id)
            if not acc:
                continue
            rdef = role_defs[row.role_definition_id]
            items.append(
                {
                    "entitlement_id": row.active_assignment_id,
                    "account_id": row.account_id,
                    "display_name": acc.display_name,
                    "user_principal_name": acc.user_principal_name,
                    "worker_id": acc.worker_id,
                    "role_definition_id": row.role_definition_id,
                    "role_display_name": rdef.display_name,
                    "assignment_kind": "active_pim_directory_role",
                    "assignment_type": row.assignment_type,
                    "directory_scope_id": row.directory_scope_id,
                    "member_type": row.member_type,
                    "start_at": row.start_at.isoformat() if row.start_at else None,
                    "end_at": row.end_at.isoformat() if row.end_at else None,
                    "status": "Active",
                }
            )

    if ctx.capabilities.pim_directory_roles and assignment_kind in (None, "eligible_pim_directory_role"):
        stmt = select(EligiblePimAssignment).where(EligiblePimAssignment.tenant_id == ctx.tenant_id)
        if account_id:
            stmt = stmt.where(EligiblePimAssignment.account_id == account_id)
        for row in db.scalars(stmt.order_by(EligiblePimAssignment.eligible_assignment_id.asc())):
            if _is_effectively_revoked(row.status, row.effective_at, scenario_now):
                continue
            acc = accounts.get(row.account_id)
            if not acc:
                continue
            rdef = role_defs[row.role_definition_id]
            items.append(
                {
                    "entitlement_id": row.eligible_assignment_id,
                    "account_id": row.account_id,
                    "display_name": acc.display_name,
                    "user_principal_name": acc.user_principal_name,
                    "worker_id": acc.worker_id,
                    "role_definition_id": row.role_definition_id,
                    "role_display_name": rdef.display_name,
                    "assignment_kind": "eligible_pim_directory_role",
                    "assignment_type": "Eligible",
                    "directory_scope_id": row.directory_scope_id,
                    "member_type": row.member_type,
                    "start_at": row.start_at.isoformat() if row.start_at else None,
                    "end_at": row.end_at.isoformat() if row.end_at else None,
                    "status": "Eligible",
                }
            )

    return {
        "items": items,
        "pim_directory_roles_enabled": ctx.capabilities.pim_directory_roles,
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }


@ui_data_router.get("/auth-methods")
def ui_auth_methods(
    account_id: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_scopes("entra.auth_methods.read")),
    db: Session = Depends(get_db),
) -> dict:
    """List tenant authentication methods safely without exposing hidden is_default_azure_mfa oracle."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    accounts = {
        a.account_id: a
        for a in db.scalars(
            select(UserAccount).where(
                UserAccount.tenant_id == ctx.tenant_id,
                UserAccount.lifecycle_state == "active",
            )
        )
    }
    stmt = select(AuthenticationMethod).where(AuthenticationMethod.tenant_id == ctx.tenant_id)
    if account_id:
        stmt = stmt.where(AuthenticationMethod.account_id == account_id)

    items = []
    for m in db.scalars(stmt.order_by(AuthenticationMethod.created_at.asc(), AuthenticationMethod.method_id.asc())):
        if _is_effectively_removed(m, scenario_now):
            continue
        acc = accounts.get(m.account_id)
        if not acc:
            continue
        items.append(
            {
                "method_id": m.method_id,
                "account_id": m.account_id,
                "user_display_name": acc.display_name,
                "user_principal_name": acc.user_principal_name,
                "worker_id": acc.worker_id,
                "method_type": m.method_type,
                "phone_type": m.phone_type,
                "phone_number": m.phone_number,
                "display_name": m.display_name,
                "model": m.model,
                "created_at": m.created_at.isoformat(),
            }
        )
    return {"items": items, "observed_at": scenario_now.isoformat(), "request_id": _req_id()}


@ui_data_router.get("/operations")
def ui_operations(
    account_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    ctx: TenantContext = Depends(require_scopes("entra.operations.read")),
    db: Session = Depends(get_db),
) -> dict:
    """List recent canonical offboarding operations for UI monitoring."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    stmt = select(Operation).where(Operation.tenant_id == ctx.tenant_id)
    if account_id:
        stmt = stmt.where(Operation.target_account_id == account_id)
    rows = list(db.scalars(stmt.order_by(Operation.created_at.desc()).limit(limit)))
    return {
        "items": [
            {
                "operation_id": op.operation_id,
                "execution_id": op.execution_id,
                "case_id": op.case_id,
                "task_id": op.task_id,
                "target_account_id": op.target_account_id,
                "operation_type": op.operation_type,
                "status": op.status,
                "outcome": op.outcome,
                "message_code": op.message_code,
                "detail": op.detail,
                "error_provenance": op.error_provenance,
                "limitations": op.limitations or [],
                "effective_at": op.effective_at.isoformat() if op.effective_at else None,
                "created_at": op.created_at.isoformat(),
                "completed_at": op.completed_at.isoformat() if op.completed_at else None,
                "observed_at": op.observed_at.isoformat(),
            }
            for op in rows
        ],
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }


@ui_data_router.get("/exceptions")
def ui_exceptions(
    account_id: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_scopes("entra.accounts.read")),
    db: Session = Depends(get_db),
) -> dict:
    """List durable DEC-02 exception records without leaking QA-only flags."""
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    accounts = {
        a.account_id: a
        for a in db.scalars(select(UserAccount).where(UserAccount.tenant_id == ctx.tenant_id))
    }
    stmt = select(ExceptionRecord).where(ExceptionRecord.tenant_id == ctx.tenant_id)
    if account_id:
        stmt = stmt.where(ExceptionRecord.account_id == account_id)
    rows = list(db.scalars(stmt.order_by(ExceptionRecord.created_at.desc())))
    return {
        "items": [
            {
                "exception_id": exc.exception_id,
                "account_id": exc.account_id,
                "user_display_name": accounts[exc.account_id].display_name if exc.account_id in accounts else None,
                "user_principal_name": accounts[exc.account_id].user_principal_name if exc.account_id in accounts else None,
                "operation_id": exc.operation_id,
                "exception_code": exc.exception_code,
                "severity": exc.severity,
                "detail": exc.detail,
                "created_at": exc.created_at.isoformat(),
                "resolved_at": exc.resolved_at.isoformat() if exc.resolved_at else None,
            }
            for exc in rows
        ],
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }


@ui_data_router.get("/sign-ins")
def ui_sign_ins(
    account_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    ctx: TenantContext = Depends(require_scopes("entra.signins.read")),
    db: Session = Depends(get_db),
) -> dict:
    """Tenant-wide sign-in telemetry feed gated by DEC-03 sign_in_telemetry capability."""
    if not ctx.capabilities.sign_in_telemetry:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CAPABILITY_DISABLED",
            detail="Tenant capability 'sign_in_telemetry' is disabled (DEC-03).",
            error_provenance="SF-CANONICAL",
        )
    scenario_now = get_scenario_now(db, ctx.tenant_id)
    stmt = select(SignInTelemetryEvent).where(SignInTelemetryEvent.tenant_id == ctx.tenant_id)
    if account_id:
        stmt = stmt.where(SignInTelemetryEvent.account_id == account_id)
    if status_filter == "success":
        stmt = stmt.where(SignInTelemetryEvent.status_error_code == 0)
    elif status_filter == "failure":
        stmt = stmt.where(SignInTelemetryEvent.status_error_code != 0)
    if since:
        stmt = stmt.where(SignInTelemetryEvent.created_at >= since)
    if until:
        stmt = stmt.where(SignInTelemetryEvent.created_at <= until)
    rows = list(db.scalars(stmt.order_by(SignInTelemetryEvent.created_at.desc())))
    return {
        "items": [
            {
                "signin_id": r.signin_id,
                "account_id": r.account_id,
                "principal_name_logged": r.principal_name_logged,
                "app_display_name": r.app_display_name,
                "ip_address": r.ip_address,
                "status_error_code": r.status_error_code,
                "failure_reason": r.failure_reason,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "observed_at": scenario_now.isoformat(),
        "request_id": _req_id(),
    }
