"""Idempotency-Key handling (contract section 1.4): replay identical requests, reject key reuse with a different body."""
import hashlib
import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.errors import DomainError, validation
from app.models import IdempotencyRecord

TTL = timedelta(hours=24)


def body_hash(body) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def begin(ctx, operation: str, key: str | None, body, required: bool) -> tuple[IdempotencyRecord | None, dict | None]:
    """Returns (record, replay). replay = {'status':..,'body':..} when this is a duplicate of a completed request."""
    if not key:
        if required:
            raise validation("SIM-IDEMPOTENCY-KEY-REQUIRED", "Idempotency-Key header is required for this operation.", "Idempotency-Key")
        return None, None
    if len(key) > 128:
        raise validation("SIM-VAL-LENGTH", "Idempotency-Key must be at most 128 characters.", "Idempotency-Key")
    h = body_hash(body)
    now = ctx.now()
    principal = f"{ctx.actor_type}:{ctx.actor_ref}"
    existing = ctx.db.execute(select(IdempotencyRecord).where(IdempotencyRecord.tenant_id == ctx.tenant_id,
                                                              IdempotencyRecord.principal_ref == principal,
                                                              IdempotencyRecord.operation == operation,
                                                              IdempotencyRecord.idem_key == key)).scalar_one_or_none()
    if existing is not None and existing.expires_at <= now:
        ctx.db.delete(existing)
        ctx.db.flush()
        existing = None
    if existing is not None:
        if existing.request_sha256 != h:
            raise DomainError("SIM-IDEMPOTENCY-KEY-REUSED", "Idempotency-Key was already used with a different request body.", 422,
                              kind="conflict", field="Idempotency-Key")
        if existing.state != "COMPLETED":
            raise DomainError("SIM-IDEMPOTENCY-IN-PROGRESS", "A request with this Idempotency-Key is in progress.", 409, kind="conflict",
                              headers={"Retry-After": "1"})
        return existing, {"status": existing.response_status, "body": existing.response_body}
    rec = IdempotencyRecord(tenant_id=ctx.tenant_id, principal_ref=principal, operation=operation, idem_key=key, request_sha256=h,
                            state="IN_PROGRESS", expires_at=now + TTL)
    sp = ctx.db.begin_nested()
    try:
        ctx.db.add(rec)
        ctx.db.flush()
        sp.commit()
    except IntegrityError:
        sp.rollback()
        raise DomainError("SIM-IDEMPOTENCY-IN-PROGRESS", "A request with this Idempotency-Key is in progress.", 409, kind="conflict",
                          headers={"Retry-After": "1"})
    return rec, None


def complete(ctx, rec: IdempotencyRecord | None, status: int, body) -> None:
    if rec is None:
        return
    rec.state, rec.response_status, rec.response_body = "COMPLETED", status, json.loads(json.dumps(body, default=str))
    ctx.db.flush()
