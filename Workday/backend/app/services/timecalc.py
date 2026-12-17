"""Temporal policy (data model section 6): Workday date-only termination -> instants."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.errors import validation


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise validation("SIM-VAL-TIMEZONE", f"Unknown IANA time zone '{name}'.", "timezone")


def _valid_local(local: datetime, tz: ZoneInfo) -> tuple[bool, bool]:
    """Return (exists, ambiguous) for a naive local time in tz."""
    a = local.replace(tzinfo=tz, fold=0)
    b = local.replace(tzinfo=tz, fold=1)
    ua, ub = a.astimezone(timezone.utc), b.astimezone(timezone.utc)
    exists = ua.astimezone(tz).replace(tzinfo=None) == local or ub.astimezone(tz).replace(tzinfo=None) == local
    ambiguous = exists and ua != ub
    return exists, ambiguous


def native_effective_at(termination_date: date, tz_name: str) -> datetime:
    """Workday: worker terminated at 00:00:01 on the day after Termination_Date in the worker's time zone (SRC-WD-005).
    If that local time does not exist (DST jump at midnight) the first valid instant after it is used (simulator rule)."""
    tz = zone(tz_name)
    local = datetime.combine(termination_date + timedelta(days=1), time(0, 0, 1))
    exists, _ = _valid_local(local, tz)
    step = 0
    while not exists and step < 180:
        local += timedelta(minutes=1)
        exists, _ = _valid_local(local, tz)
        step += 1
    return local.replace(tzinfo=tz, fold=0).astimezone(timezone.utc)


def local_to_utc(local_text: str, tz_name: str) -> datetime:
    """Convert an exact local wall time to UTC; rejects non-existent and ambiguous times (DST)."""
    tz = zone(tz_name)
    try:
        local = datetime.fromisoformat(local_text)
    except ValueError:
        raise validation("SIM-VAL-DATETIME", "local_datetime must be YYYY-MM-DDTHH:MM[:SS].", "exact_effective_local")
    if local.tzinfo is not None:
        return local.astimezone(timezone.utc)
    exists, ambiguous = _valid_local(local, tz)
    if not exists:
        raise validation("SIM-VAL-AMBIGUOUS-LOCAL-TIME", f"{local_text} does not exist in {tz_name} (DST gap); supply a UTC instant.",
                         "exact_effective_local")
    if ambiguous:
        raise validation("SIM-VAL-AMBIGUOUS-LOCAL-TIME", f"{local_text} is ambiguous in {tz_name} (DST fold); supply a UTC instant.",
                         "exact_effective_local")
    return local.replace(tzinfo=tz).astimezone(timezone.utc)


def local_date(instant: datetime, tz_name: str) -> date:
    return instant.astimezone(zone(tz_name)).date()


def validate_exact(exact: datetime, termination_date: date, last_day_of_work: date | None, tz_name: str) -> None:
    native = native_effective_at(termination_date, tz_name)
    floor_date = last_day_of_work or termination_date
    if exact.tzinfo is None:
        raise validation("SIM-VAL-TZ-REQUIRED", "exact_effective_at must include a UTC offset.", "exact_effective_at")
    if exact > native or local_date(exact, tz_name) < floor_date:
        raise validation("SIM-VAL-EFFECTIVE-OUT-OF-RANGE",
                         f"exact_effective_at must fall on or after {floor_date} (local) and not after the Workday effective instant {native.isoformat()}.",
                         "exact_effective_at")
