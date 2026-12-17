"""Approval engine: role-checked, attributable, non-bypassable decisions with history."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import DENIED, DomainError, blocked, conflict, not_found
from app.models import (ApprovalDecision, ApprovalRequest, ClearanceCase, PayResult, ProcessingRequest, Reviewer,
                        Termination, Worker)
from app.services import cases as C
from app.services.common import Principal, audit_p, new_id

DECISIONS = {"APPROVE": "APPROVED", "REJECT": "REJECTED", "REQUEST_INFO": "INFO_REQUESTED"}


def get(db: Session, p: Principal, approval_id: str) -> ApprovalRequest:
    a = db.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id,
                                                 ApprovalRequest.tenant_id == p.tenant_id)).scalar_one_or_none()
    if a is None:
        raise not_found("approval", approval_id)
    return a


def resolve_reviewer(db: Session, p: Principal, reviewer_id: str | None, role: str) -> Reviewer:
    if p.actor_type == "REVIEWER":
        if reviewer_id and reviewer_id != p.reviewer_id:
            raise DomainError(403, DENIED, "REVIEWER_IDENTITY_MISMATCH", "Signed-in reviewer cannot act as another reviewer.")
        reviewer_id = p.reviewer_id
    elif not p.has("finance.approvals.decide"):
        raise DomainError(403, DENIED, "INSUFFICIENT_SCOPE", "Token lacks required scope 'finance.approvals.decide'.")
    if not reviewer_id:
        raise blocked("REVIEWER_REQUIRED", "reviewer_id is required to attribute the decision.", http_status=400)
    rv = db.execute(select(Reviewer).where(Reviewer.tenant_id == p.tenant_id, Reviewer.reviewer_id == reviewer_id,
                                           Reviewer.active.is_(True))).scalar_one_or_none()
    if rv is None:
        raise DomainError(403, DENIED, "REVIEWER_NOT_AUTHORISED", f"Reviewer '{reviewer_id}' is not registered in this tenant.")
    if role not in rv.roles.split(","):
        raise DomainError(403, DENIED, "REVIEWER_ROLE_REQUIRED", f"Reviewer '{reviewer_id}' lacks role {role}.")
    return rv


def _record(db: Session, p: Principal, a: ApprovalRequest, decision: str, actor: str, role: str, comment: str) -> None:
    db.add(ApprovalDecision(id=new_id("APD"), tenant_id=a.tenant_id, approval_pk=a.id, decision=decision,
                            actor_id=actor, actor_role=role, via_client=p.actor_id, comment=comment or "",
                            decided_at=clock.now()))


def _check_preconditions(db: Session, case: ClearanceCase, a: ApprovalRequest) -> None:
    if a.approval_type == "PAYROLL_CLEARANCE":
        if case.discovery_status != "COMPLETED":
            raise conflict("APPROVAL_PRECONDITION_UNMET", "Payroll discovery is incomplete.")
        open_reqs = [r.id for r in C.end_requests(db, case)
                     if r.handling == "NATIVE_END_PAYROLL_INPUTS" and r.status != "APPLIED"]
        if open_reqs:
            raise conflict("APPROVAL_PRECONDITION_UNMET",
                           "Eligible payroll inputs have not been ended yet.", open_end_requests=open_reqs)
    elif a.approval_type == "FINANCE_CLEARANCE":
        open_obs = [o.obligation_ref for o in C.obligations(db, case)
                    if o.mandatory and o.status not in ("RESOLVED", "WAIVED")]
        if open_obs:
            raise conflict("OUTSTANDING_OBLIGATIONS", "Mandatory financial obligations are unresolved.",
                           outstanding_obligations=open_obs)
    elif a.approval_type == "HR_CLEARANCE":
        term = db.get(Termination, case.termination_pk)
        if term.status != "APPROVED" or term.version != case.termination_version:
            raise conflict("APPROVAL_PRECONDITION_UNMET", "Termination context is not current.")


def _proc_for(db: Session, a: ApprovalRequest) -> ProcessingRequest:
    return db.get(ProcessingRequest, a.subject_ref)


def _apply_effects(db: Session, p: Principal, case: ClearanceCase, a: ApprovalRequest, decision: str) -> None:
    from app.services.inputs import apply_end
    if a.approval_type == "PAYROLL_INPUT_END":
        for r in C.end_requests(db, case):
            if r.approval_pk == a.id and r.status in ("SUBMITTED",):
                if decision == "APPROVE":
                    apply_end(db, p, case, r)
                else:
                    r.status = DECISIONS[decision]
                    r.updated_at = clock.now()
    elif a.approval_type == "FINAL_PAY_RESULT":
        proc = _proc_for(db, a)
        res = db.get(PayResult, proc.pay_result_pk)
        if decision == "APPROVE":
            # Workday On Demand (VERIFIED): approve -> pay result status Completed; payroll still does settlement.
            res.status = "COMPLETED"
            proc.status = "AWAITING_SETTLEMENT"
            for r in db.execute(select(PayResult).where(PayResult.employment_pk == res.employment_pk,
                                                        PayResult.status == "REQUIRES_RECALCULATION")).scalars():
                r.status = "RECALCULATED"  # retro differences included in on-demand result (simulator rule)
        elif decision == "REJECT":
            res.status = "IN_PROGRESS"  # Workday: deny -> result stays In Progress with comment for payroll
            proc.status = "RESULT_DENIED"
        else:
            proc.status = "RESULT_DENIED"
        proc.updated_at = clock.now()
        res.updated_at = clock.now()


def decide(db: Session, p: Principal, approval_id: str, decision: str, reviewer_id: str | None,
           comment: str | None) -> tuple[ApprovalRequest, bool]:
    if decision not in DECISIONS:
        raise blocked("INVALID_DECISION", "decision must be APPROVE, REJECT or REQUEST_INFO.", http_status=400)
    a = get(db, p, approval_id)
    case = C.get_case(db, p, a.case_pk, lock=True)
    rv = resolve_reviewer(db, p, reviewer_id, a.required_role)
    worker = db.get(Worker, case.worker_pk)
    if rv.worker_ref and rv.worker_ref == worker.worker_id:
        raise DomainError(403, DENIED, "SELF_APPROVAL_FORBIDDEN", "A reviewer cannot decide their own clearance.")
    target = DECISIONS[decision]
    if a.status == "SUPERSEDED":
        raise conflict("APPROVAL_SUPERSEDED", "This approval was superseded by a newer revision.")
    if a.status in ("APPROVED", "REJECTED"):
        if a.status == target:
            return a, True
        raise conflict("APPROVAL_ALREADY_DECIDED", f"Approval already {a.status}; a decision cannot be reversed.",
                       current_status=a.status)
    if a.status == "INFO_REQUESTED":
        if target == "INFO_REQUESTED":
            return a, True
        raise conflict("AWAITING_RESUBMISSION", "Information was requested; the item must be resubmitted first.")
    C.require_open(case)
    if decision in ("REJECT", "REQUEST_INFO") and not (comment or "").strip():
        raise blocked("COMMENT_REQUIRED", "A comment is required to reject or request information.", http_status=400)
    if decision == "APPROVE":
        _check_preconditions(db, case, a)
    prev = a.status
    _apply_effects(db, p, case, a, decision)
    a.status = target
    a.decided_at = clock.now()
    _record(db, p, a, decision, rv.reviewer_id, a.required_role, comment or "")
    audit_p(db, p, "approval.decided", case_ref=case.id, target_ref=a.id, prev_state=prev, new_state=target,
            detail={"type": a.approval_type, "reviewer_id": rv.reviewer_id, "role": a.required_role,
                    "revision": a.revision})
    C.recompute(db, p, case, f"{a.approval_type} {target}")
    return a, False


def resubmit(db: Session, p: Principal, approval_id: str, comment: str) -> tuple[ApprovalRequest, bool]:
    a = get(db, p, approval_id)
    case = C.get_case(db, p, a.case_pk, lock=True)
    if p.actor_type != "REVIEWER" and not p.has("finance.clearance.write"):
        raise DomainError(403, DENIED, "INSUFFICIENT_SCOPE", "Token lacks required scope 'finance.clearance.write'.")
    if a.status == "PENDING":
        return a, True
    if a.status not in ("REJECTED", "INFO_REQUESTED"):
        raise conflict("RESUBMIT_NOT_ALLOWED", f"Approval is {a.status}; only REJECTED or INFO_REQUESTED items can be resubmitted.")
    C.require_open(case)
    if not (comment or "").strip():
        raise blocked("COMMENT_REQUIRED", "Describe the correction made before resubmitting.", http_status=400)
    if a.approval_type == "PAYROLL_INPUT_END":
        for r in C.end_requests(db, case):
            if r.approval_pk == a.id and r.status in ("REJECTED", "INFO_REQUESTED"):
                r.status = "SUBMITTED"
                r.updated_at = clock.now()
    if a.approval_type == "FINAL_PAY_RESULT":
        proc = _proc_for(db, a)
        if proc.status == "RESULT_DENIED":
            proc.status = "AWAITING_RESULT_REVIEW"
    prev = a.status
    a.status = "PENDING"
    a.revision += 1
    a.decided_at = None
    _record(db, p, a, "RESUBMIT", p.reviewer_id or p.actor_id, "SUBMITTER", comment)
    audit_p(db, p, "approval.resubmitted", case_ref=case.id, target_ref=a.id, prev_state=prev, new_state="PENDING",
            detail={"revision": a.revision})
    C.recompute(db, p, case, f"{a.approval_type} resubmitted")
    return a, False


def history(db: Session, a: ApprovalRequest) -> list[ApprovalDecision]:
    return list(db.execute(select(ApprovalDecision).where(ApprovalDecision.approval_pk == a.id)
                           .order_by(ApprovalDecision.decided_at)).scalars())
