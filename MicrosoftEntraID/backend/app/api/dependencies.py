"""FastAPI security dependencies enforcing isolated OAuth, BFF cookies + CSRF, tenant isolation, and Admin/QA separation."""

from fastapi import Depends, Header, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import CanonicalSimulatorError
from app.core.security import constant_time_equals, has_required_scopes, verify_admin_session_token
from app.domains.auth_service import resolve_bearer_context
from app.schemas.auth import TenantContext

UI_SESSION_COOKIE = "entra_ui_session"
UI_CSRF_COOKIE = "entra_ui_csrf"
ADMIN_SESSION_COOKIE = "entra_admin_session"
ADMIN_CSRF_COOKIE = "entra_admin_csrf"
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _enforce_double_submit_csrf(request: Request, csrf_cookie_name: str) -> None:
    """Validate X-CSRF-Token header against CSRF cookie on mutating cookie-authenticated requests."""
    if request.method.upper() not in _MUTATING_METHODS:
        return
    cookie_val = request.cookies.get(csrf_cookie_name)
    header_val = request.headers.get("X-CSRF-Token")
    if not constant_time_equals(cookie_val, header_val):
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CSRF_VALIDATION_FAILED",
            detail="Missing or mismatched X-CSRF-Token header for cookie-authenticated session.",
        )


def get_runtime_context(
    request: Request = None,  # type: ignore[assignment]
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> TenantContext:
    """Validate Authorization: Bearer <simtok_...> header OR HttpOnly BFF session cookie + CSRF."""
    if authorization is not None:
        if not authorization.lower().startswith("bearer "):
            raise CanonicalSimulatorError(
                http_status=status.HTTP_401_UNAUTHORIZED,
                canonical_status="PERMISSION_DENIED",
                message_code="MISSING_BEARER_TOKEN",
                detail="Authorization: Bearer token header is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        raw_token = authorization.split(" ", 1)[1].strip()
        if not raw_token:
            raise CanonicalSimulatorError(
                http_status=status.HTTP_401_UNAUTHORIZED,
                canonical_status="PERMISSION_DENIED",
                message_code="EMPTY_BEARER_TOKEN",
                detail="Bearer token must not be empty.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return resolve_bearer_context(db, raw_token)

    cookie_token = request.cookies.get(UI_SESSION_COOKIE) if request is not None else None
    if cookie_token:
        ctx = resolve_bearer_context(db, cookie_token)
        _enforce_double_submit_csrf(request, UI_CSRF_COOKIE)
        return ctx

    raise CanonicalSimulatorError(
        http_status=status.HTTP_401_UNAUTHORIZED,
        canonical_status="PERMISSION_DENIED",
        message_code="MISSING_BEARER_TOKEN",
        detail="Authorization: Bearer token header or active UI session cookie is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_scopes(*required_scopes: str):
    """Dependency factory enforcing least-privilege runtime scopes."""

    def _checker(ctx: TenantContext = Depends(get_runtime_context)) -> TenantContext:
        if not has_required_scopes(ctx.scopes, required_scopes):
            raise CanonicalSimulatorError(
                http_status=status.HTTP_403_FORBIDDEN,
                canonical_status="PERMISSION_DENIED",
                message_code="INSUFFICIENT_SCOPE",
                detail=f"Missing required scope(s): {', '.join(required_scopes)}",
            )
        return ctx

    return _checker


def enforce_tenant_body_match(ctx: TenantContext, body_tenant_id: str | None) -> None:
    """Reject any request whose optional body tenant_id attempts cross-tenant spoofing."""
    if body_tenant_id is not None and body_tenant_id != ctx.tenant_id:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CROSS_TENANT_FORBIDDEN",
            detail="Supplied tenant_id does not match authenticated token tenant context.",
        )


def require_admin_key(
    request: Request = None,  # type: ignore[assignment]
    x_admin_api_key: str | None = Header(default=None, alias="X-Admin-Api-Key"),
) -> str:
    """Authenticate isolated Admin plane via X-Admin-Api-Key header or signed Admin UI HttpOnly cookie + CSRF."""
    cfg = get_settings()
    if x_admin_api_key is not None:
        if not constant_time_equals(x_admin_api_key, cfg.entra_admin_api_key):
            raise CanonicalSimulatorError(
                http_status=status.HTTP_401_UNAUTHORIZED,
                canonical_status="PERMISSION_DENIED",
                message_code="UNAUTHORIZED_ADMIN_PLANE",
                detail="Valid X-Admin-Api-Key required for Admin operations.",
            )
        return "admin"

    admin_cookie = request.cookies.get(ADMIN_SESSION_COOKIE) if request is not None else None
    if admin_cookie:
        if not verify_admin_session_token(admin_cookie, cfg.entra_admin_api_key):
            raise CanonicalSimulatorError(
                http_status=status.HTTP_401_UNAUTHORIZED,
                canonical_status="PERMISSION_DENIED",
                message_code="UNAUTHORIZED_ADMIN_PLANE",
                detail="Invalid or expired Admin UI session cookie.",
            )
        _enforce_double_submit_csrf(request, ADMIN_CSRF_COOKIE)
        return "admin"

    raise CanonicalSimulatorError(
        http_status=status.HTTP_401_UNAUTHORIZED,
        canonical_status="PERMISSION_DENIED",
        message_code="UNAUTHORIZED_ADMIN_PLANE",
        detail="Valid X-Admin-Api-Key required for Admin operations.",
    )


def require_qa_key(
    x_qa_oracle_key: str | None = Header(default=None, alias="X-QA-Oracle-Key"),
) -> str:
    """Authenticate isolated QA Oracle plane (never accepts runtime tokens or Admin key)."""
    cfg = get_settings()
    if not constant_time_equals(x_qa_oracle_key, cfg.entra_qa_oracle_key):
        raise CanonicalSimulatorError(
            http_status=status.HTTP_401_UNAUTHORIZED,
            canonical_status="PERMISSION_DENIED",
            message_code="UNAUTHORIZED_QA_PLANE",
            detail="Valid X-QA-Oracle-Key required for QA oracle inspection.",
        )
    return "qa"
