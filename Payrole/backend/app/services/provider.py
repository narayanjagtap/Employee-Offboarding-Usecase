"""External payroll-provider adapter boundary.

Represents a third-party payroll partner (e.g. for countries Workday Payroll does not cover natively,
such as India). The partner keeps its own records (``provider_jobs`` / provider-held payroll inputs);
the clearance engine reaches them ONLY through this adapter, so read-back verification is independent
of the callback that claims completion. This is an in-process simulated partner, not a real provider.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Employment, FaultRule, PayrollInput, ProviderJob
from app.services.common import dumps, new_id

FAULT_MODES = {
    "provider.submit": {"TIMEOUT_BEFORE_ACCEPT", "TIMEOUT_AFTER_ACCEPT", "REJECT", "HTTP_503"},
    "provider.list_inputs": {"UNAVAILABLE"},
    "provider.get_status": {"UNAVAILABLE"},
    "provider.cancel": {"UNAVAILABLE"},
    # Runtime API faults (checked before any write: no side effect; response carries Retry-After)
    "clearance.initiate": {"HTTP_503", "HTTP_429"},
    "final_pay.submit": {"HTTP_503", "HTTP_429"},
    # Outbound completion webhook delivery faults (case state is never affected)
    "webhook.outbound": {"DROP", "DUPLICATE"},
}


class ProviderUnavailable(Exception):
    pass


class ProviderTimeout(Exception):
    pass


@dataclass
class SubmitResult:
    status: str  # ACCEPTED | REJECTED
    job_ref: str | None
    reason: str | None = None


def take_fault(db: Session, tenant_id: str, operation: str, match_ref: str | None, *more_refs: str | None) -> str | None:
    """Consume one occurrence of the oldest matching rule. A rule's match_ref may equal any of the given refs
    (employment_id, and for runtime/webhook faults also clearance_id / worker_id / supportflo_case_id)."""
    refs = {x for x in (match_ref, *more_refs) if x}
    rules = db.execute(select(FaultRule).where(FaultRule.tenant_id == tenant_id, FaultRule.operation == operation,
                                               FaultRule.remaining > 0).order_by(FaultRule.created_at)).scalars()
    for r in rules:
        if not r.match_ref or r.match_ref in refs:
            r.remaining -= 1
            r.fired += 1
            return r.mode
    return None


def list_inputs(db: Session, tenant_id: str, emp: Employment) -> list[PayrollInput]:
    if take_fault(db, tenant_id, "provider.list_inputs", emp.employment_id) == "UNAVAILABLE":
        raise ProviderUnavailable("Payroll provider input listing unavailable (HTTP 503 from partner).")
    return list(db.execute(select(PayrollInput).where(PayrollInput.tenant_id == tenant_id,
                                                      PayrollInput.employment_pk == emp.id,
                                                      PayrollInput.source == "EXTERNAL_PROVIDER")
                           .order_by(PayrollInput.input_ref)).scalars())


def find_by_client_ref(db: Session, provider_code: str, client_request_ref: str) -> ProviderJob | None:
    return db.execute(select(ProviderJob).where(ProviderJob.provider_code == provider_code,
                                                ProviderJob.client_request_ref == client_request_ref)).scalar_one_or_none()


def submit(db: Session, tenant_id: str, provider_code: str, client_request_ref: str, worker_id: str,
           employment_id: str, inputs_to_stop: list[str]) -> SubmitResult:
    """Idempotent on (provider_code, client_request_ref): resubmission never creates a second job."""
    fault = take_fault(db, tenant_id, "provider.submit", employment_id)
    if fault == "TIMEOUT_BEFORE_ACCEPT":
        raise ProviderTimeout("Provider did not respond before timeout; request not received.")
    if fault == "HTTP_503":
        raise ProviderUnavailable("Provider returned HTTP 503 Service Unavailable.")
    if fault == "REJECT":
        return SubmitResult("REJECTED", None, "Provider rejected request: VALIDATION_FAILED (synthetic fault).")
    job = find_by_client_ref(db, provider_code, client_request_ref)
    if job is None:
        job = ProviderJob(id=new_id("PJ"), tenant_id=tenant_id, provider_code=provider_code,
                          job_ref=new_id("PRV-JOB"), client_request_ref=client_request_ref, worker_id=worker_id,
                          employment_id=employment_id, status="ACCEPTED", inputs_to_stop_json=dumps(inputs_to_stop),
                          updated_at=clock.now())
        db.add(job)
        db.flush()
    if fault == "TIMEOUT_AFTER_ACCEPT":
        raise ProviderTimeout("Provider accepted the request but the response was lost (timeout after dispatch).")
    return SubmitResult("ACCEPTED", job.job_ref)


def get_status(db: Session, tenant_id: str, provider_code: str, job_ref: str, employment_id: str) -> ProviderJob | None:
    if take_fault(db, tenant_id, "provider.get_status", employment_id) == "UNAVAILABLE":
        raise ProviderUnavailable("Provider status endpoint unavailable.")
    return db.execute(select(ProviderJob).where(ProviderJob.provider_code == provider_code,
                                                ProviderJob.job_ref == job_ref)).scalar_one_or_none()


def request_cancel(db: Session, tenant_id: str, job: ProviderJob) -> str:
    if take_fault(db, tenant_id, "provider.cancel", job.employment_id) == "UNAVAILABLE":
        raise ProviderUnavailable("Provider cancel endpoint unavailable.")
    if job.status in ("ACCEPTED", "PROCESSING"):
        job.status = "CANCELLED"
        job.updated_at = clock.now()
        return "CANCELLED"
    return job.status


# ---- partner-side progression (admin / scenario plane only) ----
def advance_job(job: ProviderJob, state: str, synthetic_amounts: dict | None = None,
                failure_reason: str | None = None) -> ProviderJob:
    order = {"ACCEPTED": 0, "PROCESSING": 1, "COMPLETED": 2, "FAILED": 2, "CANCELLED": 2}
    if order.get(job.status, 0) >= 2:
        raise ValueError(f"Provider job already terminal ({job.status}).")
    if state not in ("PROCESSING", "COMPLETED", "FAILED"):
        raise ValueError("state must be PROCESSING, COMPLETED or FAILED")
    job.status = state
    if state == "COMPLETED":
        job.result_reference = job.result_reference or new_id("PRV-RES")
        job.settlement_reference = job.settlement_reference or new_id("PRV-STL")
        job.synthetic_amounts_json = dumps(synthetic_amounts or {"basis": "SYNTHETIC_PROVIDER_FIXTURE"})
    if state == "FAILED":
        job.failure_reason = failure_reason or "Synthetic provider processing failure"
    job.updated_at = clock.now()
    return job
