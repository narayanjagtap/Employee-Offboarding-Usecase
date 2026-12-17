"""Canonical SupportFlo events (SupportFlo design section 8.1) - transactional outbox + webhook deliveries."""
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select

from app.models import OutboxEvent, Termination, WebhookDelivery, WebhookSubscription, Worker
from app.security.hashing import decrypt
from app.services import counters, faults, profile as profile_svc, workers as wsvc

EVENT_TYPES = ["EXIT_APPROVED", "EXIT_UPDATED", "EXIT_RESCINDED", "EMPLOYMENT_REACTIVATED", "CONTRACT_END_APPROVED", "EMERGENCY_EXIT_APPROVED"]
STATUS_CHANGE_TYPES = {"EXIT_UPDATED", "EXIT_RESCINDED"}


def _event_id(ctx, worker: Worker, source_version: int, suffix: str = "") -> str:
    digits = "".join(ch for ch in worker.worker_number if ch.isdigit()) or worker.worker_number
    base = f"evt-{digits}-{suffix}{source_version}"
    cand, n = base, 2
    while ctx.db.execute(select(OutboxEvent.id).where(OutboxEvent.tenant_id == ctx.tenant_id, OutboxEvent.event_id == cand)).first():
        cand, n = f"{base}-{n}", n + 1
    return cand


def emit(ctx, event_type: str, term: Termination, source_version: int, employment_id: str | None = None, suffix: str = "") -> OutboxEvent:
    from app.services.terminations import effective_at_of
    worker = ctx.db.get(Worker, term.worker_id)
    manager = wsvc.manager_of(ctx, worker)
    _, prof = profile_svc.active(ctx.db, ctx.tenant_id)
    now = ctx.now()
    payload = {
        "schema_version": "1.0", "tenant_id": ctx.tenant.tenant_alias, "source": "workday-sim",
        "event_id": _event_id(ctx, worker, source_version, suffix), "exit_id": term.exit_id, "source_version": source_version,
        "event_type": event_type, "occurred_at": now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "worker_id": worker.worker_number, "employment_id": employment_id or term.job.employment_id,
        "exit_type": term.reason.exit_type,
        "effective_at": effective_at_of(term).astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "effective_timezone": term.effective_timezone, "country": term.job.position.location.country_code,
        "manager_id": manager.worker_number if manager else None, "approval_ref": term.approval_ref,
        "risk_flag": term.risk_flag, "confidentiality": term.confidentiality,
    }
    delay = 0
    if prof.event_delivery_mode == "ORCHESTRATE_DELAY":
        delay = prof.orchestrate_delay_seconds
    elif prof.event_delivery_mode == "STATUS_CHANGE_SCHEDULED" and event_type in STATUS_CHANGE_TYPES:
        delay = prof.status_change_delay_seconds
    rule = faults.evaluate(ctx, "OUTBOX", event_type, {"worker_id": worker.worker_number, "exit_id": term.exit_id})
    if rule and rule.mode == "EVENT_DELAY":
        delay += int(rule.params.get("seconds", 900))
    seq = counters.next_value(ctx.db, ctx.tenant_id, "outbox_seq")
    ev = OutboxEvent(tenant_id=ctx.tenant_id, event_id=payload["event_id"], sequence=seq, event_type=event_type, exit_id=term.exit_id,
                     worker_number=worker.worker_number, employment_id=payload["employment_id"], source_version=source_version,
                     payload=payload, occurred_logical_at=now, available_at=now + timedelta(seconds=delay))
    ctx.db.add(ev)
    ctx.db.flush()
    schedule_deliveries(ctx.db, ev)
    return ev


def schedule_deliveries(db, ev: OutboxEvent, subscription_ids: list[int] | None = None) -> list[WebhookDelivery]:
    subs = db.execute(select(WebhookSubscription).where(WebhookSubscription.tenant_id == ev.tenant_id, WebhookSubscription.enabled)).scalars()
    out = []
    for s in subs:
        if ev.event_type not in s.event_types or (subscription_ids and s.id not in subscription_ids):
            continue
        last = db.execute(select(WebhookDelivery.attempt).where(WebhookDelivery.outbox_event_id == ev.id, WebhookDelivery.subscription_id == s.id)
                          .order_by(WebhookDelivery.attempt.desc())).first()
        d = WebhookDelivery(tenant_id=ev.tenant_id, outbox_event_id=ev.id, subscription_id=s.id, attempt=(last[0] + 1) if last else 1,
                            status="PENDING", next_attempt_at=ev.available_at)
        db.add(d)
        out.append(d)
    db.flush()
    return out


def _feed_filters(q, event_types: list[str] | None, exit_id: str | None):
    if event_types:
        q = q.where(OutboxEvent.event_type.in_(event_types))
    if exit_id:
        q = q.where(OutboxEvent.exit_id == exit_id)
    return q


def first_unavailable_sequence(ctx, after_sequence: int, event_types: list[str] | None = None,
                               exit_id: str | None = None) -> int | None:
    """Lowest sequence after the cursor that is not yet available (delayed delivery). The feed never returns
    anything at or beyond it, so a cursor poller cannot skip a delayed event that has a lower sequence."""
    q = select(func.min(OutboxEvent.sequence)).where(OutboxEvent.tenant_id == ctx.tenant_id, OutboxEvent.sequence > after_sequence,
                                                     OutboxEvent.available_at > ctx.now())
    return ctx.db.execute(_feed_filters(q, event_types, exit_id)).scalar()


def feed(ctx, after_sequence: int, limit: int, event_types: list[str] | None, exit_id: str | None) -> tuple[list[OutboxEvent], bool]:
    q = select(OutboxEvent).where(OutboxEvent.tenant_id == ctx.tenant_id, OutboxEvent.sequence > after_sequence,
                                  OutboxEvent.available_at <= ctx.now()).order_by(OutboxEvent.sequence)
    q = _feed_filters(q, event_types, exit_id)
    blocked_at = first_unavailable_sequence(ctx, after_sequence, event_types, exit_id)
    if blocked_at is not None:
        q = q.where(OutboxEvent.sequence < blocked_at)
    rows = list(ctx.db.execute(q.limit(limit + 1)).scalars())
    return rows[:limit], len(rows) > limit


def sign(secret: str, timestamp: int, body: bytes) -> str:
    return "v1=" + hmac.new(secret.encode(), str(timestamp).encode() + b"." + body, hashlib.sha256).hexdigest()


def _blocked_by_earlier_version(db, d: WebhookDelivery, ev: OutboxEvent) -> bool:
    """Per exit_id ordering: wait while an earlier version for the same subscription is still pending/failed (not gave up)."""
    q = (select(WebhookDelivery.id).join(OutboxEvent, OutboxEvent.id == WebhookDelivery.outbox_event_id)
         .where(WebhookDelivery.subscription_id == d.subscription_id, OutboxEvent.exit_id == ev.exit_id,
                OutboxEvent.sequence < ev.sequence, WebhookDelivery.status.in_(["PENDING", "FAILED"])))
    return db.execute(q).first() is not None


def deliver_due(db, tenant_ids: list[int] | None = None, now_fn=None, client: httpx.Client | None = None, limit: int = 50) -> int:
    """Called by the worker: send due webhook deliveries. Returns number of attempts made."""
    from app.services import clock
    q = (select(WebhookDelivery).where(WebhookDelivery.status == "PENDING").order_by(WebhookDelivery.id)
         .with_for_update(skip_locked=True).limit(limit))
    if tenant_ids:
        q = q.where(WebhookDelivery.tenant_id.in_(tenant_ids))
    sent = 0
    own_client = client is None
    client = client or httpx.Client(timeout=10.0, follow_redirects=False)
    try:
        for d in list(db.execute(q).scalars()):
            now = now_fn(d.tenant_id) if now_fn else clock.now(db, d.tenant_id)
            if d.next_attempt_at and d.next_attempt_at > now:
                continue
            ev = db.get(OutboxEvent, d.outbox_event_id)
            if _blocked_by_earlier_version(db, d, ev):
                continue
            sub = d.subscription
            body = json.dumps(ev.payload, separators=(",", ":")).encode()
            ts = int(time.time())
            secret = decrypt(sub.secret_ciphertext)
            sigs = [sign(secret, ts, body)]
            if sub.previous_secret_ciphertext and sub.previous_secret_valid_until and sub.previous_secret_valid_until > datetime.now(timezone.utc):
                sigs.append(sign(decrypt(sub.previous_secret_ciphertext), ts, body))
            headers = {"Content-Type": "application/json", "X-WDSim-Event-Id": ev.event_id, "X-WDSim-Delivery-Id": str(d.id),
                       "X-WDSim-Attempt": str(d.attempt), "X-WDSim-Timestamp": str(ts), "X-WDSim-Signature": ",".join(sigs)}
            rule = faults.evaluate_raw(db, d.tenant_id, "WEBHOOK", ev.event_type, {"worker_id": ev.worker_number, "exit_id": ev.exit_id},
                                       request_id=f"delivery-{d.id}", logical_at=now)
            start = time.perf_counter()
            d.sent_at = datetime.now(timezone.utc)
            sent += 1
            if rule and rule.mode == "WEBHOOK_DROP":
                d.status, d.error, d.http_status = "SUCCEEDED", "DROPPED_BY_FAULT (not sent)", None
                continue
            try:
                resp = client.post(sub.url, content=body, headers=headers)
                if rule and rule.mode == "WEBHOOK_DUPLICATE":
                    client.post(sub.url, content=body, headers=headers)
                d.http_status = resp.status_code
                ok = 200 <= resp.status_code < 300
                d.error = None if ok else f"HTTP {resp.status_code}"
            except httpx.HTTPError as e:
                ok, d.error = False, f"{type(e).__name__}: {e}"[:500]
            d.duration_ms = int((time.perf_counter() - start) * 1000)
            if ok:
                d.status = "SUCCEEDED"
            elif d.attempt >= sub.max_attempts:
                d.status = "GAVE_UP"
            else:
                d.status = "FAILED"
                backoff = sub.backoff_seconds[min(d.attempt - 1, len(sub.backoff_seconds) - 1)] if sub.backoff_seconds else 30
                db.add(WebhookDelivery(tenant_id=d.tenant_id, outbox_event_id=ev.id, subscription_id=sub.id, attempt=d.attempt + 1,
                                       status="PENDING", next_attempt_at=now + timedelta(seconds=backoff)))
                db.flush()
                # the FAILED attempt no longer blocks ordering once a retry attempt exists
                d.status = "RETRIED"
        db.commit()
    finally:
        if own_client:
            client.close()
    return sent
