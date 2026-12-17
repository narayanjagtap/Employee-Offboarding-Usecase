"""Authentication dependencies and transactional write helpers."""

from typing import Any, Callable

from fastapi import Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core import clock
from app.core.config import get_settings
from app.core.database import unit_of_work
from app.core.errors import DENIED, RETRYABLE, DomainError
from app.core.logging import correlation_id_var
from app.core.security import ct_equals, verify_session
from app.models import Reviewer, Tenant
from app.services.auth import authenticate_bearer, require_scope
from app.services.common import Principal, audit
from app.services.idempotency import run_idempotent

UI_COOKIE = "paysim_ui"
CSRF_COOKIE = "paysim_csrf"
READ_SCOPES = {"finance.clearance.read", "finance.approvals.read", "finance.reports.read"}


def reviewer_principal(db, subject: str) -> Principal | None:
    tenant_slug, reviewer_id = subject.split(":", 1)
    tenant = db.execute(select(Tenant).where(Tenant.slug == tenant_slug)).scalar_one_or_none()
    if tenant is None:
        return None
    rv = db.execute(select(Reviewer).where(Reviewer.tenant_id == tenant.id, Reviewer.reviewer_id == reviewer_id,
                                           Reviewer.active.is_(True))).scalar_one_or_none()
    if rv is None:
        return None
    roles = set(rv.roles.split(","))
    scopes = set(READ_SCOPES)
    if roles & {"PAYROLL_REVIEWER", "FINANCE_APPROVER", "HR_APPROVER"}:
        scopes.add("finance.approvals.decide")
    if "FINANCE_APPROVER" in roles:
        scopes.add("finance.obligations.write")
    if "SIM_ADMIN" in roles:
        scopes.add("sim.admin")
    if "PAYROLL_OPERATOR" in roles:  # SupportFlo Demo V1: may submit final pay from the portal "Final pay" screen
        scopes.add("finance.final_pay.submit")
    return Principal(tenant.id, tenant.slug, rv.reviewer_id, "REVIEWER", scopes, reviewer_id=rv.reviewer_id)


def principal(request: Request, authorization: str | None = Header(default=None)) -> Principal:
    with unit_of_work() as db:
        if authorization:
            return authenticate_bearer(db, authorization)
        subject = verify_session(get_settings().ui_session_secret, request.cookies.get(UI_COOKIE))
        if subject:
            p = reviewer_principal(db, subject)
            if p is not None:
                if request.method not in ("GET", "HEAD") and not ct_equals(
                        request.headers.get("X-CSRF-Token"), request.cookies.get(CSRF_COOKIE)):
                    raise DomainError(403, DENIED, "CSRF_TOKEN_INVALID", "Missing or invalid X-CSRF-Token.")
                return p
        return authenticate_bearer(db, None)


def admin_principal(request: Request, x_admin_key: str | None = Header(default=None)) -> Principal:
    if x_admin_key and ct_equals(x_admin_key, get_settings().admin_api_key):
        return Principal("TEN-DEMO", get_settings().default_tenant_slug, "sim-admin", "ADMIN", {"sim.admin"})
    subject = verify_session(get_settings().ui_session_secret, request.cookies.get(UI_COOKIE))
    if subject:
        with unit_of_work() as db:
            p = reviewer_principal(db, subject)
        if p is not None and p.has("sim.admin"):
            if request.method not in ("GET", "HEAD") and not ct_equals(
                    request.headers.get("X-CSRF-Token"), request.cookies.get(CSRF_COOKIE)):
                raise DomainError(403, DENIED, "CSRF_TOKEN_INVALID", "Missing or invalid X-CSRF-Token.")
            return Principal(p.tenant_id, p.tenant_slug, p.actor_id, "ADMIN", {"sim.admin"})
    raise DomainError(401, DENIED, "ADMIN_AUTH_REQUIRED", "Admin plane requires X-Admin-Key or an admin UI session.")


def envelope(status: str, message_code: str, operation_id: str | None = None, execution_id: str | None = None,
             **data: Any) -> dict:
    out = {"execution_id": execution_id, "operation_id": operation_id, "status": status,
           "request_id": correlation_id_var.get("-"), "observed_at": clock.now().isoformat(),
           "message_code": message_code}
    out.update(data)
    return out


def read(p: Principal, scope: str, fn: Callable[[Any], Any]) -> Any:
    require_scope(p, scope)
    with unit_of_work() as db:
        return fn(db)


def check_runtime_fault(p: Principal, operation: str, refs_fn: Callable[[Any], list[str | None]] | None = None) -> None:
    """Admin-injected HTTP_503 / HTTP_429 for a runtime write. Runs BEFORE the business transaction (only the fault
    counter is decremented), so a faulted call has no business side effect and is safe to retry."""
    from app.services import provider
    with unit_of_work() as db:
        refs = refs_fn(db) if refs_fn else []
        mode = provider.take_fault(db, p.tenant_id, operation, *(refs or [None]))
    if not mode:
        return
    retry_after = str(get_settings().fault_retry_after_seconds)
    if mode == "HTTP_429":
        raise DomainError(429, RETRYABLE, "RATE_LIMITED", f"Too many requests (injected fault on {operation}). "
                          "Nothing was written; retry after the Retry-After interval.",
                          {"injected_fault": True, "retry_after_seconds": int(retry_after)}, {"Retry-After": retry_after})
    raise DomainError(503, RETRYABLE, "SERVICE_UNAVAILABLE", f"Service unavailable (injected fault on {operation}). "
                      "Nothing was written; retry after the Retry-After interval.",
                      {"injected_fault": True, "retry_after_seconds": int(retry_after)}, {"Retry-After": retry_after})


def write(p: Principal, scope: str | None, action: str, request: Request, body: Any,
          fn: Callable[[Any], tuple[int, dict]], idem_required: bool = True, target: str | None = None,
          fault_op: str | None = None, fault_refs: Callable[[Any], list[str | None]] | None = None) -> JSONResponse:
    """Run a write in one serialised transaction with idempotency; audit rejections in a separate tx."""
    try:
        if scope:
            require_scope(p, scope)
        if fault_op:
            check_runtime_fault(p, fault_op, fault_refs)
        key = request.headers.get("Idempotency-Key") or (body or {}).get("idempotency_key")
        clean = {k: v for k, v in (body or {}).items() if k != "idempotency_key"}
        with unit_of_work() as db:
            code, payload, replay = run_idempotent(db, p, key, f"{request.method} {request.url.path}", clean,
                                                   lambda: fn(db), required=idem_required)
    except DomainError as exc:
        with unit_of_work() as db:
            audit(db, tenant_id=p.tenant_id, actor=p.actor_id, actor_type=p.actor_type, action=action,
                  target_ref=target, result="REJECTED", error_code=exc.message_code, detail={"detail": exc.detail})
        raise
    headers = {"Idempotent-Replay": "true"} if replay else {}
    return JSONResponse(status_code=code, content=payload, headers=headers)
