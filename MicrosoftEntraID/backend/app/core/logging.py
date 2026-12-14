"""Structured JSON logging and strict credential/token/PII redaction."""

import contextvars
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")

_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"\bsimtok_[A-Za-z0-9_\-]+"), "simtok_[REDACTED]"),
    (re.compile(r"\bsimsec_[A-Za-z0-9_\-]+"), "simsec_[REDACTED]"),
    (re.compile(r'("?(?:client_secret|access_token|secret|X-Admin-Api-Key|X-QA-Oracle-Key)"?\s*[:=]\s*"?)([^"\s,&}]+)', re.IGNORECASE), r"\1[REDACTED]"),
)


def redact_sensitive_text(message: str, extra_secrets: tuple[str, ...] = ()) -> str:
    """Scrub Bearer tokens, synthetic secrets, and configured keys from strings."""
    cleaned = message
    for pattern, repl in _REDACTION_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    for secret in extra_secrets:
        if secret and len(secret) >= 8 and secret in cleaned:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


class RedactingJsonFormatter(logging.Formatter):
    """Emit structured JSON log records with automatic secret scrubbing."""

    def __init__(self, admin_key: str = "", qa_key: str = "") -> None:
        super().__init__()
        self._extra_secrets = tuple(s for s in (admin_key, qa_key) if s)

    def format(self, record: logging.LogRecord) -> str:
        msg = redact_sensitive_text(record.getMessage(), self._extra_secrets)
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": correlation_id_var.get("-"),
            "message": msg,
        }
        if record.exc_info:
            payload["exception"] = redact_sensitive_text(self.formatException(record.exc_info), self._extra_secrets)
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str = "INFO", admin_key: str = "", qa_key: str = "") -> None:
    """Install structured redacting logging on root and uvicorn loggers."""
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingJsonFormatter(admin_key=admin_key, qa_key=qa_key))

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level.upper())

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.addHandler(handler)
        lg.propagate = False
