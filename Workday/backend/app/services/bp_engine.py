"""Durable Business Process engine (data model section 5.1/5.2).

Event status:  IN_PROGRESS -> SUCCESSFULLY_COMPLETED | DENIED | CANCELED ;  SUCCESSFULLY_COMPLETED -> RESCINDED
Step status:   NOT_STARTED -> AWAITING_ACTION -> COMPLETED | DENIED | SENT_BACK | CANCELED | SKIPPED | ERROR
'INITIATED' is transient inside start(); AWAITING_* sub-states are derived from the current step; FAILED is not a BP status.
"""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.errors import DomainError, conflict, not_found, validation
from app.core.ids import new_wid
from app.models import (BpDefinition, BpEvent, BpEventHistory, BpEventStep, BpStepAssignee, Worker)
from app.services import audit, counters, profile as profile_svc, workers as wsvc

TERMINAL = {"DENIED", "CANCELED", "RESCINDED"}
STATUS_DESCRIPTOR = {"IN_PROGRESS": "In Progress", "SUCCESSFULLY_COMPLETED": "Successfully Completed", "DENIED": "Denied",
                     "CANCELED": "Canceled", "RESCINDED": "Rescinded"}
STEP_STATUS_DESCRIPTOR = {"AWAITING_ACTION": "Awaiting Action", "COMPLETED": "Successfully Completed", "DENIED": "Denied",
                          "SENT_BACK": "Sent Back", "CANCELED": "Canceled", "SKIPPED": "Skipped", "ERROR": "Error",
                          "NOT_STARTED": "Not Started"}
BP_TYPE_NAMES = {"TERMINATION": "Termination", "END_CONTINGENT_WORKER_CONTRACT": "End Contingent Worker Contract",
                 "END_ADDITIONAL_JOB": "End Additional Job"}


# ------------------------------------------------------------------ queries
def _event_query(tenant_id):
    return (select(BpEvent).where(BpEvent.tenant_id == tenant_id)
            .options(selectinload(BpEvent.steps).selectinload(BpEventStep.assignees).selectinload(BpStepAssignee.worker),
                     selectinload(BpEvent.definition)))


def get_event(ctx, *, wid: str | None = None, event_id: str | None = None, pk: int | None = None, lock: bool = False) -> BpEvent:
    q = _event_query(ctx.tenant_id)
    if wid is not None:
        q = q.where(BpEvent.wid == wid.lower())
    elif event_id is not None:
        q = q.where(BpEvent.event_id == event_id)
    else:
        q = q.where(BpEvent.id == pk)
    if lock:
        q = q.with_for_update(of=BpEvent)
    ev = ctx.db.execute(q).scalars().first()
    if ev is None:
        raise not_found("Business process event", "ID")
    if lock:
        ctx.db.refresh(ev)
    return ev


def get_event_by_native_id(ctx, value: str, lock: bool = False) -> BpEvent:
    t, v = wsvc.parse_native_id(value)
    if t == "WID":
        return get_event(ctx, wid=v, lock=lock)
    if t == "Event_ID":
        return get_event(ctx, event_id=v, lock=lock)
    raise not_found("Business process event", "ID")


def get_step(ctx, wid: str, lock: bool = False) -> BpEventStep:
    step = ctx.db.execute(select(BpEventStep).where(BpEventStep.tenant_id == ctx.tenant_id, BpEventStep.wid == wid.lower())).scalar_one_or_none()
    if step is None:
        raise not_found("Business process step", "ID")
    if lock:
        get_event(ctx, pk=step.event_id, lock=True)
        ctx.db.refresh(step)
    return step


def current_step(ev: BpEvent) -> BpEventStep | None:
    for s in ev.steps:
        if s.status in ("AWAITING_ACTION", "ERROR"):
            return s
    return None


def awaiting_substate(ev: BpEvent) -> str | None:
    if ev.status != "IN_PROGRESS":
        return None
    s = current_step(ev)
    if s is None:
        return None
    return {"APPROVAL": "AWAITING_APPROVAL", "TODO": "AWAITING_TODO", "REVIEW": "AWAITING_REVIEW", "SERVICE": "AWAITING_SERVICE"}[s.step_type]


def active_assignees(step: BpEventStep) -> list[Worker]:
    return [a.worker for a in step.assignees if a.active]


def active_definition(ctx, bp_type: str) -> BpDefinition:
    d = ctx.db.execute(select(BpDefinition).where(BpDefinition.tenant_id == ctx.tenant_id, BpDefinition.bp_type == bp_type,
                                                  BpDefinition.is_active)).scalar_one_or_none()
    if d is None:
        raise DomainError("SIM-BP-NOT-CONFIGURED", f"No active business process definition for {bp_type}.", 409, kind="conflict")
    return d


# ------------------------------------------------------------------ history
def _history(ctx, ev: BpEvent, action: str, step: BpEventStep | None = None, from_status=None, to_status=None, comment=None,
             actor: str | None = None):
    ctx.db.add(BpEventHistory(tenant_id=ctx.tenant_id, event_id=ev.id, step_id=step.id if step else None, action=action,
                              actor_ref=actor or ctx.actor_ref, from_status=from_status, to_status=to_status, comment=comment,
                              logical_at=ctx.now()))


# ------------------------------------------------------------------ creation
def create_event(ctx, bp_type: str, subject: Worker, effective_date, initiator_type: str, comment: str | None = None) -> BpEvent:
    d = active_definition(ctx, bp_type)
    pver, prof = profile_svc.active(ctx.db, ctx.tenant_id)
    seq = counters.next_value(ctx.db, ctx.tenant_id, "event_seq")
    now = ctx.now()
    ev = BpEvent(tenant_id=ctx.tenant_id, wid=new_wid(), event_id=f"{prof.event_id_prefix}{seq}", definition_id=d.id,
                 profile_version=pver, subject_worker_id=subject.id, initiator_type=initiator_type, initiator_ref=ctx.actor_ref,
                 status="IN_PROGRESS", effective_date=effective_date, creation_logical_at=now, correlation_id=ctx.correlation_id,
                 external_request_id=ctx.external_request_id)
    ctx.db.add(ev)
    ctx.db.flush()
    max_due = 0
    for ds in d.steps:
        skipped = ds.service_action == "TERMINATE_USER_ACCOUNT" and prof.terminate_user_account_step != "INCLUDED"
        if ds.step_type == "APPROVAL" and ds.assignee_rule and ds.assignee_rule.startswith("ROLE:") and bp_type == "TERMINATION":
            role = ds.assignee_rule.split(":", 1)[1]
            if role in ("MANAGER", "HR_PARTNER") and role not in prof.termination_approvals:
                skipped = True
        max_due = max(max_due, ds.due_days)
        ctx.db.add(BpEventStep(tenant_id=ctx.tenant_id, wid=new_wid(), event_id=ev.id, definition_step_id=ds.id, step_order=ds.step_order,
                               step_type=ds.step_type, name=ds.name, status="SKIPPED" if skipped else "NOT_STARTED",
                               due_date=(now + timedelta(days=ds.due_days)).date()))
    ev.due_date = (now + timedelta(days=max_due)).date()
    ctx.db.flush()
    ctx.db.refresh(ev)
    _history(ctx, ev, "INITIATED", to_status="IN_PROGRESS", comment=comment)
    return ev


def start(ctx, ev: BpEvent, auto_complete: bool = False) -> BpEvent:
    if auto_complete:
        if not ev.definition.auto_complete_allowed:
            raise validation("SIM-BP-AUTO-COMPLETE-NOT-ALLOWED", "Auto_Complete is not allowed by this business process definition.",
                             "Auto_Complete")
        for s in ev.steps:
            if s.status == "NOT_STARTED" and s.step_type in ("APPROVAL", "TODO", "REVIEW"):
                s.status, s.completed_logical_at, s.completed_by_ref = "COMPLETED", ctx.now(), f"{ctx.actor_ref} (auto-complete)"
                s.created_logical_at = ctx.now()
                _history(ctx, ev, "STEP_COMPLETED", s, "NOT_STARTED", "COMPLETED", "Auto_Complete")
    advance(ctx, ev)
    return ev


def _assign(ctx, ev: BpEvent, step: BpEventStep) -> None:
    rule = step.definition_step.assignee_rule or "ROLE:HR_PARTNER"
    subject = ctx.db.get(Worker, ev.subject_worker_id)
    targets: list[Worker] = []
    note = None
    if rule == "ROLE:MANAGER":
        m = wsvc.manager_of(ctx, subject)
        if m is not None and wsvc.is_active(m, ctx.now()):
            targets = [m]
        else:
            note = "No manager found for the subject worker; routed to HR Partner (fallback)."
            rule = "ROLE:HR_PARTNER"
    if rule.startswith("ROLE:") and not targets:
        targets = [w for w in wsvc.workers_with_role(ctx, rule.split(":", 1)[1]) if w.id != subject.id]
    for w in targets:
        ctx.db.add(BpStepAssignee(tenant_id=ctx.tenant_id, step_id=step.id, assignee_worker_id=w.id, added_by="routing", reason=note))
    if note:
        _history(ctx, ev, "ROUTING_FALLBACK", step, comment=note, actor="system")
    ctx.db.flush()


def advance(ctx, ev: BpEvent) -> None:
    """Move to the next step; execute service steps; complete the event when nothing remains."""
    while True:
        ctx.db.refresh(ev)
        nxt = next((s for s in ev.steps if s.status == "NOT_STARTED"), None)
        if nxt is None:
            if all(s.status in ("COMPLETED", "SKIPPED") for s in ev.steps):
                _complete(ctx, ev)
            return
        nxt.status, nxt.created_logical_at = "AWAITING_ACTION", ctx.now()
        ctx.db.flush()
        if nxt.step_type == "SERVICE":
            try:
                _run_service_step(ctx, ev, nxt)
            except DomainError as e:
                nxt.status, nxt.comment = "ERROR", e.message
                _history(ctx, ev, "SERVICE_FAILED", nxt, "AWAITING_ACTION", "ERROR", e.message, actor="system")
                ctx.db.flush()
                return
            nxt.status, nxt.completed_logical_at, nxt.completed_by_ref = "COMPLETED", ctx.now(), "system"
            _history(ctx, ev, "SERVICE_EXECUTED", nxt, "AWAITING_ACTION", "COMPLETED", nxt.name, actor="system")
            ctx.db.flush()
            continue
        _assign(ctx, ev, nxt)
        return


def _run_service_step(ctx, ev: BpEvent, step: BpEventStep) -> None:
    action = step.definition_step.service_action
    if action == "TERMINATE_USER_ACCOUNT":
        from app.services import accounts
        accounts.apply_terminate_user_account_step(ctx, ev)


def retry_service_step(ctx, ev: BpEvent) -> BpEvent:
    s = current_step(ev)
    if s is None or s.status != "ERROR":
        raise conflict("SIM-BP-NO-FAILED-STEP", "The event has no failed service step.")
    s.status = "NOT_STARTED"
    ctx.db.flush()
    advance(ctx, ev)
    return ev


def _complete(ctx, ev: BpEvent) -> None:
    ev.status, ev.completed_logical_at = "SUCCESSFULLY_COMPLETED", ctx.now()
    ev.lock_version += 1
    _history(ctx, ev, "COMPLETED", from_status="IN_PROGRESS", to_status="SUCCESSFULLY_COMPLETED", actor="system")
    ctx.db.flush()
    from app.services import terminations
    terminations.on_bp_completed(ctx, ev)


# ------------------------------------------------------------------ step actions
def _require_awaiting(step: BpEventStep, ev: BpEvent) -> None:
    if ev.status != "IN_PROGRESS" or step.status != "AWAITING_ACTION":
        raise DomainError("SIM-BP-STEP-NOT-AWAITING", "The step is not awaiting action.", 400, kind="validation", field="ID")


def _require_assignee(step: BpEventStep, acting_worker_id: int | None) -> None:
    if acting_worker_id is None:
        return
    if acting_worker_id not in [a.assignee_worker_id for a in step.assignees if a.active]:
        raise DomainError("SIM-BP-NOT-ASSIGNEE", "You are not an assignee of this step.", 403, kind="permission")


def _check_lock(ev: BpEvent, expected: int | None) -> None:
    if expected is not None and ev.lock_version != expected:
        raise conflict("SIM-CONFLICT-STALE", "The business process changed since it was read.")


def approve(ctx, step_wid: str, comment: str | None, acting_worker_id: int | None = None, expected_lock: int | None = None) -> BpEvent:
    step = get_step(ctx, step_wid, lock=True)
    ev = get_event(ctx, pk=step.event_id)
    _check_lock(ev, expected_lock)
    _require_awaiting(step, ev)
    if step.step_type == "SERVICE":
        raise validation("SIM-BP-SERVICE-STEP", "Service steps cannot be approved.", "ID")
    _require_assignee(step, acting_worker_id)
    step.status, step.completed_logical_at, step.completed_by_ref, step.comment = "COMPLETED", ctx.now(), ctx.actor_ref, comment
    ev.lock_version += 1
    _history(ctx, ev, "APPROVED" if step.step_type == "APPROVAL" else "STEP_COMPLETED", step, "AWAITING_ACTION", "COMPLETED", comment)
    ctx.db.flush()
    advance(ctx, ev)
    audit.record(ctx, "BP_STEP_APPROVED", "BP_EVENT", ev.event_id, after={"step": step.name, "event_status": ev.status})
    return ev


def deny(ctx, step_wid: str, comment: str | None, acting_worker_id: int | None = None) -> BpEvent:
    step = get_step(ctx, step_wid, lock=True)
    ev = get_event(ctx, pk=step.event_id)
    _require_awaiting(step, ev)
    if step.step_type != "APPROVAL":
        raise validation("SIM-BP-NOT-APPROVAL-STEP", "Only approval steps can be denied.", "ID")
    _require_assignee(step, acting_worker_id)
    step.status, step.completed_logical_at, step.completed_by_ref, step.comment = "DENIED", ctx.now(), ctx.actor_ref, comment
    for s in ev.steps:
        if s.status in ("NOT_STARTED",):
            s.status = "CANCELED"
    ev.status, ev.completed_logical_at = "DENIED", ctx.now()
    ev.lock_version += 1
    _history(ctx, ev, "DENIED", step, "IN_PROGRESS", "DENIED", comment)
    ctx.db.flush()
    from app.services import terminations
    terminations.on_bp_terminal(ctx, ev, "DENIED")
    audit.record(ctx, "BP_DENIED", "BP_EVENT", ev.event_id, after={"step": step.name, "comment": comment})
    return ev


def send_back(ctx, step_wid: str, to_step_wid: str, reason: str, acting_worker_id: int | None = None) -> BpEvent:
    if not reason or not reason.strip():
        raise validation("SIM-VAL-REQUIRED", "reason is required.", "reason")
    step = get_step(ctx, step_wid, lock=True)
    ev = get_event(ctx, pk=step.event_id)
    _require_awaiting(step, ev)
    _require_assignee(step, acting_worker_id)
    target = next((s for s in ev.steps if s.wid == (to_step_wid or "").lower()), None)
    if target is None or target.step_order >= step.step_order or target.status != "COMPLETED" or target.step_type == "SERVICE":
        raise validation("SIM-BP-INVALID-SEND-BACK", "'to' must be an earlier completed step of the same event.", "to")
    step.status, step.comment = "SENT_BACK", reason
    for s in ev.steps:
        if s.step_order >= target.step_order and s.status in ("COMPLETED", "SENT_BACK", "AWAITING_ACTION"):
            for a in s.assignees:
                if a.active:
                    a.active, a.removed_at = False, ctx.now()
            s.status, s.completed_logical_at, s.completed_by_ref = "NOT_STARTED", None, None
    ev.lock_version += 1
    _history(ctx, ev, "SENT_BACK", step, "AWAITING_ACTION", "SENT_BACK", reason)
    ctx.db.flush()
    advance(ctx, ev)
    audit.record(ctx, "BP_SENT_BACK", "BP_EVENT", ev.event_id, after={"from_step": step.name, "to_step": target.name})
    return ev


def reassign(ctx, step_wid: str, add: list[Worker], remove: list[Worker], reason: str | None) -> BpEvent:
    step = get_step(ctx, step_wid, lock=True)
    ev = get_event(ctx, pk=step.event_id)
    _require_awaiting(step, ev)
    if step.step_type == "SERVICE":
        raise validation("SIM-BP-SERVICE-STEP", "Service steps cannot be reassigned.", "ID")
    now = ctx.now()
    current = {a.assignee_worker_id: a for a in step.assignees if a.active}
    for w in add:
        if not wsvc.is_active(w, now):
            raise DomainError("SIM-ASSIGNEE-INACTIVE", f"{w.worker_number} is not an active worker.", 422, kind="validation", field="addAssignees")
        if w.id == ev.subject_worker_id:
            raise DomainError("SIM-ASSIGNEE-IS-SUBJECT", "The subject of the event cannot be assigned its own step.", 422, kind="validation",
                              field="addAssignees")
    for w in remove:
        a = current.get(w.id)
        if a is None:
            raise validation("SIM-ASSIGNEE-NOT-ASSIGNED", f"{w.worker_number} is not an assignee of this step.", "removeAssignees")
        a.active, a.removed_at, a.reason = False, now, reason
        current.pop(w.id)
    for w in add:
        if w.id not in current:
            na = BpStepAssignee(tenant_id=ctx.tenant_id, step_id=step.id, assignee_worker_id=w.id, added_by=ctx.actor_ref, reason=reason)
            ctx.db.add(na)
            current[w.id] = na
    if not current:
        raise validation("SIM-BP-NO-ASSIGNEE", "A step must keep at least one assignee.", "removeAssignees")
    ev.lock_version += 1
    _history(ctx, ev, "REASSIGNED", step, comment=f"+{[w.worker_number for w in add]} -{[w.worker_number for w in remove]} {reason or ''}".strip())
    ctx.db.flush()
    ctx.db.refresh(step)
    audit.record(ctx, "BP_STEP_REASSIGNED", "BP_EVENT", ev.event_id,
                 after={"step": step.name, "added": [w.worker_number for w in add], "removed": [w.worker_number for w in remove]})
    return ev


# ------------------------------------------------------------------ event actions
def cancel(ctx, ev: BpEvent, comment: str | None, soap: bool = False) -> BpEvent:
    ev = get_event(ctx, pk=ev.id, lock=True)
    if ev.status != "IN_PROGRESS":
        raise DomainError("SIM-BP-NOT-IN-PROGRESS", "Only an in-progress business process can be canceled.", 400, kind="validation", field="ID")
    if not ev.definition.cancel_allowed:
        raise validation("SIM-BP-CANCEL-NOT-ALLOWED", "This business process definition does not allow cancel.", "ID")
    cur = current_step(ev)
    if soap and cur is not None and cur.definition_step.is_participation:
        raise validation("SIM-BP-PARTICIPATION-STEP", "Cancel_Business_Process cannot cancel an event awaiting a participation step.", "Event_Reference")
    for s in ev.steps:
        if s.status in ("NOT_STARTED", "AWAITING_ACTION", "ERROR"):
            s.status = "CANCELED"
    ev.status, ev.completed_logical_at = "CANCELED", ctx.now()
    ev.lock_version += 1
    _history(ctx, ev, "CANCELED", from_status="IN_PROGRESS", to_status="CANCELED", comment=comment)
    ctx.db.flush()
    from app.services import terminations
    terminations.on_bp_terminal(ctx, ev, "CANCELED")
    audit.record(ctx, "BP_CANCELED", "BP_EVENT", ev.event_id, after={"comment": comment})
    return ev


def rescind(ctx, ev: BpEvent, comment: str | None) -> BpEvent:
    ev = get_event(ctx, pk=ev.id, lock=True)
    if ev.status != "SUCCESSFULLY_COMPLETED":
        raise DomainError("A219", "Only a successfully completed business process can be rescinded.", 400, kind="validation", field="ID")
    if not ev.definition.rescind_allowed:
        raise DomainError("A2444", "This business process cannot be rescinded.", 400, kind="validation", field="ID")
    ev.status = "RESCINDED"
    ev.lock_version += 1
    _history(ctx, ev, "RESCINDED", from_status="SUCCESSFULLY_COMPLETED", to_status="RESCINDED", comment=comment)
    ctx.db.flush()
    from app.services import terminations
    terminations.on_bp_rescinded(ctx, ev)
    audit.record(ctx, "BP_RESCINDED", "BP_EVENT", ev.event_id, after={"comment": comment})
    return ev


def history(ctx, ev: BpEvent) -> list[BpEventHistory]:
    return list(ctx.db.execute(select(BpEventHistory).where(BpEventHistory.event_id == ev.id).order_by(BpEventHistory.id)).scalars())
