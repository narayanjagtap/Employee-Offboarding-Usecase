"""Append-only audit trail with a per-tenant SHA-256 hash chain (security architecture section 10)."""
import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.db import new_session
from app.core.logging import redact
from app.models import AuditEvent, TenantCounter

GENESIS = "0" * 64


def _canonical(row: dict) -> str:
    return json.dumps(row, sort_keys=True, default=str, separators=(",", ":"))


def write(db, *, tenant_id: int | None, logical_at: datetime, actor_type: str, actor_ref: str, surface: str, action: str,
          outcome: str, request_id: str, target_type: str | None = None, target_ref: str | None = None,
          correlation_id: str | None = None, before: dict | None = None, after: dict | None = None) -> AuditEvent:
    chain_tenant = tenant_id or 0
    head = None
    if tenant_id:
        head = db.execute(select(TenantCounter).where(TenantCounter.tenant_id == tenant_id, TenantCounter.name == "audit_head")
                          .with_for_update()).scalar_one_or_none()
        if head is None:
            head = TenantCounter(tenant_id=tenant_id, name="audit_head", value=0, text_value=GENESIS)
            db.add(head)
            db.flush()
    prev = head.text_value if head else GENESIS
    body = {"tenant_id": tenant_id, "occurred_logical_at": logical_at.astimezone(timezone.utc).isoformat(), "actor_type": actor_type,
            "actor_ref": actor_ref, "surface": surface, "action": action, "target_type": target_type, "target_ref": target_ref,
            "outcome": outcome, "request_id": request_id, "correlation_id": correlation_id,
            "before": redact(before) if before else None, "after": redact(after) if after else None}
    digest = hashlib.sha256((prev + _canonical(body)).encode()).hexdigest()
    ev = AuditEvent(tenant_id=tenant_id, occurred_logical_at=logical_at, actor_type=actor_type, actor_ref=actor_ref, surface=surface,
                    action=action, target_type=target_type, target_ref=target_ref, outcome=outcome, request_id=request_id,
                    correlation_id=correlation_id, before=body["before"], after=body["after"], prev_hash=prev, hash=digest)
    db.add(ev)
    if head is not None:
        head.text_value = digest
        head.value += 1
    db.flush()
    _ = chain_tenant
    return ev


def record(ctx, action: str, target_type: str | None = None, target_ref: str | None = None, outcome: str = "SUCCESS",
           before: dict | None = None, after: dict | None = None) -> AuditEvent:
    """Audit inside the caller's transaction (rolled back together with a failed mutation)."""
    return write(ctx.db, tenant_id=ctx.tenant_id, logical_at=ctx.now(), actor_type=ctx.actor_type, actor_ref=ctx.actor_ref,
                 surface=ctx.surface, action=action, outcome=outcome, request_id=ctx.request_id, target_type=target_type,
                 target_ref=target_ref, correlation_id=ctx.correlation_id, before=before, after=after)


def record_independent(*, tenant_id: int | None, actor_type: str, actor_ref: str, surface: str, action: str, outcome: str,
                       request_id: str, target_type: str | None = None, target_ref: str | None = None,
                       correlation_id: str | None = None, after: dict | None = None, logical_at: datetime | None = None) -> None:
    """Audit in its own transaction (denials, failed logins) so it survives the caller's rollback."""
    db = new_session()
    try:
        if logical_at is None:
            from app.services import clock
            logical_at = clock.now(db, tenant_id) if tenant_id else datetime.now(timezone.utc)
        write(db, tenant_id=tenant_id, logical_at=logical_at, actor_type=actor_type, actor_ref=actor_ref, surface=surface,
              action=action, outcome=outcome, request_id=request_id, target_type=target_type, target_ref=target_ref,
              correlation_id=correlation_id, after=after)
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def verify_chain(db, tenant_id: int, limit: int | None = None) -> dict:
    q = select(AuditEvent).where(AuditEvent.tenant_id == tenant_id).order_by(AuditEvent.id)
    rows = db.execute(q).scalars().all()
    if limit:
        rows = rows[-limit:]
    prev = rows[0].prev_hash if rows else GENESIS
    for r in rows:
        body = {"tenant_id": r.tenant_id, "occurred_logical_at": r.occurred_logical_at.astimezone(timezone.utc).isoformat(),
                "actor_type": r.actor_type, "actor_ref": r.actor_ref, "surface": r.surface, "action": r.action,
                "target_type": r.target_type, "target_ref": r.target_ref, "outcome": r.outcome, "request_id": r.request_id,
                "correlation_id": r.correlation_id, "before": r.before, "after": r.after}
        if r.prev_hash != prev or hashlib.sha256((prev + _canonical(body)).encode()).hexdigest() != r.hash:
            return {"valid": False, "checked": len(rows), "broken_at_id": r.id}
        prev = r.hash
    return {"valid": True, "checked": len(rows), "broken_at_id": None}
