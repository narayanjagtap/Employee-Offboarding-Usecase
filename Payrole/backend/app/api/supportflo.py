"""SupportFlo Demo V1 additive read: final-pay summary per worker (used by the portal "Final pay" screen and AE).

Final_Payment_Status / Pending_Amount for the offboarding workflow. No payroll is calculated here:
settlement_amount is the sum of non-waived payable-to-employee items (synthetic references), labelled as such;
pending_amount equals it until final pay is independently VERIFIED, then 0.
"""
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.deps import principal, read
from app.core.errors import DomainError, DENIED, NOT_FOUND
from app.models import ClearanceCase, Employment, FinancialObligation, Worker
from app.services import cases as C
from app.services.common import Principal

router = APIRouter(prefix="/v1", tags=["SupportFlo demo (additive)"])
READ = "finance.clearance.read"
PAID_PROCESSING = {"VERIFIED"}  # paid only after independent verification, never on a reported completion alone
IN_FLIGHT_PROCESSING = C.IN_FLIGHT_PROC | {"COMPLETION_REPORTED"}


def _summary(db, p: Principal, worker_id: str) -> dict:
    worker = db.execute(select(Worker).where(Worker.tenant_id == p.tenant_id, Worker.worker_id == worker_id)).scalar_one_or_none()
    if worker is None:
        raise DomainError(404, NOT_FOUND, "WORKER_NOT_FOUND", f"Worker {worker_id} not found.")
    case = db.execute(select(ClearanceCase).where(ClearanceCase.tenant_id == p.tenant_id, ClearanceCase.worker_pk == worker.id)
                      .order_by(ClearanceCase.created_at.desc())).scalars().first()
    emp = db.get(Employment, case.employment_pk) if case else db.execute(
        select(Employment).where(Employment.worker_pk == worker.id).order_by(Employment.employment_id)).scalars().first()
    payable = db.execute(select(FinancialObligation).where(
        FinancialObligation.employment_pk == emp.id, FinancialObligation.direction == "PAYABLE_TO_EMPLOYEE",
        FinancialObligation.status != "WAIVED")).scalars().all() if emp else []
    settlement = sum((Decimal(str(o.amount)) for o in payable if o.amount is not None), Decimal("0"))
    # Additive (activity 74): loans / advances / dues recoverable from the full-and-final settlement. Shown
    # alongside - pending_amount keeps its original meaning (payable items only). Items WAIVED or SETTLED_SEPARATELY
    # are not recovered from final pay.
    recoverable = db.execute(select(FinancialObligation).where(
        FinancialObligation.employment_pk == emp.id, FinancialObligation.direction == "RECOVERABLE_FROM_EMPLOYEE",
        FinancialObligation.status != "WAIVED")).scalars().all() if emp else []
    recoverable = [o for o in recoverable if o.resolution_type != "SETTLED_SEPARATELY"]
    recovery = sum((Decimal(str(o.amount)) for o in recoverable if o.amount is not None), Decimal("0"))
    proc = C.current_processing(db, case) if case else None

    if case is None:
        status, stage, can_submit, blocked = "PENDING", "NO_CLEARANCE_CASE", False, "No clearance case has been initiated."
    elif case.status == C.COMPLETED or (proc is not None and proc.status in PAID_PROCESSING):
        status, stage, can_submit, blocked = "PAID", "COMPLETED", False, None
    elif proc is not None and proc.status == "FAILED":
        status, stage, can_submit, blocked = "PENDING", "FINAL_PAY_FAILED", False, "Final pay failed; use the retry operation."
    elif proc is not None and proc.status in IN_FLIGHT_PROCESSING:
        status, stage, can_submit, blocked = "PENDING", f"FINAL_PAY_{proc.status}", False, "Final pay already submitted."
    elif case.status == C.APPROVED:
        status, stage, can_submit, blocked = "PENDING", "READY_FOR_FINAL_PAY", True, None
    else:
        status, stage, can_submit, blocked = "PENDING", f"CLEARANCE_{case.status}", False, \
            f"All clearance approvals are required first (case is {case.status})."
    return {
        "worker_id": worker.worker_id, "display_name": worker.display_name,
        "employment_id": emp.employment_id if emp else None,
        "clearance_id": case.id if case else None, "clearance_status": case.status if case else None,
        "final_payment_status": status, "payment_stage": stage,
        "settlement_amount": float(settlement),
        "pending_amount": 0.0 if status == "PAID" else float(settlement), "currency": emp.currency if emp else None,
        "amount_basis": "SYNTHETIC_REFERENCE_SUM_OF_PAYABLE_ITEMS (no payroll calculation)",
        "payable_items": [{"obligation_ref": o.obligation_ref, "description": o.description,
                           "amount": float(o.amount) if o.amount is not None else None, "status": o.status}
                          for o in payable],
        "recoverable_amount": float(recovery),
        "recoverable_items": [{"obligation_ref": o.obligation_ref, "obligation_type": o.obligation_type,
                               "description": o.description,
                               "amount": float(o.amount) if o.amount is not None else None, "status": o.status,
                               "resolution_type": o.resolution_type} for o in recoverable],
        "net_settlement_amount": float(settlement - recovery),
        "net_settlement_basis": "payable items minus recoverable items (synthetic references; negative = amount "
                                "due from the employee; no payroll calculation, no money movement)",
        "payment_transaction_id": proc.id if proc else None,
        "processing_status": proc.status if proc else None,
        "can_submit_final_pay": can_submit and _may_submit(p),
        "blocked_reason": blocked if not can_submit else (None if _may_submit(p)
                                                           else "Signed-in user is not a payroll operator."),
    }


def _may_submit(p: Principal) -> bool:
    return p.has("finance.clearance.write") or p.has("finance.final_pay.submit")


@router.get("/finance/workers/{worker_id}/final-pay-summary", operation_id="getFinalPaySummary")
def final_pay_summary(worker_id: str, p: Principal = Depends(principal)):
    if p.actor_type not in ("CLIENT", "REVIEWER"):
        raise DomainError(403, DENIED, "FORBIDDEN", "Runtime or portal principal required.")
    return read(p, READ, lambda db: _summary(db, p, worker_id))
