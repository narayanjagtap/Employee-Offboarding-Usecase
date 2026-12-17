"""Worker, job/employment and organisation domain logic (status is always derived from source rows)."""
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.core.errors import not_found, validation
from app.core.ids import is_wid
from app.models import (Location, Position, SupervisoryOrganization, Worker, WorkerIdentifier, WorkerJob, WorkerRole)

WORKER_REF_TYPES = {"WID", "Employee_ID", "Contingent_Worker_ID"}


# ------------------------------------------------------------------ status derivation
def job_status(job: WorkerJob, now: datetime) -> str:
    if job.end_effective_at is None:
        return "ACTIVE"
    return "PENDING_END" if job.end_effective_at > now else "ENDED"


def jobs_of(worker: Worker) -> list[WorkerJob]:
    return list(worker.jobs)


def live_jobs(worker: Worker, now: datetime) -> list[WorkerJob]:
    return [j for j in worker.jobs if job_status(j, now) in ("ACTIVE", "PENDING_END")]


def is_active(worker: Worker, now: datetime) -> bool:
    return bool(live_jobs(worker, now))


def primary_job(worker: Worker, now: datetime) -> WorkerJob | None:
    """Current primary job (ACTIVE/PENDING_END); otherwise the most recent primary job."""
    prim = [j for j in worker.jobs if j.is_primary]
    live = [j for j in prim if job_status(j, now) != "ENDED"]
    if live:
        return live[-1]
    return max(prim, key=lambda j: (j.start_date, j.id)) if prim else None


def additional_jobs(worker: Worker, now: datetime, include_ended: bool = False) -> list[WorkerJob]:
    return [j for j in worker.jobs if not j.is_primary and (include_ended or job_status(j, now) != "ENDED")]


def worker_timezone(worker: Worker, now: datetime) -> str:
    if worker.timezone_override:
        return worker.timezone_override
    pj = primary_job(worker, now)
    return pj.position.location.timezone if pj else "UTC"


def worker_country(worker: Worker, now: datetime) -> str:
    pj = primary_job(worker, now)
    return pj.position.location.country_code if pj else "US"


def sync_worker(ctx, worker: Worker) -> None:
    """Materialise job.status / worker.active / position status from source rows at logical now."""
    now = ctx.now()
    for j in worker.jobs:
        st = job_status(j, now)
        if j.status != st:
            j.status = st
        if st == "ENDED" and j.position.status == "FILLED":
            from app.models import Termination
            term = ctx.db.get(Termination, j.ended_by_termination_id) if j.ended_by_termination_id else None
            j.position.status = "CLOSED" if term is not None and term.close_position else "VACANT"
        elif st != "ENDED" and j.position.status != "FILLED":
            j.position.status = "FILLED"
    active = is_active(worker, now)
    if worker.active != active:
        worker.active = active
    worker.status_computed_at = now
    ctx.db.flush()


# ------------------------------------------------------------------ lookup
def _worker_query(tenant_id: int):
    return (select(Worker).where(Worker.tenant_id == tenant_id)
            .options(selectinload(Worker.jobs).selectinload(WorkerJob.position).selectinload(Position.location),
                     selectinload(Worker.jobs).selectinload(WorkerJob.position).selectinload(Position.sup_org)))


def find_worker(ctx, id_type: str, value: str, lock: bool = False) -> Worker | None:
    q = _worker_query(ctx.tenant_id)
    if id_type == "WID":
        q = q.where(Worker.wid == value.lower())
    elif id_type == "Employee_ID":
        q = q.where(Worker.worker_number == value, Worker.worker_type == "EMPLOYEE")
    elif id_type == "Contingent_Worker_ID":
        q = q.where(Worker.worker_number == value, Worker.worker_type == "CONTINGENT_WORKER")
    elif id_type == "ANY_NUMBER":
        q = q.where(Worker.worker_number == value)
    elif id_type == "USER_NAME":
        from app.models import WorkdayAccount
        q = q.join(WorkdayAccount, WorkdayAccount.worker_id == Worker.id).where(WorkdayAccount.user_name == value)
    else:
        raise validation("SIM-VAL-ID-TYPE", f"Unsupported worker reference type '{id_type}'.", "ID")
    if lock:
        q = q.with_for_update(of=Worker)
    return ctx.db.execute(q).scalars().first()


def parse_native_id(value: str) -> tuple[str, str]:
    """Native REST {ID}: a WID or `Type=value` reference (SRC-WD-031)."""
    if "=" in value:
        t, v = value.split("=", 1)
        return t, v
    if is_wid(value.lower()):
        return "WID", value.lower()
    return "INVALID", value


def get_worker_by_native_id(ctx, value: str, allowed_types=WORKER_REF_TYPES) -> Worker:
    t, v = parse_native_id(value)
    if t not in allowed_types:
        raise not_found("Worker", "ID")
    w = find_worker(ctx, t, v)
    if w is None:
        raise not_found("Worker", "ID")
    return w


def get_worker_by_number(ctx, number: str, lock: bool = False) -> Worker:
    w = find_worker(ctx, "ANY_NUMBER", number, lock=lock)
    if w is None:
        raise not_found("Worker", "worker_id")
    return w


def get_worker_by_wid(ctx, wid: str, lock: bool = False) -> Worker:
    w = find_worker(ctx, "WID", wid, lock=lock)
    if w is None:
        raise not_found("Worker", "wid")
    return w


def list_workers(ctx, *, include_terminated: bool, search: str | None = None, email: str | None = None,
                 worker_type: str | None = None, sup_org_id: int | None = None, active: bool | None = None) -> list[Worker]:
    q = _worker_query(ctx.tenant_id).order_by(Worker.id)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Worker.legal_first_name.ilike(like), Worker.legal_last_name.ilike(like), Worker.preferred_name.ilike(like),
                        Worker.worker_number.ilike(like), Worker.work_email.ilike(like),
                        (Worker.legal_first_name + " " + Worker.legal_last_name).ilike(like)))
    if email:
        q = q.where(Worker.work_email.ilike(email.strip()))
    if worker_type:
        q = q.where(Worker.worker_type == worker_type)
    workers = list(ctx.db.execute(q).scalars().unique())
    now = ctx.now()
    if not include_terminated:
        workers = [w for w in workers if is_active(w, now)]
    if active is not None:
        workers = [w for w in workers if is_active(w, now) == active]
    if sup_org_id is not None:
        workers = [w for w in workers if (pj := primary_job(w, now)) and pj.position.sup_org_id == sup_org_id]
    return workers


def get_job_by_wid(ctx, wid: str) -> WorkerJob:
    j = ctx.db.execute(select(WorkerJob).where(WorkerJob.tenant_id == ctx.tenant_id, WorkerJob.wid == wid.lower())).scalar_one_or_none()
    if j is None:
        raise not_found("Job", "ID")
    return j


def get_job_by_employment_id(ctx, employment_id: str) -> WorkerJob | None:
    return ctx.db.execute(select(WorkerJob).where(WorkerJob.tenant_id == ctx.tenant_id, WorkerJob.employment_id == employment_id)).scalar_one_or_none()


# ------------------------------------------------------------------ organisation
def org_by_wid(ctx, wid: str) -> SupervisoryOrganization:
    o = ctx.db.execute(select(SupervisoryOrganization).where(SupervisoryOrganization.tenant_id == ctx.tenant_id,
                                                            SupervisoryOrganization.wid == wid.lower())).scalar_one_or_none()
    if o is None:
        raise not_found("Supervisory organization", "ID")
    return o


def org_by_ref(ctx, ref: str) -> SupervisoryOrganization:
    o = ctx.db.execute(select(SupervisoryOrganization).where(SupervisoryOrganization.tenant_id == ctx.tenant_id,
                                                            SupervisoryOrganization.org_ref_id == ref)).scalar_one_or_none()
    if o is None:
        raise not_found("Supervisory organization", "organization_id")
    return o


def all_orgs(ctx) -> list[SupervisoryOrganization]:
    return list(ctx.db.execute(select(SupervisoryOrganization).where(SupervisoryOrganization.tenant_id == ctx.tenant_id)
                               .order_by(SupervisoryOrganization.id)).scalars())


def org_descendants(ctx, org_ids: list[int]) -> set[int]:
    orgs = all_orgs(ctx)
    children: dict[int, list[int]] = {}
    for o in orgs:
        if o.parent_id:
            children.setdefault(o.parent_id, []).append(o.id)
    out, stack = set(), list(org_ids)
    while stack:
        cur = stack.pop()
        if cur in out:
            continue
        out.add(cur)
        stack.extend(children.get(cur, []))
    return out


def manager_of(ctx, worker: Worker) -> Worker | None:
    """Derived manager: manager of the primary job's org; if the worker manages it, the nearest ancestor org manager."""
    now = ctx.now()
    pj = primary_job(worker, now)
    if pj is None:
        return None
    org = pj.position.sup_org
    seen = set()
    while org is not None and org.id not in seen:
        seen.add(org.id)
        if org.manager_worker_id and org.manager_worker_id != worker.id:
            return ctx.db.get(Worker, org.manager_worker_id)
        org = ctx.db.get(SupervisoryOrganization, org.parent_id) if org.parent_id else None
    return None


def orgs_managed_by(ctx, worker: Worker) -> list[SupervisoryOrganization]:
    return list(ctx.db.execute(select(SupervisoryOrganization).where(SupervisoryOrganization.tenant_id == ctx.tenant_id,
                                                                    SupervisoryOrganization.manager_worker_id == worker.id)
                               .order_by(SupervisoryOrganization.id)).scalars())


def direct_reports(ctx, worker: Worker) -> list[Worker]:
    now = ctx.now()
    managed = orgs_managed_by(ctx, worker)
    if not managed:
        return []
    managed_ids = {o.id for o in managed}
    out: dict[int, Worker] = {}
    for w in list_workers(ctx, include_terminated=False):
        if w.id == worker.id:
            continue
        pj = primary_job(w, now)
        if pj and pj.position.sup_org_id in managed_ids and (pj.position.sup_org.manager_worker_id in (None, worker.id)):
            out[w.id] = w
    for child in ctx.db.execute(select(SupervisoryOrganization).where(SupervisoryOrganization.parent_id.in_(managed_ids))).scalars():
        if child.manager_worker_id and child.manager_worker_id != worker.id:
            m = ctx.db.get(Worker, child.manager_worker_id)
            if m and is_active(m, now):
                out[m.id] = m
    return sorted(out.values(), key=lambda w: w.worker_number)


def workers_with_role(ctx, role: str) -> list[Worker]:
    q = (select(Worker).join(WorkerRole, WorkerRole.worker_id == Worker.id)
         .where(WorkerRole.tenant_id == ctx.tenant_id, WorkerRole.role_name == role).order_by(Worker.worker_number))
    now = ctx.now()
    return [w for w in ctx.db.execute(q).scalars() if is_active(w, now)]


def worker_roles(ctx, worker: Worker) -> list[str]:
    return list(ctx.db.execute(select(WorkerRole.role_name).where(WorkerRole.worker_id == worker.id)).scalars())


def visible_org_ids(ctx, principal) -> set[int] | None:
    """None = unconstrained. Computed once per request and cached on the principal."""
    if principal is None or getattr(principal, "constrained_org_ids", None) is None:
        return None
    if getattr(principal, "_visible_cache", None) is None:
        principal._visible_cache = org_descendants(ctx, list(principal.constrained_org_ids))
    return principal._visible_cache


def can_see(ctx, worker: Worker) -> bool:
    vis = visible_org_ids(ctx, ctx.principal)
    if vis is None:
        return True
    return any(j.position.sup_org_id in vis for j in worker.jobs)


def require_visible(ctx, worker: Worker, field: str = "ID") -> Worker:
    if not can_see(ctx, worker):
        raise not_found("Worker", field)
    return worker


# ------------------------------------------------------------------ identifiers
def next_employment_id(ctx, worker: Worker, country: str) -> str:
    digits = "".join(ch for ch in worker.worker_number if ch.isdigit()) or worker.worker_number
    base = f"EMPLOYMENT-{digits}-{country}"
    existing = set(ctx.db.execute(select(WorkerJob.employment_id).where(WorkerJob.tenant_id == ctx.tenant_id,
                                                                       WorkerJob.employment_id.like(base + "%"))).scalars())
    if base not in existing:
        return base
    n = 2
    while f"{base}-{n}" in existing:
        n += 1
    return f"{base}-{n}"


def add_identifier(ctx, worker: Worker, id_type: str, value: str) -> None:
    exists = ctx.db.execute(select(WorkerIdentifier).where(WorkerIdentifier.tenant_id == ctx.tenant_id, WorkerIdentifier.id_type == id_type,
                                                           WorkerIdentifier.value == value)).scalar_one_or_none()
    if exists is None:
        ctx.db.add(WorkerIdentifier(tenant_id=ctx.tenant_id, worker_id=worker.id, id_type=id_type, value=value))


def location_by_id(ctx, location_id: int) -> Location:
    return ctx.db.get(Location, location_id)
