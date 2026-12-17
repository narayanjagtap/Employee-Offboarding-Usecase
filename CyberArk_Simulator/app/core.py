"""Auth (PVWA session tokens + shared demo token), errors, request ids, faults and simulator audit."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid

from fastapi import Depends, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import AuditEvent, Fault, SessionToken, VaultUser, get_db, now

settings = get_settings()
SHARED_TOKEN_USER = "svc-supportflo"


class SimError(Exception):
    """Error body in the PVWA shape: {ErrorCode, ErrorMessage} (+ request_id)."""

    def __init__(self, status: int, code: str, message: str, headers: dict | None = None, extra: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.headers, self.extra = headers or {}, extra or {}


def request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if not rid:
        rid = f"req-cyb-{uuid.uuid4().hex[:12]}"
        request.state.request_id = rid
    return rid


def case_id(request: Request) -> str | None:
    return (request.headers.get("X-SupportFlo-Case-Id") or "").strip() or None


def error_response(request: Request, exc: SimError) -> JSONResponse:
    body = {"ErrorCode": exc.code, "ErrorMessage": exc.message, **exc.extra, "request_id": request_id(request)}
    return JSONResponse(status_code=exc.status, content=body, headers=exc.headers)


def hash_secret(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------- PVWA logon / tokens ----------------

def logon(db: Session, username: str | None, password: str | None) -> str:
    user = db.query(VaultUser).filter(VaultUser.username == (username or "")).first()
    if (not user or not password or not user.password_hash
            or not hmac.compare_digest(user.password_hash, hash_secret(password))):
        raise SimError(403, "ITATS004E", f"Authentication failure for User [{username}].")
    if not user.enable_user or user.suspended:
        raise SimError(403, "ITATS004E", f"Authentication failure for User [{username}]: user is disabled or "
                                         "suspended.")
    raw = secrets.token_urlsafe(48)
    db.add(SessionToken(token_hash=hash_secret(raw), username=user.username, expires=now() + settings.token_ttl_seconds))
    user.last_login = now()
    return raw


def _raw_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    raw = authorization.strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    return raw or None


def resolve_token(db: Session, authorization: str | None) -> str | None:
    raw = _raw_token(authorization)
    if not raw:
        return None
    shared = settings.shared_demo_token
    if shared and len(shared) >= 24 and hmac.compare_digest(raw, shared):
        return SHARED_TOKEN_USER
    tok = db.get(SessionToken, hash_secret(raw))
    if not tok or tok.expires < now():
        return None
    return tok.username


def logoff(db: Session, authorization: str | None) -> None:
    raw = _raw_token(authorization)
    if raw:
        tok = db.get(SessionToken, hash_secret(raw))
        if tok:
            db.delete(tok)


def require_runtime(request: Request, authorization: str | None = Header(default=None),
                    db: Session = Depends(get_db)) -> str:
    user = resolve_token(db, authorization)
    if not user:
        raise SimError(401, "PASWS006E", "Your session has expired. Please log on again.")
    request.state.vault_user = user
    # Advance-on-read: the simulated CPM finishes any due Change/Verify/Reconcile before this request is served.
    from app.services import advance_cpm  # local import avoids a cycle
    advance_cpm(db)
    return user


def require_admin(x_admin_key: str | None = Header(default=None)) -> str:
    if not x_admin_key or not hmac.compare_digest(x_admin_key, settings.admin_api_key):
        raise SimError(401, "SIM_ADMIN_KEY_REQUIRED", "X-Admin-Key header required (simulator admin plane)")
    return "admin"


# ---------------- UI session cookie (HMAC signed, HttpOnly) ----------------

def sign_session(user: str) -> str:
    sig = hmac.new(settings.session_secret.encode(), user.encode(), hashlib.sha256).hexdigest()
    return f"{user}.{sig}"


def verify_session(value: str | None) -> str | None:
    if not value or "." not in value:
        return None
    user, sig = value.rsplit(".", 1)
    good = hmac.new(settings.session_secret.encode(), user.encode(), hashlib.sha256).hexdigest()
    return user if hmac.compare_digest(sig, good) else None


# ---------------- fault injection ----------------

FAULT_OPS = {"disable_user", "remove_member", "change", "terminate_session", "ccp_retrieve"}
FAULT_MODES = {"HTTP_503", "HTTP_429", "PERMISSION_DENIED", "TIMEOUT_AFTER_MUTATION", "SUCCESS_NO_MUTATION",
               "CPM_CHANGE_FAILED", "DEPENDENT_UPDATE_FAILED"}
CPM_ONLY_MODES = {"CPM_CHANGE_FAILED", "DEPENDENT_UPDATE_FAILED"}


def check_fault(db: Session, operation: str, *targets: str | None) -> str | None:
    """Return the fault mode to apply to this call, if a configured rule fires now. target_id matches any of the
    given identifiers (e.g. user id or username)."""
    ids = {str(t) for t in targets if t is not None}
    for rule in db.query(Fault).filter(Fault.operation == operation, Fault.fired.is_(False)).all():
        if rule.target_id and rule.target_id not in ids:
            continue
        rule.seen += 1
        if rule.seen >= rule.occurrence:
            rule.fired = True
            db.flush()
            return rule.mode
    db.flush()
    return None


def raise_for_http_fault(mode: str | None) -> None:
    if mode == "HTTP_503":
        raise SimError(503, "SIM_SERVICE_UNAVAILABLE", "Service temporarily unavailable (injected fault)")
    if mode == "HTTP_429":
        raise SimError(429, "SIM_TOO_MANY_REQUESTS", "Too many requests (injected fault)", headers={"Retry-After": "5"})
    if mode == "PERMISSION_DENIED":
        raise SimError(403, "SIM_PERMISSION_DENIED", "You are not authorized to perform this action (injected fault)")


def raise_if_timeout_after_mutation(mode: str | None) -> None:
    if mode == "TIMEOUT_AFTER_MUTATION":
        raise SimError(504, "SIM_TIMEOUT_AFTER_MUTATION",
                       "Gateway timeout after the request was sent (injected): the change WAS applied; read the "
                       "target back before retrying")


# ---------------- simulator audit ----------------

def audit(db: Session, actor: str, action: str, target: str, result: str, *, rid: str = "", case: str | None = None,
          before: dict | None = None, after: dict | None = None, detail: str = "") -> None:
    db.add(AuditEvent(at=now(), actor=actor, action=action, target=target, result=result, case_id=case,
                      before=before, after=after, request_id=rid, detail=detail))
    db.flush()
