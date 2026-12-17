"""Workday account state (independent from worker employment status; data model section 7)."""
from datetime import datetime

from sqlalchemy import select

from app.core.errors import not_found, validation
from app.models import BpEvent, Termination, WorkdayAccount, Worker
from app.services import audit, profile as profile_svc


def effective_state(acc: WorkdayAccount, now: datetime) -> str:
    if acc.account_disabled:
        return "DISABLED"
    if acc.account_expires_at is not None and acc.account_expires_at <= now:
        return "EXPIRED"
    return "ENABLED"


def account_for(ctx, worker: Worker) -> WorkdayAccount | None:
    return ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.worker_id == worker.id)).scalar_one_or_none()


def require_account(ctx, worker: Worker) -> WorkdayAccount:
    acc = account_for(ctx, worker)
    if acc is None:
        raise not_found("Workday account", "worker_id")
    return acc


def by_wid(ctx, wid: str) -> WorkdayAccount:
    acc = ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.tenant_id == ctx.tenant_id, WorkdayAccount.wid == wid.lower())).scalar_one_or_none()
    if acc is None:
        raise not_found("Workday account", "wid")
    return acc


def snapshot(acc: WorkdayAccount) -> dict:
    return {"account_disabled": acc.account_disabled,
            "account_expires_at": acc.account_expires_at.isoformat() if acc.account_expires_at else None}


def apply_terminate_user_account_step(ctx, ev: BpEvent) -> None:
    """Service step 'Terminate User Account' (TENANT_CONFIGURABLE modelling choice, labelled; not claimed as Workday timing)."""
    from app.services.terminations import effective_at_of
    term = ctx.db.execute(select(Termination).where(Termination.bp_event_id == ev.id)).scalar_one()
    worker = ctx.db.get(Worker, ev.subject_worker_id)
    acc = account_for(ctx, worker)
    if acc is None:
        return
    if term.kind == "ADDITIONAL_JOB_END":
        return  # ending an additional job never affects the worker's single Workday account
    _, prof = profile_svc.active(ctx.db, ctx.tenant_id)
    before = snapshot(acc)
    acc.prior_state = before
    if prof.terminate_user_account_mode == "DISABLE_IMMEDIATELY":
        acc.account_disabled = True
    else:
        acc.account_expires_at = effective_at_of(term)
    acc.last_changed_by_event_id = ev.id
    acc.lock_version += 1
    ctx.db.flush()
    audit.record(ctx, "ACCOUNT_TERMINATE_STEP", "WORKDAY_ACCOUNT", acc.user_name, before=before, after=snapshot(acc))


def restore_after_rescind(ctx, ev: BpEvent) -> None:
    acc = ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.last_changed_by_event_id == ev.id)).scalar_one_or_none()
    if acc is None or acc.prior_state is None:
        return
    before = snapshot(acc)
    acc.account_disabled = bool(acc.prior_state.get("account_disabled"))
    exp = acc.prior_state.get("account_expires_at")
    acc.account_expires_at = datetime.fromisoformat(exp) if exp else None
    acc.last_changed_by_event_id, acc.prior_state = None, None
    acc.lock_version += 1
    ctx.db.flush()
    audit.record(ctx, "ACCOUNT_RESTORED_ON_RESCIND", "WORKDAY_ACCOUNT", acc.user_name, before=before, after=snapshot(acc))


def realign_after_correction(ctx, ev: BpEvent, new_effective_at: datetime) -> None:
    acc = ctx.db.execute(select(WorkdayAccount).where(WorkdayAccount.last_changed_by_event_id == ev.id)).scalar_one_or_none()
    if acc is None or acc.account_disabled or acc.account_expires_at is None:
        return
    before = snapshot(acc)
    acc.account_expires_at = new_effective_at
    acc.lock_version += 1
    ctx.db.flush()
    audit.record(ctx, "ACCOUNT_EXPIRATION_REALIGNED", "WORKDAY_ACCOUNT", acc.user_name, before=before, after=snapshot(acc))


def update(ctx, acc: WorkdayAccount, *, user_name: str | None = None, disabled: bool | None = None,
           expires_at: datetime | None | str = "unchanged", action: str = "ACCOUNT_UPDATED") -> WorkdayAccount:
    if user_name is not None and user_name != acc.user_name:
        raise validation("SIM-VAL-USER-NAME", "User_Name must match the existing Workday account user name (rename is not supported).", "User_Name")
    before = snapshot(acc)
    if disabled is not None:
        acc.account_disabled = disabled
    if expires_at != "unchanged":
        if isinstance(expires_at, datetime) and expires_at.tzinfo is None:
            raise validation("SIM-VAL-TZ-REQUIRED", "account_expires_at must include a UTC offset.", "account_expires_at")
        acc.account_expires_at = expires_at
    acc.last_changed_by_event_id, acc.prior_state = None, None  # manual change wins over later rescind restore
    acc.lock_version += 1
    ctx.db.flush()
    audit.record(ctx, action, "WORKDAY_ACCOUNT", acc.user_name, before=before, after=snapshot(acc))
    return acc
