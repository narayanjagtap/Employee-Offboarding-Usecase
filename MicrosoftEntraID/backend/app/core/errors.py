"""Canonical SupportFlo Section 11.2 / 14.5 error and outcome response builders."""

from datetime import datetime, timezone
from typing import Any
import uuid

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import correlation_id_var


class CanonicalSimulatorError(Exception):
    """Domain/contract error mapped deterministically to SupportFlo §11.2 JSON envelope."""

    def __init__(
        self,
        *,
        http_status: int,
        canonical_status: str,
        message_code: str,
        detail: str,
        outcome: str = "exception",
        error_provenance: str = "SF-CANONICAL",
        execution_id: str | None = None,
        operation_id: str | None = None,
        exception_record_id: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.http_status = http_status
        self.canonical_status = canonical_status
        self.message_code = message_code
        self.detail = detail
        self.outcome = outcome
        self.error_provenance = error_provenance
        self.execution_id = execution_id or f"exec-err-{uuid.uuid4().hex[:10]}"
        self.operation_id = operation_id or f"entra-op-err-{uuid.uuid4().hex[:10]}"
        self.exception_record_id = exception_record_id
        self.headers = headers or {}

    def to_payload(self, observed_at: datetime | None = None) -> dict[str, Any]:
        ts = (observed_at or datetime.now(timezone.utc)).isoformat()
        return {
            "execution_id": self.execution_id,
            "operation_id": self.operation_id,
            "status": self.canonical_status,
            "outcome": self.outcome,
            "request_id": correlation_id_var.get("-"),
            "observed_at": ts,
            "message_code": self.message_code,
            "detail": self.detail,
            "error_provenance": self.error_provenance,
            "exception_record_id": self.exception_record_id,
            "limitations": [],
        }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach canonical JSON error handlers to FastAPI app."""

    @app.exception_handler(CanonicalSimulatorError)
    async def handle_canonical_error(_req: Request, exc: CanonicalSimulatorError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=exc.to_payload(), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_req: Request, exc: RequestValidationError) -> JSONResponse:
        err = CanonicalSimulatorError(
            http_status=status.HTTP_400_BAD_REQUEST,
            canonical_status="POLICY_BLOCKED",
            message_code="INVALID_REQUEST_PAYLOAD",
            detail=f"Request validation error: {exc.errors()[0].get('msg', 'invalid input')}",
            outcome="exception",
            error_provenance="SF-CANONICAL",
        )
        return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content=err.to_payload())

    @app.exception_handler(HTTPException)
    async def handle_http_exc(_req: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict) and "message_code" in exc.detail:
            return JSONResponse(status_code=exc.status_code, content=exc.detail, headers=exc.headers)
        err = CanonicalSimulatorError(
            http_status=exc.status_code,
            canonical_status="PERMISSION_DENIED" if exc.status_code in (401, 403) else "FAILED",
            message_code="HTTP_ERROR",
            detail=str(exc.detail),
            outcome="exception",
            error_provenance="SF-CANONICAL",
            headers=exc.headers,
        )
        return JSONResponse(status_code=exc.status_code, content=err.to_payload(), headers=exc.headers)
