"""Atomic SQLite BEGIN IMMEDIATE operation orchestration, idempotency, faults, and /v1/operations/{id}."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable
import uuid

from fastapi import status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database as core_database
from app.core.clock import get_scenario_now
from app.core.errors import CanonicalSimulatorError
from app.core.faults import ConsumedFault, evaluate_and_consume_fault
from app.core.logging import correlation_id_var
from app.core.security import sha256_canonical_json
from app.domains.audit_service import record_operation_audit
from app.models.operations import IdempotencyRecord, Operation
from app.schemas.auth import TenantContext
from app.schemas.operations import ExecutionEnvelopeRequest, OperationResponseEnvelope


@dataclass
class MutationOutcome:
    """Structured result returned by a domain handler inside BEGIN IMMEDIATE."""

    http_status: int
    envelope: OperationResponseEnvelope
    target_account_id: str | None = None
    effective_at: datetime | None = None
    skip_operation_insert: bool = False


DomainHandler = Callable[[Session, datetime, str, int], MutationOutcome]


def _default_req_id() -> str:
    return correlation_id_var.get() or "req-local"


def execute_idempotent_operation(
    *,
    ctx: TenantContext,
    operation_name: str,
    http_method: str,
    route_path: str,
    request_model: ExecutionEnvelopeRequest,
    target_account_hint: str | None,
    domain_handler: DomainHandler,
) -> JSONResponse:
    """Run fault evaluation, idempotent replay, BEGIN IMMEDIATE mutation, and response serialization."""
    if request_model.tenant_id is not None and request_model.tenant_id != ctx.tenant_id:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_403_FORBIDDEN,
            canonical_status="PERMISSION_DENIED",
            message_code="CROSS_TENANT_FORBIDDEN",
            detail="Supplied tenant_id does not match authenticated token tenant context.",
            execution_id=request_model.execution_id,
        )

    payload_dict = request_model.model_dump(mode="json")
    request_hash = sha256_canonical_json(payload_dict)

    # First check idempotency before consuming fault occurrence counts on pure replays!
    with core_database.SessionLocal() as read_db:
        existing_idem = read_db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.tenant_id == ctx.tenant_id,
                IdempotencyRecord.idempotency_key == request_model.idempotency_key,
                IdempotencyRecord.http_method == http_method,
                IdempotencyRecord.route_path == route_path,
            )
        )
        if existing_idem is not None:
            if existing_idem.request_hash != request_hash:
                raise CanonicalSimulatorError(
                    http_status=status.HTTP_409_CONFLICT,
                    canonical_status="CONFLICT",
                    message_code="IDEMPOTENCY_KEY_CONFLICT",
                    detail="Idempotency key was reused with a different request payload.",
                    execution_id=request_model.execution_id,
                    error_provenance="SF-CANONICAL",
                )
            return JSONResponse(status_code=existing_idem.response_status_code, content=existing_idem.response_body)

    consumed: ConsumedFault | None = evaluate_and_consume_fault(
        tenant_id=ctx.tenant_id,
        operation_name=operation_name,
        target_account_id=target_account_hint,
    )

    delay_seconds = 0
    if consumed and consumed.fault_mode == "DELAY_PROPAGATION":
        delay_seconds = consumed.delay_seconds if consumed.delay_seconds is not None else 300

    op_id = f"op-{uuid.uuid4().hex[:16]}"

    def _tx(db: Session) -> tuple[int, dict]:
        existing = db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.tenant_id == ctx.tenant_id,
                IdempotencyRecord.idempotency_key == request_model.idempotency_key,
                IdempotencyRecord.http_method == http_method,
                IdempotencyRecord.route_path == route_path,
            )
        )
        if existing is not None:
            if existing.request_hash != request_hash:
                raise CanonicalSimulatorError(
                    http_status=status.HTTP_409_CONFLICT,
                    canonical_status="CONFLICT",
                    message_code="IDEMPOTENCY_KEY_CONFLICT",
                    detail="Idempotency key was reused with a different request payload.",
                    execution_id=request_model.execution_id,
                    error_provenance="SF-CANONICAL",
                )
            return existing.response_status_code, existing.response_body

        scenario_now = get_scenario_now(db, ctx.tenant_id)

        if consumed and consumed.fault_mode == "SUCCESS_NO_MUTATION":
            env = OperationResponseEnvelope(
                execution_id=request_model.execution_id,
                operation_id=op_id,
                status="COMPLETED",
                outcome="none",
                request_id=_default_req_id(),
                observed_at=scenario_now,
                message_code="SIMULATED_SUCCESS_NO_MUTATION",
                detail="Fault injection returned COMPLETED without mutating Entra state (detectable via independent GET).",
                error_provenance="SIM-FAULT",
                limitations=[],
            )
            body_json = env.model_dump(mode="json")
            op_row = Operation(
                operation_id=op_id,
                tenant_id=ctx.tenant_id,
                execution_id=request_model.execution_id,
                case_id=request_model.case_id,
                task_id=request_model.task_id,
                target_account_id=target_account_hint,
                operation_type=operation_name,
                status="COMPLETED",
                outcome="none",
                message_code=env.message_code,
                detail=env.detail,
                error_provenance=env.error_provenance,
                limitations=[],
                created_at=scenario_now,
                completed_at=scenario_now,
                observed_at=scenario_now,
            )
            db.add(op_row)
            db.flush()
            idem_row = IdempotencyRecord(
                tenant_id=ctx.tenant_id,
                operation_id=op_id,
                idempotency_key=request_model.idempotency_key,
                http_method=http_method,
                route_path=route_path,
                request_hash=request_hash,
                response_status_code=200,
                response_body=body_json,
            )
            db.add(idem_row)
            db.flush()
            return 200, body_json

        # Insert parent Operation row BEFORE domain_handler so child FKs (watermarks, exceptions) succeed.
        op_row = Operation(
            operation_id=op_id,
            tenant_id=ctx.tenant_id,
            execution_id=request_model.execution_id,
            case_id=request_model.case_id,
            task_id=request_model.task_id,
            target_account_id=target_account_hint,
            operation_type=operation_name,
            status="RUNNING",
            outcome="none",
            message_code="IN_PROGRESS",
            created_at=scenario_now,
            observed_at=scenario_now,
        )
        db.add(op_row)
        db.flush()

        outcome = domain_handler(db, scenario_now, op_id, delay_seconds)
        env = outcome.envelope
        body_json = env.model_dump(mode="json")

        op_row.target_account_id = outcome.target_account_id
        op_row.status = env.status
        op_row.outcome = env.outcome
        op_row.message_code = env.message_code
        op_row.detail = env.detail
        op_row.error_provenance = env.error_provenance
        op_row.error_payload = body_json if outcome.http_status >= 400 else None
        op_row.limitations = env.limitations
        op_row.effective_at = outcome.effective_at
        op_row.completed_at = None if env.status == "ACCEPTED" else scenario_now
        op_row.observed_at = scenario_now
        db.flush()

        record_operation_audit(
            db,
            tenant_id=ctx.tenant_id,
            actor_client_id=ctx.client_id,
            case_id=request_model.case_id,
            execution_id=env.execution_id,
            request_id=env.request_id,
            operation_id=env.operation_id,
            operation_name=operation_name,
            target_id=outcome.target_account_id or (target_account_hint or "unknown"),
            result_status=env.status,
            result_reason=env.detail or env.message_code,
            policy_decision_ref=request_model.policy_decision_ref,
            error_provenance=env.error_provenance,
            scenario_timestamp=scenario_now,
        )

        idem_row = IdempotencyRecord(
            tenant_id=ctx.tenant_id,
            operation_id=env.operation_id,
            idempotency_key=request_model.idempotency_key,
            http_method=http_method,
            route_path=route_path,
            request_hash=request_hash,
            response_status_code=outcome.http_status,
            response_body=body_json,
        )
        db.add(idem_row)
        db.flush()
        return outcome.http_status, body_json

    http_code, resp_body = core_database.run_in_immediate_tx(core_database.SessionLocal, _tx)

    if consumed and consumed.fault_mode == "TIMEOUT_AFTER_MUTATION":
        raise CanonicalSimulatorError(
            http_status=status.HTTP_504_GATEWAY_TIMEOUT,
            canonical_status="UNKNOWN_OUTCOME",
            message_code="SIMULATED_TIMEOUT_AFTER_MUTATION",
            detail="Simulated gateway timeout after state commit; retry safely using same idempotency_key.",
            outcome="unknown",
            error_provenance="SIM-FAULT",
            execution_id=request_model.execution_id,
            operation_id=op_id,
        )

    return JSONResponse(status_code=http_code, content=resp_body)


def get_operation_status_for_tenant(
    db: Session,
    ctx: TenantContext,
    operation_id: str,
) -> OperationResponseEnvelope:
    """Retrieve canonical operation status, transitioning ACCEPTED -> COMPLETED once effective_at passes."""
    op_row = db.scalar(
        select(Operation).where(
            Operation.tenant_id == ctx.tenant_id,
            Operation.operation_id == operation_id,
        )
    )
    if op_row is None:
        raise CanonicalSimulatorError(
            http_status=status.HTTP_404_NOT_FOUND,
            canonical_status="NOT_FOUND",
            message_code="OPERATION_NOT_FOUND",
            detail=f"Operation '{operation_id}' was not found in tenant context.",
            error_provenance="SF-CANONICAL",
        )

    scenario_now = get_scenario_now(db, ctx.tenant_id)
    effective_status = op_row.status
    msg_code = op_row.message_code
    if op_row.status == "ACCEPTED" and op_row.effective_at is not None and scenario_now >= op_row.effective_at:
        effective_status = "COMPLETED"
        if msg_code.endswith("_ACCEPTED"):
            msg_code = msg_code.replace("_ACCEPTED", "_COMPLETED")

    return OperationResponseEnvelope(
        execution_id=op_row.execution_id,
        operation_id=op_row.operation_id,
        status=effective_status,  # type: ignore[arg-type]
        outcome=op_row.outcome,  # type: ignore[arg-type]
        request_id=_default_req_id(),
        observed_at=scenario_now,
        message_code=msg_code,
        detail=op_row.detail,
        error_provenance=op_row.error_provenance,
        exception_record_id=(op_row.error_payload or {}).get("exception_record_id"),
        limitations=list(op_row.limitations or []),
    )
