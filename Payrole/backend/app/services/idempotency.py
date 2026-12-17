"""Idempotency-Key replay store: same key + same body = stored response; same key + new body = 409."""

from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import DomainError, POLICY_BLOCKED, conflict
from app.core.security import canonical_hash
from app.models import IdempotencyRecord
from app.services.common import Principal, dumps, loads, new_id


def run_idempotent(db: Session, p: Principal, key: str | None, endpoint: str, body: Any,
                   fn: Callable[[], tuple[int, dict]], required: bool = True) -> tuple[int, dict, bool]:
    if not key:
        if required:
            raise DomainError(400, POLICY_BLOCKED, "IDEMPOTENCY_KEY_REQUIRED",
                              "Provide an Idempotency-Key header (or idempotency_key body field) for this write.")
        code, payload = fn()
        return code, payload, False
    if len(key) > 200:
        raise DomainError(400, POLICY_BLOCKED, "IDEMPOTENCY_KEY_INVALID", "Idempotency-Key must be <= 200 chars.")
    req_hash = canonical_hash({"endpoint": endpoint, "body": body})
    rec = db.execute(select(IdempotencyRecord).where(
        IdempotencyRecord.tenant_id == p.tenant_id, IdempotencyRecord.client_id == p.actor_id,
        IdempotencyRecord.idem_key == key)).scalar_one_or_none()
    if rec is not None:
        if rec.request_hash != req_hash:
            raise conflict("IDEMPOTENCY_KEY_REUSED",
                           "This Idempotency-Key was already used with a different request.")
        return rec.status_code, loads(rec.response_json, {}), True
    code, payload = fn()
    db.add(IdempotencyRecord(id=new_id("IDM"), tenant_id=p.tenant_id, client_id=p.actor_id, idem_key=key,
                             endpoint=endpoint, request_hash=req_hash, status_code=code, response_json=dumps(payload)))
    db.flush()
    return code, payload, False
