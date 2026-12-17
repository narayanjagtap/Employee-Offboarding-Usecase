"""Domain error type rendered per surface (Workday REST model, simulator model or SOAP fault)."""
from typing import Any


class DomainError(Exception):
    """Business/validation error raised by services.

    code      Workday code where evidenced (S22, A219 ...) or SIM-* simulator code.
    status    HTTP status for REST surfaces.
    kind      'validation' | 'auth' | 'permission' | 'not_found' | 'conflict' | 'processing' | 'unavailable' | 'rate'
    """

    def __init__(self, code: str, message: str, status: int = 400, *, kind: str = "validation", field: str | None = None,
                 xpath: str | None = None, result_code: str | None = None, detail: str | None = None,
                 headers: dict[str, str] | None = None, extra: dict[str, Any] | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.kind = code, message, status, kind
        self.field, self.xpath, self.detail, self.headers, self.extra = field, xpath, detail, headers or {}, extra or {}
        self.result_code = result_code or {
            400: "POLICY_BLOCKED", 401: "PERMISSION_DENIED", 403: "PERMISSION_DENIED", 404: "NOT_FOUND",
            409: "CONFLICT", 422: "CONFLICT", 429: "RETRYABLE_ERROR", 500: "RETRYABLE_ERROR", 503: "RETRYABLE_ERROR",
            504: "UNKNOWN_OUTCOME"}.get(status, "POLICY_BLOCKED")


def not_found(what: str, field: str | None = None) -> DomainError:
    return DomainError("SIM-NOT-FOUND", f"{what} not found or not visible.", 404, kind="not_found", field=field)


def conflict(code: str, message: str, field: str | None = None) -> DomainError:
    return DomainError(code, message, 409, kind="conflict", field=field)


def validation(code: str, message: str, field: str | None = None, xpath: str | None = None) -> DomainError:
    return DomainError(code, message, 400, kind="validation", field=field, xpath=xpath)


def forbidden(code: str, message: str) -> DomainError:
    return DomainError(code, message, 403, kind="permission")
