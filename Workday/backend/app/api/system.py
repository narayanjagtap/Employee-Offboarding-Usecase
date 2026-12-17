"""System endpoints (no auth, no tenant data)."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import __version__
from app.core.config import get_settings
from app.core.db import new_session

router = APIRouter(tags=["system"])


def _db_state() -> tuple[bool, str | None, str | None]:
    s = new_session()
    try:
        s.execute(text("SELECT 1"))
        head = s.execute(text("SELECT version_num FROM alembic_version")).scalar()
        from app.core.migrations import expected_head
        exp = expected_head()
        return head == exp, head, exp
    except Exception:  # noqa: BLE001 - readiness reports failure, never raises
        return False, None, None
    finally:
        s.close()


@router.get("/health/live")
@router.get("/health")
def live():
    return {"status": "ok"}


@router.get("/health/ready")
@router.get("/ready")
def ready():
    ok, head, exp = _db_state()
    body = {"status": "ready" if ok else "not_ready", "database": "ok" if head else "unavailable", "migration_head": head, "expected_head": exp}
    return JSONResponse(body, 200 if ok else 503)


@router.get("/version")
def version():
    import os
    s = get_settings()
    return {"version": __version__, "git_sha": os.environ.get("WD_SIM_GIT_SHA", "unknown"), "mode": s.mode, "wws_version": "v47.1"}
