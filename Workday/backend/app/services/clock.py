"""Scenario (logical) clock per tenant: REAL | OFFSET | FROZEN. Forward-only within a run."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import get_settings
from app.core.errors import DomainError, validation
from app.models import ClockChange, ScenarioClock


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _row(db, tenant_id: int, lock: bool = False) -> ScenarioClock:
    q = select(ScenarioClock).where(ScenarioClock.tenant_id == tenant_id)
    if lock:
        q = q.with_for_update()
    row = db.execute(q).scalar_one_or_none()
    if row is None:
        row = ScenarioClock(tenant_id=tenant_id, mode="REAL", offset_ms=0)
        db.add(row)
        db.flush()
    return row


def compute(row: ScenarioClock) -> datetime:
    if row.mode == "FROZEN" and row.frozen_at is not None:
        return row.frozen_at.astimezone(timezone.utc)
    if row.mode == "OFFSET":
        return utcnow() + timedelta(milliseconds=row.offset_ms)
    return utcnow()


def now(db, tenant_id: int) -> datetime:
    return compute(_row(db, tenant_id))


def state(db, tenant_id: int) -> dict:
    row = _row(db, tenant_id)
    return {"mode": row.mode, "logical_now": compute(row).isoformat(), "offset_ms": row.offset_ms,
            "frozen_at": row.frozen_at.isoformat() if row.frozen_at else None,
            "changeable": not get_settings().production_like}


def _guard():
    if get_settings().production_like:
        raise DomainError("SIM-CLOCK-LOCKED", "The scenario clock is fixed to REAL in production-like mode.", 409, kind="conflict")


def _record(db, tenant_id, before, after, mode, actor, reason):
    db.add(ClockChange(tenant_id=tenant_id, from_logical=before, to_logical=after, mode=mode, actor=actor, reason=reason))


def advance(db, tenant_id: int, delta: timedelta, actor: str, reason: str) -> datetime:
    _guard()
    if delta.total_seconds() <= 0:
        raise validation("SIM-CLOCK-BACKWARDS", "Clock can only move forward; use scenario reset to go back.", "duration")
    row = _row(db, tenant_id, lock=True)
    before = compute(row)
    if row.mode == "FROZEN":
        row.frozen_at = before + delta
    else:
        row.mode = "OFFSET"
        row.offset_ms += int(delta.total_seconds() * 1000)
    row.lock_version += 1
    after = compute(row)
    _record(db, tenant_id, before, after, row.mode, actor, reason)
    db.flush()
    return after


def set_to(db, tenant_id: int, instant: datetime, actor: str, reason: str, allow_backwards: bool = False) -> datetime:
    _guard()
    if instant.tzinfo is None:
        raise validation("SIM-VAL-TZ-REQUIRED", "logical_now must include a UTC offset.", "logical_now")
    row = _row(db, tenant_id, lock=True)
    before = compute(row)
    if instant < before and not allow_backwards:
        raise validation("SIM-CLOCK-BACKWARDS", "Clock can only move forward; use scenario reset to go back.", "logical_now")
    if row.mode == "FROZEN":
        row.frozen_at = instant
    else:
        row.mode = "OFFSET"
        row.offset_ms = int((instant - utcnow()).total_seconds() * 1000)
    row.lock_version += 1
    _record(db, tenant_id, before, instant, row.mode, actor, reason)
    db.flush()
    return compute(row)


def set_mode(db, tenant_id: int, mode: str, actor: str, reason: str) -> datetime:
    _guard()
    row = _row(db, tenant_id, lock=True)
    before = compute(row)
    if mode == "FROZEN":
        row.frozen_at, row.mode = before, "FROZEN"
    elif mode == "OFFSET":
        row.offset_ms, row.mode, row.frozen_at = int((before - utcnow()).total_seconds() * 1000), "OFFSET", None
    elif mode == "REAL":
        if before > utcnow() + timedelta(seconds=1):
            raise validation("SIM-CLOCK-BACKWARDS", "Switching to REAL would move the clock backwards; reset the scenario first.", "mode")
        row.mode, row.offset_ms, row.frozen_at = "REAL", 0, None
    else:
        raise validation("SIM-VAL-ENUM", "mode must be REAL, OFFSET or FROZEN.", "mode")
    row.lock_version += 1
    _record(db, tenant_id, before, compute(row), row.mode, actor, reason)
    db.flush()
    return compute(row)


def parse_duration(text: str) -> timedelta:
    import re
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text or "")
    if not m or text in ("P", "PT"):
        raise validation("SIM-VAL-DURATION", "duration must be an ISO-8601 duration such as P1D or PT6H30M.", "duration")
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return timedelta(days=d, hours=h, minutes=mi, seconds=s)
