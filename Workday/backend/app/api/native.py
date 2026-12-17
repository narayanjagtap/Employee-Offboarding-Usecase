"""Native Workday REST subset: staffing/v7, common/v1, businessProcess/v1, wql/v1 (contract section 6)."""
from datetime import datetime, time, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select

from app.api import views as V
from app.api.common import fault_gate, mutate, page_params, runtime_ctx
from app.core.errors import DomainError, not_found, validation
from app.models import BpDefinition, BpEvent, BpEventStep, Worker
from app.security.principal import require_bp, require_domain
from app.services import bp_engine as bp, workers as wsvc, wql
from app.services.context import Ctx

router = APIRouter()


def _page(items: list, limit: int | None, offset: int | None, maximum: int = 100) -> dict:
    lim, off = page_params(limit, offset, 20, maximum)
    return {"total": len(items), "data": items[off: off + lim]}


def _visible_worker(ctx: Ctx, id_value: str, allowed=("WID", "Employee_ID", "Contingent_Worker_ID")) -> Worker:
    w = wsvc.get_worker_by_native_id(ctx, id_value, allowed)
    return wsvc.require_visible(ctx, w)


# ------------------------------------------------------------------ staffing/v7
@router.get("/staffing/v7/workers", tags=["staffing"])
def staffing_workers(ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None, search: str | None = None,
                     email: str | None = None, includeTerminatedWorkers: bool = False, filterByOrgVisibility: bool | None = None,
                     effectiveAsOfDay: str | None = None, effectiveAsOfMoment: str | None = None):
    require_domain(ctx.principal, "staffing.workers", "rest_view")
    fault_gate(ctx, "staffing.workers.list")
    _as_of(ctx, effectiveAsOfDay, effectiveAsOfMoment)
    ws = [w for w in wsvc.list_workers(ctx, include_terminated=includeTerminatedWorkers, search=search, email=email) if wsvc.can_see(ctx, w)]
    page_limit, page_off = page_params(limit, offset, 20, 100)
    return {"total": len(ws), "data": [V.worker_data(ctx, w) for w in ws[page_off: page_off + page_limit]]}


def _as_of(ctx: Ctx, day: str | None, moment: str | None) -> None:
    """As-of evaluation applies to worker/job status only (documented limitation)."""
    if moment:
        try:
            m = datetime.fromisoformat(moment.replace("Z", "+00:00"))
        except ValueError:
            raise validation("SIM-VAL-DATE", "effectiveAsOfMoment must be an ISO-8601 instant.", "effectiveAsOfMoment")
        if m.tzinfo is None:
            raise validation("SIM-VAL-TZ-REQUIRED", "effectiveAsOfMoment must include an offset.", "effectiveAsOfMoment")
        ctx._now = m.astimezone(timezone.utc)
    elif day:
        d = V.parse_day(day, "effectiveAsOfDay")
        ctx._now = datetime.combine(d, time(23, 59, 59), tzinfo=timezone.utc)


@router.get("/staffing/v7/workers/{ID}", tags=["staffing"])
def staffing_worker(ID: str, ctx: Ctx = Depends(runtime_ctx), effectiveAsOfDay: str | None = None, effectiveAsOfMoment: str | None = None):
    require_domain(ctx.principal, "staffing.workers", "rest_view")
    fault_gate(ctx, "staffing.workers.get", {"id": ID})
    _as_of(ctx, effectiveAsOfDay, effectiveAsOfMoment)
    return V.worker_data(ctx, _visible_worker(ctx, ID))


@router.get("/staffing/v7/jobs", tags=["staffing"])
def staffing_jobs(ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None,
                  effectiveAsOfDay: str | None = None, effectiveAsOfMoment: str | None = None):
    require_domain(ctx.principal, "staffing.jobs", "rest_view")
    fault_gate(ctx, "staffing.jobs.list")
    _as_of(ctx, effectiveAsOfDay, effectiveAsOfMoment)
    now = ctx.now()
    jobs = [j for w in wsvc.list_workers(ctx, include_terminated=True) if wsvc.can_see(ctx, w) for j in w.jobs
            if wsvc.job_status(j, now) != "ENDED"]
    jobs.sort(key=lambda j: j.id)
    lim, off = page_params(limit, offset, 20, 100)
    return {"total": len(jobs), "data": [V.job_data(ctx, j) for j in jobs[off: off + lim]]}


@router.get("/staffing/v7/jobs/{ID}", tags=["staffing"])
def staffing_job(ID: str, ctx: Ctx = Depends(runtime_ctx)):
    require_domain(ctx.principal, "staffing.jobs", "rest_view")
    fault_gate(ctx, "staffing.jobs.get", {"id": ID})
    t, v = wsvc.parse_native_id(ID)
    if t != "WID":
        raise not_found("Job", "ID")
    job = wsvc.get_job_by_wid(ctx, v)
    wsvc.require_visible(ctx, job.worker)
    return V.job_data(ctx, job)


# ------------------------------------------------------------------ common/v1
@router.get("/common/v1/workers/{ID}", tags=["common"])
def common_worker(ID: str, ctx: Ctx = Depends(runtime_ctx)):
    require_domain(ctx.principal, "common.workers", "rest_view")
    fault_gate(ctx, "common.workers.get", {"id": ID})
    return V.worker_profile(ctx, _visible_worker(ctx, ID, ("WID",)))


@router.get("/common/v1/workers/{ID}/directReports", tags=["common"])
def common_direct_reports(ID: str, ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None):
    require_domain(ctx.principal, "common.directReports", "rest_view")
    fault_gate(ctx, "common.directReports", {"id": ID})
    w = _visible_worker(ctx, ID, ("WID",))
    reps = [r for r in wsvc.direct_reports(ctx, w) if wsvc.can_see(ctx, r)]
    lim, off = page_params(limit, offset, 20, 100)
    return {"total": len(reps), "data": [V.worker_summary(ctx, r) for r in reps[off: off + lim]]}


@router.get("/common/v1/supervisoryOrganizations/{ID}", tags=["common"])
def common_org(ID: str, ctx: Ctx = Depends(runtime_ctx)):
    require_domain(ctx.principal, "common.supervisoryOrganizations", "rest_view")
    fault_gate(ctx, "common.supervisoryOrganizations.get", {"id": ID})
    t, v = wsvc.parse_native_id(ID)
    if t != "WID":
        raise not_found("Supervisory organization", "ID")
    org = wsvc.org_by_wid(ctx, v)
    vis = wsvc.visible_org_ids(ctx, ctx.principal)
    if vis is not None and org.id not in vis:
        raise not_found("Supervisory organization", "ID")
    return V.org_summary(ctx, org)


# ------------------------------------------------------------------ businessProcess/v1
def _can_view_event(ctx: Ctx, ev: BpEvent) -> bool:
    return ctx.principal.has_bp(ev.definition.bp_type, "VIEW") and wsvc.can_see(ctx, ev.subject)


def _event(ctx: Ctx, ID: str, lock: bool = False) -> BpEvent:
    ev = bp.get_event_by_native_id(ctx, ID, lock=lock)
    if not _can_view_event(ctx, ev):
        raise not_found("Business process event", "ID")
    return ev


def _bp_read(ctx: Ctx, op: str, target: dict | None = None):
    require_domain(ctx.principal, "bp.read", "rest_view")
    fault_gate(ctx, op, target)


def _bp_type_from_wid(ctx: Ctx, wids: list[str]) -> set[str]:
    out = set()
    for d in ctx.db.execute(select(BpDefinition).where(BpDefinition.tenant_id == ctx.tenant_id)).scalars():
        if d.wid in wids or d.bp_type in wids:
            out.add(d.bp_type)
    return out


@router.get("/businessProcess/v1/events", tags=["businessProcess"])
def bp_events(request: Request, ctx: Ctx = Depends(runtime_ctx), worker: str | None = None, businessProcess: list[str] = Query(default=[]),
              status: list[str] = Query(default=[]), initiatedOnOrAfter: str | None = None, initiatedOnOrBefore: str | None = None,
              completedOnOrAfter: str | None = None, completedOnOrBefore: str | None = None, limit: int | None = None, offset: int | None = None):
    _bp_read(ctx, "bp.events.list", {"worker": worker})
    lim, off = page_params(limit, offset, 20, 100)
    if not worker:
        return {"total": 0, "data": []}
    try:
        w = wsvc.get_worker_by_native_id(ctx, worker if "=" in worker else f"WID={worker}" if len(worker) == 32 else f"Employee_ID={worker}")
    except DomainError:
        return {"total": 0, "data": []}
    if not wsvc.can_see(ctx, w):
        return {"total": 0, "data": []}
    q = bp._event_query(ctx.tenant_id).where(BpEvent.subject_worker_id == w.id).order_by(BpEvent.id)
    evs = list(ctx.db.execute(q).scalars())
    types = _bp_type_from_wid(ctx, businessProcess) if businessProcess else None
    status_map = {v.lower(): k for k, v in bp.STATUS_DESCRIPTOR.items()}
    wanted = {status_map.get(s.lower(), s.upper()) for s in status} if status else None
    ia, ib = V.parse_day(initiatedOnOrAfter, "initiatedOnOrAfter"), V.parse_day(initiatedOnOrBefore, "initiatedOnOrBefore")
    ca, cb = V.parse_day(completedOnOrAfter, "completedOnOrAfter"), V.parse_day(completedOnOrBefore, "completedOnOrBefore")
    out = []
    for ev in evs:
        if not ctx.principal.has_bp(ev.definition.bp_type, "VIEW"):
            continue
        if types is not None and ev.definition.bp_type not in types:
            continue
        if wanted is not None and ev.status not in wanted:
            continue
        cd = ev.creation_logical_at.date()
        if (ia and cd < ia) or (ib and cd > ib):
            continue
        comp = ev.completed_logical_at.date() if ev.completed_logical_at else None
        if (ca or cb) and (comp is None or (ca and comp < ca) or (cb and comp > cb)):
            continue
        out.append(V.event_details(ctx, ev))
    return {"total": len(out), "data": out[off: off + lim]}


@router.get("/businessProcess/v1/events/{ID}", tags=["businessProcess"])
def bp_event(ID: str, ctx: Ctx = Depends(runtime_ctx)):
    _bp_read(ctx, "bp.events.get", {"id": ID})
    return V.event_details(ctx, _event(ctx, ID))


@router.get("/businessProcess/v1/events/{ID}/inProgressSteps", tags=["businessProcess"])
def bp_in_progress(ID: str, ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None):
    _bp_read(ctx, "bp.events.inProgressSteps", {"id": ID})
    ev = _event(ctx, ID)
    return _page([V.step_in_progress(ctx, s) for s in ev.steps if s.status in ("AWAITING_ACTION", "ERROR")], limit, offset)


@router.get("/businessProcess/v1/events/{ID}/completedSteps", tags=["businessProcess"])
def bp_completed(ID: str, ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None):
    _bp_read(ctx, "bp.events.completedSteps", {"id": ID})
    ev = _event(ctx, ID)
    return _page([V.step_completed(ctx, ev, s) for s in ev.steps if s.status in ("COMPLETED", "DENIED")], limit, offset)


@router.get("/businessProcess/v1/events/{ID}/remainingSteps", tags=["businessProcess"])
def bp_remaining(ID: str, ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None):
    _bp_read(ctx, "bp.events.remainingSteps", {"id": ID})
    ev = _event(ctx, ID)
    return _page([V.step_remaining(ctx, s) for s in ev.steps if s.status == "NOT_STARTED"], limit, offset)


def _bp_mutation(request: Request, ctx: Ctx, op: str, body: dict, fn, target: dict):
    require_domain(ctx.principal, "bp.write", "rest_modify")
    rule = fault_gate(ctx, op, target)
    return mutate(ctx, request, op, body, lambda: _post_faults(ctx, rule, fn), idem_required=False)


def _post_faults(ctx, rule, fn):
    if rule is not None and rule.mode == "SUCCESS_NO_MUTATION":
        raise DomainError("SIM-FAULT-SUCCESS-NO-MUTATION", "Injected: request accepted but no change applied.", 202, kind="processing")
    res = fn()
    if rule is not None and rule.mode == "TIMEOUT_AFTER_COMMIT":
        ctx.db.commit()
        raise DomainError("SIM-FAULT-TIMEOUT", "Gateway timeout (injected after commit; the change WAS applied).", 504, kind="unavailable")
    return res


@router.post("/businessProcess/v1/events/{ID}/cancel", tags=["businessProcess"])
async def bp_cancel(ID: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    def fn():
        ev = _event(ctx, ID)
        require_bp(ctx.principal, ev.definition.bp_type, "CANCEL")
        ev = bp.cancel(ctx, ev, body.get("comment"))
        return 201, {"id": ev.wid, "descriptor": V.event_descriptor(ev), "comment": body.get("comment"), "status": "Canceled"}
    return _bp_mutation(request, ctx, "bp.events.cancel", body, fn, {"id": ID})


@router.post("/businessProcess/v1/events/{ID}/rescind", tags=["businessProcess"])
async def bp_rescind(ID: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    def fn():
        ev = _event(ctx, ID)
        require_bp(ctx.principal, ev.definition.bp_type, "RESCIND")
        ev = bp.rescind(ctx, ev, body.get("comment"))
        return 201, {"id": ev.wid, "descriptor": V.event_descriptor(ev), "comment": body.get("comment"), "status": "Rescinded"}
    return _bp_mutation(request, ctx, "bp.events.rescind", body, fn, {"id": ID})


def _step(ctx: Ctx, ID: str) -> tuple[BpEvent, BpEventStep]:
    t, v = wsvc.parse_native_id(ID)
    if t != "WID":
        raise not_found("Business process step", "ID")
    st = bp.get_step(ctx, v)
    ev = bp.get_event(ctx, pk=st.event_id)
    if not _can_view_event(ctx, ev):
        raise not_found("Business process step", "ID")
    st = next(s for s in ev.steps if s.id == st.id)
    return ev, st


@router.get("/businessProcess/v1/eventSteps", tags=["businessProcess"])
def bp_event_steps(ctx: Ctx = Depends(runtime_ctx), businessProcess: list[str] = Query(default=[]), stepType: list[str] = Query(default=[]),
                   createdOnOrAfter: str | None = None, createdOnOrBefore: str | None = None, dueDateOnOrAfter: str | None = None,
                   dueDateOnOrBefore: str | None = None, limit: int | None = None, offset: int | None = None):
    """Steps awaiting the processing person. For an ISU: awaiting steps of BP types its groups may APPROVE (simulator rule)."""
    _bp_read(ctx, "bp.eventSteps.list")
    types = _bp_type_from_wid(ctx, businessProcess) if businessProcess else None
    ca, cb = V.parse_day(createdOnOrAfter, "createdOnOrAfter"), V.parse_day(createdOnOrBefore, "createdOnOrBefore")
    da, db_ = V.parse_day(dueDateOnOrAfter, "dueDateOnOrAfter"), V.parse_day(dueDateOnOrBefore, "dueDateOnOrBefore")
    q = (select(BpEventStep).where(BpEventStep.tenant_id == ctx.tenant_id, BpEventStep.status == "AWAITING_ACTION").order_by(BpEventStep.id))
    out = []
    for st in ctx.db.execute(q).scalars():
        ev = bp.get_event(ctx, pk=st.event_id)
        bpt = ev.definition.bp_type
        if not ctx.principal.has_bp(bpt, "APPROVE") or not _can_view_event(ctx, ev):
            continue
        if types is not None and bpt not in types:
            continue
        if stepType and st.step_type.lower() not in {s.lower() for s in stepType}:
            continue
        cd = st.created_logical_at.date() if st.created_logical_at else None
        if (ca and (cd is None or cd < ca)) or (cb and (cd is None or cd > cb)):
            continue
        if (da and (st.due_date is None or st.due_date < da)) or (db_ and (st.due_date is None or st.due_date > db_)):
            continue
        out.append(V.event_step_summary(ctx, ev, st))
    return _page(out, limit, offset)


@router.get("/businessProcess/v1/eventSteps/{ID}", tags=["businessProcess"])
def bp_event_step(ID: str, ctx: Ctx = Depends(runtime_ctx)):
    _bp_read(ctx, "bp.eventSteps.get", {"id": ID})
    ev, st = _step(ctx, ID)
    return V.event_step_view(ctx, ev, st)


def _worker_refs(ctx: Ctx, items, field: str) -> list[Worker]:
    out = []
    for it in items or []:
        if not isinstance(it, dict) or not it.get("id"):
            raise validation("SIM-VAL-REQUIRED", f"{field}[].id is required.", field)
        v = it["id"]
        w = wsvc.find_worker(ctx, "WID", v) if "=" not in v else wsvc.get_worker_by_native_id(ctx, v)
        if w is None or not wsvc.can_see(ctx, w):
            raise validation("SIM-VAL-INVALID-ID", f"Worker {v} not found.", field)
        out.append(w)
    return out


@router.post("/businessProcess/v1/eventSteps/{ID}/reassign", tags=["businessProcess"])
async def bp_reassign(ID: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    def fn():
        ev, st = _step(ctx, ID)
        require_bp(ctx.principal, ev.definition.bp_type, "REASSIGN")
        add = _worker_refs(ctx, body.get("addAssignees"), "addAssignees")
        rem = _worker_refs(ctx, body.get("removeAssignees"), "removeAssignees")
        if not add and not rem:
            raise validation("SIM-VAL-REQUIRED", "addAssignees or removeAssignees is required.", "addAssignees")
        ev = bp.reassign(ctx, st.wid, add, rem, body.get("comment"))
        st2 = next(s for s in ev.steps if s.id == st.id)
        ctx.db.refresh(st2)
        return 201, {"id": st2.wid, "descriptor": st2.name, "comment": body.get("comment"),
                     "assignees": [V.ref(w.wid, w.display_name) for w in bp.active_assignees(st2)]}
    return _bp_mutation(request, ctx, "bp.eventSteps.reassign", body, fn, {"id": ID})


@router.post("/businessProcess/v1/eventSteps/{ID}/approve", tags=["businessProcess"])
async def bp_approve(ID: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    def fn():
        ev, st = _step(ctx, ID)
        require_bp(ctx.principal, ev.definition.bp_type, "APPROVE")
        ev = bp.approve(ctx, st.wid, body.get("comment"))
        return 201, {"id": st.wid, "descriptor": st.name, "comment": body.get("comment"), "eventStatus": V.event_status_ref(ctx, ev)}
    return _bp_mutation(request, ctx, "bp.eventSteps.approve", body, fn, {"id": ID})


@router.post("/businessProcess/v1/eventSteps/{ID}/deny", tags=["businessProcess"])
async def bp_deny(ID: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    def fn():
        ev, st = _step(ctx, ID)
        require_bp(ctx.principal, ev.definition.bp_type, "APPROVE")
        ev = bp.deny(ctx, st.wid, body.get("comment"))
        return 201, {"id": st.wid, "descriptor": st.name, "comment": body.get("comment"), "eventStatus": V.event_status_ref(ctx, ev)}
    return _bp_mutation(request, ctx, "bp.eventSteps.deny", body, fn, {"id": ID})


@router.post("/businessProcess/v1/eventSteps/{ID}/sendBack", tags=["businessProcess"])
async def bp_send_back(ID: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    def fn():
        ev, st = _step(ctx, ID)
        require_bp(ctx.principal, ev.definition.bp_type, "APPROVE")
        to = (body.get("to") or {}).get("id") if isinstance(body.get("to"), dict) else None
        if not to:
            raise validation("SIM-VAL-REQUIRED", "to.id is required.", "to")
        ev = bp.send_back(ctx, st.wid, to, body.get("reason") or "")
        return 201, {"id": st.wid, "descriptor": st.name, "reason": body.get("reason"), "to": {"id": to},
                     "eventStatus": V.event_status_ref(ctx, ev)}
    return _bp_mutation(request, ctx, "bp.eventSteps.sendBack", body, fn, {"id": ID})


async def _json(request: Request) -> dict:
    raw = await request.body()
    if not raw:
        return {}
    import json
    try:
        data = json.loads(raw)
    except ValueError:
        raise validation("SIM-VAL-JSON", "Request body must be valid JSON.", "body")
    if not isinstance(data, dict):
        raise validation("SIM-VAL-JSON", "Request body must be a JSON object.", "body")
    return data


# ------------------------------------------------------------------ wql/v1
@router.get("/wql/v1/data", tags=["wql"])
def wql_get(ctx: Ctx = Depends(runtime_ctx), query: str = "", limit: int | None = None, offset: int | None = None):
    return _wql(ctx, query, limit, offset)


@router.post("/wql/v1/data", tags=["wql"])
async def wql_post(request: Request, ctx: Ctx = Depends(runtime_ctx), limit: int | None = None, offset: int | None = None):
    body = await _json(request)
    return _wql(ctx, body.get("query") or "", limit, offset)


def _wql(ctx: Ctx, query: str, limit, offset):
    require_domain(ctx.principal, "wql", "rest_view")
    fault_gate(ctx, "wql.data")
    if not query or len(query) > 2048:
        raise validation("SIM-WQL-SYNTAX", "query is required (max 2048 characters).", "query")
    lim, off = page_params(limit, offset, 20, 10000)
    total, rows = wql.execute(ctx, query, lim, off)
    return {"total": total, "data": rows}
