"""Injectable demo clock. Logical scenario time = real UTC now + persisted offset (admin only)."""

from datetime import date, datetime, timedelta, timezone

_offset_seconds: float = 0.0


def set_offset(seconds: float) -> None:
    global _offset_seconds
    _offset_seconds = float(seconds)


def get_offset() -> float:
    return _offset_seconds


def now() -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=_offset_seconds)


def real_now() -> datetime:
    return datetime.now(timezone.utc)


def today() -> date:
    return now().date()
