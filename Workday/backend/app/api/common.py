"""Request plumbing shared by all routers: request IDs, surface detection, per-surface error rendering, contexts, faults, mutations."""
import json
import logging
import re
import time
from datetime import date, datetime, timezone
from typing import Any, Callable

from fastapi import Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import DomainError
from app.core.ids import new_request_id
from app.core.logging import log
from app.models import ConsoleUser, Tenant
from app.security import console_auth, oauth, principal as psvc, qa_keys, ratelimit
from app.services import audit, faults, idempotency
from app.services.context import Ctx

logger = logging.getLogger("wdsim.api")
CORR_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
NATIVE_PREFIXES = ("/staffing/", "/common/", "/businessProcess/", "/wql/")


def surface_of(path: str) -> str:
    if path.startswith(NATIVE_PREFIXES):
        return "REST_NATIVE"
    if path.startswith("/v1/workday"):
        return "CANONICAL"
    if path.startswith("/ccx/service"):
        return "SOAP"
    if path.startswith("/console/"):
        return "CONSOLE"
    if path.startswith("/qa/"):
        return "QA"
    if path.startswith("/auth/"):
        return "AUTH"
    return "SYSTEM"


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = new_request_id()
        corr = request.headers.get("x-correlation-id")
        request.state.request_id = rid
        request.state.correlation_id = corr if corr and CORR_RE.match(corr) else None
        request.state.surface = surface_of(request.url.path)
        t0 = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        if request.state.correlation_id:
            response.headers["X-Correlation-ID"] = request.state.correlation_id
        if request.state.surface not in ("SYSTEM",):
            response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        lt = getattr(request.state, "logical_time", None)
        if lt is not None and request.state.surface in ("CANONICAL", "CONSOLE", "QA"):
            response.headers["X-WDSim-Logical-Time"] = iso(lt)
        log(logger, logging.INFO, "request", request_id=rid, method=request.method, path=request.url.path, status=response.status_code,
            surface=request.state.surface, ms=round((time.perf_counter() - t0) * 1000, 1))
        return response


def iso(dt: datetime | date | None) -> str | None:
    if dt is None:
        return None
    if isinstance(dt, datetime):
        return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return dt.isoformat()


def iso_ms(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.astimezone(timezone.utc).microsecond // 1000:03d}Z"


# ------------------------------------------------------------------ error rendering
def render_error(request: Request, e: DomainError) -> Response:
    surface = getattr(request.state, "surface", surface_of(request.url.path))
    rid = getattr(request.state, "request_id", "-")
    headers = dict(e.headers)
    if surface == "REST_NATIVE":
        if e.status == 401:
            body: dict[str, Any] = {"error": "invalid_token"}
        elif e.status == 400 and e.kind == "validation":
            body = {"error": "Invalid request.", "errors": [{"error": e.message, "code": e.code, "field": e.field, "path": f"/{e.field}" if e.field else None}]}
        else:
            body = {"error": e.message, "code": e.code, "field": e.field, "path": f"/{e.field}" if e.field else None}
        body = {k: v for k, v in body.items() if v is not None}
        if "errors" in body:
            body["errors"] = [{k: v for k, v in x.items() if v is not None} for x in body["errors"]]
    else:
        body = {"error": e.message, "code": e.code, "errors": [{"error": e.message, "code": e.code, "field": e.field}],
                "request_id": rid, "result_code": e.result_code}
        if e.extra:
            body["details"] = e.extra
    return JSONResponse(body, status_code=e.status, headers=headers)


async def domain_error_handler(request: Request, e: DomainError):
    return render_error(request, e)


async def validation_error_handler(request: Request, e: RequestValidationError):
    errs = e.errors()
    first = errs[0] if errs else {"msg": "Invalid request", "loc": []}
    field = ".".join(str(x) for x in first.get("loc", [])[1:]) or None
    surface = getattr(request.state, "surface", surface_of(request.url.path))
    rid = getattr(request.state, "request_id", "-")
    items = [{"error": x.get("msg"), "code": "SIM-VAL-REQUEST", "field": ".".join(str(y) for y in x.get("loc", [])[1:]) or None} for x in errs]
    if surface == "REST_NATIVE":
        return JSONResponse({"error": "Invalid request.", "errors": [{k: v for k, v in i.items() if v is not None} for i in items]}, 400)
    return JSONResponse({"error": first.get("msg", "Invalid request"), "code": "SIM-VAL-REQUEST", "errors": items, "request_id": rid,
                         "result_code": "POLICY_BLOCKED", "field": field}, 400)


async def integrity_error_handler(request: Request, e: Exception):
    """A unique/foreign-key violation that slipped past service checks: the transaction was rolled back; report a conflict."""
    rid = getattr(request.state, "request_id", "-")
    logger.warning("integrity error request_id=%s path=%s: %s", rid, request.url.path, type(getattr(e, "orig", e)).__name__)
    return render_error(request, DomainError("SIM-CONFLICT-CONSTRAINT", "The change conflicts with existing data.", 409, kind="conflict"))


async def unhandled_error_handler(request: Request, e: Exception):
    rid = getattr(request.state, "request_id", "-")
    logger.exception("unhandled error request_id=%s path=%s", rid, request.url.path)
    surface = getattr(request.state, "surface", surface_of(request.url.path))
    if surface == "REST_NATIVE":
        return JSONResponse({"error": "An unexpected error occurred.", "code": "SIM-INTERNAL"}, 500)
    return JSONResponse({"error": "An unexpected error occurred.", "code": "SIM-INTERNAL", "request_id": rid, "result_code": "UNKNOWN_OUTCOME"}, 500)


# ------------------------------------------------------------------ runtime (OAuth bearer) context
def runtime_principal(request: Request, db: Session) -> tuple[Tenant, psvc.RuntimePrincipal]:
    res = oauth.authenticate_bearer(db, request.headers.get("authorization"))
    if res is None:
        raise DomainError("SIM-UNAUTHENTICATED", "Missing, invalid or expired bearer token.", 401, kind="auth",
                          headers={"WWW-Authenticate": "Bearer"})
    return res


def make_ctx(request: Request, db: Session, tenant: Tenant, actor_type: str, actor_ref: str, principal=None) -> Ctx:
    ctx = Ctx(db=db, tenant=tenant, actor_type=actor_type, actor_ref=actor_ref, surface=request.state.surface,
              request_id=request.state.request_id, correlation_id=request.state.correlation_id,
              external_request_id=(request.headers.get("wd-external-request-id") or "")[:50] or None, principal=principal)
    request.state.logical_time = ctx.now()
    return ctx


def runtime_ctx(request: Request, db: Session = Depends(get_db)) -> Ctx:
    tenant, p = runtime_principal(request, db)
    ratelimit.check(f"rt:{p.actor_ref}", 600)
    return make_ctx(request, db, tenant, p.actor_type, p.actor_ref, p)


def fault_gate(ctx: Ctx, operation: str, target: dict | None = None) -> Any:
    rule = faults.evaluate(ctx, ctx.surface, operation, target or {})
    faults.raise_pre(rule, soap=ctx.surface == "SOAP")
    return rule


def deny_audit(ctx: Ctx, action: str, e: DomainError) -> None:
    audit.record_independent(tenant_id=ctx.tenant_id, actor_type=ctx.actor_type, actor_ref=ctx.actor_ref, surface=ctx.surface,
                             action=action, outcome="DENIED", request_id=ctx.request_id, correlation_id=ctx.correlation_id,
                             after={"code": e.code})


# ------------------------------------------------------------------ console context
class ConsoleCtx(Ctx):
    pass


def _console_base(request: Request, db: Session):
    sess = console_auth.session_for(db, request.cookies.get(console_auth.COOKIE))
    if sess is None:
        raise DomainError("SIM-UNAUTHENTICATED", "Sign in required.", 401, kind="auth")
    user = db.get(ConsoleUser, sess.user_id)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        console_auth.check_csrf(sess, request.headers.get("x-csrf-token"))
    return sess, user


def console_tenant(request: Request, db: Session, user: ConsoleUser) -> Tenant:
    alias = request.headers.get("x-wdsim-tenant")
    q = select(Tenant).order_by(Tenant.id)
    tenants = [t for t in db.execute(q).scalars() if t.id in (user.tenant_ids or []) or "SCENARIO_ADMIN" in user.roles or "SECURITY_ADMIN" in user.roles]
    if alias:
        t = next((t for t in tenants if t.tenant_alias == alias), None)
        if t is None:
            raise DomainError("SIM-TENANT-FORBIDDEN", "You do not have access to that tenant.", 403, kind="permission")
        return t
    if not tenants:
        raise DomainError("SIM-NO-TENANT", "No tenant is available. Seed a scenario first.", 409, kind="conflict")
    return tenants[0]


def console_ctx(request: Request, db: Session = Depends(get_db)) -> Ctx:
    sess, user = _console_base(request, db)
    ratelimit.check(f"con:{user.id}", 1200)
    tenant = console_tenant(request, db, user)
    ctx = make_ctx(request, db, tenant, "CONSOLE_USER", user.username, None)
    ctx.user = user  # type: ignore[attr-defined]
    ctx.session = sess  # type: ignore[attr-defined]
    return ctx


def console_user_only(request: Request, db: Session = Depends(get_db)):
    """Session without tenant resolution (session info, logout)."""
    sess, user = _console_base(request, db)
    return db, sess, user


def require_roles(ctx: Ctx, *roles: str) -> None:
    user = ctx.user  # type: ignore[attr-defined]
    if not set(roles) & set(user.roles):
        raise DomainError("SIM-ROLE-REQUIRED", f"This action requires one of the roles: {', '.join(roles)}.", 403, kind="permission")


def acting_worker_id(ctx: Ctx) -> int | None:
    """Console approvals: HR_ADMIN may act on any task; others must be the assignee (mapped through worker_number)."""
    user = ctx.user  # type: ignore[attr-defined]
    if "HR_ADMIN" in user.roles:
        return None
    from app.services import workers as wsvc
    if not user.worker_number:
        raise DomainError("SIM-BP-NOT-ASSIGNEE", "Your console user is not linked to a worker and cannot act on tasks.", 403, kind="permission")
    w = wsvc.find_worker(ctx, "ANY_NUMBER", user.worker_number)
    if w is None:
        raise DomainError("SIM-BP-NOT-ASSIGNEE", "Your linked worker does not exist in this tenant.", 403, kind="permission")
    return w.id


# ------------------------------------------------------------------ QA context
def qa_ctx(request: Request, db: Session = Depends(get_db)) -> Ctx:
    s = get_settings()
    if not s.qa_api_enabled or s.production_like:
        raise DomainError("SIM-NOT-FOUND", "Not found.", 404, kind="not_found")
    key = qa_keys.verify(db, request.headers.get("x-qa-api-key"))
    alias = request.query_params.get("tenant_alias") or request.headers.get("x-wdsim-tenant") or "demo-enterprise"
    t = db.execute(select(Tenant).where(Tenant.tenant_alias == alias)).scalar_one_or_none()
    if t is None or t.id not in key.tenant_ids:
        raise DomainError("SIM-NOT-FOUND", "Tenant not found.", 404, kind="not_found")
    ctx = make_ctx(request, db, t, "QA_KEY", f"qa:{key.key_prefix}", None)
    ctx.qa_key = key  # type: ignore[attr-defined]
    return ctx


# ------------------------------------------------------------------ mutation wrapper
def mutate(ctx: Ctx, request: Request, operation: str, body: Any, fn: Callable[[], tuple[int, Any]], idem_required: bool) -> Response:
    """Idempotency + single commit + audit-on-failure. fn returns (status, json-able body)."""
    key = request.headers.get("idempotency-key")
    rec, replay = idempotency.begin(ctx, operation, key, body, idem_required)
    if replay is not None:
        ctx.db.commit()
        return JSONResponse(replay["body"], status_code=replay["status"], headers={"Idempotent-Replayed": "true"})
    try:
        status, out = fn()
        out = json.loads(json.dumps(out, default=_json_default))
        idempotency.complete(ctx, rec, status, redact_secrets(out))
        ctx.db.commit()
    except DomainError as e:
        ctx.db.rollback()
        deny_audit(ctx, f"{operation}_REJECTED", e)
        raise
    except Exception:
        ctx.db.rollback()
        raise
    return JSONResponse(out, status_code=status)


SECRET_KEYS = {"client_secret", "password", "secret", "new_credentials", "new_console_users", "confirm_token", "access_token"}
REDACTED = "[REDACTED - shown once in the original response]"


def redact_secrets(o):
    """Secrets returned once are never persisted (idempotency replays carry this marker instead)."""
    if isinstance(o, dict):
        return {k: (REDACTED if k in SECRET_KEYS and v not in (None, [], "") else redact_secrets(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [redact_secrets(v) for v in o]
    return o


def direct(ctx: Ctx, operation: str, fn: Callable[[], tuple[int, Any]]) -> Response:
    """Single commit without idempotency (used by seed/reset, which wipe the tenant's idempotency records)."""
    try:
        status, out = fn()
        out = json.loads(json.dumps(out, default=_json_default))
        ctx.db.commit()
    except DomainError as e:
        ctx.db.rollback()
        deny_audit(ctx, f"{operation}_REJECTED", e)
        raise
    except Exception:
        ctx.db.rollback()
        raise
    return JSONResponse(out, status_code=status)


def _json_default(o):
    if isinstance(o, (datetime, date)):
        return iso(o)
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o).__name__)


def page_params(limit: int | None, offset: int | None, default: int, maximum: int) -> tuple[int, int]:
    if limit is None:
        limit = default
    if limit < 1 or limit > maximum:
        raise DomainError("SIM-VAL-LIMIT", f"limit must be between 1 and {maximum}.", 400, kind="validation", field="limit")
    if offset is None:
        offset = 0
    if offset < 0:
        raise DomainError("SIM-VAL-OFFSET", "offset must be >= 0.", 400, kind="validation", field="offset")
    return limit, offset
