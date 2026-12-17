"""Worker/employment/termination references and the authoritative HR (Workday) termination event feed."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import blocked, conflict, not_found
from app.core.security import canonical_hash
from app.models import Employment, HrEvent, Termination, Worker
from app.services import cases as C
from app.services.common import Principal, audit_p, new_id


def get_worker(db: Session, p: Principal, worker_id: str) -> Worker:
    w = db.execute(select(Worker).where(Worker.tenant_id == p.tenant_id, Worker.worker_id == worker_id)).scalar_one_or_none()
    if w is None:
        raise not_found("worker", worker_id)
    return w


def get_employment(db: Session, p: Principal, employment_id: str) -> Employment:
    e = db.execute(select(Employment).where(Employment.tenant_id == p.tenant_id,
                                            Employment.employment_id == employment_id)).scalar_one_or_none()
    if e is None:
        raise not_found("employment", employment_id)
    return e


def employments_of(db: Session, w: Worker) -> list[Employment]:
    return list(db.execute(select(Employment).where(Employment.worker_pk == w.id).order_by(Employment.employment_id)).scalars())


def terminations_of(db: Session, e: Employment) -> list[Termination]:
    return list(db.execute(select(Termination).where(Termination.employment_pk == e.id)
                           .order_by(Termination.updated_at)).scalars())


def apply_hr_event(db: Session, p: Principal, body: dict) -> tuple[int, dict]:
    payload_hash = canonical_hash(body)
    prior = db.execute(select(HrEvent).where(HrEvent.tenant_id == p.tenant_id,
                                             HrEvent.event_id == body["event_id"])).scalar_one_or_none()
    if prior is not None:
        if prior.payload_hash != payload_hash:
            raise conflict("EVENT_ID_REUSED", "event_id already received with a different payload.")
        return 200, {"status": "ALREADY_IN_DESIRED_STATE", "message_code": "DUPLICATE_IGNORED", "event_id": prior.event_id}
    worker = get_worker(db, p, body["worker_id"])
    emp = get_employment(db, p, body["employment_id"])
    if emp.worker_pk != worker.id:
        raise blocked("EMPLOYMENT_WORKER_MISMATCH", "Employment does not belong to worker.")
    etype = body["event_type"]
    term = db.execute(select(Termination).where(Termination.tenant_id == p.tenant_id,
                                                Termination.termination_ref == body["termination_ref"])).scalar_one_or_none()
    if term is not None and term.employment_pk != emp.id:
        raise blocked("TERMINATION_EMPLOYMENT_MISMATCH", "termination_ref belongs to a different employment.")
    ev = HrEvent(id=new_id("HRE"), tenant_id=p.tenant_id, event_id=body["event_id"], event_type=etype,
                 version=body["version"], payload_hash=payload_hash, outcome="APPLIED", received_at=clock.now())
    affected: list[str] = []

    def dates() -> tuple[date, date, date]:
        td = body.get("termination_date")
        if td is None:
            raise blocked("TERMINATION_DATE_REQUIRED", "termination_date is required.", http_status=400)
        return td, body.get("last_day_of_work") or td, body.get("pay_through_date") or td  # Workday defaults (VERIFIED)

    if term is not None and body["version"] <= term.version:
        ev.outcome = "STALE_IGNORED"
        ev.termination_pk = term.id
        db.add(ev)
        audit_p(db, p, "hr_event.stale_ignored", target_ref=term.termination_ref,
                detail={"event_version": body["version"], "current_version": term.version})
        return 200, {"status": "ALREADY_IN_DESIRED_STATE", "message_code": "STALE_EVENT_IGNORED",
                     "event_id": ev.event_id, "current_version": term.version}
    if etype == "TERMINATION_APPROVED":
        if term is not None:
            raise conflict("TERMINATION_EXISTS", "Use TERMINATION_CHANGED for an existing termination.")
        td, ldw, ptd = dates()
        term = Termination(id=new_id("TRM"), tenant_id=p.tenant_id, employment_pk=emp.id,
                           termination_ref=body["termination_ref"], authority_ref=body["authority_ref"],
                           version=body["version"], status="APPROVED",
                           termination_type=body.get("termination_type") or "UNSPECIFIED", termination_date=td,
                           last_day_of_work=ldw, pay_through_date=ptd, updated_at=clock.now())
        db.add(term)
        emp.status = "TERMINATION_PENDING"
    elif term is None:
        raise not_found("termination", body["termination_ref"])
    elif etype == "TERMINATION_CHANGED":
        if term.status == "RESCINDED":
            raise conflict("TERMINATION_RESCINDED", "A rescinded termination cannot be changed.")
        td, ldw, ptd = dates()
        term.termination_date, term.last_day_of_work, term.pay_through_date = td, ldw, ptd
        term.version = body["version"]
        term.authority_ref = body.get("authority_ref") or term.authority_ref
        term.termination_type = body.get("termination_type") or term.termination_type
        term.updated_at = clock.now()
        db.flush()
        affected = C.on_termination_changed(db, p, term)
    elif etype == "TERMINATION_RESCINDED":
        term.status = "RESCINDED"
        term.version = body["version"]
        term.updated_at = clock.now()
        emp.status = "ACTIVE"
        db.flush()
        affected = C.on_termination_rescinded(db, p, term)
    else:
        raise blocked("UNKNOWN_EVENT_TYPE", f"Unsupported event_type {etype}.", http_status=400)
    db.flush()
    ev.termination_pk = term.id
    db.add(ev)
    audit_p(db, p, f"hr_event.{etype.lower()}", target_ref=term.termination_ref, new_state=term.status,
            detail={"version": term.version, "affected_clearances": affected})
    return 202, {"status": "ACCEPTED", "message_code": "HR_EVENT_APPLIED", "event_id": ev.event_id,
                 "termination_ref": term.termination_ref, "termination_version": term.version,
                 "termination_status": term.status, "affected_clearances": affected}
