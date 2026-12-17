"""Authenticated settlement-completion callbacks (SupportFlo §12.3).

Bearer token (scope finance.callbacks.write, bound to a source identity) + HMAC-SHA256 body signature.
Validate tenant, known operation, source authorisation, references, allowed transition and event version;
deduplicate and persist before acknowledging. A callback never marks a case COMPLETED: independent
read-back verification (verification.py) is required.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import DENIED, DomainError, blocked, conflict, not_found
from app.core.security import canonical_hash
from app.models import CallbackEvent, ClearanceCase, Employment, PayResult, ProcessingRequest, RejectedCallback, Worker
from app.services import cases as C
from app.services.common import Principal, audit_p, dumps, new_id

EXTERNAL_ALLOWED = {"ACCEPTED": {"PROCESSING", "COMPLETED", "FAILED", "CANCELLED"},
                    "PROCESSING": {"COMPLETED", "FAILED", "CANCELLED"}}
NATIVE_ALLOWED = {"AWAITING_SETTLEMENT": {"COMPLETED", "FAILED"}}


def record_rejection(db: Session, tenant_id: str | None, source: str | None, event_id: str | None, code: str,
                     detail: str) -> None:
    db.add(RejectedCallback(id=new_id("RCB"), tenant_id=tenant_id, source_hint=(source or "")[:64] or None,
                            event_id=(event_id or "")[:64] or None, reason_code=code, detail=detail[:250],
                            received_at=clock.now()))
    from app.services.common import audit
    audit(db, tenant_id=tenant_id, actor=(source or "unknown")[:64], actor_type="CLIENT", action="callback.rejected",
          target_ref=(event_id or "")[:64] or None, result="REJECTED", error_code=code, detail={"detail": detail})


def receive(db: Session, p: Principal, body: dict) -> tuple[int, dict]:
    if body.get("tenant_id") and body["tenant_id"] != p.tenant_slug:
        raise DomainError(403, DENIED, "TENANT_MISMATCH", "Callback tenant does not match the authenticated source.")
    payload_hash = canonical_hash(body)
    dup = db.execute(select(CallbackEvent).where(CallbackEvent.tenant_id == p.tenant_id,
                                                 CallbackEvent.source_code == p.source_code,
                                                 CallbackEvent.event_id == body["event_id"])).scalar_one_or_none()
    if dup is not None:
        if dup.payload_hash != payload_hash:
            raise conflict("EVENT_ID_REUSED", "event_id was already received with a different payload.")
        audit_p(db, p, "callback.duplicate_ignored", case_ref=dup.case_pk, target_ref=dup.event_id)
        return 200, {"status": "ALREADY_IN_DESIRED_STATE", "message_code": "DUPLICATE_IGNORED",
                     "event_id": dup.event_id, "original_outcome": dup.outcome, "verification_required": True}
    proc = db.execute(select(ProcessingRequest).where(ProcessingRequest.id == body["operation_id"],
                                                      ProcessingRequest.tenant_id == p.tenant_id)).scalar_one_or_none()
    if proc is None:
        raise not_found("operation", body["operation_id"])
    if proc.source_code != p.source_code:
        raise DomainError(403, DENIED, "SOURCE_NOT_AUTHORISED_FOR_OPERATION",
                          "This callback source is not the configured completion source for the operation.")
    case = db.get(ClearanceCase, proc.case_pk)
    emp = db.get(Employment, case.employment_pk)
    worker = db.get(Worker, case.worker_pk)
    mism = [k for k, v in (("clearance_id", case.id), ("employment_id", emp.employment_id),
                           ("worker_id", worker.worker_id)) if body.get(k) != v]
    if proc.mode == "EXTERNAL_PROVIDER" and body.get("external_reference") != proc.external_ref:
        mism.append("external_reference")
    if mism:
        raise conflict("CALLBACK_REFERENCE_MISMATCH", f"Callback references do not match the operation: {mism}.",
                       mismatched_fields=mism)
    state = body["state"]
    ev = CallbackEvent(id=new_id("CBE"), tenant_id=p.tenant_id, source_code=p.source_code, event_id=body["event_id"],
                       processing_pk=proc.id, case_pk=case.id, state=state, event_version=body["event_version"],
                       payload_hash=payload_hash, payload_json=dumps(body), outcome="APPLIED", received_at=clock.now())

    def store(outcome: str, reason: str) -> None:
        ev.outcome, ev.reason = outcome, reason
        db.add(ev)
        db.flush()
        audit_p(db, p, f"callback.{outcome.lower()}", case_ref=case.id, target_ref=proc.id, detail={
            "event_id": ev.event_id, "state": state, "event_version": ev.event_version, "reason": reason})

    if body["event_version"] <= proc.last_event_version:
        store("STALE_IGNORED", f"event_version {body['event_version']} <= last applied {proc.last_event_version}")
        return 200, {"status": "ALREADY_IN_DESIRED_STATE", "message_code": "STALE_EVENT_IGNORED",
                     "event_id": ev.event_id, "verification_required": True}
    if proc.status in ("SUPERSEDED", "CANCELLED") or case.status == C.CANCELLED or \
            proc.termination_version != case.termination_version or case.hold_reason == "TERMINATION_CHANGED":
        store("RECORDED_ONLY", f"operation is stale/superseded (processing {proc.status}, case {case.status})")
        if state == "COMPLETED":
            C.add_residual(case, f"LATE_COMPLETION_ON_STALE_OPERATION:{proc.id}: payroll correction review required")
        return 202, {"status": "ACCEPTED", "message_code": "RECORDED_STALE_REVISION", "event_id": ev.event_id,
                     "verification_required": True}
    allowed = (EXTERNAL_ALLOWED if proc.mode == "EXTERNAL_PROVIDER" else NATIVE_ALLOWED).get(proc.status, set())
    if state not in allowed:
        raise conflict("CALLBACK_STATE_TRANSITION_INVALID",
                       f"Callback state {state} is not valid while processing is {proc.status}.",
                       processing_status=proc.status)
    if state == "COMPLETED":
        if not body.get("settlement_reference") or not body.get("result_reference"):
            raise blocked("COMPLETION_REFERENCES_REQUIRED",
                          "COMPLETED callbacks must carry result_reference and settlement_reference.", http_status=400)
        if proc.mode == "NATIVE_ON_DEMAND":
            res = db.get(PayResult, proc.pay_result_pk)
            if body["result_reference"] != res.result_ref:
                raise conflict("CALLBACK_REFERENCE_MISMATCH", "result_reference does not match the on-demand result.",
                               mismatched_fields=["result_reference"])
    prev = proc.status
    if state == "PROCESSING":
        proc.status = "PROCESSING"
    elif state == "COMPLETED":
        proc.status = "COMPLETION_REPORTED"
        proc.result_reference = body["result_reference"]
        proc.settlement_reference = body["settlement_reference"]
    elif state == "FAILED":
        proc.status = "FAILED"
        proc.failure_reason = (body.get("failure_reason") or "Reported failed by source")[:250]
    elif state == "CANCELLED":
        proc.status = "CANCELLED"
    proc.last_event_version = body["event_version"]
    proc.updated_at = clock.now()
    store("APPLIED", f"processing {prev} -> {proc.status}")
    if state == "CANCELLED" and case.hold_reason == "TERMINATION_RESCINDED_IN_FLIGHT":
        case.hold_reason = None
        case.cancel_reason = "TERMINATION_RESCINDED"
        C.set_status(db, p, case, C.CANCELLED, "provider confirmed cancellation after rescind")
    else:
        C.recompute(db, p, case, f"callback {state}")
    return 202, {"status": "ACCEPTED", "message_code": "CALLBACK_RECORDED_VERIFICATION_REQUIRED",
                 "event_id": ev.event_id, "operation_id": proc.id, "processing_status": proc.status,
                 "clearance_id": case.id, "clearance_status": case.status, "verification_required": True}


def list_for_case(db: Session, case: ClearanceCase) -> list[CallbackEvent]:
    return list(db.execute(select(CallbackEvent).where(CallbackEvent.case_pk == case.id)
                           .order_by(CallbackEvent.received_at)).scalars())
