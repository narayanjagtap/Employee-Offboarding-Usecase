"""Final-pay / external payroll processing initiation, tracking and safe retry.

NATIVE_ON_DEMAND represents Workday's USA On Demand Event (termination subprocess) - VERIFIED behaviour:
termination date must be within the current processing period; an off-cycle calculation runs and the
result is reviewed (Review On Demand Calculation); approve -> Completed, deny -> stays In Progress.
The calculation itself is NOT performed: a pre-configured SYNTHETIC result is attached.

EXTERNAL_PROVIDER sends the request to the configured partner adapter; Workday does not calculate it.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import blocked, conflict
from app.models import ApprovalRequest, ClearanceCase, PayResult, ProcessingRequest
from app.services import cases as C
from app.services import provider
from app.services.common import Principal, audit_p, loads, new_id

NATIVE_SOURCE = "WORKDAY-NATIVE-PAYROLL"


def initiate(db: Session, p: Principal, case: ClearanceCase, requested_mode: str | None) -> tuple[int, ProcessingRequest, str]:
    worker, emp, term, profile = C.case_context(db, case)
    existing = C.current_processing(db, case)
    if existing is not None:
        return 200, existing, "ALREADY_IN_DESIRED_STATE"
    modes = [m for m in profile.final_pay_modes.split(",") if m]
    mode = requested_mode or (modes[0] if modes else None)
    if mode is None or mode not in modes:
        audit_p(db, p, "final_pay.initiate", case_ref=case.id, result="REJECTED", error_code="CAPABILITY_UNAVAILABLE",
                detail={"requested_mode": requested_mode, "available_modes": modes})
        raise blocked("CAPABILITY_UNAVAILABLE",
                      f"Final-pay mode '{requested_mode}' is not available for payroll profile {profile.code} "
                      f"({profile.country}, {profile.payroll_model}). No outcome was invented.",
                      available_modes=modes, payroll_profile=profile.code)
    C.require_open(case)
    if case.status != C.APPROVED:
        raise conflict("INVALID_STATE_TRANSITION",
                       f"Final pay requires all clearance approvals; case is {case.status}.", current_status=case.status)
    if term.status != "APPROVED" or term.version != case.termination_version:
        raise conflict("STALE_TERMINATION_VERSION", "Termination changed; revalidate before processing.")
    proc = ProcessingRequest(id=new_id("FPO"), tenant_id=case.tenant_id, case_pk=case.id, mode=mode,
                             source_code=NATIVE_SOURCE if mode == "NATIVE_ON_DEMAND" else profile.provider_code,
                             status="SUBMITTED", termination_version=case.termination_version,
                             created_at=clock.now(), updated_at=clock.now())
    db.add(proc)
    db.flush()
    if mode == "NATIVE_ON_DEMAND":
        if not (emp.current_period_start <= term.termination_date <= emp.current_period_end):
            raise blocked("ON_DEMAND_PERIOD_RULE",
                          "Workday On Demand Event requires the termination date to fall within the current "
                          f"processing period ({emp.current_period_start}..{emp.current_period_end}).",
                          http_status=422)
        fx = loads(emp.synthetic_final_pay_json, {})
        res = PayResult(id=new_id("PR"), tenant_id=case.tenant_id, employment_pk=emp.id, result_ref=new_id("ODR"),
                        result_type="ON_DEMAND", period_start=emp.current_period_start,
                        period_end=emp.current_period_end, status="IN_PROGRESS",
                        gross_amount=fx.get("gross", 0), net_amount=fx.get("net", 0), currency=emp.currency,
                        amount_basis="SYNTHETIC_FIXTURE", updated_at=clock.now())
        db.add(res)
        db.flush()
        proc.pay_result_pk = res.id
        proc.result_reference = res.result_ref
        proc.status = "AWAITING_RESULT_REVIEW"
        db.add(ApprovalRequest(id=new_id("APR"), tenant_id=case.tenant_id, case_pk=case.id,
                               approval_type="FINAL_PAY_RESULT", required_role=profile.final_pay_review_role,
                               status="PENDING", subject_ref=proc.id, workday_step=C.APPROVAL_STEP["FINAL_PAY_RESULT"],
                               created_at=clock.now()))
        code, msg = 202, "ON_DEMAND_RESULT_AWAITING_REVIEW"
    else:
        code, msg = _submit_external(db, case, proc, worker.worker_id, emp.employment_id)
    audit_p(db, p, "final_pay.initiated", case_ref=case.id, target_ref=proc.id, new_state=proc.status,
            detail={"mode": mode, "message_code": msg, "external_ref": proc.external_ref})
    C.recompute(db, p, case, f"final pay {mode} -> {proc.status}")
    return code, proc, msg


def _external_inputs(db: Session, case: ClearanceCase) -> list[str]:
    from app.models import PayrollInput
    return [db.get(PayrollInput, r.input_pk).input_ref for r in C.end_requests(db, case)
            if r.handling == "EXTERNAL_PROVIDER" and r.status == "EXTERNAL_PENDING"]


def _submit_external(db: Session, case: ClearanceCase, proc: ProcessingRequest, worker_id: str,
                     employment_id: str) -> tuple[int, str]:
    try:
        res = provider.submit(db, case.tenant_id, proc.source_code, proc.id, worker_id, employment_id,
                              _external_inputs(db, case))
    except provider.ProviderTimeout as exc:
        proc.status = "UNKNOWN_OUTCOME"
        proc.failure_reason = str(exc)
        return 504, "PROVIDER_TIMEOUT_OUTCOME_UNKNOWN"
    except provider.ProviderUnavailable as exc:
        proc.status = "FAILED"
        proc.failure_reason = str(exc)
        return 503, "PROVIDER_UNAVAILABLE_RETRYABLE"
    if res.status == "REJECTED":
        proc.status = "FAILED"
        proc.failure_reason = res.reason
        return 502, "PROVIDER_REJECTED"
    proc.status = "ACCEPTED"
    proc.external_ref = res.job_ref
    proc.failure_reason = None
    proc.updated_at = clock.now()
    return 202, "PROVIDER_ACCEPTED_AWAITING_RESULT"


def retry(db: Session, p: Principal, case: ClearanceCase) -> tuple[int, ProcessingRequest, str]:
    C.require_open(case)
    worker, emp, term, profile = C.case_context(db, case)
    proc = C.current_processing(db, case)
    if proc is None or proc.status not in ("FAILED", "UNKNOWN_OUTCOME"):
        raise conflict("RETRY_NOT_APPLICABLE", "Retry is only allowed for FAILED or UNKNOWN_OUTCOME processing.",
                       processing_status=proc.status if proc else None)
    if proc.mode != "EXTERNAL_PROVIDER":
        raise conflict("RETRY_NOT_APPLICABLE", "Native processing failures require payroll correction, not retry.")
    if term.status != "APPROVED" or term.version != proc.termination_version:
        raise conflict("STALE_TERMINATION_VERSION", "Termination changed; revalidate instead of retrying.")
    prev = proc.status
    if prev == "UNKNOWN_OUTCOME":
        # Verify before replay: the provider may already hold the job (timeout after dispatch).
        try:
            job = provider.find_by_client_ref(db, proc.source_code, proc.id)
        except provider.ProviderUnavailable:
            job = None
        if job is not None:
            proc.status = {"ACCEPTED": "ACCEPTED", "PROCESSING": "PROCESSING"}.get(job.status, proc.status)
            proc.external_ref = job.job_ref
            proc.failure_reason = None
            if job.status == "COMPLETED":
                proc.status = "PROCESSING"  # completion must still arrive by authenticated callback
            audit_p(db, p, "final_pay.reconciled", case_ref=case.id, target_ref=proc.id, prev_state=prev,
                    new_state=proc.status, detail={"provider_job": job.job_ref, "duplicate_submission": False})
            C.recompute(db, p, case, "reconciled existing provider job after timeout")
            return 202, proc, "RECONCILED_EXISTING_PROVIDER_JOB"
    proc.attempt += 1
    code, msg = _submit_external(db, case, proc, worker.worker_id, emp.employment_id)
    audit_p(db, p, "final_pay.retried", case_ref=case.id, target_ref=proc.id, prev_state=prev, new_state=proc.status,
            detail={"attempt": proc.attempt, "message_code": msg})
    C.recompute(db, p, case, f"final pay retry -> {proc.status}")
    return code, proc, msg


def list_for_case(db: Session, case: ClearanceCase) -> list[ProcessingRequest]:
    return list(db.execute(select(ProcessingRequest).where(ProcessingRequest.case_pk == case.id)
                           .order_by(ProcessingRequest.created_at)).scalars())
