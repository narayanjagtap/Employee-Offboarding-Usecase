"""Workday Payroll & Finance Clearance Simulator - FastAPI application."""

import logging
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app.api import platform, runtime, supportflo
from app.core import clock
from app.core.config import get_settings
from app.core.database import init_engine, unit_of_work
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_var

DESCRIPTION = """
**SIMULATOR_SPECIFIC canonical API** for SupportFlo's Finance / Payroll clearance profile (P0 minimal).

* This is **not** Workday, and it does **not** reproduce any Workday SOAP/REST wire contract. Paths follow
  SupportFlo §14.3 canonical simulation APIs (`POST /v1/finance/clearances`, `GET /v1/operations/{id}`).
* Workday-native *behaviours* are modelled where publicly documented (End Payroll Inputs, USA On Demand Event);
  non-native countries (e.g. India) route to a simulated external payroll-partner adapter.
* No payroll is calculated and **no payment is ever executed**. All amounts are SYNTHETIC or EXTERNALLY_SUPPLIED.
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    cfg = get_settings()
    configure_logging(cfg.log_level)
    init_engine()
    if os.environ.get("PAYSIM_SKIP_MIGRATIONS") != "1":
        from app.core.migrate import upgrade_head
        upgrade_head()
    from app.models import SimState
    from app.services.fixtures import ensure_seeded
    with unit_of_work() as db:
        if cfg.auto_seed:
            ensure_seeded(db)
        st = db.get(SimState, "clock_offset")
        clock.set_offset(float(st.value) if st else 0.0)
    logging.getLogger("payroll.sim").info("Simulator ready")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Workday Payroll & Finance Clearance Simulator", version="1.0.0", description=DESCRIPTION,
                  lifespan=lifespan)
    register_exception_handlers(app)

    @app.middleware("http")
    async def correlation(request: Request, call_next):
        cid = request.headers.get("X-Correlation-Id") or f"req-{uuid.uuid4().hex[:12]}"
        token = correlation_id_var.set(cid[:64])
        try:
            response = await call_next(request)
        finally:
            correlation_id_var.reset(token)
        response.headers["X-Correlation-Id"] = cid[:64]
        response.headers["X-Simulator"] = "workday-payroll-finance-clearance; simulator-specific; no-real-payments"
        response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(platform.router)
    app.include_router(runtime.router)
    app.include_router(supportflo.router)
    app.include_router(platform.admin)
    app.include_router(platform.qa)
    app.include_router(platform.ui)
    web = os.path.join(os.path.dirname(__file__), "web")
    app.mount("/ui", StaticFiles(directory=web, html=True), name="ui")
    return app


app = create_app()
