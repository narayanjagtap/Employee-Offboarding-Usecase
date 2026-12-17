"""Durable background job queue in PostgreSQL (FOR UPDATE SKIP LOCKED) + temporal sweep."""
import logging
import socket
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select

from app.core.logging import log
from app.models import Job, Tenant, Worker, WorkerJob

logger = logging.getLogger("wdsim.jobs")
WORKER_NAME = f"{socket.gethostname()}"[:40]


def enqueue(db, queue: str, payload: dict, tenant_id: int | None = None, run_at: datetime | None = None, max_attempts: int = 5) -> Job:
    j = Job(tenant_id=tenant_id, queue=queue, payload=payload, run_at=run_at or datetime.now(timezone.utc), max_attempts=max_attempts)
    db.add(j)
    db.flush()
    return j


def claim(db, queues: list[str] | None = None) -> Job | None:
    now = datetime.now(timezone.utc)
    q = (select(Job).where(or_(Job.status == "PENDING", and_(Job.status == "RUNNING", Job.locked_until < now)), Job.run_at <= now)
         .order_by(Job.run_at, Job.id).with_for_update(skip_locked=True).limit(1))
    if queues:
        q = q.where(Job.queue.in_(queues))
    j = db.execute(q).scalars().first()
    if j is None:
        return None
    j.status, j.locked_by, j.locked_until = "RUNNING", WORKER_NAME, now + timedelta(minutes=5)
    j.attempts += 1
    db.commit()
    return j


def run_one(db, queues: list[str] | None = None) -> bool:
    j = claim(db, queues)
    if j is None:
        return False
    handler = HANDLERS.get(j.queue)
    try:
        result = handler(db, j) if handler else {"skipped": "no handler"}
        j = db.get(Job, j.id)
        j.status, j.result, j.locked_until, j.last_error = "DONE", result or {}, None, None
        db.commit()
    except Exception as e:  # noqa: BLE001 - recorded and retried, never swallowed silently
        db.rollback()
        j = db.get(Job, j.id)
        j.last_error = f"{type(e).__name__}: {e}"[:2000]
        j.status = "FAILED" if j.attempts >= j.max_attempts else "PENDING"
        j.run_at = datetime.now(timezone.utc) + timedelta(seconds=min(60, 2 ** j.attempts))
        j.locked_until = None
        db.commit()
        log(logger, logging.ERROR, "job failed", job_id=j.id, queue=j.queue, error=j.last_error)
    return True


def drain(db, queues: list[str] | None = None, max_jobs: int = 10000) -> int:
    """Run jobs until none are due (used by tests and the CLI)."""
    n = 0
    while n < max_jobs and run_one(db, queues):
        n += 1
    return n


# ------------------------------------------------------------------ handlers
def _system_ctx(db, tenant_id: int, surface: str = "WORKER"):
    from app.core.ids import new_request_id
    from app.services.context import Ctx
    return Ctx(db=db, tenant=db.get(Tenant, tenant_id), actor_type="SYSTEM", actor_ref="workday-worker", surface=surface,
               request_id=new_request_id())


def temporal_sweep(db, tenant_id: int) -> dict:
    from app.services import workers as wsvc
    ctx = _system_ctx(db, tenant_id)
    now = ctx.now()
    q = (select(Worker.id).join(WorkerJob, WorkerJob.worker_id == Worker.id)
         .where(Worker.tenant_id == tenant_id,
                or_(and_(WorkerJob.end_effective_at.is_not(None), WorkerJob.end_effective_at <= now, WorkerJob.status != "ENDED"),
                    and_(WorkerJob.end_effective_at.is_not(None), WorkerJob.end_effective_at > now, WorkerJob.status != "PENDING_END"),
                    and_(WorkerJob.end_effective_at.is_(None), WorkerJob.status != "ACTIVE"))).distinct())
    ids = list(db.execute(q).scalars())
    for wid in ids:
        w = wsvc.find_worker(ctx, "WID", db.get(Worker, wid).wid)
        wsvc.sync_worker(ctx, w)
    db.commit()
    return {"workers_synced": len(ids), "logical_now": now.isoformat()}


def _h_sweep(db, j: Job) -> dict:
    return temporal_sweep(db, j.tenant_id)


def _h_import(db, j: Job) -> dict:
    from app.services import imports
    return imports.process_chunk(db, j.payload["import_id"])


def _h_recon(db, j: Job) -> dict:
    from app.services import reconciliation
    return reconciliation.execute(db, j.payload["run_id"])


def _h_backup(db, j: Job) -> dict:
    from app.services import backup
    return backup.run_backup(j.payload.get("label", "manual"))


HANDLERS = {"TEMPORAL_SWEEP": _h_sweep, "IMPORT_ITEMS": _h_import, "RECONCILIATION": _h_recon, "BACKUP": _h_backup}
