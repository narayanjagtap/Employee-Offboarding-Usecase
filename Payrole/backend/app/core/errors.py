"""Canonical SupportFlo §11.2 error envelope and result codes."""

import uuid
from typing import Any

from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core import clock
from app.core.logging import correlation_id_var

# §11.2 result codes
COMPLETED = "COMPLETED"
ACCEPTED = "ACCEPTED"
ALREADY = "ALREADY_IN_DESIRED_STATE"
RETRYABLE = "RETRYABLE_ERROR"
DENIED = "PERMISSION_DENIED"
NOT_FOUND = "NOT_FOUND"
CONFLICT = "CONFLICT"
POLICY_BLOCKED = "POLICY_BLOCKED"
UNKNOWN = "UNKNOWN_OUTCOME"


class DomainError(Exception):
    """Business/contract error mapped to a deterministic HTTP status and §11.2 envelope."""

    def __init__(self, http_status: int, status: str, message_code: str, detail: str,
                 extra: dict[str, Any] | None = None, headers: dict[str, str] | None = None) -> None:
        super().__init__(detail)
        self.http_status = http_status
        self.status = status
        self.message_code = message_code
        self.detail = detail
        self.extra = extra or {}
        self.headers = headers or {}

    def payload(self) -> dict[str, Any]:
        body = {
            "operation_id": None,
            "status": self.status,
            "request_id": correlation_id_var.get("-"),
            "observed_at": clock.now().isoformat(),
            "message_code": self.message_code,
            "detail": self.detail,
        }
        body.update(self.extra)
        return body


def not_found(what: str, ref: str) -> DomainError:
    return DomainError(404, NOT_FOUND, f"{what.upper()}_NOT_FOUND", f"{what} '{ref}' was not found in this tenant.")


def conflict(code: str, detail: str, **extra: Any) -> DomainError:
    return DomainError(409, CONFLICT, code, detail, extra)


def blocked(code: str, detail: str, http_status: int = 422, **extra: Any) -> DomainError:
    return DomainError(http_status, POLICY_BLOCKED, code, detail, extra)


def denied(code: str, detail: str, http_status: int = 403) -> DomainError:
    return DomainError(http_status, DENIED, code, detail)


def new_request_id() -> str:
    return f"req-{uuid.uuid4().hex[:12]}"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_r: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=exc.payload(), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_r: Request, exc: RequestValidationError) -> JSONResponse:
        errs = [{"loc": ".".join(str(p) for p in e.get("loc", [])), "msg": e.get("msg")} for e in exc.errors()]
        err = DomainError(400, POLICY_BLOCKED, "INVALID_REQUEST_PAYLOAD",
                          f"Request validation failed: {errs[0]['loc']}: {errs[0]['msg']}" if errs else "Invalid request",
                          {"errors": errs})
        return JSONResponse(status_code=400, content=err.payload())

    @app.exception_handler(HTTPException)
    async def _http(_r: Request, exc: HTTPException) -> JSONResponse:
        code = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "ROUTE_NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        status = DENIED if exc.status_code in (401, 403) else (NOT_FOUND if exc.status_code == 404 else CONFLICT)
        err = DomainError(exc.status_code, status, code, str(exc.detail))
        return JSONResponse(status_code=exc.status_code, content=err.payload(), headers=getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def _unhandled(_r: Request, exc: Exception) -> JSONResponse:
        import logging
        logging.getLogger("payroll.sim").exception("Unhandled error")
        err = DomainError(500, RETRYABLE, "INTERNAL_ERROR",
                          "Unexpected simulator error; the outcome of any write is unknown - read state before retrying.")
        return JSONResponse(status_code=500, content=err.payload())
