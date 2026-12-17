"""Deterministic Section 14.5 fault-injection evaluator and pre-flight applier."""

from dataclasses import dataclass

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database as core_database
from app.core.errors import CanonicalSimulatorError
from app.models.foundation import FaultRule


ALLOWED_FAULT_MODES: tuple[str, ...] = (
    "HTTP_429",
    "HTTP_503",
    "HTTP_500",
    "CONFLICT",
    "PERMISSION_DENIED",
    "DELAY_PROPAGATION",
    "SUCCESS_NO_MUTATION",
    "TIMEOUT_AFTER_MUTATION",
)


@dataclass(frozen=True)
class ConsumedFault:
    """Committed fault rule outcome ready to apply to the current request."""

    fault_mode: str
    retry_after_seconds: int | None
    delay_seconds: int | None


def consume_matching_fault(
    db: Session,
    tenant_id: str,
    operation_name: str,
    target_account_id: str | None = None,
) -> FaultRule | None:
    """Increment occurrence hit count and return active fault rule if occurrence matches."""
    stmt = (
        select(FaultRule)
        .where(
            FaultRule.tenant_id == tenant_id,
            FaultRule.operation_name == operation_name,
            FaultRule.is_active.is_(True),
        )
        .order_by(FaultRule.rule_id.asc())
    )
    rules = list(db.scalars(stmt))
    for rule in rules:
        if rule.target_account_id is not None and rule.target_account_id != target_account_id:
            continue
        rule.trigger_count += 1
        if rule.trigger_count == rule.occurrence_no:
            return rule
    return None


def evaluate_and_consume_fault(
    tenant_id: str,
    operation_name: str,
    target_account_id: str | None = None,
) -> ConsumedFault | None:
    """Atomically record fault rule hit and raise pre-execution HTTP faults if configured."""

    def _check(db: Session) -> ConsumedFault | None:
        matched = consume_matching_fault(
            db,
            tenant_id=tenant_id,
            operation_name=operation_name,
            target_account_id=target_account_id,
        )
        if matched is None:
            return None
        return ConsumedFault(
            fault_mode=matched.fault_mode,
            retry_after_seconds=matched.retry_after_seconds,
            delay_seconds=matched.delay_seconds,
        )

    consumed = core_database.run_in_immediate_tx(core_database.SessionLocal, _check)
    if consumed is None:
        return None

    mode = consumed.fault_mode
    if mode == "HTTP_429":
        retry_after = consumed.retry_after_seconds if consumed.retry_after_seconds is not None else 5
        raise CanonicalSimulatorError(
            http_status=status.HTTP_429_TOO_MANY_REQUESTS,
            canonical_status="RETRYABLE_ERROR",
            message_code="FAULT_INJECTED_RATE_LIMIT",
            detail="Simulated HTTP 429 rate-limit fault injected.",
            error_provenance="SIM-FAULT",
            headers={"Retry-After": str(retry_after)},
        )
    if mode == "HTTP_503":
        raise CanonicalSimulatorError(
            http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
            canonical_status="RETRYABLE_ERROR",
            message_code="FAULT_INJECTED_UNAVAILABLE",
            detail="Simulated transient HTTP 503 unavailability injected.",
            error_provenance="SIM-FAULT",
        )
    if mode == "HTTP_500":
        raise CanonicalSimulatorError(
            http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            canonical_status="RETRYABLE_ERROR",
            message_code="FAULT_INJECTED_INTERNAL_ERROR",
            detail="Simulated HTTP 500 server error injected.",
            error_provenance="SIM-FAULT",
        )
    if mode == "PERMISSION_DENIED":
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="FAULT_INJECTED_PERMISSION_DENIED",
            detail="Simulated Authorization_RequestDenied: insufficient privileges to complete the operation (no change made).",
            error_provenance="SIM-FAULT",
        )
    if mode == "CONFLICT":
        raise CanonicalSimulatorError(
            http_status=status.HTTP_409_CONFLICT,
            canonical_status="CONFLICT",
            message_code="FAULT_INJECTED_CONCURRENCY_CONFLICT",
            detail="Simulated Directory_ConcurrencyViolation synthetic fault.",
            error_provenance="SIM-FAULT",
        )
    return consumed
