"""Canonical runtime API (SIMULATOR_SPECIFIC; not a Workday wire protocol). SupportFlo §11.1, §12.3, §14.3."""

import json

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import func, select

from app.api import schemas as S
from app.api.deps import envelope, principal, read, write
from app.core import clock
from app.core.config import get_settings
from app.core.database import unit_of_work
from app.core.errors import DENIED, POLICY_BLOCKED, DomainError, not_found
from app.core.security import callback_signature, ct_equals
from app.models import ApprovalRequest, AuditEvent, ClearanceCase, Employment, PayrollInput, PayrollProfile, \
    ProcessingRequest, Worker
from app.services import approvals as A
from app.services import callbacks as CB
from app.services import cases as C
from app.services import final_pay as FP
from app.services import inputs as I
from app.services import obligations as O
from app.services import references as R
from app.services import verification as V
from app.services import views as VW
from app.services.auth import require_scope
from app.services.common import Principal

router = APIRouter(prefix="/v1", tags=["Finance clearance (canonical, simulator-specific)"])
READ, WRITE = "finance.clearance.read", "finance.clearance.write"
FINAL_PAY_SUBMIT = "finance.final_pay.submit"  # SupportFlo Demo V1


def _page(q, db, page: int, size: int):
    total = db.execute(select(func.count()).select_from(q.subquery())).scalar()
    return total, db.execute(q.offset((page - 1) * size).limit(size)).scalars().all()


# ------------------------------------------------------------- references
@router.get("/finance/workers/{worker_id}", operation_id="getWorker")
def get_worker(worker_id: str, p: Principal = Depends(principal)):
    return read(p, READ, lambda db: VW.worker_view(db, R.get_worker(db, p, worker_id)))


@router.get("/finance/employments/{employment_id}", operation_id="getEmployment")
def get_employment(employment_id: str, p: Principal = Depends(principal)):
    def fn(db):
        e = R.get_employment(db, p, employment_id)
        out = VW.employment_view(db, e)
        out["worker_id"] = db.get(Worker, e.worker_pk).worker_id
        pr = C.get_profile(db, p.tenant_id, e.payroll_profile_code)
        out["payroll_profile_detail"] = VW.profile_view(pr) if pr else None
        return out
    return read(p, READ, fn)


@router.get("/finance/payroll-profiles", operation_id="listPayrollProfiles")
def list_profiles(p: Principal = Depends(principal)):
    return read(p, READ, lambda db: {"items": [VW.profile_view(x) for x in db.execute(
        select(PayrollProfile).where(PayrollProfile.tenant_id == p.tenant_id).order_by(PayrollProfile.code)).scalars()]})


@router.post("/finance/hr-events", operation_id="postHrEvent", status_code=202)
def post_hr_event(body: S.HrEventIn, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()

    def fn(db):
        code, out = R.apply_hr_event(db, p, data)
        return code, envelope(out.pop("status"), out.pop("message_code"), **out)
    return write(p, "finance.hr_events.write", "hr_event.receive", request, data, fn, idem_required=False,
                 target=body.termination_ref)


# ------------------------------------------------------------- clearance cases
@router.post("/finance/clearances", operation_id="initiateClearance", status_code=201)
def initiate(body: S.InitiateClearance, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()
    if data.get("callback_url") is None:
        data.pop("callback_url", None)  # keep idempotency request hashes identical to pre-0002 requests
    if data.get("tenant_id") and data["tenant_id"] != p.tenant_slug:
        raise DomainError(403, DENIED, "TENANT_MISMATCH", "tenant_id does not match the authenticated tenant.")

    def fn(db):
        case, created = C.initiate(db, p, data)
        return (201 if created else 200), envelope("COMPLETED" if created else "ALREADY_IN_DESIRED_STATE",
                                                    "CLEARANCE_INITIATED" if created else "CLEARANCE_ALREADY_EXISTS",
                                                    execution_id=data.get("execution_id"),
                                                    clearance=VW.case_view(db, case))
    return write(p, WRITE, "clearance.initiate", request, data, fn, target=body.employment_id,
                 fault_op="clearance.initiate",
                 fault_refs=lambda db: [body.employment_id, body.worker_id, body.supportflo_case_id])


@router.get("/finance/clearances", operation_id="listClearances")
def list_clearances(p: Principal = Depends(principal), status: str | None = None, worker_id: str | None = None,
                    employment_id: str | None = None, page: int = Query(1, ge=1),
                    page_size: int = Query(25, ge=1, le=100)):
    def fn(db):
        q = select(ClearanceCase).where(ClearanceCase.tenant_id == p.tenant_id)
        if status:
            q = q.where(ClearanceCase.status == status)
        if worker_id:
            q = q.join(Worker, Worker.id == ClearanceCase.worker_pk).where(Worker.worker_id == worker_id)
        if employment_id:
            q = q.join(Employment, Employment.id == ClearanceCase.employment_pk).where(Employment.employment_id == employment_id)
        total, rows = _page(q.order_by(ClearanceCase.created_at.desc()), db, page, page_size)
        return {"items": [VW.case_summary(db, c) for c in rows], "page": page, "page_size": page_size, "total": total}
    return read(p, READ, fn)


@router.get("/finance/clearances/{clearance_id}", operation_id="getClearance")
def get_clearance(clearance_id: str, p: Principal = Depends(principal)):
    return read(p, READ, lambda db: VW.case_view(db, C.get_case(db, p, clearance_id)))


def _case_write(p, request, body, clearance_id, action, fn_case, scope=WRITE, idem=True, fault_op=None):
    data = body.model_dump() if body is not None else {}

    def fn(db):
        case = C.get_case(db, p, clearance_id, lock=True)
        return fn_case(db, case, data)

    def refs(db):
        case = db.execute(select(ClearanceCase).where(ClearanceCase.id == clearance_id,
                                                      ClearanceCase.tenant_id == p.tenant_id)).scalar_one_or_none()
        if case is None:
            return [clearance_id]
        emp = db.get(Employment, case.employment_pk)
        return [emp.employment_id, case.id, case.supportflo_case_id]
    return write(p, scope, action, request, data, fn, idem_required=idem, target=clearance_id,
                 fault_op=fault_op, fault_refs=refs if fault_op else None)


@router.post("/finance/clearances/{clearance_id}/discovery", operation_id="rerunDiscovery")
def rerun_discovery(clearance_id: str, request: Request, body: S.WriteBase | None = None,
                    p: Principal = Depends(principal)):
    def fn(db, case, data):
        C.require_open(case)
        if case.discovery_status == "COMPLETED":
            return 200, envelope("ALREADY_IN_DESIRED_STATE", "DISCOVERY_ALREADY_COMPLETE", clearance=VW.case_view(db, case))
        C.run_discovery(db, p, case)
        ok = case.discovery_status == "COMPLETED"
        return (200 if ok else 503), envelope("COMPLETED" if ok else "RETRYABLE_ERROR",
                                              "DISCOVERY_COMPLETED" if ok else "DISCOVERY_FAILED",
                                              clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "clearance.discovery", fn)


@router.post("/finance/clearances/{clearance_id}/revalidate", operation_id="revalidateClearance")
def revalidate(clearance_id: str, body: S.Revalidate, request: Request, p: Principal = Depends(principal)):
    def fn(db, case, data):
        C.revalidate(db, p, case, data["termination_version"])
        return 200, envelope("COMPLETED", "CLEARANCE_REVALIDATED", clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "clearance.revalidate", fn)


@router.post("/finance/clearances/{clearance_id}/hold", operation_id="holdClearance")
def hold(clearance_id: str, body: S.Reason, request: Request, p: Principal = Depends(principal)):
    def fn(db, case, data):
        C.hold(db, p, case, data["reason"])
        return 200, envelope("COMPLETED", "CLEARANCE_ON_HOLD", clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "clearance.hold", fn)


@router.post("/finance/clearances/{clearance_id}/resume", operation_id="resumeClearance")
def resume(clearance_id: str, request: Request, body: S.WriteBase | None = None, p: Principal = Depends(principal)):
    def fn(db, case, data):
        C.resume(db, p, case)
        return 200, envelope("COMPLETED", "CLEARANCE_RESUMED", clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "clearance.resume", fn)


@router.post("/finance/clearances/{clearance_id}/cancel", operation_id="cancelClearance")
def cancel(clearance_id: str, body: S.Reason, request: Request, p: Principal = Depends(principal)):
    def fn(db, case, data):
        already = case.status == C.CANCELLED
        C.cancel(db, p, case, data["reason"])
        return 200, envelope("ALREADY_IN_DESIRED_STATE" if already else "COMPLETED", "CLEARANCE_CANCELLED",
                             clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "clearance.cancel", fn)


# ------------------------------------------------------------- payroll inputs
@router.get("/finance/clearances/{clearance_id}/payroll-inputs", operation_id="listClearancePayrollInputs")
def list_inputs(clearance_id: str, p: Principal = Depends(principal)):
    def fn(db):
        case = C.get_case(db, p, clearance_id)
        return {"clearance_id": case.id, "discovery_status": case.discovery_status,
                "coverage": VW.loads(case.discovery_detail, {}).get("coverage", "UNKNOWN"),
                "items": VW.case_inputs(db, case) if case.discovery_status == "COMPLETED" else [],
                "note": None if case.discovery_status == "COMPLETED" else
                "Discovery incomplete: an empty list is NOT evidence that no payroll inputs exist."}
    return read(p, READ, fn)


@router.get("/finance/payroll-inputs/{input_ref}", operation_id="getPayrollInput")
def get_input(input_ref: str, p: Principal = Depends(principal)):
    def fn(db):
        inp = db.execute(select(PayrollInput).where(PayrollInput.tenant_id == p.tenant_id,
                                                    PayrollInput.input_ref == input_ref)).scalar_one_or_none()
        if inp is None:
            raise not_found("payroll_input", input_ref)
        out = VW.input_view(db, inp)
        out["employment_id"] = db.get(Employment, inp.employment_pk).employment_id
        return out
    return read(p, READ, fn)


@router.post("/finance/clearances/{clearance_id}/payroll-input-end-requests/submit", operation_id="submitInputEndRequests")
def submit_end(clearance_id: str, request: Request, body: S.WriteBase | None = None, p: Principal = Depends(principal)):
    def fn(db, case, data):
        appr, already = I.submit(db, p, case)
        return (200 if already else 202), envelope("ALREADY_IN_DESIRED_STATE" if already else "ACCEPTED",
                                                   "END_REQUESTS_ALREADY_SUBMITTED" if already else "END_REQUESTS_SUBMITTED_FOR_REVIEW",
                                                   approval=VW.approval_view(db, appr), clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "payroll_input.submit", fn)


@router.patch("/finance/clearances/{clearance_id}/payroll-input-end-requests/{request_id}", operation_id="correctInputEndRequest")
def patch_end(clearance_id: str, request_id: str, body: S.EndDatePatch, request: Request, p: Principal = Depends(principal)):
    def fn(db, case, data):
        req = I.patch(db, p, case, request_id, data["proposed_end_date"], data["reason"])
        inp = db.get(PayrollInput, req.input_pk)
        return 200, envelope("COMPLETED", "END_DATE_CORRECTED", payroll_input=VW.input_view(db, inp, req))
    return _case_write(p, request, body, clearance_id, "payroll_input.correct", fn)


# ------------------------------------------------------------- obligations
@router.get("/finance/clearances/{clearance_id}/obligations", operation_id="listObligations")
def list_obligations(clearance_id: str, p: Principal = Depends(principal)):
    def fn(db):
        case = C.get_case(db, p, clearance_id)
        return {"clearance_id": case.id, "items": [VW.obligation_view(o) for o in C.obligations(db, case)]}
    return read(p, READ, fn)


@router.post("/finance/clearances/{clearance_id}/obligations", operation_id="createObligation", status_code=201)
def create_obligation(clearance_id: str, body: S.ObligationCreate, request: Request, p: Principal = Depends(principal)):
    def fn(db, case, data):
        ob = O.create(db, p, case, data)
        return 201, envelope("COMPLETED", "OBLIGATION_CREATED", obligation=VW.obligation_view(ob))
    return _case_write(p, request, body, clearance_id, "obligation.create", fn, scope="finance.obligations.write")


@router.get("/finance/obligations/{obligation_ref}", operation_id="getObligation")
def get_obligation(obligation_ref: str, p: Principal = Depends(principal)):
    return read(p, READ, lambda db: VW.obligation_view(O.get(db, p, obligation_ref)))


@router.post("/finance/obligations/{obligation_ref}/assign", operation_id="assignObligation")
def assign_obligation(obligation_ref: str, body: S.Assign, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()
    return write(p, "finance.obligations.write", "obligation.assign", request, data, lambda db: (
        200, envelope("COMPLETED", "OBLIGATION_ASSIGNED",
                      obligation=VW.obligation_view(O.assign(db, p, obligation_ref, data.get("reviewer_id"))))),
                 target=obligation_ref)


@router.post("/finance/obligations/{obligation_ref}/adjust", operation_id="adjustObligation")
def adjust_obligation(obligation_ref: str, body: S.Adjust, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()
    return write(p, "finance.obligations.write", "obligation.adjust", request, data, lambda db: (
        200, envelope("COMPLETED", "OBLIGATION_ADJUSTED", obligation=VW.obligation_view(
            O.adjust(db, p, obligation_ref, data.get("reviewer_id"), data["new_amount"], data["reason"])))),
                 target=obligation_ref)


@router.post("/finance/obligations/{obligation_ref}/resolve", operation_id="resolveObligation")
def resolve_obligation(obligation_ref: str, body: S.Resolve, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()

    def fn(db):
        ob, already = O.resolve(db, p, obligation_ref, data.get("reviewer_id"), data["resolution_type"],
                                data.get("resolution_ref"), data.get("comment"))
        return 200, envelope("ALREADY_IN_DESIRED_STATE" if already else "COMPLETED", "OBLIGATION_RESOLVED",
                             obligation=VW.obligation_view(ob))
    return write(p, "finance.obligations.write", "obligation.resolve", request, data, fn, target=obligation_ref)


# ------------------------------------------------------------- approvals
@router.get("/finance/approvals", operation_id="listApprovals")
def list_approvals(p: Principal = Depends(principal), status: str | None = "PENDING", role: str | None = None,
                   clearance_id: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)):
    def fn(db):
        q = select(ApprovalRequest).where(ApprovalRequest.tenant_id == p.tenant_id)
        if status and status != "ALL":
            q = q.where(ApprovalRequest.status == status)
        if role:
            q = q.where(ApprovalRequest.required_role == role)
        if clearance_id:
            q = q.where(ApprovalRequest.case_pk == clearance_id)
        total, rows = _page(q.order_by(ApprovalRequest.created_at), db, page, page_size)
        return {"items": [VW.approval_view(db, a) for a in rows], "page": page, "page_size": page_size, "total": total}
    return read(p, "finance.approvals.read", fn)


@router.get("/finance/approvals/{approval_id}", operation_id="getApproval")
def get_approval(approval_id: str, p: Principal = Depends(principal)):
    return read(p, "finance.approvals.read", lambda db: VW.approval_view(db, A.get(db, p, approval_id), with_history=True))


@router.post("/finance/approvals/{approval_id}/decision", operation_id="decideApproval")
def decide(approval_id: str, body: S.Decision, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()

    def fn(db):
        a, already = A.decide(db, p, approval_id, data["decision"], data.get("reviewer_id"), data.get("comment"))
        case = db.get(ClearanceCase, a.case_pk)
        return 200, envelope("ALREADY_IN_DESIRED_STATE" if already else "COMPLETED", f"APPROVAL_{a.status}",
                             approval=VW.approval_view(db, a, with_history=True), clearance=VW.case_view(db, case))
    return write(p, None, "approval.decide", request, data, fn, target=approval_id)


@router.post("/finance/approvals/{approval_id}/resubmit", operation_id="resubmitApproval")
def resubmit(approval_id: str, body: S.Resubmit, request: Request, p: Principal = Depends(principal)):
    data = body.model_dump()

    def fn(db):
        a, already = A.resubmit(db, p, approval_id, data["comment"])
        case = db.get(ClearanceCase, a.case_pk)
        return 200, envelope("ALREADY_IN_DESIRED_STATE" if already else "COMPLETED", "APPROVAL_RESUBMITTED",
                             approval=VW.approval_view(db, a, with_history=True), clearance=VW.case_view(db, case))
    return write(p, None, "approval.resubmit", request, data, fn, target=approval_id)


# ------------------------------------------------------------- final pay / processing
@router.post("/finance/clearances/{clearance_id}/final-pay", operation_id="initiateFinalPay", status_code=202)
def final_pay(clearance_id: str, request: Request, body: S.FinalPayRequest | None = None,
              p: Principal = Depends(principal)):
    def fn(db, case, data):
        code, proc, msg = FP.initiate(db, p, case, data.get("requested_mode"))
        status = {200: "ALREADY_IN_DESIRED_STATE", 202: "ACCEPTED", 502: "RETRYABLE_ERROR", 503: "RETRYABLE_ERROR",
                  504: "UNKNOWN_OUTCOME"}[code]
        return code, envelope(status, msg, operation_id=proc.id, execution_id=data.get("execution_id"),
                              processing=VW.processing_view(db, proc), clearance=VW.case_view(db, case))
    # SupportFlo Demo V1: a portal PAYROLL_OPERATOR holds only finance.final_pay.submit (least privilege).
    scope = WRITE if p.has(WRITE) or not p.has(FINAL_PAY_SUBMIT) else FINAL_PAY_SUBMIT
    return _case_write(p, request, body or S.FinalPayRequest(), clearance_id, "final_pay.initiate", fn, scope=scope,
                       fault_op="final_pay.submit")


@router.post("/finance/clearances/{clearance_id}/final-pay/retry", operation_id="retryFinalPay", status_code=202)
def final_pay_retry(clearance_id: str, request: Request, body: S.WriteBase | None = None,
                    p: Principal = Depends(principal)):
    def fn(db, case, data):
        code, proc, msg = FP.retry(db, p, case)
        status = {202: "ACCEPTED", 502: "RETRYABLE_ERROR", 503: "RETRYABLE_ERROR", 504: "UNKNOWN_OUTCOME"}[code]
        return code, envelope(status, msg, operation_id=proc.id, processing=VW.processing_view(db, proc),
                              clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "final_pay.retry", fn)


@router.get("/finance/clearances/{clearance_id}/final-pay", operation_id="getFinalPay")
def get_final_pay(clearance_id: str, p: Principal = Depends(principal)):
    def fn(db):
        case = C.get_case(db, p, clearance_id)
        cur = C.current_processing(db, case)
        return {"clearance_id": case.id, "current": VW.processing_view(db, cur) if cur else None,
                "history": [VW.processing_view(db, x) for x in FP.list_for_case(db, case)]}
    return read(p, READ, fn)


@router.get("/operations/{operation_id}", operation_id="getOperation")
def get_operation(operation_id: str, p: Principal = Depends(principal)):
    def fn(db):
        proc = db.execute(select(ProcessingRequest).where(ProcessingRequest.id == operation_id,
                                                          ProcessingRequest.tenant_id == p.tenant_id)).scalar_one_or_none()
        if proc is None:
            raise not_found("operation", operation_id)
        result = {"VERIFIED": "COMPLETED", "FAILED": "FAILED", "UNKNOWN_OUTCOME": "UNKNOWN_OUTCOME",
                  "SUPERSEDED": "SUPERSEDED", "CANCELLED": "CANCELLED"}.get(proc.status, "ACCEPTED")
        return {"operation_id": proc.id, "clearance_id": proc.case_pk, "status": result, "state": proc.status,
                "verified": proc.status == "VERIFIED", "observed_at": clock.now().isoformat(),
                "processing": VW.processing_view(db, proc)}
    return read(p, READ, fn)


# ------------------------------------------------------------- callbacks
@router.post("/finance/callbacks/settlement", operation_id="receiveSettlementCallback", status_code=202)
async def settlement_callback(request: Request, authorization: str | None = Header(default=None),
                              x_callback_timestamp: str | None = Header(default=None),
                              x_callback_signature: str | None = Header(default=None)):
    raw = await request.body()
    return await run_in_threadpool(_callback_sync, raw, authorization, x_callback_timestamp, x_callback_signature)


def _hmac_secret(source_code: str | None) -> str | None:
    cfg = get_settings()
    return {"SIM-PAYPARTNER-IN": cfg.callback_hmac_partner_in,
            "WORKDAY-NATIVE-PAYROLL": cfg.callback_hmac_native_payroll}.get(source_code or "")


def _callback_sync(raw: bytes, authorization, ts, sig) -> JSONResponse:
    try:
        hint = json.loads(raw).get("event_id") if raw else None
    except Exception:
        hint = None
    p: Principal | None = None
    try:
        with unit_of_work() as db:
            p = R_auth(db, authorization)
        require_scope(p, "finance.callbacks.write")
        secret = _hmac_secret(p.source_code)
        if not secret or not ts or not sig:
            raise DomainError(401, DENIED, "SIGNATURE_REQUIRED", "X-Callback-Timestamp and X-Callback-Signature are required.")
        if not ts.isdigit() or abs(int(clock.real_now().timestamp()) - int(ts)) > get_settings().callback_tolerance_seconds:
            raise DomainError(401, DENIED, "SIGNATURE_EXPIRED", "Callback timestamp outside tolerance window.")
        if not ct_equals(sig, callback_signature(secret, ts, raw)):
            raise DomainError(401, DENIED, "INVALID_SIGNATURE", "Callback signature verification failed.")
        try:
            body = S.Callback.model_validate_json(raw)
        except ValidationError as exc:
            e = exc.errors()[0]
            raise DomainError(400, POLICY_BLOCKED, "INVALID_REQUEST_PAYLOAD",
                              f"Request validation failed: {'.'.join(str(x) for x in e['loc'])}: {e['msg']}")
        data = body.model_dump(mode="json")
        with unit_of_work() as db:
            code, out = CB.receive(db, p, data)
        return JSONResponse(status_code=code, content=envelope(out.pop("status"), out.pop("message_code"), **out))
    except DomainError as exc:
        with unit_of_work() as db:
            CB.record_rejection(db, p.tenant_id if p else None, (p.source_code or p.actor_id) if p else None,
                                hint, exc.message_code, exc.detail)
        raise


def R_auth(db, authorization):
    from app.services.auth import authenticate_bearer
    return authenticate_bearer(db, authorization)


@router.get("/finance/clearances/{clearance_id}/callbacks", operation_id="listCallbacks")
def list_callbacks(clearance_id: str, p: Principal = Depends(principal)):
    def fn(db):
        case = C.get_case(db, p, clearance_id)
        return {"clearance_id": case.id, "items": [VW.callback_view(e) for e in CB.list_for_case(db, case)]}
    return read(p, READ, fn)


# ------------------------------------------------------------- verification & reports
@router.post("/finance/clearances/{clearance_id}/verify", operation_id="verifyClearance")
def verify(clearance_id: str, request: Request, body: S.WriteBase | None = None, p: Principal = Depends(principal)):
    def fn(db, case, data):
        rec, already = V.run(db, p, case)
        status = "ALREADY_IN_DESIRED_STATE" if already else ("COMPLETED" if rec.outcome == "PASS" else
                                                              ("UNKNOWN_OUTCOME" if rec.outcome == "UNKNOWN" else "POLICY_BLOCKED"))
        return 200, envelope(status, f"VERIFICATION_{rec.outcome}", verification=VW.verification_view(rec),
                             clearance=VW.case_view(db, case))
    return _case_write(p, request, body, clearance_id, "clearance.verify", fn, idem=False)


@router.get("/finance/clearances/{clearance_id}/report", operation_id="getClearanceReport")
def report(clearance_id: str, p: Principal = Depends(principal)):
    return read(p, READ, lambda db: VW.clearance_report(db, C.get_case(db, p, clearance_id)))


@router.get("/finance/clearances/{clearance_id}/audit", operation_id="getClearanceAudit")
def case_audit(clearance_id: str, p: Principal = Depends(principal)):
    def fn(db):
        case = C.get_case(db, p, clearance_id)
        rows = db.execute(select(AuditEvent).where(AuditEvent.tenant_id == p.tenant_id, AuditEvent.case_ref == case.id)
                          .order_by(AuditEvent.seq)).scalars()
        return {"clearance_id": case.id, "items": [VW.audit_view(e) for e in rows]}
    return read(p, READ, fn)


@router.get("/finance/audit-events", operation_id="listAuditEvents")
def audit_events(p: Principal = Depends(principal), supportflo_case_id: str | None = None,
                 clearance_id: str | None = None, limit: int = Query(200, ge=1, le=1000)):
    """Tenant audit trail, filterable by SupportFlo case id (copied from the clearance) or clearance id."""
    def fn(db):
        q = select(AuditEvent).where(AuditEvent.tenant_id == p.tenant_id)
        if supportflo_case_id:
            q = q.where(AuditEvent.supportflo_case_id == supportflo_case_id)
        if clearance_id:
            q = q.where(AuditEvent.case_ref == clearance_id)
        rows = db.execute(q.order_by(AuditEvent.seq).limit(limit)).scalars().all()
        return {"supportflo_case_id": supportflo_case_id, "clearance_id": clearance_id,
                "items": [VW.audit_view(e) for e in rows]}
    return read(p, READ, fn)


@router.get("/finance/clearances/{clearance_id}/outbound-webhooks", operation_id="listOutboundWebhooks")
def outbound_webhooks(clearance_id: str, p: Principal = Depends(principal)):
    """Read-only delivery log of the outbound completion webhook for this case (notification only)."""
    from app.services import webhooks as WH

    def fn(db):
        case = C.get_case(db, p, clearance_id)
        return {"clearance_id": case.id, "callback_url": case.callback_url,
                "note": "Delivery outcome never changes case state; poll the clearance for the authoritative state.",
                "items": WH.list_events(db, p.tenant_id, case.id)}
    return read(p, READ, fn)


@router.get("/finance/reports/{report_name}", operation_id="getReport")
def reports(report_name: str, p: Principal = Depends(principal), delay_hours: int = Query(24, ge=1, le=720)):
    fns = {"settlement-status": lambda db: VW.settlement_status_report(db, p.tenant_id),
           "pending-approvals": lambda db: VW.pending_approvals_report(db, p.tenant_id),
           "outstanding-obligations": lambda db: VW.outstanding_obligations_report(db, p.tenant_id),
           "failed-delayed": lambda db: VW.failed_delayed_report(db, p.tenant_id, delay_hours)}
    if report_name not in fns:
        raise not_found("report", report_name)
    return read(p, "finance.reports.read", fns[report_name])
