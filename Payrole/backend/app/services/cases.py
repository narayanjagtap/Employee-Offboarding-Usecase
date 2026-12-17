"""Payroll clearance case engine: validation, discovery, explicit state machine and HR-change handling.

Case states are SIMULATOR states (not Workday statuses). Workday-native behaviour reproduced here is cited
in docs/stage01/STAGE_01_WORKDAY_PAYROLL_RESEARCH.md (End Payroll Inputs eligibility / default end date).
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import DomainError, POLICY_BLOCKED, blocked, conflict, not_found
from app.models import (ApprovalRequest, ClearanceCase, Employment, FinancialObligation, InputEndRequest,
                        PayrollInput, PayrollProfile, ProcessingRequest, Termination, Worker)
from app.services import provider
from app.services.common import Principal, audit_p, dumps, loads, new_id

# ------------------------------------------------------------------ states
INITIATED = "INITIATED"
VALIDATING = "VALIDATING"
AW_PAYROLL = "AWAITING_PAYROLL_REVIEW"
AW_FINANCE = "AWAITING_FINANCE_APPROVAL"
AW_HR = "AWAITING_HR_APPROVAL"
APPROVED = "APPROVED"
PROCESSING = "PROCESSING"
AW_EXTERNAL = "AWAITING_EXTERNAL_PAYROLL_RESULT"
AW_SETTLEMENT = "AWAITING_SETTLEMENT_COMPLETION"
COMPLETED = "COMPLETED"
REJECTED = "REJECTED"
ON_HOLD = "ON_HOLD"
FAILED = "FAILED"
CANCELLED = "CANCELLED"

PRE = {INITIATED, AW_PAYROLL, AW_FINANCE, AW_HR, APPROVED, REJECTED}
TERMINAL = {COMPLETED, CANCELLED}
ALL_STATES = PRE | {VALIDATING, PROCESSING, AW_EXTERNAL, AW_SETTLEMENT, ON_HOLD, FAILED} | TERMINAL

_EDGES: set[tuple[str, str]] = {(INITIATED, VALIDATING)}
_EDGES |= {(VALIDATING, s) for s in PRE | {ON_HOLD, CANCELLED}}
_EDGES |= {(a, b) for a in PRE for b in PRE if a != b}
_EDGES |= {(APPROVED, PROCESSING), (APPROVED, AW_EXTERNAL), (APPROVED, FAILED)}  # FAILED: provider rejected/timeout on submit
_EDGES |= {(PROCESSING, AW_SETTLEMENT), (PROCESSING, REJECTED), (PROCESSING, FAILED)}
_EDGES |= {(REJECTED, PROCESSING)}  # final-pay result re-review after payroll correction
_EDGES |= {(AW_EXTERNAL, AW_SETTLEMENT), (AW_EXTERNAL, FAILED)}
_EDGES |= {(FAILED, AW_EXTERNAL), (FAILED, PROCESSING), (FAILED, APPROVED)}
_EDGES |= {(AW_SETTLEMENT, COMPLETED), (AW_SETTLEMENT, FAILED)}
_EDGES |= {(s, ON_HOLD) for s in ALL_STATES - TERMINAL - {ON_HOLD}}
_EDGES |= {(s, CANCELLED) for s in ALL_STATES - TERMINAL}
_EDGES |= {(ON_HOLD, s) for s in PRE | {PROCESSING, AW_EXTERNAL, AW_SETTLEMENT, FAILED}}
ALLOWED_TRANSITIONS = frozenset(_EDGES)

ACTIVE_PROC = {"SUBMITTED", "ACCEPTED", "PROCESSING", "AWAITING_RESULT_REVIEW", "RESULT_DENIED",
               "AWAITING_SETTLEMENT", "COMPLETION_REPORTED", "FAILED", "UNKNOWN_OUTCOME", "VERIFIED"}
IN_FLIGHT_PROC = {"SUBMITTED", "ACCEPTED", "PROCESSING", "AWAITING_RESULT_REVIEW", "RESULT_DENIED",
                  "AWAITING_SETTLEMENT", "UNKNOWN_OUTCOME"}

APPROVAL_ROLE = {"PAYROLL_CLEARANCE": "PAYROLL_REVIEWER", "FINANCE_CLEARANCE": "FINANCE_APPROVER",
                 "HR_CLEARANCE": "HR_APPROVER", "PAYROLL_INPUT_END": "PAYROLL_REVIEWER"}
APPROVAL_STEP = {
    "PAYROLL_CLEARANCE": "Simulator payroll clearance sign-off (SupportFlo Finance/Payroll profile)",
    "FINANCE_CLEARANCE": "Simulator finance dues clearance sign-off (SupportFlo §4 Finance/Payroll)",
    "HR_CLEARANCE": "Simulator HR clearance confirmation",
    "PAYROLL_INPUT_END": "Workday End Payroll Inputs - approval step (Review End Payroll Inputs by Worker)",
    "FINAL_PAY_RESULT": "Workday On Demand Event (USA) - Review On Demand Calculation",
}


def assert_transition(old: str, new: str) -> None:
    if old != new and (old, new) not in ALLOWED_TRANSITIONS:
        raise conflict("INVALID_STATE_TRANSITION", f"Transition {old} -> {new} is not permitted.",
                       current_status=old, requested_status=new)


def set_status(db: Session, p: Principal, case: ClearanceCase, new: str, reason: str) -> None:
    old = case.status
    if old == new:
        return
    assert_transition(old, new)
    case.status = new
    case.updated_at = clock.now()
    case.row_version += 1
    audit_p(db, p, "case.state_changed", case_ref=case.id, prev_state=old, new_state=new, detail={"reason": reason})
    from app.services import webhooks  # outbound completion webhook: queued here, sent only after commit
    webhooks.on_status_change(db, case, old, new)


# ------------------------------------------------------------------ lookups
def get_case(db: Session, p: Principal, clearance_id: str, lock: bool = False) -> ClearanceCase:
    q = select(ClearanceCase).where(ClearanceCase.id == clearance_id, ClearanceCase.tenant_id == p.tenant_id)
    if lock:
        q = q.with_for_update()
    case = db.execute(q).scalar_one_or_none()
    if case is None:
        raise not_found("clearance", clearance_id)
    return case


def get_profile(db: Session, tenant_id: str, code: str | None) -> PayrollProfile | None:
    if not code:
        return None
    return db.execute(select(PayrollProfile).where(PayrollProfile.tenant_id == tenant_id,
                                                   PayrollProfile.code == code)).scalar_one_or_none()


def case_context(db: Session, case: ClearanceCase):
    return (db.get(Worker, case.worker_pk), db.get(Employment, case.employment_pk),
            db.get(Termination, case.termination_pk), get_profile(db, case.tenant_id, case.profile_code))


def approvals(db: Session, case: ClearanceCase, include_superseded: bool = False) -> list[ApprovalRequest]:
    q = select(ApprovalRequest).where(ApprovalRequest.case_pk == case.id)
    if not include_superseded:
        q = q.where(ApprovalRequest.status != "SUPERSEDED")
    return list(db.execute(q.order_by(ApprovalRequest.created_at)).scalars())


def end_requests(db: Session, case: ClearanceCase, include_superseded: bool = False) -> list[InputEndRequest]:
    q = select(InputEndRequest).where(InputEndRequest.case_pk == case.id)
    if not include_superseded:
        q = q.where(InputEndRequest.status != "SUPERSEDED")
    return list(db.execute(q.order_by(InputEndRequest.created_at)).scalars())


def obligations(db: Session, case: ClearanceCase) -> list[FinancialObligation]:
    return list(db.execute(select(FinancialObligation).where(
        FinancialObligation.tenant_id == case.tenant_id, FinancialObligation.employment_pk == case.employment_pk)
        .order_by(FinancialObligation.obligation_ref)).scalars())


def current_processing(db: Session, case: ClearanceCase) -> ProcessingRequest | None:
    return db.execute(select(ProcessingRequest).where(ProcessingRequest.case_pk == case.id,
                                                      ProcessingRequest.status.in_(ACTIVE_PROC))
                      .order_by(ProcessingRequest.created_at.desc())).scalars().first()


def required_approval_types(profile: PayrollProfile | None) -> list[str]:
    if profile is None:
        return []
    return [a for a in profile.required_approvals.split(",") if a]


# ------------------------------------------------------------------ derived state
def compute_status(db: Session, case: ClearanceCase) -> str:
    if case.status in TERMINAL:
        return case.status
    if case.hold_reason:
        return ON_HOLD
    proc = current_processing(db, case)
    if proc is not None:
        return {"AWAITING_RESULT_REVIEW": PROCESSING, "RESULT_DENIED": REJECTED, "AWAITING_SETTLEMENT": AW_SETTLEMENT,
                "COMPLETION_REPORTED": AW_SETTLEMENT, "SUBMITTED": AW_EXTERNAL, "ACCEPTED": AW_EXTERNAL,
                "PROCESSING": AW_EXTERNAL, "FAILED": FAILED, "UNKNOWN_OUTCOME": FAILED,
                "VERIFIED": AW_SETTLEMENT}[proc.status]
    if case.discovery_status != "COMPLETED":
        return INITIATED
    appr = approvals(db, case)
    reqs = end_requests(db, case)
    if any(a.status == "REJECTED" for a in appr) or any(r.status == "REJECTED" for r in reqs):
        return REJECTED
    by_type = {a.approval_type: a for a in appr}
    native_pending = any(r.handling == "NATIVE_END_PAYROLL_INPUTS" and r.status not in ("APPLIED",) for r in reqs)
    _, _, _, profile = case_context(db, case)
    needed = required_approval_types(profile)

    def pending(t: str) -> bool:
        return t in needed and (by_type.get(t) is None or by_type[t].status != "APPROVED")

    if native_pending or pending("PAYROLL_CLEARANCE"):
        return AW_PAYROLL
    if pending("FINANCE_CLEARANCE"):
        return AW_FINANCE
    if pending("HR_CLEARANCE"):
        return AW_HR
    return APPROVED


def recompute(db: Session, p: Principal, case: ClearanceCase, reason: str) -> str:
    target = compute_status(db, case)
    if target != case.status:
        if case.status == ON_HOLD or target == ON_HOLD or (case.status, target) in ALLOWED_TRANSITIONS:
            set_status(db, p, case, target, reason)
        else:  # route via an allowed path only; never jump silently
            assert_transition(case.status, target)
    case.updated_at = clock.now()
    return case.status


# ------------------------------------------------------------------ validation / initiation
def resolve_context(db: Session, p: Principal, worker_id: str, employment_id: str, authority_ref: str,
                    termination_ref: str | None, termination_version: int | None):
    worker = db.execute(select(Worker).where(Worker.tenant_id == p.tenant_id, Worker.worker_id == worker_id)).scalar_one_or_none()
    if worker is None:
        raise not_found("worker", worker_id)
    emp = db.execute(select(Employment).where(Employment.tenant_id == p.tenant_id,
                                              Employment.employment_id == employment_id)).scalar_one_or_none()
    if emp is None:
        raise not_found("employment", employment_id)
    if emp.worker_pk != worker.id:
        raise blocked("EMPLOYMENT_WORKER_MISMATCH",
                      f"Employment '{employment_id}' does not belong to worker '{worker_id}'.")
    term = db.execute(select(Termination).where(Termination.tenant_id == p.tenant_id,
                                                Termination.employment_pk == emp.id,
                                                Termination.authority_ref == authority_ref)).scalar_one_or_none()
    if term is None:
        raise blocked("TERMINATION_AUTHORITY_INVALID",
                      "No termination with this authority_ref exists for the employment.", http_status=422)
    if termination_ref and termination_ref != term.termination_ref:
        raise blocked("TERMINATION_REFERENCE_MISMATCH", "termination_ref does not match the authority_ref.")
    if term.status != "APPROVED":
        raise blocked("TERMINATION_NOT_APPROVED", f"Termination is {term.status}; clearance cannot start.",
                      http_status=409, termination_status=term.status)
    if termination_version is not None and termination_version != term.version:
        raise conflict("STALE_TERMINATION_VERSION",
                       f"Termination version {termination_version} is stale; current version is {term.version}.",
                       current_version=term.version)
    return worker, emp, term


def initiate(db: Session, p: Principal, body: dict) -> tuple[ClearanceCase, bool]:
    worker, emp, term = resolve_context(db, p, body["worker_id"], body["employment_id"], body["authority_ref"],
                                        body.get("termination_ref"), body.get("termination_version"))
    existing = db.execute(select(ClearanceCase).where(ClearanceCase.tenant_id == p.tenant_id,
                                                      ClearanceCase.termination_pk == term.id)).scalar_one_or_none()
    if existing is not None:
        if existing.status in TERMINAL:
            raise conflict("CLEARANCE_ALREADY_CLOSED",
                           f"Clearance {existing.id} for this termination is already {existing.status}.",
                           clearance_id=existing.id)
        return existing, False
    profile = get_profile(db, p.tenant_id, emp.payroll_profile_code)
    if profile is None or profile.country != emp.country:
        audit_p(db, p, "clearance.initiate", target_ref=emp.employment_id, result="REJECTED",
                error_code="PAYROLL_PROFILE_NOT_CONFIGURED")
        raise blocked("PAYROLL_PROFILE_NOT_CONFIGURED",
                      f"No payroll profile is configured for country '{emp.country}' on this employment; the "
                      "simulator will not invent payroll behaviour for an unconfigured country.",
                      country=emp.country)
    case = ClearanceCase(id=new_id("FCL"), tenant_id=p.tenant_id, worker_pk=worker.id, employment_pk=emp.id,
                         termination_pk=term.id, termination_version=term.version, profile_code=profile.code,
                         payroll_model=profile.payroll_model, status=INITIATED, created_by=p.actor_id,
                         supportflo_case_id=body.get("supportflo_case_id"), execution_id=body.get("execution_id"),
                         callback_url=body.get("callback_url"), created_at=clock.now(), updated_at=clock.now())
    db.add(case)
    db.flush()
    audit_p(db, p, "clearance.initiated", case_ref=case.id, target_ref=emp.employment_id, new_state=INITIATED,
            detail={"termination_ref": term.termination_ref, "termination_version": term.version,
                    "profile": profile.code, "callback_url_registered": bool(case.callback_url)})
    set_status(db, p, case, VALIDATING, "context validated: worker, employment, approved termination, profile")
    run_discovery(db, p, case)
    return case, True


# ------------------------------------------------------------------ discovery
def proposed_end_date(profile: PayrollProfile, emp: Employment, term: Termination) -> date:
    if profile.end_date_rule == "TERMINATION_DATE":
        return term.termination_date
    # Workday default (VERIFIED): later of pay-through date and end date of last completed period
    return max(term.pay_through_date, emp.last_completed_period_end)


def is_eligible(inp: PayrollInput, emp: Employment, term: Termination) -> tuple[bool, str]:
    """Workday End Payroll Inputs eligibility (VERIFIED): ongoing input that started on/before the
    termination date and extends past the current period end."""
    if inp.input_type != "ONGOING":
        return False, "One-time input: not ended by End Payroll Inputs"
    if inp.start_date > term.termination_date:
        return False, "Starts after termination date"
    if inp.end_date is not None and inp.end_date <= emp.current_period_end:
        return False, "Already ends on/before current period end"
    return True, "Ongoing input started on/before termination date and extends past current period end"


def run_discovery(db: Session, p: Principal, case: ClearanceCase) -> None:
    worker, emp, term, profile = case_context(db, case)
    native = list(db.execute(select(PayrollInput).where(PayrollInput.tenant_id == case.tenant_id,
                                                        PayrollInput.employment_pk == emp.id,
                                                        PayrollInput.source == "WORKDAY_NATIVE")).scalars())
    external: list[PayrollInput] = []
    if profile.payroll_model == "EXTERNAL_PARTNER":
        try:
            external = provider.list_inputs(db, case.tenant_id, emp)
        except provider.ProviderUnavailable as exc:
            case.discovery_status = "FAILED"
            case.discovery_detail = dumps({"error": str(exc), "coverage": "INCOMPLETE",
                                           "note": "Failed discovery is not evidence that no records exist."})
            audit_p(db, p, "clearance.discovery", case_ref=case.id, result="ERROR", error_code="DISCOVERY_FAILED",
                    detail={"error": str(exc)})
            recompute(db, p, case, "discovery failed")
            return
    existing = {r.input_pk: r for r in end_requests(db, case)}
    end_date = proposed_end_date(profile, emp, term)
    created = 0
    for inp in native + external:
        ok, why = is_eligible(inp, emp, term)
        prior = existing.get(inp.id)
        ended_here = prior is not None and prior.status == "APPLIED"
        if not ok and not ended_here:
            continue
        if prior is not None and prior.termination_version == case.termination_version:
            continue
        if prior is not None:
            if ended_here and inp.end_date == end_date:
                prior.termination_version = case.termination_version  # still correct for new version
                continue
            prior.status = "SUPERSEDED"
            prior.updated_at = clock.now()
        handling = "NATIVE_END_PAYROLL_INPUTS" if inp.source == "WORKDAY_NATIVE" else "EXTERNAL_PROVIDER"
        if handling == "NATIVE_END_PAYROLL_INPUTS" and not profile.native_end_inputs:
            continue
        status = "PROPOSED" if handling == "NATIVE_END_PAYROLL_INPUTS" else "EXTERNAL_PENDING"
        req = InputEndRequest(id=new_id("PIE"), tenant_id=case.tenant_id, case_pk=case.id, input_pk=inp.id,
                              handling=handling, proposed_end_date=end_date, status=status,
                              eligibility_reason=why if ok else "Correction of end date after termination change",
                              termination_version=case.termination_version, created_at=clock.now(),
                              updated_at=clock.now())
        db.add(req)
        created += 1
        if handling == "NATIVE_END_PAYROLL_INPUTS" and profile.end_inputs_autocomplete:
            from app.services.inputs import apply_end
            db.flush()
            apply_end(db, p, case, req, autocompleted=True)
    db.flush()
    for ob in obligations(db, case):
        pass  # obligations are scoped to the employment; nothing is copied - read live
    current = {a.approval_type for a in approvals(db, case)}
    for t in required_approval_types(profile):
        if t not in current:
            db.add(ApprovalRequest(id=new_id("APR"), tenant_id=case.tenant_id, case_pk=case.id, approval_type=t,
                                   required_role=APPROVAL_ROLE[t], status="PENDING", workday_step=APPROVAL_STEP[t],
                                   created_at=clock.now()))
    case.discovery_status = "COMPLETED"
    case.discovery_detail = dumps({"native_inputs": len(native), "external_inputs": len(external),
                                   "end_requests_created": created, "proposed_end_date": end_date.isoformat(),
                                   "obligations": len(obligations(db, case)), "coverage": "COMPLETE",
                                   "observed_at": clock.now().isoformat()})
    db.flush()
    audit_p(db, p, "clearance.discovery", case_ref=case.id, detail=loads(case.discovery_detail))
    recompute(db, p, case, "discovery completed")


# ------------------------------------------------------------------ holds, revalidation, cancellation
def add_residual(case: ClearanceCase, action: str) -> None:
    items = loads(case.residual_actions_json, [])
    if action not in items:
        items.append(action)
    case.residual_actions_json = dumps(items)


def supersede_open_work(db: Session, case: ClearanceCase, include_applied: bool = False) -> None:
    for a in approvals(db, case):
        if a.status in ("PENDING", "INFO_REQUESTED", "REJECTED") or (include_applied and a.status == "APPROVED"):
            a.status = "SUPERSEDED"
    for r in end_requests(db, case):
        if r.status in ("PROPOSED", "SUBMITTED", "INFO_REQUESTED", "REJECTED", "EXTERNAL_PENDING"):
            r.status = "SUPERSEDED"
            r.updated_at = clock.now()


def on_termination_changed(db: Session, p: Principal, term: Termination) -> list[str]:
    affected = []
    for case in db.execute(select(ClearanceCase).where(ClearanceCase.termination_pk == term.id)).scalars():
        affected.append(case.id)
        if case.status in TERMINAL:
            add_residual(case, f"POST_{case.status}_TERMINATION_CHANGE_V{term.version}: manual payroll review required")
            audit_p(db, p, "case.termination_changed_after_close", case_ref=case.id)
            continue
        case.revalidation_required = True
        case.hold_reason = "TERMINATION_CHANGED"
        supersede_open_work(db, case)
        recompute(db, p, case, f"termination changed to version {term.version}; revalidation required")
    return affected


def on_termination_rescinded(db: Session, p: Principal, term: Termination) -> list[str]:
    affected = []
    for case in db.execute(select(ClearanceCase).where(ClearanceCase.termination_pk == term.id)).scalars():
        affected.append(case.id)
        if case.status in TERMINAL:
            add_residual(case, "TERMINATION_RESCINDED_AFTER_CLOSE: settlement already recorded; manual correction required")
            audit_p(db, p, "case.rescinded_after_close", case_ref=case.id)
            continue
        proc = current_processing(db, case)
        supersede_open_work(db, case)
        for r in end_requests(db, case):
            if r.status == "APPLIED":
                r.status = "REVERSAL_REQUIRED"
                add_residual(case, f"REINSTATE_PAYROLL_INPUT:{r.input_pk} requires separately approved restoration")
        if proc is not None and proc.status in IN_FLIGHT_PROC | {"COMPLETION_REPORTED"}:
            case.hold_reason = "TERMINATION_RESCINDED_IN_FLIGHT"
            if proc.mode == "EXTERNAL_PROVIDER" and proc.external_ref:
                from app.models import ProviderJob
                job = db.execute(select(ProviderJob).where(ProviderJob.job_ref == proc.external_ref)).scalar_one_or_none()
                if job is not None:
                    try:
                        outcome = provider.request_cancel(db, case.tenant_id, job)
                        add_residual(case, f"PROVIDER_CANCEL_REQUESTED:{job.job_ref}:{outcome}")
                    except provider.ProviderUnavailable:
                        add_residual(case, f"PROVIDER_CANCEL_FAILED:{job.job_ref}: outcome unknown")
            elif proc.status == "AWAITING_RESULT_REVIEW":
                add_residual(case, "ON_DEMAND_PAYMENT_CANNOT_BE_CANCELLED_UNTIL_REVIEW_COMPLETES (Workday rule)")
            recompute(db, p, case, "termination rescinded while payroll processing in flight")
        else:
            if proc is not None:
                proc.status = "CANCELLED"
            case.cancel_reason = "TERMINATION_RESCINDED"
            case.hold_reason = None
            set_status(db, p, case, CANCELLED, "termination rescinded; open work cancelled, completed effects recorded")
    return affected


def revalidate(db: Session, p: Principal, case: ClearanceCase, termination_version: int) -> ClearanceCase:
    _, emp, term, _ = case_context(db, case)
    if case.status in TERMINAL:
        raise conflict("CASE_CLOSED", f"Clearance is {case.status}.")
    if not case.revalidation_required:
        raise conflict("REVALIDATION_NOT_REQUIRED", "Case does not require revalidation.")
    if term.status != "APPROVED":
        raise conflict("TERMINATION_NOT_APPROVED", f"Termination is {term.status}.")
    if termination_version != term.version:
        raise conflict("STALE_TERMINATION_VERSION", f"Current termination version is {term.version}.",
                       current_version=term.version)
    proc = current_processing(db, case)
    if proc is not None and proc.status != "VERIFIED":
        proc.status = "SUPERSEDED"
        add_residual(case, f"PROCESSING_SUPERSEDED:{proc.id} (created for termination v{proc.termination_version})")
    supersede_open_work(db, case, include_applied=True)
    old_version = case.termination_version
    case.termination_version = term.version
    case.revalidation_required = False
    case.hold_reason = None
    audit_p(db, p, "case.revalidated", case_ref=case.id, detail={"from_version": old_version, "to_version": term.version})
    set_status(db, p, case, INITIATED, "revalidated against new termination version; rediscovery")
    run_discovery(db, p, case)
    return case


def hold(db: Session, p: Principal, case: ClearanceCase, reason: str) -> None:
    if case.status in TERMINAL:
        raise conflict("CASE_CLOSED", f"Clearance is {case.status}.")
    if case.hold_reason:
        return
    case.hold_reason = f"MANUAL:{reason[:200]}"
    recompute(db, p, case, "manual hold")


def resume(db: Session, p: Principal, case: ClearanceCase) -> None:
    if not case.hold_reason:
        return
    if not case.hold_reason.startswith("MANUAL:"):
        raise conflict("HOLD_NOT_MANUAL", f"Hold '{case.hold_reason}' must be resolved via revalidation or cancellation.")
    case.hold_reason = None
    recompute(db, p, case, "manual hold released")


def cancel(db: Session, p: Principal, case: ClearanceCase, reason: str) -> None:
    _, _, term, _ = case_context(db, case)
    if case.status == CANCELLED:
        return
    if case.status == COMPLETED:
        raise conflict("CASE_CLOSED", "Completed clearance cannot be cancelled.")
    if term.status != "RESCINDED":
        raise blocked("CANCEL_REQUIRES_RESCINDED_TERMINATION",
                      "Clearance can only be cancelled when the authoritative termination is rescinded.", http_status=409)
    proc = current_processing(db, case)
    if proc is not None and proc.status in IN_FLIGHT_PROC:
        raise conflict("IN_FLIGHT_OUTCOME_UNKNOWN",
                       f"Payroll processing {proc.id} is {proc.status}; its outcome must be known before cancelling.")
    if proc is not None and proc.status in ("COMPLETION_REPORTED", "VERIFIED"):
        add_residual(case, f"SETTLEMENT_REPORTED_BEFORE_CANCEL:{proc.id}: recovery requires separate approval")
    case.cancel_reason = reason[:250]
    case.hold_reason = None
    set_status(db, p, case, CANCELLED, f"cancelled: {reason}")


def require_open(case: ClearanceCase, allow_hold: bool = False) -> None:
    if case.status in TERMINAL:
        raise conflict("CASE_CLOSED", f"Clearance is {case.status}.", current_status=case.status)
    if case.status == ON_HOLD and not allow_hold:
        raise DomainError(409, POLICY_BLOCKED, "CASE_ON_HOLD",
                          f"Clearance is on hold ({case.hold_reason}); revalidate or resume first.",
                          {"current_status": case.status, "hold_reason": case.hold_reason})
