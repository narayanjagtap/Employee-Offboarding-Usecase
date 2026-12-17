"""Workday End Payroll Inputs representation (native profiles) and external-input tracking."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import blocked, conflict, not_found
from app.models import ApprovalRequest, ClearanceCase, InputEndRequest, PayResult, PayrollInput
from app.services import cases as C
from app.services.common import Principal, audit_p, new_id


def get_request(db: Session, case: ClearanceCase, req_id: str) -> InputEndRequest:
    req = db.execute(select(InputEndRequest).where(InputEndRequest.id == req_id,
                                                   InputEndRequest.case_pk == case.id)).scalar_one_or_none()
    if req is None:
        raise not_found("payroll_input_end_request", req_id)
    return req


def apply_end(db: Session, p: Principal, case: ClearanceCase, req: InputEndRequest, autocompleted: bool = False) -> None:
    inp = db.get(PayrollInput, req.input_pk)
    prev = inp.end_date
    inp.end_date = req.proposed_end_date
    inp.status = "ENDED"
    req.status = "APPLIED"
    req.updated_at = clock.now()
    # Workday (VERIFIED): after End Payroll Inputs completes, pay results are set to Requires Re-calculation.
    flagged = []
    for res in db.execute(select(PayResult).where(PayResult.employment_pk == inp.employment_pk,
                                                  PayResult.result_type == "REGULAR",
                                                  PayResult.status.in_(("COMPLETED", "IN_PROGRESS")),
                                                  PayResult.period_end > req.proposed_end_date)).scalars():
        res.status = "REQUIRES_RECALCULATION"
        res.updated_at = clock.now()
        flagged.append(res.result_ref)
    audit_p(db, p, "payroll_input.end_applied", case_ref=case.id, target_ref=inp.input_ref,
            prev_state=str(prev), new_state=req.proposed_end_date.isoformat(),
            detail={"autocompleted": autocompleted, "results_requiring_recalculation": flagged})


def submit(db: Session, p: Principal, case: ClearanceCase) -> tuple[ApprovalRequest, bool]:
    C.require_open(case)
    if case.discovery_status != "COMPLETED":
        raise conflict("DISCOVERY_INCOMPLETE", "Payroll discovery has not completed; cannot submit input end requests.")
    reqs = C.end_requests(db, case)
    proposed = [r for r in reqs if r.handling == "NATIVE_END_PAYROLL_INPUTS" and r.status == "PROPOSED"]
    if not proposed:
        submitted = [r for r in reqs if r.status in ("SUBMITTED", "APPLIED") and r.approval_pk]
        if submitted:
            return db.get(ApprovalRequest, submitted[-1].approval_pk), True
        raise conflict("NOTHING_TO_SUBMIT", "No proposed native payroll input end requests exist for this case.")
    appr = ApprovalRequest(id=new_id("APR"), tenant_id=case.tenant_id, case_pk=case.id,
                           approval_type="PAYROLL_INPUT_END", required_role="PAYROLL_REVIEWER", status="PENDING",
                           subject_ref=",".join(r.id for r in proposed), workday_step=C.APPROVAL_STEP["PAYROLL_INPUT_END"],
                           created_at=clock.now())
    db.add(appr)
    db.flush()
    for r in proposed:
        r.status = "SUBMITTED"
        r.approval_pk = appr.id
        r.updated_at = clock.now()
    audit_p(db, p, "payroll_input.end_submitted", case_ref=case.id, target_ref=appr.id,
            detail={"requests": [r.id for r in proposed]})
    C.recompute(db, p, case, "payroll input end requests submitted for review")
    return appr, False


def patch(db: Session, p: Principal, case: ClearanceCase, req_id: str, new_date: date, reason: str) -> InputEndRequest:
    C.require_open(case)
    req = get_request(db, case, req_id)
    if req.handling != "NATIVE_END_PAYROLL_INPUTS":
        raise blocked("EXTERNAL_INPUT_NOT_EDITABLE",
                      "External provider inputs are ended by the provider, not by the Workday End Payroll Inputs process.")
    if req.status not in ("PROPOSED", "REJECTED", "INFO_REQUESTED"):
        raise conflict("END_REQUEST_NOT_EDITABLE", f"End request is {req.status}; only PROPOSED, REJECTED or "
                       "INFO_REQUESTED requests can be corrected.", current_status=req.status)
    inp = db.get(PayrollInput, req.input_pk)
    if new_date < inp.start_date:
        raise blocked("END_DATE_BEFORE_START", "Proposed end date precedes the payroll input start date.")
    old = req.proposed_end_date
    req.proposed_end_date = new_date
    req.updated_at = clock.now()
    audit_p(db, p, "payroll_input.end_date_corrected", case_ref=case.id, target_ref=req.id,
            prev_state=old.isoformat(), new_state=new_date.isoformat(), detail={"reason": reason})
    return req
