"""Workday-side reconciliation (data model section 4.12): event delivery, status consistency, roster snapshot."""
from datetime import datetime, timezone

from sqlalchemy import select

from app.models import (OutboxEvent, ReconciliationFinding, ReconciliationRun, WebhookDelivery, WebhookSubscription)
from app.services import accounts as acc_svc, jobs, workers as wsvc


def start(ctx, run_type: str, scope: dict) -> ReconciliationRun:
    run = ReconciliationRun(tenant_id=ctx.tenant_id, run_type=run_type, scope=scope or {}, status="QUEUED", requested_by=ctx.actor_ref)
    ctx.db.add(run)
    ctx.db.flush()
    jobs.enqueue(ctx.db, "RECONCILIATION", {"run_id": run.id}, tenant_id=ctx.tenant_id)
    return run


def execute(db, run_id: int) -> dict:
    from app.services.jobs import _system_ctx
    run = db.get(ReconciliationRun, run_id)
    run.status, run.started_at = "RUNNING", datetime.now(timezone.utc)
    db.commit()
    ctx = _system_ctx(db, run.tenant_id)
    now = ctx.now()
    findings: list[ReconciliationFinding] = []
    summary: dict = {"logical_now": now.isoformat()}

    def add(ftype, target, sev, expected, observed):
        findings.append(ReconciliationFinding(tenant_id=run.tenant_id, run_id=run.id, finding_type=ftype, target_ref=target, severity=sev,
                                              expected=expected, observed=observed))

    if run.run_type == "EVENT_DELIVERY":
        subs = list(db.execute(select(WebhookSubscription).where(WebhookSubscription.tenant_id == run.tenant_id, WebhookSubscription.enabled)).scalars())
        events = list(db.execute(select(OutboxEvent).where(OutboxEvent.tenant_id == run.tenant_id, OutboxEvent.available_at <= now)).scalars())
        for ev in events:
            for s in subs:
                if ev.event_type not in s.event_types:
                    continue
                st = [d.status for d in db.execute(select(WebhookDelivery).where(WebhookDelivery.outbox_event_id == ev.id,
                                                                                  WebhookDelivery.subscription_id == s.id)).scalars()]
                if "SUCCEEDED" not in st:
                    add("EVENT_UNDELIVERED", ev.event_id, "HIGH" if "GAVE_UP" in st else "MEDIUM",
                        {"subscription": s.name, "status": "SUCCEEDED"}, {"statuses": st})
        summary.update(events_checked=len(events), subscriptions=len(subs))
    elif run.run_type == "STATUS_CONSISTENCY":
        workers = wsvc.list_workers(ctx, include_terminated=True)
        ids = set(run.scope.get("worker_ids") or [])
        for w in workers:
            if ids and w.worker_number not in ids:
                continue
            computed = wsvc.is_active(w, now)
            if w.active != computed:
                add("STATUS_MISMATCH", w.worker_number, "MEDIUM", {"active": computed}, {"active": w.active})
            for j in w.jobs:
                cj = wsvc.job_status(j, now)
                if j.status != cj:
                    add("STATUS_MISMATCH", j.employment_id, "MEDIUM", {"status": cj}, {"status": j.status})
            a = acc_svc.account_for(ctx, w)
            if a is not None and not computed and acc_svc.effective_state(a, now) == "ENABLED":
                add("ACCOUNT_STATE_MISMATCH", a.user_name, "LOW", {"note": "terminated worker with enabled Workday account"},
                    {"state": "ENABLED"})
        summary.update(workers_checked=len(workers))
    elif run.run_type == "ROSTER_SNAPSHOT":
        workers = wsvc.list_workers(ctx, include_terminated=True)
        summary.update(total=len(workers), active=sum(1 for w in workers if wsvc.is_active(w, now)),
                       roster=[{"worker_id": w.worker_number, "active": wsvc.is_active(w, now)} for w in workers][:1000])
    for f in findings:
        db.add(f)
    run = db.get(ReconciliationRun, run_id)
    summary["findings"] = len(findings)
    run.summary, run.status, run.completed_at = summary, "COMPLETED", datetime.now(timezone.utc)
    db.commit()
    return {"findings": len(findings)}


def findings_for(db, run: ReconciliationRun) -> list[ReconciliationFinding]:
    return list(db.execute(select(ReconciliationFinding).where(ReconciliationFinding.run_id == run.id).order_by(ReconciliationFinding.id)).scalars())
