"""Scenario/demo logical clock helper (isolated from host OS time per Section 14.6)."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.foundation import ScenarioClock


def get_scenario_now(db: Session, tenant_id: str) -> datetime:
    """Return current logical clock for tenant (falls back to real UTC if unconfigured)."""
    row = db.get(ScenarioClock, tenant_id)
    if row and row.clock_mode == "scenario":
        return row.logical_now
    return datetime.now(timezone.utc)
