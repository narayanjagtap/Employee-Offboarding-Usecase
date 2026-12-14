"""Liveness and dependency readiness endpoints."""

from fastapi import APIRouter, Response, status
from sqlalchemy import text

from app.core import database as core_database

router = APIRouter(tags=["Health"])


@router.get("/health", operation_id="getLivenessHealth")
def health() -> dict[str, str]:
    """Process liveness probe."""
    return {"status": "ok"}


@router.get("/ready", operation_id="getReadinessState")
def ready(response: Response) -> dict[str, object]:
    """Check database connectivity, SQLite foreign_keys enforcement, and Alembic revision."""
    try:
        with core_database.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            fk_on = True
            if core_database.engine.dialect.name == "sqlite":
                fk_val = conn.execute(text("PRAGMA foreign_keys")).scalar_one()
                fk_on = fk_val == 1
            alembic_rev = None
            try:
                alembic_rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
            except Exception:
                alembic_rev = None
            if not fk_on or alembic_rev is None:
                response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
                return {"status": "not_ready", "foreign_keys_on": fk_on, "alembic_revision": alembic_rev}
            return {"status": "ready", "foreign_keys_on": fk_on, "alembic_revision": alembic_rev}
    except Exception as exc:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "detail": str(exc)}
