"""Financial obligation / clearance-item tracker. Amounts are SYNTHETIC or EXTERNALLY_SUPPLIED references."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import blocked, conflict, not_found
from app.models import ApprovalRequest, ClearanceCase, Employment, FinancialObligation, ObligationAdjustment
from app.services import cases as C
from app.services.approvals import resolve_reviewer
from app.services.common import Principal, audit_p, new_id

RESOLUTIONS = {"RECOVERED_IN_FINAL_PAY", "PAID_IN_FINAL_PAY", "SETTLED_SEPARATELY", "WAIVED", "CONFIRMED_REFERENCE"}


def get(db: Session, p: Principal, ref: str) -> FinancialObligation:
    ob = db.execute(select(FinancialObligation).where(FinancialObligation.tenant_id == p.tenant_id,
                                                      FinancialObligation.obligation_ref == ref)).scalar_one_or_none()
    if ob is None:
        raise not_found("obligation", ref)
    return ob


def _open_case(db: Session, p: Principal, ob: FinancialObligation) -> ClearanceCase | None:
    from app.models import ClearanceCase as CC
    return db.execute(select(CC).where(CC.employment_pk == ob.employment_pk, CC.tenant_id == p.tenant_id,
                                       CC.status.notin_(tuple(C.TERMINAL))).with_for_update()).scalars().first()


def _reopen_finance_approval(db: Session, p: Principal, case: ClearanceCase) -> None:
    for a in C.approvals(db, case):
        if a.approval_type == "FINANCE_CLEARANCE" and a.status == "APPROVED":
            a.status = "SUPERSEDED"
            db.add(ApprovalRequest(id=new_id("APR"), tenant_id=case.tenant_id, case_pk=case.id,
                                   approval_type="FINANCE_CLEARANCE", required_role="FINANCE_APPROVER",
                                   status="PENDING", revision=a.revision + 1,
                                   workday_step=C.APPROVAL_STEP["FINANCE_CLEARANCE"], created_at=clock.now()))
            audit_p(db, p, "approval.reopened", case_ref=case.id, target_ref=a.id,
                    detail={"reason": "new mandatory obligation added after finance approval"})


def create(db: Session, p: Principal, case: ClearanceCase, body: dict) -> FinancialObligation:
    C.require_open(case, allow_hold=True)
    ref = body.get("obligation_ref") or new_id("OBL")
    if db.execute(select(FinancialObligation).where(FinancialObligation.tenant_id == p.tenant_id,
                                                    FinancialObligation.obligation_ref == ref)).scalar_one_or_none():
        raise conflict("OBLIGATION_EXISTS", f"Obligation '{ref}' already exists.")
    if body.get("amount") is not None and body.get("amount_basis") not in ("SYNTHETIC", "EXTERNALLY_SUPPLIED"):
        raise blocked("AMOUNT_BASIS_REQUIRED", "amount_basis must be SYNTHETIC or EXTERNALLY_SUPPLIED.")
    emp = db.get(Employment, case.employment_pk)
    ob = FinancialObligation(id=new_id("OB"), tenant_id=p.tenant_id, employment_pk=emp.id, obligation_ref=ref,
                             obligation_type=body["obligation_type"], direction=body["direction"],
                             description=body["description"], amount=body.get("amount"),
                             currency=body.get("currency") or (emp.currency if body.get("amount") is not None else None),
                             amount_basis=body.get("amount_basis") or "SYNTHETIC", mandatory=body.get("mandatory", True),
                             status="OPEN", source=body.get("source") or p.actor_id, created_at=clock.now())
    db.add(ob)
    db.flush()
    if ob.mandatory:
        _reopen_finance_approval(db, p, case)
    audit_p(db, p, "obligation.created", case_ref=case.id, target_ref=ref, new_state="OPEN",
            detail={"type": ob.obligation_type, "mandatory": ob.mandatory, "amount_basis": ob.amount_basis})
    C.recompute(db, p, case, "obligation added")
    return ob


def assign(db: Session, p: Principal, ref: str, reviewer_id: str | None) -> FinancialObligation:
    ob = get(db, p, ref)
    case = _open_case(db, p, ob)
    rv = resolve_reviewer(db, p, reviewer_id, "FINANCE_APPROVER")
    if ob.status in ("RESOLVED", "WAIVED"):
        raise conflict("OBLIGATION_CLOSED", f"Obligation is {ob.status}.")
    prev = ob.status
    ob.assigned_reviewer = rv.reviewer_id
    ob.status = "UNDER_REVIEW"
    audit_p(db, p, "obligation.assigned", case_ref=case.id if case else None, target_ref=ref, prev_state=prev,
            new_state=ob.status, detail={"reviewer_id": rv.reviewer_id})
    return ob


def adjust(db: Session, p: Principal, ref: str, reviewer_id: str | None, new_amount: Decimal, reason: str) -> FinancialObligation:
    ob = get(db, p, ref)
    case = _open_case(db, p, ob)
    rv = resolve_reviewer(db, p, reviewer_id, "FINANCE_APPROVER")
    if ob.status in ("RESOLVED", "WAIVED"):
        raise conflict("OBLIGATION_CLOSED", f"Obligation is {ob.status}; adjustments are not permitted.")
    if not (reason or "").strip():
        raise blocked("REASON_REQUIRED", "An adjustment reason is required.", http_status=400)
    db.add(ObligationAdjustment(id=new_id("ADJ"), tenant_id=p.tenant_id, obligation_pk=ob.id,
                                previous_amount=ob.amount, new_amount=new_amount, reason=reason,
                                reviewer_id=rv.reviewer_id, created_at=clock.now()))
    prev = ob.amount
    ob.amount = new_amount
    ob.amount_basis = "EXTERNALLY_SUPPLIED"
    audit_p(db, p, "obligation.adjusted", case_ref=case.id if case else None, target_ref=ref,
            prev_state=str(prev), new_state=str(new_amount), detail={"reviewer_id": rv.reviewer_id, "reason": reason})
    return ob


def resolve(db: Session, p: Principal, ref: str, reviewer_id: str | None, resolution_type: str,
            resolution_ref: str | None, comment: str | None) -> tuple[FinancialObligation, bool]:
    ob = get(db, p, ref)
    case = _open_case(db, p, ob)
    rv = resolve_reviewer(db, p, reviewer_id, "FINANCE_APPROVER")
    if resolution_type not in RESOLUTIONS:
        raise blocked("INVALID_RESOLUTION", f"resolution_type must be one of {sorted(RESOLUTIONS)}.", http_status=400)
    target = "WAIVED" if resolution_type == "WAIVED" else "RESOLVED"
    if ob.status in ("RESOLVED", "WAIVED"):
        if ob.status == target and ob.resolution_type == resolution_type:
            return ob, True
        raise conflict("OBLIGATION_CLOSED", f"Obligation already {ob.status} ({ob.resolution_type}).")
    if case is not None and case.status == C.ON_HOLD:
        C.require_open(case)
    if resolution_type != "WAIVED" and not resolution_ref:
        raise blocked("RESOLUTION_REF_REQUIRED", "resolution_ref (evidence reference) is required.", http_status=400)
    if resolution_type == "WAIVED" and not (comment or "").strip():
        raise blocked("COMMENT_REQUIRED", "A waiver requires a justification comment.", http_status=400)
    prev = ob.status
    ob.status = target
    ob.resolution_type = resolution_type
    ob.resolution_ref = resolution_ref
    ob.resolved_by = rv.reviewer_id
    ob.resolved_at = clock.now()
    audit_p(db, p, "obligation.resolved", case_ref=case.id if case else None, target_ref=ref, prev_state=prev,
            new_state=target, detail={"resolution_type": resolution_type, "resolution_ref": resolution_ref,
                                      "reviewer_id": rv.reviewer_id, "comment": comment})
    if case is not None:
        C.recompute(db, p, case, "obligation resolved")
    return ob, False
