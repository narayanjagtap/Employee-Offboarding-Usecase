"""Console API /console/v1 (browser only; session cookie + CSRF; roles). HR mutations call the same services as SOAP/REST."""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api import supportflo as sf_api
from app.api.common import (acting_worker_id, console_ctx, console_user_only, iso, mutate, page_params, require_roles)
from app.api.native import _json
from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import DomainError, not_found, validation
from app.models import (AuditEvent, BpEvent, BpEventStep, BpStepAssignee, ImportItem, ImportProcess, OutboxEvent, ReconciliationRun,
                        SupervisoryOrganization, SupportfloOffboardingStatus, Termination, Tenant, WebhookDelivery, WebhookSubscription, WorkdayAccount, Worker)
from app.security import console_auth, ratelimit
from app.security.hashing import encrypt, random_secret
from app.services import (accounts, audit, bp_engine as bp, clock, imports as imp_svc, outbox, reconciliation, terminations as ts,
                          workers as wsvc)
from app.services.context import Ctx

router = APIRouter(prefix="/console/v1", tags=["console"])
HR = ("HR_PARTNER", "HR_ADMIN")
ANY = ("HR_PARTNER", "HR_ADMIN", "MANAGER_PROXY", "VIEWER", "AUDITOR", "INTEGRATION_ADMIN", "SECURITY_ADMIN", "SCENARIO_ADMIN")


def _list(items: list, limit: int | None, offset: int | None) -> dict:
    lim, off = page_params(limit, offset, 50, 200)
    return {"total": len(items), "limit": lim, "offset": off, "data": items[off: off + lim]}


# ------------------------------------------------------------------ auth
@router.post("/auth/login")
async def login(request: Request, db: Session = Depends(get_db)):
    body = await _json(request)
    ip = request.client.host if request.client else "?"
    ratelimit.check(f"login:{ip}", 20)
    user, sid, csrf = console_auth.login(db, str(body.get("username") or "")[:128], str(body.get("password") or "")[:256],
                                         request.state.request_id, ip)
    resp = JSONResponse(_session_view(db, user, csrf))
    s = get_settings()
    resp.set_cookie(console_auth.COOKIE, sid, httponly=True, secure=s.cookie_secure or s.production_like, samesite="strict",
                    max_age=s.session_absolute_hours * 3600, path="/")
    return resp


def _session_view(db, user, csrf: str) -> dict:
    tenants = [t for t in db.execute(select(Tenant).order_by(Tenant.id)).scalars()
               if t.id in (user.tenant_ids or []) or {"SCENARIO_ADMIN", "SECURITY_ADMIN"} & set(user.roles)]
    return {"username": user.username, "display_name": user.display_name, "roles": user.roles, "worker_number": user.worker_number,
            "must_change_password": user.must_change_password, "csrf_token": csrf,
            "tenants": [{"tenant_alias": t.tenant_alias, "display_name": t.display_name} for t in tenants]}


@router.post("/auth/logout")
def logout(request: Request, dep=Depends(console_user_only)):
    db, sess, user = dep
    console_auth.logout(db, sess, request.state.request_id)
    resp = JSONResponse({"result_code": "COMPLETED"})
    resp.delete_cookie(console_auth.COOKIE, path="/")
    return resp


@router.get("/auth/session")
def session(dep=Depends(console_user_only)):
    db, sess, user = dep
    return _session_view(db, user, console_auth.rotate_csrf(db, sess))


# ------------------------------------------------------------------ dashboard
@router.get("/dashboard/summary")
def dashboard(ctx: Ctx = Depends(console_ctx)):
    t = ctx.tenant_id
    now = ctx.now()
    ws = wsvc.list_workers(ctx, include_terminated=True)
    pending = ctx.db.execute(select(func.count()).select_from(BpEvent).where(BpEvent.tenant_id == t, BpEvent.status == "IN_PROGRESS")).scalar()
    deliveries = ctx.db.execute(select(func.count()).select_from(WebhookDelivery).where(WebhookDelivery.tenant_id == t,
                                                                                        WebhookDelivery.status.in_(["PENDING", "RETRIED"]))).scalar()
    imports = ctx.db.execute(select(func.count()).select_from(ImportProcess).where(ImportProcess.tenant_id == t,
                                                                                   ImportProcess.status.in_(["QUEUED", "PROCESSING", "PAUSED"]))).scalar()
    terms = ts.list_terminations(ctx)
    return {"tenant_alias": ctx.tenant.tenant_alias, "workers_total": len(ws), "workers_active": sum(1 for w in ws if wsvc.is_active(w, now)),
            "pending_terminations": sum(1 for x in terms if x.bp_event.status == "IN_PROGRESS"),
            "approved_future_terminations": sum(1 for x in terms if x.bp_event.status == "SUCCESSFULLY_COMPLETED" and ts.effective_at_of(x) > now),
            "bp_in_progress": pending, "events_pending_delivery": deliveries, "imports_running": imports,
            "clock": {k: iso(v) if isinstance(v, datetime) else v for k, v in clock.state(ctx.db, t).items()}}


# ------------------------------------------------------------------ workers
def _worker_row(ctx: Ctx, w: Worker) -> dict:
    now = ctx.now()
    pj = wsvc.primary_job(w, now)
    m = wsvc.manager_of(ctx, w)
    return {"wid": w.wid, "worker_id": w.worker_number, "worker_type": w.worker_type, "display_name": w.display_name, "work_email": w.work_email,
            "active": wsvc.is_active(w, now), "business_title": pj.position.business_title if pj else None,
            "supervisory_organization": pj.position.sup_org.name if pj else None, "location": pj.position.location.name if pj else None,
            "country": wsvc.worker_country(w, now), "manager_id": m.worker_number if m else None, "manager_name": m.display_name if m else None,
            "hire_date": iso(w.hire_date)}


@router.get("/workers")
def workers(ctx: Ctx = Depends(console_ctx), search: str | None = None, status: str | None = None, worker_type: str | None = None,
            limit: int | None = None, offset: int | None = None):
    active = {"active": True, "terminated": False}.get((status or "").lower())
    ws = wsvc.list_workers(ctx, include_terminated=True, search=search, worker_type=worker_type, active=active)
    return _list([_worker_row(ctx, w) for w in ws], limit, offset)


def _worker(ctx: Ctx, wid: str) -> Worker:
    return wsvc.get_worker_by_wid(ctx, wid)


def _job_row(ctx: Ctx, j) -> dict:
    now = ctx.now()
    return {"job_wid": j.wid, "employment_id": j.employment_id, "is_primary": j.is_primary, "status": wsvc.job_status(j, now),
            "start_date": iso(j.start_date), "end_date": iso(j.end_date), "end_effective_at": iso(j.end_effective_at),
            "position_id": j.position.position_id, "business_title": j.position.business_title, "job_profile": j.position.job_profile_name,
            "location": j.position.location.name, "country": j.position.location.country_code, "timezone": j.position.location.timezone,
            "supervisory_organization": j.position.sup_org.name, "open_exit_id": (lambda t: t.exit_id if t else None)(ts.open_termination_for_job(ctx, j))}


@router.get("/workers/{wid}")
def worker(wid: str, ctx: Ctx = Depends(console_ctx)):
    w = _worker(ctx, wid)
    now = ctx.now()
    acc = accounts.account_for(ctx, w)
    row = _worker_row(ctx, w)
    row.update({"legal_first_name": w.legal_first_name, "legal_last_name": w.legal_last_name, "work_phone": w.work_phone,
                "original_hire_date": iso(w.original_hire_date), "timezone": wsvc.worker_timezone(w, now), "roles": wsvc.worker_roles(ctx, w),
                "jobs": [_job_row(ctx, j) for j in w.jobs],
                "direct_reports": [{"wid": r.wid, "worker_id": r.worker_number, "display_name": r.display_name} for r in wsvc.direct_reports(ctx, w)],
                "workday_account": _account_row(ctx, acc) if acc else None})
    return row


@router.get("/workers/{wid}/jobs")
def worker_jobs(wid: str, ctx: Ctx = Depends(console_ctx)):
    w = _worker(ctx, wid)
    return {"worker_id": w.worker_number, "data": [_job_row(ctx, j) for j in w.jobs]}


@router.get("/workers/{wid}/terminations")
def worker_terminations(wid: str, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_PARTNER", "HR_ADMIN", "AUDITOR")
    w = _worker(ctx, wid)
    return {"worker_id": w.worker_number, "data": [_term_row(ctx, t) for t in ts.list_terminations(ctx, w)]}


@router.get("/workers/{wid}/business-processes")
def worker_bps(wid: str, ctx: Ctx = Depends(console_ctx)):
    w = _worker(ctx, wid)
    evs = ctx.db.execute(bp._event_query(ctx.tenant_id).where(BpEvent.subject_worker_id == w.id).order_by(BpEvent.id.desc())).scalars()
    return {"worker_id": w.worker_number, "data": [_bp_row(ctx, e) for e in evs]}


@router.get("/workers/{wid}/audit")
def worker_audit(wid: str, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "AUDITOR", "HR_ADMIN")
    w = _worker(ctx, wid)
    refs = {w.worker_number} | {t.exit_id for t in ts.list_terminations(ctx, w)} | {t.approval_ref for t in ts.list_terminations(ctx, w)}
    acc = accounts.account_for(ctx, w)
    if acc:
        refs.add(acc.user_name)
    rows = ctx.db.execute(select(AuditEvent).where(AuditEvent.tenant_id == ctx.tenant_id, AuditEvent.target_ref.in_(refs))
                          .order_by(AuditEvent.id.desc()).limit(500)).scalars()
    return {"worker_id": w.worker_number, "data": [_audit_row(a) for a in rows]}


# ------------------------------------------------------------------ organizations
def _org_row(ctx: Ctx, o: SupervisoryOrganization) -> dict:
    m = ctx.db.get(Worker, o.manager_worker_id) if o.manager_worker_id else None
    parent = ctx.db.get(SupervisoryOrganization, o.parent_id) if o.parent_id else None
    return {"wid": o.wid, "id": o.org_ref_id, "name": o.name, "code": o.code, "parent_id": parent.org_ref_id if parent else None,
            "manager": {"wid": m.wid, "worker_id": m.worker_number, "display_name": m.display_name} if m else None}


@router.get("/supervisory-organizations")
def orgs(ctx: Ctx = Depends(console_ctx)):
    return {"data": [_org_row(ctx, o) for o in wsvc.all_orgs(ctx)]}


@router.get("/supervisory-organizations/{wid}")
def org(wid: str, ctx: Ctx = Depends(console_ctx)):
    o = wsvc.org_by_wid(ctx, wid)
    members = wsvc.list_workers(ctx, include_terminated=False, sup_org_id=o.id)
    return {**_org_row(ctx, o), "members": [_worker_row(ctx, w) for w in members]}


# ------------------------------------------------------------------ terminations
def _term_row(ctx: Ctx, t: Termination) -> dict:
    now = ctx.now()
    ev = t.bp_event
    return {"exit_id": t.exit_id, "approval_ref": t.approval_ref, "kind": t.kind, "status": ts.canonical_status(t, ev, now), "bp_status": ev.status,
            "event_wid": ev.wid, "event_id": ev.event_id, "worker_wid": t.worker.wid, "worker_id": t.worker.worker_number,
            "worker_name": t.worker.display_name, "employment_id": t.job.employment_id, "termination_date": iso(t.termination_date),
            "last_day_of_work": iso(t.last_day_of_work), "effective_at": iso(ts.effective_at_of(t)), "native_effective_at": iso(ts.native_effective_of(t)),
            "effective_timezone": t.effective_timezone, "reason": t.reason.reason_ref_id, "reason_name": t.reason.name, "urgency": t.urgency,
            "risk_flag": t.risk_flag, "confidentiality": t.confidentiality, "source_version": t.current_version,
            "awaiting": bp.awaiting_substate(ev)}


@router.get("/terminations")
def terminations(ctx: Ctx = Depends(console_ctx), status: str | None = None, search: str | None = None, limit: int | None = None,
                 offset: int | None = None):
    require_roles(ctx, "HR_PARTNER", "HR_ADMIN", "AUDITOR")
    rows = [_term_row(ctx, t) for t in ts.list_terminations(ctx)]
    if status:
        rows = [r for r in rows if r["status"] == status or r["bp_status"] == status]
    if search:
        s = search.lower()
        rows = [r for r in rows if s in r["worker_name"].lower() or s in r["worker_id"].lower() or s in r["exit_id"].lower()]
    # Additive (SupportFlo demo): SupportFlo's Offboarding_Status per exit, one query for the whole list.
    sf = dict(ctx.db.execute(select(SupportfloOffboardingStatus.exit_id, SupportfloOffboardingStatus.status)
                             .where(SupportfloOffboardingStatus.tenant_id == ctx.tenant_id)).all())
    for r in rows:
        r["supportflo_offboarding_status"] = sf.get(r["exit_id"]) or ("PENDING" if r["status"] in sf_api.APPROVED_EXIT_STATUSES else None)
    return _list(rows, limit, offset)


@router.get("/terminations/{exit_id}")
def termination(exit_id: str, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_PARTNER", "HR_ADMIN", "AUDITOR")
    t = ts.get_by_exit_id(ctx, exit_id)
    ev = bp.get_event(ctx, pk=t.bp_event_id)
    return {**_term_row(ctx, t), "versions": ts.versions_view(ctx, t), "canonical": ts.canonical_exit(ctx, t, include_reason=True),
            "business_process": _bp_detail(ctx, ev),
            "outbox_events": [{"event_id": o.event_id, "event_type": o.event_type, "sequence": o.sequence, "source_version": o.source_version,
                               "available_at": iso(o.available_at)}
                              for o in ctx.db.execute(select(OutboxEvent).where(OutboxEvent.tenant_id == ctx.tenant_id, OutboxEvent.exit_id == exit_id)
                                                      .order_by(OutboxEvent.sequence)).scalars()]}


@router.get("/terminations/{exit_id}/supportflo-offboarding")
def termination_supportflo(exit_id: str, ctx: Ctx = Depends(console_ctx)):
    """Read-only console view of what SupportFlo reads (Step 1, GET /v1/workday/offboarding-requests) and writes
    (Steps 3 and 12, PUT /v1/workday/exits/{exit_id}/offboarding-status) for one exit. Same view builder as the runtime endpoint."""
    require_roles(ctx, "HR_PARTNER", "HR_ADMIN", "AUDITOR")
    t = ts.get_by_exit_id(ctx, exit_id)
    view = sf_api._request_view(ctx, t)
    row = sf_api._status_row(ctx, exit_id)
    # The status table keeps only the latest row; earlier transitions come from the audit trail. The audit trail survives
    # scenario resets, so only entries recorded after this exit was created belong to it.
    hist = ctx.db.execute(select(AuditEvent).where(AuditEvent.tenant_id == ctx.tenant_id, AuditEvent.target_ref == exit_id,
                                                   AuditEvent.action == "SUPPORTFLO_OFFBOARDING_STATUS_SET",
                                                   AuditEvent.recorded_at >= t.created_at)
                          .order_by(AuditEvent.id)).scalars()
    return {**view, "is_offboarding_request": view["exit_status"] in sf_api.APPROVED_EXIT_STATUSES,
            "offboarding_note": row.note if row else None, "offboarding_updated_by": row.updated_by if row else None,
            "history": [{"logical_at": iso(a.occurred_logical_at), "actor": a.actor_ref,
                         "from_status": (a.before or {}).get("status"), "to_status": (a.after or {}).get("status"),
                         "ticket_number": (a.after or {}).get("ticket_number")} for a in hist]}


def _parse_dt(v, field: str) -> datetime | None:
    if v in (None, ""):
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        raise validation("SIM-VAL-DATE", f"{field} must be an ISO-8601 instant with offset.", field)
    if d.tzinfo is None:
        raise validation("SIM-VAL-TZ-REQUIRED", f"{field} must include a UTC offset (or use exact_effective_local + timezone).", field)
    return d


def _parse_date(v, field: str, required: bool = False) -> date | None:
    if v in (None, ""):
        if required:
            raise validation("SIM-VAL-REQUIRED", f"{field} is required.", field)
        return None
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise validation("SIM-VAL-DATE", f"{field} must be YYYY-MM-DD.", field)


@router.post("/terminations")
async def initiate(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, *HR)
    body = await _json(request)

    def fn():
        w = wsvc.get_worker_by_wid(ctx, str(body.get("worker_wid") or ""))
        kind = body.get("kind") or ("TERMINATION" if w.worker_type == "EMPLOYEE" else "CONTRACT_END")
        exact = _parse_dt(body.get("exact_effective_at"), "exact_effective_at")
        if body.get("exact_effective_local"):
            from app.services import timecalc
            exact = timecalc.local_to_utc(str(body["exact_effective_local"]), wsvc.worker_timezone(w, ctx.now()))
        job = None
        if body.get("job_wid"):
            job = wsvc.get_job_by_wid(ctx, body["job_wid"])
        inp = ts.TerminationInput(kind=kind, job=job, termination_date=_parse_date(body.get("termination_date"), "termination_date", True),
                                  last_day_of_work=_parse_date(body.get("last_day_of_work"), "last_day_of_work"), exact_effective_at=exact,
                                  primary_reason_ref=str(body.get("primary_reason") or ""), urgency=body.get("urgency") or "STANDARD",
                                  risk_flag=body.get("risk_flag") or "STANDARD", confidentiality=body.get("confidentiality") or "STANDARD",
                                  regrettable=body.get("regrettable"), eligible_for_rehire=body.get("eligible_for_rehire"),
                                  close_position=bool(body.get("close_position")), notification_date=_parse_date(body.get("notification_date"), "notification_date"),
                                  resignation_date=_parse_date(body.get("resignation_date"), "resignation_date"), comment=body.get("comment"),
                                  acknowledge_warnings=bool(body.get("acknowledge_warnings")))
        if not inp.primary_reason_ref:
            raise validation("SIM-VAL-REQUIRED", "primary_reason is required.", "primary_reason")
        t = ts.initiate(ctx, w, inp, "CONSOLE_USER")
        return 201, _term_row(ctx, t)
    return mutate(ctx, request, "API-CON-20", body, fn, idem_required=True)


@router.post("/terminations/{exit_id}/correct")
async def correct(exit_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)

    def fn():
        t = ts.get_by_exit_id(ctx, exit_id)
        if body.get("expected_source_version") is None:
            raise validation("SIM-VAL-REQUIRED", "expected_source_version is required.", "expected_source_version")
        exact = "unchanged"
        if "exact_effective_at" in body:
            exact = _parse_dt(body.get("exact_effective_at"), "exact_effective_at")
        t = ts.correct(ctx, t, int(body["expected_source_version"]), termination_date=_parse_date(body.get("termination_date"), "termination_date"),
                       last_day_of_work=_parse_date(body.get("last_day_of_work"), "last_day_of_work"), exact_effective_at=exact,
                       primary_reason_ref=body.get("primary_reason"), urgency=body.get("urgency"), comment=str(body.get("comment") or ""))
        return 200, _term_row(ctx, t)
    return mutate(ctx, request, "API-CON-23", body, fn, idem_required=True)


@router.post("/terminations/{exit_id}/rescind")
async def rescind(exit_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)

    def fn():
        t = ts.get_by_exit_id(ctx, exit_id)
        bp.rescind(ctx, bp.get_event(ctx, pk=t.bp_event_id), body.get("comment"))
        return 200, _term_row(ctx, ts.get_by_exit_id(ctx, exit_id))
    return mutate(ctx, request, "API-CON-24", body, fn, idem_required=True)


@router.post("/terminations/{exit_id}/cancel")
async def cancel(exit_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, *HR)
    body = await _json(request)

    def fn():
        t = ts.get_by_exit_id(ctx, exit_id)
        bp.cancel(ctx, bp.get_event(ctx, pk=t.bp_event_id), body.get("comment"))
        return 200, _term_row(ctx, ts.get_by_exit_id(ctx, exit_id))
    return mutate(ctx, request, "API-CON-25", body, fn, idem_required=True)


@router.post("/workers/{wid}/jobs/{job_wid}/end")
async def end_job(wid: str, job_wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)

    def fn():
        w = wsvc.get_worker_by_wid(ctx, wid)
        job = wsvc.get_job_by_wid(ctx, job_wid)
        if job.worker_id != w.id:
            raise validation("SIM-VAL-JOB-MISMATCH", "The job does not belong to the worker.", "job_wid")
        inp = ts.TerminationInput(kind="ADDITIONAL_JOB_END", job=job, termination_date=_parse_date(body.get("end_date"), "end_date", True),
                                  primary_reason_ref=body.get("primary_reason") or "TERM_END_ADDITIONAL_JOB", comment=body.get("comment"),
                                  acknowledge_warnings=bool(body.get("acknowledge_warnings", True)))
        t = ts.initiate(ctx, w, inp, "CONSOLE_USER")
        return 201, _term_row(ctx, t)
    return mutate(ctx, request, "API-CON-26", body, fn, idem_required=True)


@router.post("/workers/{wid}/rehire")
async def rehire(wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)

    def fn():
        w = wsvc.get_worker_by_wid(ctx, wid)
        if not body.get("position_id"):
            raise validation("SIM-VAL-REQUIRED", "position_id is required.", "position_id")
        job = ts.rehire(ctx, w, _parse_date(body.get("hire_date"), "hire_date", True), body["position_id"], body.get("employment_id"),
                        bool(body.get("reactivate_account", True)), body.get("comment"))
        return 201, _job_row(ctx, job)
    return mutate(ctx, request, "API-CON-27", body, fn, idem_required=True)


@router.get("/termination-reasons")
def reasons(ctx: Ctx = Depends(console_ctx)):
    from app.models import TerminationReason
    rows = ctx.db.execute(select(TerminationReason).where(TerminationReason.tenant_id == ctx.tenant_id).order_by(TerminationReason.id)).scalars()
    return {"data": [{"id": r.reason_ref_id, "wid": r.wid, "name": r.name, "category": r.category, "exit_type": r.exit_type,
                      "applies_to": r.applies_to, "active": r.active} for r in rows]}


@router.get("/positions")
def positions(ctx: Ctx = Depends(console_ctx), vacant: bool = False):
    from app.models import Position, WorkerJob
    now = ctx.now()
    rows = []
    for p in ctx.db.execute(select(Position).where(Position.tenant_id == ctx.tenant_id).order_by(Position.id)).scalars():
        filled = any(wsvc.job_status(j, now) != "ENDED" for j in ctx.db.execute(select(WorkerJob).where(WorkerJob.position_id == p.id)).scalars())
        if vacant and filled:
            continue
        rows.append({"position_id": p.position_id, "business_title": p.business_title, "location": p.location.name,
                     "supervisory_organization": p.sup_org.name, "filled": filled})
    return {"data": rows}


# ------------------------------------------------------------------ business processes & tasks
def _bp_row(ctx: Ctx, ev: BpEvent) -> dict:
    cur = bp.current_step(ev)
    return {"event_wid": ev.wid, "event_id": ev.event_id, "business_process": ev.definition.bp_type,
            "business_process_name": bp.BP_TYPE_NAMES.get(ev.definition.bp_type), "status": ev.status, "status_label": bp.STATUS_DESCRIPTOR[ev.status],
            "awaiting": bp.awaiting_substate(ev), "subject_wid": ev.subject.wid, "subject_worker_id": ev.subject.worker_number,
            "subject_name": ev.subject.display_name, "effective_date": iso(ev.effective_date), "initiator": ev.initiator_ref,
            "initiator_type": ev.initiator_type, "created_at": iso(ev.creation_logical_at), "completed_at": iso(ev.completed_logical_at),
            "due_date": iso(ev.due_date), "current_step": cur.name if cur else None, "lock_version": ev.lock_version}


def _step_row(ctx: Ctx, st: BpEventStep) -> dict:
    return {"step_wid": st.wid, "order": st.step_order, "type": st.step_type, "name": st.name, "status": st.status,
            "status_label": bp.STEP_STATUS_DESCRIPTOR.get(st.status), "due_date": iso(st.due_date), "created_at": iso(st.created_logical_at),
            "completed_at": iso(st.completed_logical_at), "completed_by": st.completed_by_ref, "comment": st.comment,
            "assignees": [{"wid": w.wid, "worker_id": w.worker_number, "display_name": w.display_name} for w in bp.active_assignees(st)]}


def _bp_detail(ctx: Ctx, ev: BpEvent) -> dict:
    return {**_bp_row(ctx, ev), "steps": [_step_row(ctx, s) for s in ev.steps],
            "history": [{"action": h.action, "actor": h.actor_ref, "from_status": h.from_status, "to_status": h.to_status, "comment": h.comment,
                         "logical_at": iso(h.logical_at)} for h in bp.history(ctx, ev)]}


@router.get("/business-processes")
def bps(ctx: Ctx = Depends(console_ctx), status: str | None = None, limit: int | None = None, offset: int | None = None):
    q = bp._event_query(ctx.tenant_id).order_by(BpEvent.id.desc())
    if status:
        q = q.where(BpEvent.status == status)
    return _list([_bp_row(ctx, e) for e in ctx.db.execute(q).scalars()], limit, offset)


@router.get("/business-processes/{event_wid}")
def bp_detail(event_wid: str, ctx: Ctx = Depends(console_ctx)):
    return _bp_detail(ctx, bp.get_event(ctx, wid=event_wid))


@router.get("/tasks")
def tasks(ctx: Ctx = Depends(console_ctx), scope: str = "mine"):
    if scope == "all":
        require_roles(ctx, "HR_ADMIN")
        mine = None
    else:
        user = ctx.user  # type: ignore[attr-defined]
        w = wsvc.find_worker(ctx, "ANY_NUMBER", user.worker_number) if user.worker_number else None
        mine = w.id if w else -1
    q = select(BpEventStep).where(BpEventStep.tenant_id == ctx.tenant_id, BpEventStep.status.in_(["AWAITING_ACTION", "ERROR"])).order_by(BpEventStep.id)
    if mine is not None:
        q = q.join(BpStepAssignee, BpStepAssignee.step_id == BpEventStep.id).where(BpStepAssignee.active, BpStepAssignee.assignee_worker_id == mine)
    out = []
    for st in ctx.db.execute(q).scalars().unique():
        ev = bp.get_event(ctx, pk=st.event_id)
        st = next(s for s in ev.steps if s.id == st.id)
        out.append({**_step_row(ctx, st), "event": _bp_row(ctx, ev)})
    return {"data": out}


def _task_action(request: Request, ctx: Ctx, step_wid: str, op: str, body: dict, action):
    require_roles(ctx, "HR_PARTNER", "HR_ADMIN", "MANAGER_PROXY")

    def fn():
        ev = action(acting_worker_id(ctx))
        return 200, _bp_detail(ctx, bp.get_event(ctx, pk=ev.id))
    return mutate(ctx, request, op, body, fn, idem_required=True)


@router.post("/tasks/{step_wid}/approve")
async def approve(step_wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    body = await _json(request)
    return _task_action(request, ctx, step_wid, "API-CON-33", body,
                        lambda aw: bp.approve(ctx, step_wid, body.get("comment"), aw, body.get("expected_lock_version")))


@router.post("/tasks/{step_wid}/deny")
async def deny(step_wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    body = await _json(request)
    return _task_action(request, ctx, step_wid, "API-CON-34", body, lambda aw: bp.deny(ctx, step_wid, body.get("comment"), aw))


@router.post("/tasks/{step_wid}/send-back")
async def send_back(step_wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    body = await _json(request)
    return _task_action(request, ctx, step_wid, "API-CON-35", body,
                        lambda aw: bp.send_back(ctx, step_wid, str(body.get("to_step_wid") or ""), str(body.get("reason") or ""), aw))


@router.post("/tasks/{step_wid}/reassign")
async def reassign(step_wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)

    def fn():
        add = [wsvc.get_worker_by_number(ctx, n) for n in body.get("add_worker_ids") or []]
        rem = [wsvc.get_worker_by_number(ctx, n) for n in body.get("remove_worker_ids") or []]
        if not add and not rem:
            raise validation("SIM-VAL-REQUIRED", "add_worker_ids or remove_worker_ids is required.", "add_worker_ids")
        ev = bp.reassign(ctx, step_wid, add, rem, body.get("reason"))
        return 200, _bp_detail(ctx, bp.get_event(ctx, pk=ev.id))
    return mutate(ctx, request, "API-CON-36", body, fn, idem_required=True)


@router.post("/business-processes/{event_wid}/retry-service-step")
async def retry_service(event_wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)

    def fn():
        ev = bp.get_event(ctx, wid=event_wid, lock=True)
        ev = bp.retry_service_step(ctx, ev)
        audit.record(ctx, "BP_SERVICE_STEP_RETRIED", "BP_EVENT", ev.event_id)
        return 200, _bp_detail(ctx, bp.get_event(ctx, pk=ev.id))
    return mutate(ctx, request, "API-CON-31R", body, fn, idem_required=True)


# ------------------------------------------------------------------ workday accounts
def _account_row(ctx: Ctx, a: WorkdayAccount) -> dict:
    w = ctx.db.get(Worker, a.worker_id)
    ev = ctx.db.get(BpEvent, a.last_changed_by_event_id) if a.last_changed_by_event_id else None
    return {"wid": a.wid, "user_name": a.user_name, "worker_wid": w.wid, "worker_id": w.worker_number, "worker_name": w.display_name,
            "state": accounts.effective_state(a, ctx.now()), "account_disabled": a.account_disabled, "account_expires_at": iso(a.account_expires_at),
            "last_changed_by_event_id": ev.event_id if ev else None, "lock_version": a.lock_version}


ACC_READ = ("SECURITY_ADMIN", "HR_ADMIN", "AUDITOR")


@router.get("/workday-accounts")
def account_list(ctx: Ctx = Depends(console_ctx), limit: int | None = None, offset: int | None = None):
    require_roles(ctx, *ACC_READ)
    rows = ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.tenant_id == ctx.tenant_id).order_by(WorkdayAccount.id)).scalars()
    return _list([_account_row(ctx, a) for a in rows], limit, offset)


@router.get("/workday-accounts/{wid}")
def account_get(wid: str, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, *ACC_READ)
    return _account_row(ctx, accounts.by_wid(ctx, wid))


def _acc_mut(request, ctx, op, body, fn):
    require_roles(ctx, "SECURITY_ADMIN")
    return mutate(ctx, request, op, body, fn, idem_required=True)


@router.post("/workday-accounts/{wid}/disable")
async def account_disable(wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    body = await _json(request)
    return _acc_mut(request, ctx, "API-CON-42", body,
                    lambda: (200, _account_row(ctx, accounts.update(ctx, accounts.by_wid(ctx, wid), disabled=True, action="ACCOUNT_DISABLED"))))


@router.post("/workday-accounts/{wid}/enable")
async def account_enable(wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    body = await _json(request)
    return _acc_mut(request, ctx, "API-CON-43", body,
                    lambda: (200, _account_row(ctx, accounts.update(ctx, accounts.by_wid(ctx, wid), disabled=False, action="ACCOUNT_ENABLED"))))


@router.put("/workday-accounts/{wid}/expiration")
async def account_expiration(wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    body = await _json(request)

    def fn():
        exp = _parse_dt(body.get("account_expires_at"), "account_expires_at")
        return 200, _account_row(ctx, accounts.update(ctx, accounts.by_wid(ctx, wid), expires_at=exp, action="ACCOUNT_EXPIRATION_SET"))
    return _acc_mut(request, ctx, "API-CON-44", body, fn)


# ------------------------------------------------------------------ integration events & webhooks
@router.get("/integration-events")
def integration_events(ctx: Ctx = Depends(console_ctx), limit: int | None = None, offset: int | None = None, exit_id: str | None = None):
    require_roles(ctx, "INTEGRATION_ADMIN", "AUDITOR")
    q = select(OutboxEvent).where(OutboxEvent.tenant_id == ctx.tenant_id).order_by(OutboxEvent.sequence.desc())
    if exit_id:
        q = q.where(OutboxEvent.exit_id == exit_id)
    rows = []
    for o in ctx.db.execute(q).scalars():
        dels = ctx.db.execute(select(WebhookDelivery).where(WebhookDelivery.outbox_event_id == o.id).order_by(WebhookDelivery.id)).scalars()
        rows.append({"event_id": o.event_id, "sequence": o.sequence, "event_type": o.event_type, "exit_id": o.exit_id, "worker_id": o.worker_number,
                     "employment_id": o.employment_id, "source_version": o.source_version, "occurred_at": iso(o.occurred_logical_at),
                     "available_at": iso(o.available_at), "available": o.available_at <= ctx.now(), "payload": o.payload,
                     "deliveries": [{"id": d.id, "subscription_id": d.subscription_id, "status": d.status, "attempt": d.attempt,
                                     "http_status": d.http_status, "error": d.error, "next_attempt_at": iso(d.next_attempt_at)}
                                    for d in dels]})
    return _list(rows, limit, offset)


@router.post("/integration-events/{event_id}/redeliver")
async def redeliver(event_id: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")
    body = await _json(request)

    def fn():
        o = ctx.db.execute(select(OutboxEvent).where(OutboxEvent.tenant_id == ctx.tenant_id, OutboxEvent.event_id == event_id)).scalar_one_or_none()
        if o is None:
            raise not_found("Integration event", "event_id")
        ds = outbox.schedule_deliveries(ctx.db, o, body.get("subscription_ids"))
        audit.record(ctx, "EVENT_REDELIVERY_QUEUED", "OUTBOX_EVENT", event_id, after={"deliveries": len(ds)})
        return 202, {"result_code": "ACCEPTED", "event_id": event_id, "deliveries_queued": len(ds)}
    return mutate(ctx, request, "API-CON-51", body, fn, idem_required=True)


def _sub_row(s: WebhookSubscription) -> dict:
    return {"id": s.id, "name": s.name, "url": s.url, "event_types": s.event_types, "enabled": s.enabled, "backoff_seconds": s.backoff_seconds,
            "max_attempts": s.max_attempts, "secret_version": s.secret_version, "created_at": iso(s.created_at)}


def _validate_url(url: str) -> str:
    from urllib.parse import urlparse
    u = urlparse(url or "")
    if u.scheme not in ("http", "https") or not u.netloc:
        raise validation("SIM-VAL-URL", "url must be an absolute http(s) URL.", "url")
    if get_settings().production_like and u.scheme != "https":
        raise validation("SIM-VAL-URL", "https is required in production-like mode.", "url")
    return url


def _event_types(v) -> list[str]:
    types = v or list(outbox.EVENT_TYPES)
    bad = set(types) - set(outbox.EVENT_TYPES)
    if bad:
        raise validation("SIM-VAL-ENUM", f"Unknown event types {sorted(bad)}.", "event_types")
    return list(types)


@router.get("/webhook-subscriptions")
def subs(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")
    rows = ctx.db.execute(select(WebhookSubscription).where(WebhookSubscription.tenant_id == ctx.tenant_id).order_by(WebhookSubscription.id)).scalars()
    return {"data": [_sub_row(s) for s in rows]}


@router.post("/webhook-subscriptions")
async def sub_create(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")
    body = await _json(request)

    def fn():
        name = str(body.get("name") or "").strip()
        if not name:
            raise validation("SIM-VAL-REQUIRED", "name is required.", "name")
        if ctx.db.execute(select(WebhookSubscription.id).where(WebhookSubscription.tenant_id == ctx.tenant_id,
                                                               WebhookSubscription.name == name[:64])).first():
            raise DomainError("SIM-WEBHOOK-NAME-TAKEN", "A subscription with this name already exists.", 409, kind="conflict", field="name")
        secret = random_secret(32)
        s = WebhookSubscription(tenant_id=ctx.tenant_id, name=name[:64], url=_validate_url(body.get("url")), event_types=_event_types(body.get("event_types")),
                                secret_ciphertext=encrypt(secret), enabled=bool(body.get("enabled", True)))
        ctx.db.add(s)
        ctx.db.flush()
        audit.record(ctx, "WEBHOOK_SUBSCRIPTION_CREATED", "WEBHOOK_SUBSCRIPTION", str(s.id), after={"name": s.name, "url": s.url})
        return 201, {**_sub_row(s), "secret": secret, "secret_notice": "Shown once. Store it securely; it cannot be retrieved again."}
    return mutate(ctx, request, "API-CON-53", body, fn, idem_required=True)


def _sub(ctx: Ctx, sid: int) -> WebhookSubscription:
    s = ctx.db.get(WebhookSubscription, sid)
    if s is None or s.tenant_id != ctx.tenant_id:
        raise not_found("Webhook subscription", "id")
    return s


@router.patch("/webhook-subscriptions/{sid}")
async def sub_update(sid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")
    body = await _json(request)

    def fn():
        s = _sub(ctx, sid)
        before = _sub_row(s)
        if "url" in body:
            s.url = _validate_url(body["url"])
        if "event_types" in body:
            s.event_types = _event_types(body["event_types"])
        if "enabled" in body:
            s.enabled = bool(body["enabled"])
        if "name" in body and str(body["name"])[:64] != s.name:
            if ctx.db.execute(select(WebhookSubscription.id).where(WebhookSubscription.tenant_id == ctx.tenant_id,
                                                                   WebhookSubscription.name == str(body["name"])[:64])).first():
                raise DomainError("SIM-WEBHOOK-NAME-TAKEN", "A subscription with this name already exists.", 409, kind="conflict", field="name")
            s.name = str(body["name"])[:64]
        ctx.db.flush()
        audit.record(ctx, "WEBHOOK_SUBSCRIPTION_UPDATED", "WEBHOOK_SUBSCRIPTION", str(s.id), before=before, after=_sub_row(s))
        return 200, _sub_row(s)
    return mutate(ctx, request, "API-CON-54", body, fn, idem_required=True)


@router.post("/webhook-subscriptions/{sid}/rotate-secret")
async def sub_rotate(sid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")
    body = await _json(request)

    def fn():
        s = _sub(ctx, sid)
        secret = random_secret(32)
        s.previous_secret_ciphertext, s.previous_secret_valid_until = s.secret_ciphertext, ctx.now() + timedelta(hours=24)
        s.secret_ciphertext = encrypt(secret)
        s.secret_version += 1
        audit.record(ctx, "WEBHOOK_SECRET_ROTATED", "WEBHOOK_SUBSCRIPTION", str(s.id))
        return 200, {**_sub_row(s), "secret": secret, "secret_notice": "Shown once. The previous secret remains valid for 24 hours."}
    return mutate(ctx, request, "API-CON-55", body, fn, idem_required=True)


@router.delete("/webhook-subscriptions/{sid}")
def sub_delete(sid: int, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")

    def fn():
        s = _sub(ctx, sid)
        audit.record(ctx, "WEBHOOK_SUBSCRIPTION_DELETED", "WEBHOOK_SUBSCRIPTION", str(s.id), before=_sub_row(s))
        ctx.db.delete(s)  # delivery rows cascade; the outbox (poll feed) is unaffected
        return 200, {"result_code": "COMPLETED", "id": sid}
    return mutate(ctx, request, "API-CON-56", {"id": sid}, fn, idem_required=True)


# ------------------------------------------------------------------ imports
def _import_row(i: ImportProcess) -> dict:
    return {"wid": i.wid, "background_process_id": i.background_process_id, "source": i.source, "status": i.status, "total_items": i.total_items,
            "processed_items": i.processed_items, "failed_items": i.failed_items, "chunk_size": i.chunk_size, "validate_only": i.validate_only,
            "pause_reason": i.pause_reason, "submitted_by": i.submitted_by, "submitted_at": iso(i.submitted_logical_at),
            "completed_at": iso(i.completed_logical_at), "manifest_sha256": i.manifest_sha256}


IMP_ROLES = ("HR_ADMIN", "INTEGRATION_ADMIN")


@router.get("/imports")
def imports(ctx: Ctx = Depends(console_ctx), limit: int | None = None, offset: int | None = None):
    require_roles(ctx, *IMP_ROLES)
    rows = ctx.db.execute(select(ImportProcess).where(ImportProcess.tenant_id == ctx.tenant_id).order_by(ImportProcess.id.desc())).scalars()
    return _list([_import_row(i) for i in rows], limit, offset)


@router.post("/imports")
async def import_upload(request: Request, ctx: Ctx = Depends(console_ctx), file: UploadFile = File(...)):
    require_roles(ctx, "HR_ADMIN")
    raw = await file.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise DomainError("SIM-IMPORT-TOO-LARGE", "CSV file must be at most 5 MiB.", 413, kind="validation", field="file")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise validation("SIM-IMPORT-CSV-ENCODING", "CSV must be UTF-8.", "file")
    items = imp_svc.parse_csv(text)

    def fn():
        imp = imp_svc.submit(ctx, items, source="CONSOLE_CSV")
        return 202, {**_import_row(imp), "result_code": "ACCEPTED",
                     "notice": "Accepted for asynchronous processing. Acceptance does not mean any termination is complete."}
    return mutate(ctx, request, "API-CON-63", {"file_sha": __import__("hashlib").sha256(raw).hexdigest()}, fn, idem_required=True)


@router.get("/imports/{wid}")
def import_get(wid: str, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, *IMP_ROLES)
    return _import_row(imp_svc.get(ctx, wid))


@router.get("/imports/{wid}/items")
def import_items(wid: str, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, *IMP_ROLES)
    imp = imp_svc.get(ctx, wid)
    items = ctx.db.execute(select(ImportItem).where(ImportItem.import_id == imp.id).order_by(ImportItem.seq)).scalars()
    out = []
    for it in items:
        ev = ctx.db.get(BpEvent, it.bp_event_pk) if it.bp_event_pk else None
        out.append({"seq": it.seq, "worker_ref": it.worker_ref, "status": it.status, "attempts": it.attempts, "error_code": it.last_error_code,
                    "event_id": ev.event_id if ev else None, "event_wid": ev.wid if ev else None, "bp_status": ev.status if ev else None})
    msgs = [{"severity": m.severity, "code": m.code, "message": m.message, "line_number": m.line_number, "logical_at": iso(m.logical_at)}
            for m in imp_svc.messages(ctx, imp)]
    return {"import": _import_row(imp), "items": out, "messages": msgs}


@router.post("/imports/{wid}/resume")
async def import_resume(wid: str, request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "HR_ADMIN")
    body = await _json(request)
    return mutate(ctx, request, "API-CON-64", body, lambda: (200, _import_row(imp_svc.resume(ctx, imp_svc.get(ctx, wid)))), idem_required=True)


# ------------------------------------------------------------------ reconciliation
def _recon_row(r: ReconciliationRun) -> dict:
    return {"id": r.id, "run_type": r.run_type, "status": r.status, "scope": r.scope, "summary": r.summary, "requested_by": r.requested_by,
            "started_at": iso(r.started_at), "completed_at": iso(r.completed_at), "created_at": iso(r.created_at)}


@router.post("/reconciliation-runs")
async def recon_start(request: Request, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN")
    body = await _json(request)

    def fn():
        rt = body.get("run_type")
        if rt not in ("EVENT_DELIVERY", "STATUS_CONSISTENCY", "ROSTER_SNAPSHOT"):
            raise validation("SIM-VAL-ENUM", "run_type must be EVENT_DELIVERY, STATUS_CONSISTENCY or ROSTER_SNAPSHOT.", "run_type")
        r = reconciliation.start(ctx, rt, body.get("scope") or {})
        audit.record(ctx, "RECONCILIATION_STARTED", "RECONCILIATION_RUN", str(r.id), after={"run_type": rt})
        return 202, _recon_row(r)
    return mutate(ctx, request, "API-CON-70", body, fn, idem_required=True)


@router.get("/reconciliation-runs")
def recon_list(ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN", "AUDITOR")
    rows = ctx.db.execute(select(ReconciliationRun).where(ReconciliationRun.tenant_id == ctx.tenant_id).order_by(ReconciliationRun.id.desc())).scalars()
    return {"data": [_recon_row(r) for r in rows]}


@router.get("/reconciliation-runs/{rid}")
def recon_get(rid: int, ctx: Ctx = Depends(console_ctx)):
    require_roles(ctx, "INTEGRATION_ADMIN", "AUDITOR")
    r = ctx.db.get(ReconciliationRun, rid)
    if r is None or r.tenant_id != ctx.tenant_id:
        raise not_found("Reconciliation run", "id")
    return {**_recon_row(r), "findings": [{"type": f.finding_type, "target": f.target_ref, "severity": f.severity, "expected": f.expected,
                                            "observed": f.observed} for f in reconciliation.findings_for(ctx.db, r)]}


# ------------------------------------------------------------------ audit
def _audit_row(a: AuditEvent) -> dict:
    return {"id": a.id, "logical_at": iso(a.occurred_logical_at), "recorded_at": iso(a.recorded_at), "actor_type": a.actor_type, "actor": a.actor_ref,
            "surface": a.surface, "action": a.action, "target_type": a.target_type, "target": a.target_ref, "outcome": a.outcome,
            "request_id": a.request_id, "correlation_id": a.correlation_id, "before": a.before, "after": a.after, "hash": a.hash}


@router.get("/audit-events")
def audit_events(ctx: Ctx = Depends(console_ctx), action: str | None = None, actor: str | None = None, target: str | None = None,
                 outcome: str | None = None, limit: int | None = None, offset: int | None = None):
    require_roles(ctx, "AUDITOR")
    q = select(AuditEvent).where(AuditEvent.tenant_id == ctx.tenant_id)
    if action:
        q = q.where(AuditEvent.action == action)
    if actor:
        q = q.where(AuditEvent.actor_ref.ilike(f"%{actor}%"))
    if target:
        q = q.where(AuditEvent.target_ref == target)
    if outcome:
        q = q.where(AuditEvent.outcome == outcome)
    lim, off = page_params(limit, offset, 50, 200)
    total = ctx.db.execute(select(func.count()).select_from(q.subquery())).scalar()
    rows = ctx.db.execute(q.order_by(AuditEvent.id.desc()).limit(lim).offset(off)).scalars()
    return {"total": total, "limit": lim, "offset": off, "data": [_audit_row(a) for a in rows],
            "chain": audit.verify_chain(ctx.db, ctx.tenant_id, limit=1000)}
