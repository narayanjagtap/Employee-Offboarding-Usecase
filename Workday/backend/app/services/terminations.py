"""Termination / exit domain service. One service for SOAP, console, imports and native REST BP actions."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.errors import DomainError, conflict, not_found, validation
from app.core.ids import new_wid
from app.models import (BpEvent, Position, Termination, TerminationReason, TerminationVersion, Worker, WorkerJob)
from app.services import accounts, audit, bp_engine, counters, outbox, profile as profile_svc, timecalc, workers as wsvc

KIND_TO_BP = {"TERMINATION": "TERMINATION", "CONTRACT_END": "END_CONTINGENT_WORKER_CONTRACT", "ADDITIONAL_JOB_END": "END_ADDITIONAL_JOB"}


@dataclass
class TerminationInput:
    kind: str                              # TERMINATION | CONTRACT_END | ADDITIONAL_JOB_END
    termination_date: date
    primary_reason_ref: str
    reason_ref_type: str = "Termination_Subcategory_ID"   # or WID / Event_Classification_Subcategory_ID
    job: WorkerJob | None = None
    last_day_of_work: date | None = None
    exact_effective_at: datetime | None = None
    secondary_reason_refs: tuple[str, ...] = ()
    urgency: str = "STANDARD"
    risk_flag: str = "STANDARD"
    confidentiality: str = "STANDARD"
    regrettable: bool | None = None
    eligible_for_rehire: bool | None = None
    close_position: bool = False
    notification_date: date | None = None
    resignation_date: date | None = None
    pay_through_date: date | None = None
    auto_complete: bool = False
    comment: str | None = None
    exit_id: str | None = None
    approval_ref: str | None = None
    acknowledge_warnings: bool = True      # SOAP: warnings never block; console asks first


# ------------------------------------------------------------------ derived values
def native_effective_of(term: Termination) -> datetime:
    return timecalc.native_effective_at(term.termination_date, term.effective_timezone)


def effective_at_of(term: Termination) -> datetime:
    return term.exact_effective_at or native_effective_of(term)


def canonical_status(term: Termination, ev: BpEvent, now: datetime) -> str:
    if ev.status == "IN_PROGRESS":
        return "PENDING_APPROVAL"
    if ev.status == "SUCCESSFULLY_COMPLETED":
        return "EFFECTIVE" if effective_at_of(term) <= now else "APPROVED"
    return ev.status  # DENIED | CANCELED | RESCINDED


def snapshot(term: Termination) -> dict:
    return {"termination_date": term.termination_date.isoformat(),
            "last_day_of_work": term.last_day_of_work.isoformat() if term.last_day_of_work else None,
            "exact_effective_at": term.exact_effective_at.isoformat() if term.exact_effective_at else None,
            "effective_at": effective_at_of(term).isoformat(), "native_effective_at": native_effective_of(term).isoformat(),
            "effective_timezone": term.effective_timezone, "reason": term.reason.reason_ref_id if term.reason else None,
            "exit_type": term.reason.exit_type if term.reason else None, "urgency": term.urgency, "risk_flag": term.risk_flag,
            "confidentiality": term.confidentiality, "kind": term.kind}


def _new_version(ctx, term: Termination, change_kind: str) -> int:
    term.current_version += 1 if change_kind != "INITIATED" else 0
    ctx.db.add(TerminationVersion(tenant_id=ctx.tenant_id, termination_id=term.id, version=term.current_version, change_kind=change_kind,
                                  snapshot=snapshot(term), changed_by=ctx.actor_ref, logical_at=ctx.now()))
    ctx.db.flush()
    return term.current_version


# ------------------------------------------------------------------ lookups
def _q(tenant_id):
    return (select(Termination).where(Termination.tenant_id == tenant_id)
            .options(selectinload(Termination.reason), selectinload(Termination.job).selectinload(WorkerJob.position).selectinload(Position.location),
                     selectinload(Termination.bp_event), selectinload(Termination.worker)))


def get_by_exit_id(ctx, exit_id: str) -> Termination:
    t = ctx.db.execute(_q(ctx.tenant_id).where(Termination.exit_id == exit_id)).scalars().first()
    if t is None:
        raise not_found("Exit", "exit_id")
    return t


def get_by_event(ctx, ev: BpEvent) -> Termination | None:
    return ctx.db.execute(_q(ctx.tenant_id).where(Termination.bp_event_id == ev.id)).scalars().first()


def list_terminations(ctx, worker: Worker | None = None) -> list[Termination]:
    q = _q(ctx.tenant_id).order_by(Termination.id.desc())
    if worker is not None:
        q = q.where(Termination.worker_id == worker.id)
    return list(ctx.db.execute(q).scalars())


def reason_by_ref(ctx, ref_type: str, ref: str) -> TerminationReason:
    q = select(TerminationReason).where(TerminationReason.tenant_id == ctx.tenant_id)
    q = q.where(TerminationReason.wid == ref.lower()) if ref_type == "WID" else q.where(TerminationReason.reason_ref_id == ref)
    r = ctx.db.execute(q).scalar_one_or_none()
    if r is None or not r.active:
        raise validation("SIM-VAL-INVALID-REASON", f"Termination reason '{ref}' is not configured or inactive in this tenant.",
                         "primary_reason", xpath="Primary_Reason_Reference")
    return r


def open_termination_for_job(ctx, job: WorkerJob) -> Termination | None:
    rows = ctx.db.execute(select(Termination).join(BpEvent, BpEvent.id == Termination.bp_event_id)
                          .where(Termination.worker_job_id == job.id, BpEvent.status.in_(["IN_PROGRESS", "SUCCESSFULLY_COMPLETED"]))).scalars()
    for t in rows:
        ev = ctx.db.get(BpEvent, t.bp_event_id)
        if ev.status == "IN_PROGRESS":
            return t
        if ev.status == "SUCCESSFULLY_COMPLETED" and wsvc.job_status(job, ctx.now()) != "ENDED":
            return t
    return None


# ------------------------------------------------------------------ initiation
def initiate(ctx, worker: Worker, inp: TerminationInput, initiator_type: str) -> Termination:
    worker = wsvc.get_worker_by_wid(ctx, worker.wid, lock=True)
    now = ctx.now()
    if inp.kind == "TERMINATION" and worker.worker_type != "EMPLOYEE":
        raise validation("SIM-VAL-WORKER-TYPE", "Terminate_Employee applies to employees; use End_Contingent_Worker_Contract for contingent workers.",
                         "worker", xpath="Employee_Reference")
    if inp.kind == "CONTRACT_END" and worker.worker_type != "CONTINGENT_WORKER":
        raise validation("SIM-VAL-WORKER-TYPE", "End_Contingent_Worker_Contract applies to contingent workers only.", "worker",
                         xpath="Contingent_Worker_Reference")
    job = inp.job
    if job is None:
        job = next((j for j in worker.jobs if j.is_primary and wsvc.job_status(j, now) != "ENDED"), None)
        if job is None:
            raise validation("SIM-VAL-WORKER-INACTIVE", f"{worker.worker_number} has no active primary job (already terminated).", "worker")
    if job.worker_id != worker.id:
        raise validation("SIM-VAL-JOB-MISMATCH", "The job does not belong to the worker.", "job")
    if inp.kind == "ADDITIONAL_JOB_END" and job.is_primary:
        raise validation("SIM-VAL-PRIMARY-JOB", "End Additional Job cannot end the primary job; terminate the worker instead.", "job")
    if inp.kind != "ADDITIONAL_JOB_END" and not job.is_primary:
        raise validation("SIM-VAL-NOT-PRIMARY", "Termination ends the primary job; use End Additional Job for additional jobs.", "job")
    st = wsvc.job_status(job, now)
    open_t = open_termination_for_job(ctx, job)
    if open_t is not None:
        raise validation("SIM-VAL-PENDING-TERMINATION", f"Termination {open_t.approval_ref} already exists for {job.employment_id} (status {ctx.db.get(BpEvent, open_t.bp_event_id).status}).",
                         "worker", xpath="Employee_Reference")
    if st == "ENDED":
        raise validation("SIM-VAL-WORKER-INACTIVE", f"Employment {job.employment_id} has already ended.", "worker")
    reason = reason_by_ref(ctx, inp.reason_ref_type, inp.primary_reason_ref)
    wt = "EMPLOYEE" if worker.worker_type == "EMPLOYEE" else "CONTINGENT_WORKER"
    if reason.applies_to not in ("BOTH", wt):
        raise validation("SIM-VAL-REASON-NOT-APPLICABLE", f"Reason {reason.reason_ref_id} does not apply to {wt.lower().replace('_', ' ')}s.",
                         "primary_reason", xpath="Primary_Reason_Reference")
    secondary = [reason_by_ref(ctx, "Termination_Subcategory_ID", r) for r in inp.secondary_reason_refs]
    if inp.termination_date < job.start_date:
        raise validation("SIM-VAL-DATE-BEFORE-HIRE", f"Termination date {inp.termination_date} is before the job start date {job.start_date}.",
                         "termination_date", xpath="Termination_Date")
    if inp.last_day_of_work and inp.last_day_of_work > inp.termination_date:
        raise validation("SIM-VAL-LAST-DAY-AFTER-TERMINATION", "Last day of work cannot be after the termination date.", "last_day_of_work",
                         xpath="Last_Day_of_Work")
    for f, v in (("urgency", inp.urgency), ("risk_flag", inp.risk_flag), ("confidentiality", inp.confidentiality)):
        allowed = {"urgency": {"STANDARD", "URGENT", "EMERGENCY"}, "risk_flag": {"STANDARD", "ELEVATED", "HIGH"},
                   "confidentiality": {"STANDARD", "RESTRICTED"}}[f]
        if v not in allowed:
            raise validation("SIM-VAL-ENUM", f"{f} must be one of {sorted(allowed)}.", f)
    tz = wsvc.worker_timezone(worker, now)
    if inp.exact_effective_at is not None:
        timecalc.validate_exact(inp.exact_effective_at, inp.termination_date, inp.last_day_of_work, tz)
    _, prof = profile_svc.active(ctx.db, ctx.tenant_id)
    today_local = timecalc.local_date(now, tz)
    if not inp.acknowledge_warnings and (today_local - inp.termination_date).days > prof.backdate_warning_days:
        raise DomainError("SIM-WARN-BACKDATED", f"Termination date is more than {prof.backdate_warning_days} days in the past. "
                          "Re-submit with acknowledge_warnings=true to proceed.", 400, kind="validation", field="termination_date",
                          extra={"severity": "WARNING"})
    if inp.approval_ref and ctx.db.execute(select(Termination.id).where(Termination.tenant_id == ctx.tenant_id,
                                                                         Termination.approval_ref == inp.approval_ref)).first():
        raise conflict("SIM-DUPLICATE-APPROVAL-REF", f"approval_ref {inp.approval_ref} is already used.", "approval_ref")
    bp_type = KIND_TO_BP[inp.kind]
    ev = bp_engine.create_event(ctx, bp_type, worker, inp.termination_date, initiator_type, inp.comment)
    exit_id = inp.exit_id
    if exit_id is None:
        seq = counters.next_value(ctx.db, ctx.tenant_id, "exit_seq")
        exit_id = f"{prof.exit_id_prefix}-{now.year}-{seq}"
    elif ctx.db.execute(select(Termination.id).where(Termination.tenant_id == ctx.tenant_id, Termination.exit_id == exit_id)).first():
        raise conflict("SIM-DUPLICATE-EXIT-ID", f"exit_id {exit_id} already exists.", "exit_id")
    term = Termination(tenant_id=ctx.tenant_id, exit_id=exit_id, worker_id=worker.id, worker_job_id=job.id, bp_event_id=ev.id,
                       kind=inp.kind, current_version=1, termination_date=inp.termination_date, last_day_of_work=inp.last_day_of_work,
                       exact_effective_at=inp.exact_effective_at.astimezone(timezone.utc) if inp.exact_effective_at else None,
                       effective_timezone=tz, primary_reason_id=reason.id, secondary_reason_ids=[r.id for r in secondary],
                       involuntary=reason.category == "INVOLUNTARY", urgency=inp.urgency, risk_flag=inp.risk_flag,
                       confidentiality=inp.confidentiality, regrettable=inp.regrettable, eligible_for_rehire=inp.eligible_for_rehire,
                       close_position=inp.close_position, notification_date=inp.notification_date, resignation_date=inp.resignation_date,
                       pay_through_date=inp.pay_through_date, approval_ref=inp.approval_ref or ev.event_id)
    ctx.db.add(term)
    ctx.db.flush()
    ctx.db.refresh(term)
    _new_version(ctx, term, "INITIATED")
    audit.record(ctx, "TERMINATION_INITIATED", "EXIT", exit_id,
                 after={**snapshot(term), "event_id": ev.event_id, "worker_id": worker.worker_number, "employment_id": job.employment_id,
                        "t0_policy": "EXACT_APPROVED_INSTANT" if term.exact_effective_at else "WORKDAY_NEXT_DAY_RULE"})
    bp_engine.start(ctx, ev, auto_complete=inp.auto_complete)
    ctx.db.refresh(term)
    return term


# ------------------------------------------------------------------ BP hooks
def on_bp_completed(ctx, ev: BpEvent) -> None:
    term = get_by_event(ctx, ev)
    if term is None:
        return
    job = term.job
    job.end_date = term.termination_date
    job.end_effective_at = native_effective_of(term)
    job.ended_by_termination_id = term.id
    job.lock_version += 1
    ver = _new_version(ctx, term, "APPROVED")
    worker = ctx.db.get(Worker, term.worker_id)
    ctx.db.refresh(worker)
    wsvc.sync_worker(ctx, worker)
    if term.kind == "CONTRACT_END":
        etype = "CONTRACT_END_APPROVED"
    elif term.urgency == "EMERGENCY":
        etype = "EMERGENCY_EXIT_APPROVED"
    else:
        etype = "EXIT_APPROVED"
    outbox.emit(ctx, etype, term, ver)
    audit.record(ctx, "TERMINATION_APPROVED", "EXIT", term.exit_id,
                 after={"event_id": ev.event_id, "source_version": ver, "effective_at": effective_at_of(term).isoformat(),
                        "native_effective_at": native_effective_of(term).isoformat(), "job_status": job.status,
                        "t0_policy": "EXACT_APPROVED_INSTANT" if term.exact_effective_at else "WORKDAY_NEXT_DAY_RULE"})


def on_bp_terminal(ctx, ev: BpEvent, status: str) -> None:
    term = get_by_event(ctx, ev)
    if term is None:
        return
    _new_version(ctx, term, status)  # DENIED / CANCELED -> no SupportFlo event (never approved)


def on_bp_rescinded(ctx, ev: BpEvent) -> None:
    term = get_by_event(ctx, ev)
    if term is None:
        return
    job = term.job
    job.end_date, job.end_effective_at, job.ended_by_termination_id = None, None, None
    job.lock_version += 1
    term.rescinded_at = ctx.now()
    ver = _new_version(ctx, term, "RESCINDED")
    accounts.restore_after_rescind(ctx, ev)
    worker = ctx.db.get(Worker, term.worker_id)
    ctx.db.refresh(worker)
    wsvc.sync_worker(ctx, worker)
    outbox.emit(ctx, "EXIT_RESCINDED", term, ver)


# ------------------------------------------------------------------ console-only operations
def correct(ctx, term: Termination, expected_source_version: int, *, termination_date: date | None = None,
            last_day_of_work: date | None = None, exact_effective_at: datetime | None | str = "unchanged",
            primary_reason_ref: str | None = None, urgency: str | None = None, comment: str = "") -> Termination:
    """'Correct Termination' is UI-only in Workday (WD-OQ-006); exposed only on the console."""
    ev = bp_engine.get_event(ctx, pk=term.bp_event_id, lock=True)
    ctx.db.refresh(term)
    if term.current_version != expected_source_version:
        raise conflict("SIM-CONFLICT-STALE", f"Exit is at source_version {term.current_version}, not {expected_source_version}.",
                       "expected_source_version")
    if ev.status != "SUCCESSFULLY_COMPLETED":
        raise conflict("SIM-CORRECT-NOT-COMPLETED", "Only a successfully completed termination can be corrected.")
    before = snapshot(term)
    if termination_date is not None:
        if termination_date < term.job.start_date:
            raise validation("SIM-VAL-DATE-BEFORE-HIRE", "Termination date is before the job start date.", "termination_date")
        term.termination_date = termination_date
    if last_day_of_work is not None:
        term.last_day_of_work = last_day_of_work
    if term.last_day_of_work and term.last_day_of_work > term.termination_date:
        raise validation("SIM-VAL-LAST-DAY-AFTER-TERMINATION", "Last day of work cannot be after the termination date.", "last_day_of_work")
    if exact_effective_at != "unchanged":
        term.exact_effective_at = exact_effective_at.astimezone(timezone.utc) if isinstance(exact_effective_at, datetime) else None
    elif termination_date is not None and term.exact_effective_at is not None:
        # a moved date invalidates the old exact instant unless it is still within the new day
        try:
            timecalc.validate_exact(term.exact_effective_at, term.termination_date, term.last_day_of_work, term.effective_timezone)
        except DomainError:
            term.exact_effective_at = None
    if term.exact_effective_at is not None:
        timecalc.validate_exact(term.exact_effective_at, term.termination_date, term.last_day_of_work, term.effective_timezone)
    if primary_reason_ref is not None:
        r = reason_by_ref(ctx, "Termination_Subcategory_ID", primary_reason_ref)
        term.primary_reason_id, term.involuntary = r.id, r.category == "INVOLUNTARY"
        ctx.db.flush()
        ctx.db.refresh(term)
    if urgency is not None:
        term.urgency = urgency
    if snapshot(term) == before:
        raise validation("SIM-VAL-NO-CHANGE", "The correction does not change anything.", None)
    job = term.job
    job.end_date, job.end_effective_at = term.termination_date, native_effective_of(term)
    job.lock_version += 1
    term.lock_version += 1
    ver = _new_version(ctx, term, "CORRECTED")
    accounts.realign_after_correction(ctx, ev, effective_at_of(term))
    worker = ctx.db.get(Worker, term.worker_id)
    ctx.db.refresh(worker)
    wsvc.sync_worker(ctx, worker)
    bp_engine._history(ctx, ev, "CORRECTED", comment=comment)
    outbox.emit(ctx, "EXIT_UPDATED", term, ver)
    audit.record(ctx, "TERMINATION_CORRECTED", "EXIT", term.exit_id, before=before, after={**snapshot(term), "source_version": ver,
                                                                                       "comment": comment})
    return term


def rehire(ctx, worker: Worker, hire_date: date, position_ref: str, employment_id: str | None, reactivate_account: bool,
           comment: str | None) -> WorkerJob:
    worker = wsvc.get_worker_by_wid(ctx, worker.wid, lock=True)
    now = ctx.now()
    live = wsvc.live_jobs(worker, now)
    if live:
        raise validation("SIM-VAL-WORKER-STILL-EMPLOYED",
                         f"{worker.worker_number} still has {len(live)} active or pending-end job(s); rescind the termination instead of rehiring before it is effective.",
                         "worker")
    pos = ctx.db.execute(select(Position).where(Position.tenant_id == ctx.tenant_id, Position.position_id == position_ref)).scalar_one_or_none()
    if pos is None:
        raise validation("SIM-VAL-POSITION", f"Position {position_ref} not found.", "position_id")
    filled = ctx.db.execute(select(WorkerJob).where(WorkerJob.position_id == pos.id)).scalars()
    if any(wsvc.job_status(j, now) != "ENDED" for j in filled):
        raise validation("SIM-VAL-POSITION-FILLED", f"Position {position_ref} is filled.", "position_id")
    last_end = max((j.end_effective_at for j in worker.jobs if j.end_effective_at), default=None)
    if last_end and datetime.combine(hire_date, datetime.min.time(), tzinfo=timezone.utc) < last_end - timedelta(days=1):
        raise validation("SIM-VAL-REHIRE-BEFORE-END", "Rehire date must be after the previous employment ended.", "hire_date")
    eid = employment_id or wsvc.next_employment_id(ctx, worker, pos.location.country_code)
    if wsvc.get_job_by_employment_id(ctx, eid):
        raise conflict("SIM-DUPLICATE-EMPLOYMENT-ID", f"employment_id {eid} already exists.", "employment_id")
    job = WorkerJob(tenant_id=ctx.tenant_id, wid=new_wid(), worker_id=worker.id, position_id=pos.id, is_primary=True, start_date=hire_date,
                    employment_id=eid, status="ACTIVE")
    ctx.db.add(job)
    worker.hire_date = hire_date
    worker.lock_version += 1
    ctx.db.flush()
    ctx.db.refresh(worker)
    wsvc.sync_worker(ctx, worker)
    acc = accounts.account_for(ctx, worker)
    if acc and reactivate_account:
        accounts.update(ctx, acc, disabled=False, expires_at=None, action="ACCOUNT_REACTIVATED_ON_REHIRE")
    prior = ctx.db.execute(_q(ctx.tenant_id).where(Termination.worker_id == worker.id).order_by(Termination.id.desc())).scalars().first()
    if prior is not None:
        outbox.emit(ctx, "EMPLOYMENT_REACTIVATED", prior, prior.current_version, employment_id=eid, suffix="r")
    audit.record(ctx, "WORKER_REHIRED", "WORKER", worker.worker_number,
                 after={"employment_id": eid, "hire_date": hire_date.isoformat(), "position_id": position_ref, "comment": comment})
    return job


# ------------------------------------------------------------------ canonical projection (SupportFlo hr.get_exit)
def canonical_exit(ctx, term: Termination, include_reason: bool) -> dict:
    now = ctx.now()
    ev = ctx.db.get(BpEvent, term.bp_event_id)
    worker = ctx.db.get(Worker, term.worker_id)
    job = term.job
    manager = wsvc.manager_of(ctx, worker)
    others = [j for j in worker.jobs if j.id != job.id and wsvc.job_status(j, now) in ("ACTIVE", "PENDING_END")]
    end = native_effective_of(term)
    rehired = ev.status == "SUCCESSFULLY_COMPLETED" and any(
        j.id > job.id and j.is_primary and j.start_date > term.termination_date for j in worker.jobs)
    superseded = ctx.db.execute(select(Termination.id).join(BpEvent, BpEvent.id == Termination.bp_event_id)
                                .where(Termination.worker_job_id == job.id, Termination.id != term.id, BpEvent.status == "IN_PROGRESS")).first() is not None
    reason_visible = include_reason
    return {
        "schema_version": "1.0", "tenant_id": ctx.tenant.tenant_alias, "exit_id": term.exit_id, "source_version": term.current_version,
        "status": canonical_status(term, ev, now), "kind": term.kind, "exit_type": term.reason.exit_type, "urgency": term.urgency,
        "worker_id": worker.worker_number, "employment_id": job.employment_id, "effective_at": _z(effective_at_of(term)),
        "effective_timezone": term.effective_timezone,
        "effective_basis": "EXACT_APPROVED_INSTANT" if term.exact_effective_at else "WORKDAY_NEXT_DAY_RULE",
        "termination_date": term.termination_date.isoformat(),
        "last_day_of_work": term.last_day_of_work.isoformat() if term.last_day_of_work else None,
        "native_effective_at": _z(end), "country": job.position.location.country_code,
        "manager_id": manager.worker_number if manager else None, "approval_ref": term.approval_ref, "risk_flag": term.risk_flag,
        "confidentiality": term.confidentiality,
        "exit_reason": ({"code": term.reason.reason_ref_id, "name": term.reason.name, "involuntary": term.involuntary}
                        if reason_visible else None),
        "authority": {"business_process": ev.definition.bp_type, "event_wid": ev.wid, "event_id": ev.event_id, "bp_status": ev.status,
                      "completed_at": _z(ev.completed_logical_at) if ev.completed_logical_at else None},
        "employment_checks": {"employment_status": wsvc.job_status(job, now), "worker_active_native": wsvc.is_active(worker, now),
                              "other_active_employments": [{"employment_id": j.employment_id, "is_primary": j.is_primary, "job_wid": j.wid,
                                                            "position_id": j.position.position_id, "status": wsvc.job_status(j, now)} for j in others],
                              "rehired_after_exit": rehired, "superseded": superseded},
        "workday": {"worker_wid": worker.wid, "job_wid": job.wid, "position_id": job.position.position_id},
        "observed_at": _z(now),
    }


def _z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def versions_view(ctx, term: Termination) -> list[dict]:
    rows = ctx.db.execute(select(TerminationVersion).where(TerminationVersion.termination_id == term.id).order_by(TerminationVersion.version,
                                                                                                               TerminationVersion.id)).scalars()
    return [{"source_version": r.version, "change_kind": r.change_kind, "termination_date": r.snapshot["termination_date"],
             "last_day_of_work": r.snapshot.get("last_day_of_work"), "effective_at": r.snapshot["effective_at"].replace("+00:00", "Z"),
             "exit_type": r.snapshot.get("exit_type"), "urgency": r.snapshot.get("urgency"), "logical_at": _z(r.logical_at)} for r in rows]
