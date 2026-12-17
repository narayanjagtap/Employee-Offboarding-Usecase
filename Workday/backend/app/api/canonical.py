"""Canonical SupportFlo facade /v1/workday (SIMULATOR_SPECIFIC; contract section 5)."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select

from app.api.common import fault_gate, iso, mutate, page_params, runtime_ctx
from app.api.native import _json
from app.core.errors import DomainError, conflict, not_found, validation
from app.core.ids import new_wid
from app.models import AuditEvent, BpEvent, BpEventStep, Termination, TerminationVersion, WorkerJob
from app.security.principal import require_bp, require_domain, require_scope
from app.services import accounts, audit, bp_engine as bp, outbox, terminations as ts, workers as wsvc
from app.services.context import Ctx

router = APIRouter(prefix="/v1/workday", tags=["canonical"])


def _worker(ctx: Ctx, worker_id: str):
    w = wsvc.find_worker(ctx, "ANY_NUMBER", worker_id)
    if w is None or not wsvc.can_see(ctx, w):
        raise not_found("Worker", "worker_id")
    return w


def _gate(ctx: Ctx, scope: str, op: str, target: dict | None = None):
    require_scope(ctx.principal, scope)
    return fault_gate(ctx, op, target)


@router.get("/exits/{exit_id}")
def get_exit(exit_id: str, ctx: Ctx = Depends(runtime_ctx), employment_id: str | None = None):
    _gate(ctx, "supportflo.exits.read", "hr.get_exit", {"exit_id": exit_id})
    if not employment_id:
        raise validation("SIM-VAL-REQUIRED", "employment_id query parameter is required.", "employment_id")
    if len(exit_id) > 64:
        raise not_found("Exit", "exit_id")
    term = ts.get_by_exit_id(ctx, exit_id)
    if not wsvc.can_see(ctx, term.worker):
        raise not_found("Exit", "exit_id")
    if term.job.employment_id != employment_id:
        raise conflict("SIM-EMPLOYMENT-MISMATCH", "Employment does not belong to exit.", "employment_id")
    sensitive = "supportflo.sensitive.read" in ctx.principal.scopes
    return ts.canonical_exit(ctx, term, include_reason=sensitive)


@router.get("/exits/{exit_id}/versions")
def exit_versions(exit_id: str, ctx: Ctx = Depends(runtime_ctx)):
    _gate(ctx, "supportflo.exits.read", "hr.get_exit_versions", {"exit_id": exit_id})
    term = ts.get_by_exit_id(ctx, exit_id)
    if not wsvc.can_see(ctx, term.worker):
        raise not_found("Exit", "exit_id")
    return {"exit_id": exit_id, "data": ts.versions_view(ctx, term)}


@router.get("/workers/{worker_id}")
def get_worker(worker_id: str, ctx: Ctx = Depends(runtime_ctx)):
    _gate(ctx, "supportflo.workers.read", "hr.get_worker", {"worker_id": worker_id})
    w = _worker(ctx, worker_id)
    now = ctx.now()
    pj = wsvc.primary_job(w, now)
    m = wsvc.manager_of(ctx, w)
    return {"worker_id": w.worker_number, "worker_type": w.worker_type, "display_name": w.display_name, "work_email": w.work_email,
            "active": wsvc.is_active(w, now), "timezone": wsvc.worker_timezone(w, now), "country": wsvc.worker_country(w, now),
            "manager_id": m.worker_number if m else None, "primary_employment_id": pj.employment_id if pj else None,
            "supervisory_organization": {"id": pj.position.sup_org.org_ref_id, "name": pj.position.sup_org.name} if pj else None,
            "workday": {"worker_wid": w.wid}, "observed_at": iso(now)}


def _open_exit_id(ctx: Ctx, job: WorkerJob) -> str | None:
    t = ts.open_termination_for_job(ctx, job)
    return t.exit_id if t else None


@router.get("/workers/{worker_id}/employments")
def employments(worker_id: str, ctx: Ctx = Depends(runtime_ctx), status: list[str] = Query(default=[])):
    _gate(ctx, "supportflo.workers.read", "hr.list_employments", {"worker_id": worker_id})
    bad = set(status) - {"ACTIVE", "PENDING_END", "ENDED"}
    if bad:
        raise validation("SIM-VAL-ENUM", "status must be ACTIVE, PENDING_END or ENDED.", "status")
    w = _worker(ctx, worker_id)
    now = ctx.now()
    data = []
    for j in w.jobs:
        st = wsvc.job_status(j, now)
        if status and st not in status:
            continue
        m = wsvc.manager_of(ctx, w)
        org = j.position.sup_org
        mgr = ctx.db.get(type(w), org.manager_worker_id) if org.manager_worker_id and org.manager_worker_id != w.id else m
        data.append({"employment_id": j.employment_id, "is_primary": j.is_primary, "status": st, "start_date": iso(j.start_date),
                     "end_date": iso(j.end_date), "country": j.position.location.country_code, "business_title": j.position.business_title,
                     "position_id": j.position.position_id, "job_wid": j.wid, "supervisory_organization_id": org.org_ref_id,
                     "manager_id": mgr.worker_number if mgr else None, "open_exit_id": _open_exit_id(ctx, j)})
    return {"worker_id": w.worker_number, "data": data, "observed_at": iso(now)}


@router.get("/events")
def events(ctx: Ctx = Depends(runtime_ctx), after_sequence: int = 0, limit: int = 100, event_type: list[str] = Query(default=[]),
           exit_id: str | None = None):
    _gate(ctx, "supportflo.events.read", "hr.list_events")
    if after_sequence < 0:
        raise validation("SIM-VAL-CURSOR", "after_sequence must be >= 0.", "after_sequence")
    if limit < 1 or limit > 500:
        raise validation("SIM-VAL-LIMIT", "limit must be between 1 and 500.", "limit")
    bad = set(event_type) - set(outbox.EVENT_TYPES)
    if bad:
        raise validation("SIM-VAL-ENUM", f"Unknown event_type {sorted(bad)}.", "event_type")
    rows, more = outbox.feed(ctx, after_sequence, limit, event_type or None, exit_id)
    vis = wsvc.visible_org_ids(ctx, ctx.principal)
    data = []
    for r in rows:
        if vis is not None:
            w = wsvc.find_worker(ctx, "ANY_NUMBER", r.worker_number)
            if w is None or not wsvc.can_see(ctx, w):
                continue
        data.append({"sequence": r.sequence, "event": r.payload})
    nxt = rows[-1].sequence if rows else after_sequence
    # additive: true while a delayed (not yet available) event holds the cursor back; poll again later
    held = outbox.first_unavailable_sequence(ctx, nxt, event_type or None, exit_id) is not None
    return {"data": data, "next_after_sequence": nxt, "has_more": more, "delayed_events_pending": held}


def _task_view(ctx: Ctx, ev: BpEvent, st: BpEventStep) -> dict:
    return {"task_id": st.wid, "event_wid": ev.wid, "event_id": ev.event_id, "business_process": ev.definition.bp_type,
            "subject_worker_id": ev.subject.worker_number, "step_type": st.step_type, "step_name": st.name, "due_date": iso(st.due_date),
            "created_at": iso(st.created_logical_at), "assignees": [w.worker_number for w in bp.active_assignees(st)],
            "reassignable": st.step_type != "SERVICE" and ctx.principal.has_bp(ev.definition.bp_type, "REASSIGN")}


@router.get("/workers/{worker_id}/pending-tasks")
def pending_tasks(worker_id: str, ctx: Ctx = Depends(runtime_ctx)):
    _gate(ctx, "supportflo.workers.read", "hr.list_pending_tasks", {"worker_id": worker_id})
    from app.models import BpStepAssignee
    w = _worker(ctx, worker_id)
    q = (select(BpEventStep).join(BpStepAssignee, BpStepAssignee.step_id == BpEventStep.id)
         .where(BpEventStep.tenant_id == ctx.tenant_id, BpEventStep.status == "AWAITING_ACTION", BpStepAssignee.active,
                BpStepAssignee.assignee_worker_id == w.id).order_by(BpEventStep.id))
    data = []
    for st in ctx.db.execute(q).scalars().unique():
        ev = bp.get_event(ctx, pk=st.event_id)
        st = next(s for s in ev.steps if s.id == st.id)
        data.append(_task_view(ctx, ev, st))
    return {"worker_id": w.worker_number, "data": data}


@router.post("/tasks/{task_id}/reassign")
async def reassign_task(task_id: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    require_scope(ctx.principal, "supportflo.tasks.write")
    rule = fault_gate(ctx, "hr.reassign_task", {"task_id": task_id})

    def fn():
        for f in ("from_worker_id", "to_worker_id", "reason"):
            if not body.get(f):
                raise validation("SIM-VAL-REQUIRED", f"{f} is required.", f)
        st = bp.get_step(ctx, task_id)
        ev = bp.get_event(ctx, pk=st.event_id, lock=True)
        if not wsvc.can_see(ctx, ev.subject):
            raise not_found("Task", "task_id")
        require_bp(ctx.principal, ev.definition.bp_type, "REASSIGN")
        if body.get("expected_event_wid") and body["expected_event_wid"].lower() != ev.wid:
            raise conflict("SIM-CONFLICT-STALE", "expected_event_wid does not match the task's event.", "expected_event_wid")
        st = next(s for s in ev.steps if s.id == st.id)
        if st.status != "AWAITING_ACTION" or ev.status != "IN_PROGRESS":
            raise conflict("SIM-TASK-NOT-AWAITING", "The task is not awaiting action.", "task_id")
        frm = _worker(ctx, body["from_worker_id"])
        to = _worker(ctx, body["to_worker_id"])
        current = {w.id for w in bp.active_assignees(st)}
        if to.id in current and frm.id not in current:
            return 200, {"result_code": "ALREADY_IN_DESIRED_STATE", "task_id": st.wid,
                         "assignees": [w.worker_number for w in bp.active_assignees(st)], "operation_id": f"op-{new_wid()[:16]}",
                         "observed_at": iso(ctx.now())}
        if frm.id not in current:
            raise conflict("SIM-CONFLICT-STALE", f"{frm.worker_number} is not an assignee of the task.", "from_worker_id")
        if not wsvc.is_active(to, ctx.now()):
            raise DomainError("SIM-ASSIGNEE-LACKS-ROLE", f"{to.worker_number} is not active.", 422, kind="validation", field="to_worker_id")
        ev = bp.reassign(ctx, st.wid, [to] if to.id not in current else [], [frm], body["reason"])
        st2 = next(s for s in ev.steps if s.id == st.id)
        ctx.db.refresh(st2)
        return 200, {"result_code": "COMPLETED", "task_id": st2.wid, "assignees": [w.worker_number for w in bp.active_assignees(st2)],
                     "operation_id": f"op-{new_wid()[:16]}", "observed_at": iso(ctx.now())}
    from app.api.native import _post_faults
    return mutate(ctx, request, "API-CAN-07", body, lambda: _post_faults(ctx, rule, fn), idem_required=True)


@router.get("/workers/{worker_id}/account")
def account(worker_id: str, ctx: Ctx = Depends(runtime_ctx)):
    _gate(ctx, "supportflo.workers.read", "hr.get_account", {"worker_id": worker_id})
    w = _worker(ctx, worker_id)
    acc = accounts.require_account(ctx, w)
    now = ctx.now()
    ev = ctx.db.get(BpEvent, acc.last_changed_by_event_id) if acc.last_changed_by_event_id else None
    return {"worker_id": w.worker_number, "user_name": acc.user_name, "state": accounts.effective_state(acc, now),
            "account_disabled": acc.account_disabled, "account_expires_at": iso(acc.account_expires_at),
            "last_changed_by_event_id": ev.event_id if ev else None, "observed_at": iso(now)}


@router.get("/roster/changes")
def roster_changes(ctx: Ctx = Depends(runtime_ctx), since: str | None = None, limit: int | None = None, offset: int | None = None):
    _gate(ctx, "supportflo.workers.read", "hr.roster_changes")
    if not since:
        raise validation("SIM-VAL-REQUIRED", "since is required (UTC instant).", "since")
    try:
        s = datetime.fromisoformat(since.replace("Z", "+00:00"))
    except ValueError:
        raise validation("SIM-VAL-DATE", "since must be an ISO-8601 instant.", "since")
    if s.tzinfo is None:
        raise validation("SIM-VAL-TZ-REQUIRED", "since must include an offset (e.g. Z).", "since")
    lim, off = page_params(limit, offset, 50, 200)
    now = ctx.now()
    out = []
    kind_map = {"APPROVED": "EXIT_APPROVED", "CORRECTED": "EXIT_UPDATED", "RESCINDED": "EXIT_RESCINDED"}
    q = (select(TerminationVersion, Termination).join(Termination, Termination.id == TerminationVersion.termination_id)
         .where(TerminationVersion.tenant_id == ctx.tenant_id, TerminationVersion.logical_at > s, TerminationVersion.logical_at <= now))
    for v, t in ctx.db.execute(q):
        if v.change_kind in kind_map:
            w = ctx.db.get(type(t.worker), t.worker_id)
            if wsvc.can_see(ctx, w):
                out.append({"worker_id": w.worker_number, "change": kind_map[v.change_kind], "employment_id": t.job.employment_id,
                            "exit_id": t.exit_id, "logical_at": v.logical_at})
    jq = select(WorkerJob).where(WorkerJob.tenant_id == ctx.tenant_id, WorkerJob.end_effective_at > s, WorkerJob.end_effective_at <= now)
    for j in ctx.db.execute(jq).scalars():
        if wsvc.can_see(ctx, j.worker):
            t = ctx.db.get(Termination, j.ended_by_termination_id) if j.ended_by_termination_id else None
            out.append({"worker_id": j.worker.worker_number, "change": "EMPLOYMENT_ENDED", "employment_id": j.employment_id,
                        "exit_id": t.exit_id if t else None, "logical_at": j.end_effective_at})
    aq = select(AuditEvent).where(AuditEvent.tenant_id == ctx.tenant_id, AuditEvent.occurred_logical_at > s, AuditEvent.occurred_logical_at <= now,
                                  AuditEvent.outcome == "SUCCESS",
                                  AuditEvent.action.in_(["WORKER_REHIRED", "ACCOUNT_UPDATED", "ACCOUNT_DISABLED", "ACCOUNT_ENABLED",
                                                         "ACCOUNT_EXPIRATION_SET", "ACCOUNT_EXPIRATION_REALIGNED", "ACCOUNT_RESTORED",
                                                         "ACCOUNT_REACTIVATED_ON_REHIRE"]))
    for a in ctx.db.execute(aq).scalars():
        if a.action == "WORKER_REHIRED":
            w = wsvc.find_worker(ctx, "ANY_NUMBER", a.target_ref)
            if w and wsvc.can_see(ctx, w):
                out.append({"worker_id": w.worker_number, "change": "EMPLOYMENT_REACTIVATED", "employment_id": (a.after or {}).get("employment_id"),
                            "exit_id": None, "logical_at": a.occurred_logical_at})
        else:
            w = wsvc.find_worker(ctx, "USER_NAME", a.target_ref)
            if w and wsvc.can_see(ctx, w):
                pj = wsvc.primary_job(w, now) or (w.jobs[-1] if w.jobs else None)
                out.append({"worker_id": w.worker_number, "change": "ACCOUNT_CHANGED", "employment_id": pj.employment_id if pj else None,
                            "exit_id": None, "logical_at": a.occurred_logical_at})
    out.sort(key=lambda r: (r["logical_at"], r["worker_id"], r["change"]))
    data = [{**r, "logical_at": iso(r["logical_at"])} for r in out[off: off + lim]]
    return {"since": iso(s), "until": iso(now), "data": data, "total": len(out)}


@router.get("/workers/{worker_id}/direct-reports")
def direct_reports(worker_id: str, ctx: Ctx = Depends(runtime_ctx)):
    _gate(ctx, "supportflo.workers.read", "hr.direct_reports", {"worker_id": worker_id})
    w = _worker(ctx, worker_id)
    now = ctx.now()
    reps = [r for r in wsvc.direct_reports(ctx, w) if wsvc.can_see(ctx, r)]
    return {"worker_id": w.worker_number,
            "manages_organizations": [{"id": o.org_ref_id, "name": o.name} for o in wsvc.orgs_managed_by(ctx, w)],
            "data": [{"worker_id": r.worker_number, "display_name": r.display_name,
                      "employment_id": (wsvc.primary_job(r, now).employment_id if wsvc.primary_job(r, now) else None)} for r in reps]}


@router.post("/workers/{worker_id}/manager-role-transfers")
async def manager_role_transfer(worker_id: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    require_scope(ctx.principal, "supportflo.tasks.write")
    require_domain(ctx.principal, "canonical.roles", "rest_modify")
    rule = fault_gate(ctx, "hr.manager_role_transfer", {"worker_id": worker_id})

    def fn():
        orgs = body.get("organization_ids")
        if not isinstance(orgs, list) or not orgs:
            raise validation("SIM-VAL-REQUIRED", "organization_ids is required.", "organization_ids")
        for f in ("successor_worker_id", "effective_date", "reason"):
            if not body.get(f):
                raise validation("SIM-VAL-REQUIRED", f"{f} is required.", f)
        try:
            date.fromisoformat(body["effective_date"])
        except (ValueError, TypeError):
            raise validation("SIM-VAL-DATE", "effective_date must be YYYY-MM-DD.", "effective_date")
        w = _worker(ctx, worker_id)
        succ = _worker(ctx, body["successor_worker_id"])
        if not wsvc.is_active(succ, ctx.now()):
            raise DomainError("SIM-SUCCESSOR-INACTIVE", f"{succ.worker_number} is not active.", 422, kind="validation", field="successor_worker_id")
        if succ.id == w.id:
            raise DomainError("SIM-SUCCESSOR-SAME", "Successor must differ from the departing worker.", 422, kind="validation",
                              field="successor_worker_id")
        transfers, already = [], 0
        for oid in orgs:
            org = wsvc.org_by_ref(ctx, oid)
            if org.manager_worker_id == succ.id:
                already += 1
                continue
            if org.manager_worker_id != w.id:
                raise conflict("SIM-ORG-NOT-MANAGED", f"{oid} is not managed by {w.worker_number}.", "organization_ids")
        for oid in orgs:
            org = wsvc.org_by_ref(ctx, oid)
            if org.manager_worker_id == w.id:
                org.manager_worker_id = succ.id
                transfers.append({"organization_id": org.org_ref_id, "from_worker_id": w.worker_number, "to_worker_id": succ.worker_number})
                audit.record(ctx, "MANAGER_ROLE_TRANSFERRED", "SUPERVISORY_ORGANIZATION", org.org_ref_id,
                             before={"manager": w.worker_number}, after={"manager": succ.worker_number, "effective_date": body["effective_date"],
                                                                         "reason": body["reason"]})
        ctx.db.flush()
        return 200, {"result_code": "COMPLETED" if transfers else "ALREADY_IN_DESIRED_STATE", "transfers": transfers,
                     "observed_at": iso(ctx.now())}
    from app.api.native import _post_faults
    return mutate(ctx, request, "API-CAN-11", body, lambda: _post_faults(ctx, rule, fn), idem_required=True)
