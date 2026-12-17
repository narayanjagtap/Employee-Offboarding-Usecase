"""Outbound settlement-completion webhook (SupportFlo §15.2: authorised finance completion arrives by callback).

A payroll / full-and-final settlement system can notify a subscriber when a settlement case finishes. When a
clearance case created with ``callback_url`` enters a terminal-for-the-subscriber finance state (CLEARED,
EXCEPTION or CANCELLED - the same ``finance_state`` shown by GET /v1/finance/clearances/{id}), one event row is
written in the SAME transaction as the state change, then POSTed AFTER commit with a short timeout.

Guarantees:
* Delivery never changes case state and never fails the request that caused it.
* Polling (GET /v1/operations/{id}, GET /v1/finance/clearances/{id}) remains the source of truth.
* event_version is monotonic per case; event_id is stable across redelivery (DUPLICATE fault reuses it).
* Signed with HMAC-SHA256 (same scheme as inbound callbacks) when OUTBOUND_WEBHOOK_SECRET is set; otherwise sent
  unsigned with ``X-Signature-Status: unsigned``.
* Admin faults (operation ``webhook.outbound``): DROP (not sent; recorded) and DUPLICATE (sent twice, same event_id).
* No money moves: the event only reports a state the simulator already holds.
"""

import logging
import threading
import time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.security import callback_signature
from app.models import (ClearanceCase, Employment, OutboundWebhookAttempt, OutboundWebhookEvent, ProcessingRequest,
                        Tenant)
from app.services.common import audit, dumps, loads, new_id

log = logging.getLogger("payroll.sim.webhook")

# finance_state groups (mirrors views.FINANCE_STATE; kept here to avoid an import cycle)
NOTIFY_STATE = {"COMPLETED": "CLEARED", "REJECTED": "EXCEPTION", "FAILED": "EXCEPTION", "ON_HOLD": "EXCEPTION",
                "CANCELLED": "CANCELLED"}
EVENT_TYPE = "finance.clearance.state_changed"


def on_status_change(db: Session, case: ClearanceCase, old: str, new: str) -> None:
    """Called by cases.set_status inside the state-change transaction."""
    if not case.callback_url:
        return
    state = NOTIFY_STATE.get(new)
    if state is None or NOTIFY_STATE.get(old) == state:
        return
    version = (db.execute(select(func.max(OutboundWebhookEvent.event_version))
                          .where(OutboundWebhookEvent.case_pk == case.id)).scalar() or 0) + 1
    tenant = db.get(Tenant, case.tenant_id)
    proc = db.execute(select(ProcessingRequest).where(ProcessingRequest.case_pk == case.id)
                      .order_by(ProcessingRequest.created_at.desc())).scalars().first()
    event_id = new_id("PWH")
    payload = {
        "event_id": event_id, "event_type": EVENT_TYPE, "event_version": version,
        "tenant_id": tenant.slug if tenant else case.tenant_id,
        "clearance_id": case.id, "operation_id": proc.id if proc else None,
        "execution_id": case.execution_id, "supportflo_case_id": case.supportflo_case_id,
        "state": state, "case_status": new, "previous_case_status": old,
        "settlement_reference": case.settlement_reference, "hold_reason": case.hold_reason,
        "occurred_at": clock.now().isoformat(),
        "source_of_truth": f"GET /v1/finance/clearances/{case.id}",
        "note": "Notification only. Poll the clearance / operation for the authoritative state. No payment executed.",
    }
    signed = bool(get_settings().outbound_webhook_secret)
    ev = OutboundWebhookEvent(id=new_id("OWE"), tenant_id=case.tenant_id, case_pk=case.id, event_id=event_id,
                              event_version=version, state=state, case_status=new, callback_url=case.callback_url,
                              payload_json=dumps(payload), signature_status="signed" if signed else "unsigned",
                              delivery_status="PENDING", attempts=0, created_at=clock.now())
    db.add(ev)
    db.flush()
    pk = ev.id
    db.info.setdefault("after_commit", []).append(lambda: dispatch(pk))


def dispatch(event_pk: str) -> None:
    if get_settings().outbound_webhook_async:
        threading.Thread(target=_safe_deliver, args=(event_pk,), name=f"webhook-{event_pk}", daemon=True).start()
    else:
        _safe_deliver(event_pk)


def _safe_deliver(event_pk: str) -> None:
    try:
        deliver(event_pk)
    except Exception:  # never propagate: the case state is already committed
        log.exception("Outbound webhook delivery crashed for %s", event_pk)


def _headers(raw: bytes, event_id: str) -> dict:
    hd = {"Content-Type": "application/json", "User-Agent": "payroll-clearance-simulator/1.0",
          "X-Event-Id": event_id, "X-Event-Type": EVENT_TYPE}
    secret = get_settings().outbound_webhook_secret
    if secret:
        ts = str(int(time.time()))
        hd.update({"X-Callback-Timestamp": ts, "X-Callback-Signature": callback_signature(secret, ts, raw),
                   "X-Signature-Status": "signed"})
    else:
        hd["X-Signature-Status"] = "unsigned"
    return hd


def http_post(url: str, raw: bytes, headers: dict, timeout: float) -> tuple[int | None, str | None]:
    """Returns (http_status, error). Separate function so tests can substitute a receiver."""
    import httpx
    try:
        r = httpx.post(url, content=raw, headers=headers, timeout=timeout)
        return r.status_code, None
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"[:250]


def deliver(event_pk: str) -> None:
    from app.core.database import unit_of_work
    from app.services import provider
    with unit_of_work() as db:
        ev = db.get(OutboundWebhookEvent, event_pk)
        if ev is None:
            return
        case = db.get(ClearanceCase, ev.case_pk)
        emp = db.get(Employment, case.employment_pk) if case else None
        fault = provider.take_fault(db, ev.tenant_id, "webhook.outbound", emp.employment_id if emp else None,
                                    case.id if case else None, case.supportflo_case_id if case else None)
        if fault == "DROP":
            ev.attempts += 1
            ev.delivery_status = "DROPPED"
            ev.last_attempt_at = clock.now()
            db.add(OutboundWebhookAttempt(id=new_id("OWA"), tenant_id=ev.tenant_id, event_pk=ev.id,
                                          attempt_no=ev.attempts, outcome="DROPPED_BY_FAULT", fault_mode="DROP",
                                          error="Not sent (admin fault DROP). Subscriber must poll.",
                                          attempted_at=clock.now()))
            audit(db, tenant_id=ev.tenant_id, actor="simulator", actor_type="SYSTEM", action="webhook.outbound",
                  case_ref=ev.case_pk, target_ref=ev.event_id, result="ERROR", error_code="DROPPED_BY_FAULT",
                  detail={"event_version": ev.event_version, "state": ev.state})
            return
        url, raw, event_id, tenant_id = ev.callback_url, ev.payload_json.encode("utf-8"), ev.event_id, ev.tenant_id
    sends = 2 if fault == "DUPLICATE" else 1
    timeout = get_settings().outbound_webhook_timeout_seconds
    for i in range(sends):
        code, err = http_post(url, raw, _headers(raw, event_id), timeout)
        ok = code is not None and 200 <= code < 300
        outcome = "DELIVERED" if ok else ("HTTP_ERROR" if code is not None else "NETWORK_ERROR")
        with unit_of_work() as db:
            ev = db.get(OutboundWebhookEvent, event_pk)
            ev.attempts += 1
            ev.last_http_status = code
            ev.last_attempt_at = clock.now()
            if ok or ev.delivery_status != "DELIVERED":
                ev.delivery_status = "DELIVERED" if ok else "FAILED"
            db.add(OutboundWebhookAttempt(id=new_id("OWA"), tenant_id=tenant_id, event_pk=ev.id,
                                          attempt_no=ev.attempts, outcome=outcome, http_status=code, error=err,
                                          fault_mode="DUPLICATE" if fault == "DUPLICATE" else None,
                                          attempted_at=clock.now()))
            audit(db, tenant_id=tenant_id, actor="simulator", actor_type="SYSTEM", action="webhook.outbound",
                  case_ref=ev.case_pk, target_ref=event_id, result="SUCCESS" if ok else "ERROR",
                  error_code=None if ok else outcome,
                  detail={"event_version": ev.event_version, "state": ev.state, "http_status": code,
                          "attempt": ev.attempts, "duplicate_send": i > 0})


def event_view(db: Session, ev: OutboundWebhookEvent) -> dict:
    attempts = db.execute(select(OutboundWebhookAttempt).where(OutboundWebhookAttempt.event_pk == ev.id)
                          .order_by(OutboundWebhookAttempt.attempt_no)).scalars().all()
    payload = loads(ev.payload_json, {})
    return {"event_id": ev.event_id, "clearance_id": ev.case_pk, "supportflo_case_id": payload.get("supportflo_case_id"),
            "operation_id": payload.get("operation_id"), "execution_id": payload.get("execution_id"),
            "state": ev.state, "case_status": ev.case_status, "event_version": ev.event_version,
            "callback_url": ev.callback_url, "signature_status": ev.signature_status,
            "delivery_status": ev.delivery_status, "attempts": ev.attempts, "last_http_status": ev.last_http_status,
            "created_at": ev.created_at.isoformat() if ev.created_at else None,
            "last_attempt_at": ev.last_attempt_at.isoformat() if ev.last_attempt_at else None,
            "payload": payload,
            "attempt_log": [{"attempt_no": a.attempt_no, "outcome": a.outcome, "http_status": a.http_status,
                             "error": a.error, "fault_mode": a.fault_mode,
                             "attempted_at": a.attempted_at.isoformat() if a.attempted_at else None} for a in attempts]}


def list_events(db: Session, tenant_id: str, case_pk: str | None = None, limit: int = 200) -> list[dict]:
    q = select(OutboundWebhookEvent).where(OutboundWebhookEvent.tenant_id == tenant_id)
    if case_pk:
        q = q.where(OutboundWebhookEvent.case_pk == case_pk)
    rows = db.execute(q.order_by(OutboundWebhookEvent.created_at.desc()).limit(limit)).scalars().all()
    return [event_view(db, e) for e in rows]


