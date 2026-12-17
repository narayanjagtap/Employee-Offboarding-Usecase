"""FastAPI application factory."""
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import auth, canonical, common, native, supportflo, system
from app.core.config import get_settings
from app.core.errors import DomainError
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)
    app = FastAPI(title="Workday Simulator", version=__version__, docs_url=None if s.production_like else "/docs",
                  redoc_url=None, openapi_url=None if s.production_like else "/openapi.json")
    app.add_middleware(common.RequestContextMiddleware)
    origins = [o.strip() for o in s.cors_origins.split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                           allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["*"])
    app.add_exception_handler(DomainError, common.domain_error_handler)
    app.add_exception_handler(RequestValidationError, common.validation_error_handler)
    from sqlalchemy.exc import IntegrityError
    app.add_exception_handler(IntegrityError, common.integrity_error_handler)
    app.add_exception_handler(Exception, common.unhandled_error_handler)
    for r in (system.router, auth.router, canonical.router, supportflo.router, native.router):
        app.include_router(r)
    from app.soap import router as soap_router
    app.include_router(soap_router.router)
    from app.api import console, admin, qa
    app.include_router(console.router)
    app.include_router(admin.router)
    app.include_router(qa.router)
    return app


app = create_app()
