"""QA plane /qa/v1 (X-QA-Api-Key; disabled by default; refused in production-like mode). Never reachable from the console frontend."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from app.api.common import direct, iso, mutate, qa_ctx
from app.api.native import _json
from app.core.errors import not_found, validation
from app.models import (FaultInjectionLog, ImportProcess, OutboxEvent, ScenarioRun, Termination, WebhookDelivery)
from app.security import qa_keys
from app.services import accounts, bp_engine as bp, clock, jobs, scenario, terminations as ts, workers as wsvc
from app.services.context import Ctx

router = APIRouter(prefix="/qa/v1", tags=["qa"])


def _scope(ctx: Ctx, scope: str) -> None:
    qa_keys.require(ctx.qa_key, scope, ctx.tenant_id)  # type: ignore[attr-defined]


def _exit_truth(ctx: Ctx, t: Termination) -> dict:
    ev = bp.get_event(ctx, pk=t.bp_event_id)
    return {"exit_id": t.exit_id, "approval_ref": t.approval_ref, "kind": t.kind, "computed_status": ts.canonical_status(t, ev, ctx.now()),
            "bp_status": ev.status, "event_wid": ev.wid, "event_id": ev.event_id, "termination_date": iso(t.termination_date),
            "effective_at": iso(ts.effective_at_of(t)), "native_effective_at": iso(ts.native_effective_of(t)), "source_version": t.current_version,
            "versions": ts.versions_view(ctx, t),
            "steps": [{"order": s.step_order, "name": s.name, "type": s.step_type, "status": s.status, "completed_by": s.completed_by_ref,
                       "assignees": [w.worker_number for w in bp.active_assignees(s)]} for s in ev.steps],
            "outbox": [{"event_id": o.event_id, "event_type": o.event_type, "sequence": o.sequence, "source_version": o.source_version,
                        "available_at": iso(o.available_at)}
                       for o in ctx.db.execute(select(OutboxEvent).where(OutboxEvent.tenant_id == ctx.tenant_id, OutboxEvent.exit_id == t.exit_id)
                                               .order_by(OutboxEvent.sequence)).scalars()]}


@router.get("/oracle/workers/{worker_id}")
def oracle_worker(worker_id: str, ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "oracle.read")
    w = wsvc.get_worker_by_number(ctx, worker_id)
    now = ctx.now()
    acc = accounts.account_for(ctx, w)
    return {"worker_id": w.worker_number, "wid": w.wid, "worker_type": w.worker_type, "computed_active": wsvc.is_active(w, now),
            "materialized_active": w.active, "logical_now": iso(now),
            "jobs": [{"employment_id": j.employment_id, "job_wid": j.wid, "is_primary": j.is_primary, "status": wsvc.job_status(j, now),
                      "start_date": iso(j.start_date), "end_date": iso(j.end_date), "end_effective_at": iso(j.end_effective_at),
                      "position_id": j.position.position_id} for j in w.jobs],
            "terminations": [_exit_truth(ctx, t) for t in ts.list_terminations(ctx, w)],
            "account": {"user_name": acc.user_name, "state": accounts.effective_state(acc, now), "account_disabled": acc.account_disabled,
                        "account_expires_at": iso(acc.account_expires_at)} if acc else None}


@router.get("/oracle/exits/{exit_id}")
def oracle_exit(exit_id: str, ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "oracle.read")
    return _exit_truth(ctx, ts.get_by_exit_id(ctx, exit_id))


@router.get("/fault-log")
def fault_log(ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "oracle.read")
    rows = ctx.db.execute(select(FaultInjectionLog).where(FaultInjectionLog.tenant_id == ctx.tenant_id).order_by(FaultInjectionLog.id)).scalars()
    return {"data": [{"rule_id": f.rule_id, "request_id": f.request_id, "operation": f.operation, "mode": f.mode, "logical_at": iso(f.logical_at)}
                     for f in rows]}


@router.get("/runs/{run_key}/report")
def run_report(run_key: str, ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "oracle.read")
    r = ctx.db.execute(select(ScenarioRun).where(ScenarioRun.tenant_id == ctx.tenant_id, ScenarioRun.run_key == run_key)).scalar_one_or_none()
    if r is None:
        raise not_found("Scenario run", "run_key")
    t = ctx.tenant_id
    terms = ts.list_terminations(ctx)
    status_counts: dict[str, int] = {}
    for x in terms:
        s = ts.canonical_status(x, x.bp_event, ctx.now())
        status_counts[s] = status_counts.get(s, 0) + 1
    dels = list(ctx.db.execute(select(WebhookDelivery).where(WebhookDelivery.tenant_id == t)).scalars())
    return {"run_key": r.run_key, "fixture_id": r.fixture_id, "fixture_sha256": r.fixture_sha256, "status": r.status, "started_at": iso(r.started_at),
            "terminations": len(terms), "termination_status_counts": status_counts,
            "outbox_events": len(list(ctx.db.execute(select(OutboxEvent.id).where(OutboxEvent.tenant_id == t)))),
            "deliveries": {s: sum(1 for d in dels if d.status == s) for s in sorted({d.status for d in dels})},
            "faults_fired": len(list(ctx.db.execute(select(FaultInjectionLog.id).where(FaultInjectionLog.tenant_id == t)))),
            "imports": [{"background_process_id": i.background_process_id, "status": i.status, "total": i.total_items, "failed": i.failed_items}
                        for i in ctx.db.execute(select(ImportProcess).where(ImportProcess.tenant_id == t)).scalars()]}


def _instant(v):
    if not v:
        return None
    from datetime import datetime
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        raise validation("SIM-VAL-DATE", "clock_start must be an ISO-8601 instant with offset.", "clock_start")
    if d.tzinfo is None:
        raise validation("SIM-VAL-TZ-REQUIRED", "clock_start must include an offset.", "clock_start")
    return d


@router.post("/scenarios/{fixture_id}/seed")
async def seed(fixture_id: str, request: Request, ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "seed")
    body = await _json(request)
    run_key = str(body.get("run_key") or "")
    if not run_key:
        raise validation("SIM-VAL-REQUIRED", "run_key is required.", "run_key")

    def fn():
        return 201, scenario.seed(ctx.db, fixture_id, run_key[:64], actor=ctx.actor_ref, tenant_alias=ctx.tenant.tenant_alias,
                                  clock_start=_instant(body.get("clock_start")))
    return direct(ctx, "API-QA-05", fn)


@router.post("/clock/advance")
async def clock_advance(request: Request, ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "clock")
    body = await _json(request)

    def fn():
        clock.advance(ctx.db, ctx.tenant_id, clock.parse_duration(str(body.get("duration") or "")), ctx.actor_ref, "qa advance")
        jobs.enqueue(ctx.db, "TEMPORAL_SWEEP", {}, tenant_id=ctx.tenant_id)
        st = clock.state(ctx.db, ctx.tenant_id)
        return 200, {k: iso(v) if hasattr(v, "isoformat") else v for k, v in st.items()}
    return mutate(ctx, request, "API-QA-06", body, fn, idem_required=False)


@router.get("/outbox")
def outbox_all(ctx: Ctx = Depends(qa_ctx)):
    _scope(ctx, "oracle.read")
    out = []
    for o in ctx.db.execute(select(OutboxEvent).where(OutboxEvent.tenant_id == ctx.tenant_id).order_by(OutboxEvent.sequence)).scalars():
        dels = ctx.db.execute(select(WebhookDelivery).where(WebhookDelivery.outbox_event_id == o.id).order_by(WebhookDelivery.id)).scalars()
        out.append({"event_id": o.event_id, "sequence": o.sequence, "event_type": o.event_type, "exit_id": o.exit_id, "source_version": o.source_version,
                    "available_at": iso(o.available_at), "payload": o.payload,
                    "deliveries": [{"subscription_id": d.subscription_id, "attempt": d.attempt, "status": d.status, "http_status": d.http_status}
                                   for d in dels]})
    return {"data": out}
