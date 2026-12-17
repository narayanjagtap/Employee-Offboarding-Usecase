"""Auth, errors, request ids, fault injection, idempotency and audit helpers."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import uuid
from datetime import timedelta

from fastapi import Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import AccessToken, AuditEvent, Fault, IdempotencyRecord, as_utc, get_db, now

settings = get_settings()


class SimError(Exception):
    """Canonical error: {result_code, message, request_id}."""

    def __init__(self, status: int, result_code: str, message: str, extra: dict | None = None,
                 headers: dict | None = None):
        super().__init__(message)
        self.status, self.result_code, self.message = status, result_code, message
        self.extra, self.headers = extra or {}, headers or {}


def request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if not rid:
        rid = f"req-m365-{uuid.uuid4().hex[:10]}"
        request.state.request_id = rid
    return rid


def error_response(request: Request, exc: SimError) -> JSONResponse:
    body = {"result_code": exc.result_code, "message": exc.message, "request_id": request_id(request), **exc.extra}
    return JSONResponse(status_code=exc.status, content=body, headers=exc.headers)


# ---------------- OAuth client credentials ----------------

def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_token(db: Session, client_id: str | None, client_secret: str | None) -> dict:
    if not client_id or not client_secret:
        raise SimError(401, "INVALID_CLIENT", "client_id and client_secret are required")
    ok_id = hmac.compare_digest(client_id, settings.runtime_client_id)
    ok_secret = hmac.compare_digest(client_secret, settings.runtime_client_secret)
    if not (ok_id and ok_secret):
        raise SimError(401, "INVALID_CLIENT", "Unknown client or bad secret")
    raw = f"m365tok_{secrets.token_urlsafe(32)}"
    db.add(AccessToken(token_hash=_hash(raw), client_id=client_id,
                       expires_at=now(db) + timedelta(seconds=settings.token_ttl_seconds)))
    return {"access_token": raw, "token_type": "Bearer", "expires_in": settings.token_ttl_seconds,
            "scope": "m365.read m365.write purview.read"}


def parse_basic(header: str | None) -> tuple[str | None, str | None]:
    if not header or not header.lower().startswith("basic "):
        return None, None
    try:
        cid, csec = base64.b64decode(header.split(" ", 1)[1]).decode().split(":", 1)
        return cid, csec
    except Exception:
        return None, None


def require_runtime(request: Request, authorization: str | None = Header(default=None),
                    x_tenant_id: str | None = Header(default=None), db: Session = Depends(get_db)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise SimError(401, "UNAUTHENTICATED", "Bearer token required")
    raw = authorization.split(" ", 1)[1].strip()
    shared = settings.shared_demo_token
    if shared and len(shared) >= 24 and hmac.compare_digest(raw, shared):
        client = settings.runtime_client_id  # alias of the runtime client, same permissions
    else:
        tok = db.get(AccessToken, _hash(raw))
        if not tok or as_utc(tok.expires_at) < now(db):
            raise SimError(401, "UNAUTHENTICATED", "Invalid or expired token")
        client = tok.client_id
    # Tokens are opaque (no tenant claim), so the tenant is asserted by the optional X-Tenant-Id header.
    # No header = single-tenant behaviour as before. A different tenant gets no data.
    if x_tenant_id is not None and not hmac.compare_digest(x_tenant_id.strip(), settings.tenant_id):
        audit(db, client, "CROSS_TENANT_REJECTED", request.url.path, "CROSS_TENANT_FORBIDDEN", request_id(request),
              {"summary": f"Request for tenant '{x_tenant_id}' refused; this simulator serves '{settings.tenant_id}'",
               "requested_tenant": x_tenant_id})
        raise SimError(403, "CROSS_TENANT_FORBIDDEN", "Request tenant does not match this tenant; no data returned")
    return client


def require_admin(x_admin_key: str | None = Header(default=None)) -> str:
    if not x_admin_key or not hmac.compare_digest(x_admin_key, settings.admin_api_key):
        raise SimError(401, "UNAUTHENTICATED", "X-Admin-Key required")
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

# Persistent modes are scenario conditions, not one-shot faults: they apply while the rule exists (until the
# faults are cleared) and are never consumed by check_fault.
PERSISTENT_MODES = {"HOLD_STATUS_UNKNOWN", "HOLD_STATUS_STALE"}


def check_fault(db: Session, operation: str, target_id: str) -> str | None:
    """Return the fault mode to apply to this call, if a configured rule fires now."""
    rules = db.query(Fault).filter(Fault.operation == operation, Fault.fired.is_(False),
                                   Fault.mode.notin_(PERSISTENT_MODES)).all()
    for rule in rules:
        if rule.target_id and rule.target_id != target_id:
            continue
        rule.seen += 1
        if rule.seen == rule.occurrence:
            rule.fired = True
            db.flush()
            return rule.mode
    db.flush()
    return None


def raise_for_http_fault(mode: str | None) -> None:
    if mode == "HTTP_503":
        raise SimError(503, "RETRYABLE_ERROR", "Service temporarily unavailable (injected)")
    if mode == "HTTP_429":
        raise SimError(429, "RETRYABLE_ERROR", "Too many requests (injected)", headers={"Retry-After": "5"})
    if mode == "PERMISSION_DENIED":
        raise SimError(403, "PERMISSION_DENIED", "Connector lacks permission (injected)")


def raise_if_timeout_after_mutation(mode: str | None) -> None:
    """Call AFTER the change is applied (and audited). The change is committed (get_db commits on SimError) but
    the caller sees a gateway timeout and must verify the target before retrying."""
    if mode == "TIMEOUT_AFTER_MUTATION":
        raise SimError(504, "UNKNOWN_OUTCOME", "Gateway timeout after the request was sent (injected): "
                                               "the change may have been applied; read the target back before retrying")


# ---------------- idempotency ----------------

def fingerprint(path: str, body: dict) -> str:
    return hashlib.sha256(json.dumps({"p": path, "b": body}, sort_keys=True, default=str).encode()).hexdigest()


def idem_lookup(db: Session, key: str | None, fp: str) -> IdempotencyRecord | None:
    if not key:
        return None
    rec = db.get(IdempotencyRecord, key)
    if rec and rec.fingerprint != fp:
        raise SimError(409, "CONFLICT", "Idempotency-Key reused with a different request")
    return rec


def idem_store(db: Session, key: str | None, fp: str, status: int, body: dict) -> None:
    if key:
        db.merge(IdempotencyRecord(key=key, fingerprint=fp, status_code=status, body=body))


# ---------------- audit ----------------

def audit(db: Session, actor: str, action: str, target_id: str, outcome: str, rid: str = "",
          detail: dict | None = None) -> None:
    db.add(AuditEvent(at=now(db), actor=actor, action=action, target_id=target_id, outcome=outcome,
                      request_id=rid, detail=detail or {}))
