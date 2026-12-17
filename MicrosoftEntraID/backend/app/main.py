"""FastAPI application factory and correlation-ID middleware."""

from contextlib import asynccontextmanager
from pathlib import Path
import uuid

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.admin.router import router as admin_router
from app.api.auth.token import router as oauth_router
from app.api.health import router as health_router
from app.api.qa.router import router as qa_router
from app.api.runtime.accounts import router as accounts_router
from app.api.runtime.audit_telemetry import router as audit_telemetry_router
from app.api.runtime.auth_methods import router as auth_methods_router
from app.api.runtime.entitlements import router as entitlements_router
from app.api.runtime.groups_apps import router as groups_apps_router
from app.api.runtime.operations import router as operations_router
from app.api.runtime.sessions import router as sessions_router
from app.api.ui_bff import admin_ui_auth_router, ui_auth_router, ui_data_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, correlation_id_var


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cfg = get_settings()
    configure_logging(
        level=cfg.log_level,
        admin_key=cfg.entra_admin_api_key,
        qa_key=cfg.entra_qa_oracle_key,
    )
    yield


def create_app() -> FastAPI:
    """Instantiate FastAPI simulator application."""
    cfg = get_settings()
    app = FastAPI(
        title="SupportFlo Microsoft Entra ID Simulator",
        version="0.5.1-dev01",
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-Id") or f"req-{uuid.uuid4().hex[:12]}"
        token = correlation_id_var.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-Id"] = req_id
            return response
        finally:
            correlation_id_var.reset(token)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(oauth_router)
    app.include_router(accounts_router)
    app.include_router(audit_telemetry_router)
    app.include_router(auth_methods_router)
    app.include_router(entitlements_router)
    app.include_router(groups_apps_router)
    app.include_router(sessions_router)
    app.include_router(operations_router)
    app.include_router(admin_router)
    app.include_router(qa_router)
    app.include_router(ui_auth_router)
    app.include_router(admin_ui_auth_router)
    app.include_router(ui_data_router)

    frontend_dist = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()

    @app.get("/", include_in_schema=False)
    def root_redirect():
        return RedirectResponse(url="/ui/overview", status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    assets_dir = frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/ui/assets", StaticFiles(directory=str(assets_dir)), name="ui-assets")

    def _serve_spa_index() -> FileResponse | JSONResponse:
        index_path = frontend_dist / "index.html"
        if not index_path.is_file():
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"detail": "Frontend SPA build not present at frontend/dist/index.html."},
            )
        return FileResponse(
            path=str(index_path),
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
            },
        )

    @app.get("/ui", include_in_schema=False)
    def ui_root():
        return _serve_spa_index()

    @app.get("/ui/{full_path:path}", include_in_schema=False)
    def ui_spa_fallback(full_path: str):
        if full_path.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Asset not found")
        if full_path:
            candidate = (frontend_dist / full_path).resolve()
            try:
                candidate.relative_to(frontend_dist)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail="Invalid UI path") from exc
            if candidate.is_file():
                return FileResponse(path=str(candidate), headers={"X-Content-Type-Options": "nosniff"})
            if "." in full_path.rsplit("/", 1)[-1]:
                raise HTTPException(status_code=404, detail="Static file not found")
        return _serve_spa_index()

    app.state.settings = cfg
    return app


app = create_app()
