"""Per-tenant monotonic counters (row-locked)."""
from sqlalchemy import select

from app.models import TenantCounter


def next_value(db, tenant_id: int, name: str, start: int = 1) -> int:
    row = db.execute(select(TenantCounter).where(TenantCounter.tenant_id == tenant_id, TenantCounter.name == name)
                     .with_for_update()).scalar_one_or_none()
    if row is None:
        row = TenantCounter(tenant_id=tenant_id, name=name, value=start)
        db.add(row)
        db.flush()
        return start
    row.value += 1
    db.flush()
    return row.value


def set_value(db, tenant_id: int, name: str, value: int) -> None:
    row = db.get(TenantCounter, (tenant_id, name))
    if row is None:
        db.add(TenantCounter(tenant_id=tenant_id, name=name, value=value))
    else:
        row.value = value
    db.flush()
