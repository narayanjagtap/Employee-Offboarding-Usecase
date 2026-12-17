"""Read models: case status, clearance report and aggregate reports (all computed from persisted state)."""

from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.models import (ApprovalRequest, AuditEvent, CallbackEvent, ClearanceCase, Employment, FinancialObligation,
                        InputEndRequest, PayResult, PayrollInput, PayrollProfile, ProcessingRequest, Tenant,
                        Termination, Worker)
from app.services import approvals as A
from app.services import cases as C
from app.services import callbacks as CB
from app.services import final_pay as FP
from app.services import verification as V
from app.services.common import SYNTHETIC_NOTICE, loads

FINANCE_STATE = {C.INITIATED: "OPEN", C.VALIDATING: "OPEN", C.AW_PAYROLL: "PENDING_APPROVAL",
                 C.AW_FINANCE: "PENDING_APPROVAL", C.AW_HR: "PENDING_APPROVAL", C.APPROVED: "PENDING_SETTLEMENT",
                 C.PROCESSING: "PENDING_SETTLEMENT", C.AW_EXTERNAL: "PENDING_SETTLEMENT",
                 C.AW_SETTLEMENT: "PENDING_SETTLEMENT", C.COMPLETED: "CLEARED", C.REJECTED: "EXCEPTION",
                 C.FAILED: "EXCEPTION", C.ON_HOLD: "EXCEPTION", C.CANCELLED: "CANCELLED"}


def iso(v: Any) -> Any:
    return v.isoformat() if v is not None and hasattr(v, "isoformat") else v


def money(v: Any) -> Any:
    return None if v is None else float(v)


def employment_view(db: Session, e: Employment) -> dict:
    terms = db.execute(select(Termination).where(Termination.employment_pk == e.id)).scalars().all()
    return {"employment_id": e.employment_id, "country": e.country, "payroll_profile": e.payroll_profile_code,
            "status": e.status, "pay_group": e.pay_group, "currency": e.currency,
            "current_period": {"start": iso(e.current_period_start), "end": iso(e.current_period_end)},
            "last_completed_period_end": iso(e.last_completed_period_end),
            "terminations": [termination_view(t) for t in terms]}


def termination_view(t: Termination) -> dict:
    return {"termination_ref": t.termination_ref, "authority_ref": t.authority_ref, "version": t.version,
            "status": t.status, "termination_type": t.termination_type, "termination_date": iso(t.termination_date),
            "last_day_of_work": iso(t.last_day_of_work), "pay_through_date": iso(t.pay_through_date),
            "updated_at": iso(t.updated_at)}


def worker_view(db: Session, w: Worker) -> dict:
    from app.services.references import employments_of
    return {"worker_id": w.worker_id, "display_name": w.display_name, "department": w.department,
            "manager_ref": w.manager_ref, "is_synthetic": w.is_synthetic,
            "employments": [employment_view(db, e) for e in employments_of(db, w)]}


def profile_view(pr: PayrollProfile) -> dict:
    return {"code": pr.code, "country": pr.country, "payroll_model": pr.payroll_model,
            "provider_code": pr.provider_code, "native_end_payroll_inputs": pr.native_end_inputs,
            "end_inputs_autocomplete": pr.end_inputs_autocomplete, "end_date_rule": pr.end_date_rule,
            "final_pay_modes": [m for m in pr.final_pay_modes.split(",") if m],
            "required_approvals": [a for a in pr.required_approvals.split(",") if a],
            "final_pay_review_role": pr.final_pay_review_role, "notes": pr.notes, "evidence": pr.evidence}


def approval_view(db: Session, a: ApprovalRequest, with_history: bool = False) -> dict:
    case = db.get(ClearanceCase, a.case_pk)
    worker = db.get(Worker, case.worker_pk)
    emp = db.get(Employment, case.employment_pk)
    out = {"approval_id": a.id, "clearance_id": a.case_pk, "worker_id": worker.worker_id,
           "employment_id": emp.employment_id, "approval_type": a.approval_type, "required_role": a.required_role,
           "status": a.status, "revision": a.revision, "subject_ref": a.subject_ref, "workday_step": a.workday_step,
           "created_at": iso(a.created_at), "decided_at": iso(a.decided_at)}
    hist = A.history(db, a)
    if hist:
        last = hist[-1]
        out["last_decision"] = {"decision": last.decision, "actor_id": last.actor_id, "role": last.actor_role,
                                "comment": last.comment, "decided_at": iso(last.decided_at)}
    if with_history:
        out["history"] = [{"decision": h.decision, "actor_id": h.actor_id, "role": h.actor_role,
                           "via_client": h.via_client, "comment": h.comment, "decided_at": iso(h.decided_at)} for h in hist]
    return out


def input_view(db: Session, inp: PayrollInput, req: InputEndRequest | None = None) -> dict:
    out = {"input_ref": inp.input_ref, "source": inp.source, "input_type": inp.input_type,
           "pay_component": inp.pay_component, "category": inp.category, "amount": money(inp.amount),
           "currency": inp.currency, "amount_basis": inp.amount_basis, "start_date": iso(inp.start_date),
           "end_date": iso(inp.end_date), "status": inp.status}
    if req is not None:
        out["end_request"] = {"request_id": req.id, "handling": req.handling, "status": req.status,
                              "proposed_end_date": iso(req.proposed_end_date), "approval_id": req.approval_pk,
                              "eligibility_reason": req.eligibility_reason,
                              "termination_version": req.termination_version}
    return out


def case_inputs(db: Session, case: ClearanceCase) -> list[dict]:
    reqs = {r.input_pk: r for r in C.end_requests(db, case)}
    inputs = db.execute(select(PayrollInput).where(PayrollInput.employment_pk == case.employment_pk)
                        .order_by(PayrollInput.input_ref)).scalars().all()
    out = []
    for inp in inputs:
        v = input_view(db, inp, reqs.get(inp.id))
        if inp.id not in reqs:
            emp, term = db.get(Employment, case.employment_pk), db.get(Termination, case.termination_pk)
            v["end_request"] = None
            v["not_ended_reason"] = C.is_eligible(inp, emp, term)[1]
        out.append(v)
    return out


def obligation_view(o: FinancialObligation) -> dict:
    return {"obligation_ref": o.obligation_ref, "obligation_type": o.obligation_type, "direction": o.direction,
            "description": o.description, "amount": money(o.amount), "currency": o.currency,
            "amount_basis": o.amount_basis, "mandatory": o.mandatory, "status": o.status,
            "assigned_reviewer": o.assigned_reviewer, "resolution_type": o.resolution_type,
            "resolution_ref": o.resolution_ref, "resolved_by": o.resolved_by, "resolved_at": iso(o.resolved_at),
            "source": o.source}


def processing_view(db: Session, pr: ProcessingRequest) -> dict:
    out = {"operation_id": pr.id, "mode": pr.mode, "status": pr.status, "attempt": pr.attempt,
           "completion_source": pr.source_code, "termination_version": pr.termination_version,
           "external_reference": pr.external_ref, "result_reference": pr.result_reference,
           "settlement_reference": pr.settlement_reference, "last_event_version": pr.last_event_version,
           "failure_reason": pr.failure_reason, "created_at": iso(pr.created_at), "updated_at": iso(pr.updated_at),
           "is_native_workday_calculation": False}
    if pr.pay_result_pk:
        res = db.get(PayResult, pr.pay_result_pk)
        out["pay_result"] = {"result_ref": res.result_ref, "result_type": res.result_type, "status": res.status,
                             "gross_amount": money(res.gross_amount), "net_amount": money(res.net_amount),
                             "currency": res.currency, "amount_basis": res.amount_basis,
                             "settlement_status": res.settlement_status}
    return out


def next_actions(db: Session, case: ClearanceCase) -> list[str]:
    s = case.status
    if s in C.TERMINAL:
        return []
    if s == C.ON_HOLD:
        return ["REVALIDATE_CLEARANCE"] if case.hold_reason == "TERMINATION_CHANGED" else \
            (["RESUME_CLEARANCE"] if (case.hold_reason or "").startswith("MANUAL:") else ["AWAIT_PROCESSING_OUTCOME_THEN_CANCEL"])
    acts = []
    if case.discovery_status != "COMPLETED":
        acts.append("RETRY_DISCOVERY")
    reqs = C.end_requests(db, case)
    if any(r.status == "PROPOSED" for r in reqs):
        acts.append("SUBMIT_PAYROLL_INPUT_END_REQUESTS")
    for a in C.approvals(db, case):
        if a.status == "PENDING":
            acts.append(f"AWAIT_APPROVAL:{a.approval_type}")
        if a.status in ("REJECTED", "INFO_REQUESTED"):
            acts.append(f"CORRECT_AND_RESUBMIT:{a.approval_type}")
    for o in C.obligations(db, case):
        if o.mandatory and o.status not in ("RESOLVED", "WAIVED"):
            acts.append(f"RESOLVE_OBLIGATION:{o.obligation_ref}")
    if s == C.APPROVED:
        acts.append("INITIATE_FINAL_PAY")
    if s == C.AW_EXTERNAL:
        acts.append("AWAIT_PROVIDER_CALLBACK_OR_POLL_OPERATION")
    if s == C.FAILED:
        acts.append("RETRY_FINAL_PAY")
    proc = C.current_processing(db, case)
    if proc is not None and proc.status == "AWAITING_SETTLEMENT":
        acts.append("AWAIT_SETTLEMENT_CALLBACK")
    if proc is not None and proc.status == "COMPLETION_REPORTED":
        acts.append("VERIFY_CLEARANCE")
    return acts


def case_view(db: Session, case: ClearanceCase) -> dict:
    worker, emp, term, profile = C.case_context(db, case)
    tenant = db.get(Tenant, case.tenant_id)
    appr = C.approvals(db, case)
    obs = C.obligations(db, case)
    reqs = C.end_requests(db, case)
    proc = C.current_processing(db, case)
    return {
        "clearance_id": case.id, "tenant_id": tenant.slug, "worker_id": worker.worker_id,
        "employment_id": emp.employment_id, "country": emp.country, "payroll_profile": case.profile_code,
        "payroll_model": case.payroll_model, "termination_ref": term.termination_ref,
        "authority_ref": term.authority_ref, "termination_version": case.termination_version,
        "current_termination_version": term.version, "termination_status": term.status,
        "termination_date": iso(term.termination_date), "pay_through_date": iso(term.pay_through_date),
        "status": case.status, "finance_state": FINANCE_STATE[case.status],
        "hr_finance_track": "CLEARED" if case.status == C.COMPLETED else (
            "EXCEPTION" if FINANCE_STATE[case.status] in ("EXCEPTION",) else ("CANCELLED" if case.status == C.CANCELLED else "PENDING")),
        "discovery_status": case.discovery_status, "discovery": loads(case.discovery_detail, {}),
        "hold_reason": case.hold_reason, "revalidation_required": case.revalidation_required,
        "cancel_reason": case.cancel_reason, "residual_actions": loads(case.residual_actions_json, []),
        "supportflo_case_id": case.supportflo_case_id, "settlement_reference": case.settlement_reference,
        "execution_id": case.execution_id, "callback_url": case.callback_url,
        "approvals": [{"approval_id": a.id, "approval_type": a.approval_type, "required_role": a.required_role,
                       "status": a.status, "revision": a.revision} for a in appr],
        "payroll_input_end_requests": {s: sum(1 for r in reqs if r.status == s) for s in sorted({r.status for r in reqs})},
        "obligations": {"total": len(obs), "mandatory_unresolved": sum(
            1 for o in obs if o.mandatory and o.status not in ("RESOLVED", "WAIVED"))},
        "processing": processing_view(db, proc) if proc else None,
        "next_actions": next_actions(db, case), "created_at": iso(case.created_at), "updated_at": iso(case.updated_at),
        "completed_at": iso(case.completed_at), "row_version": case.row_version, "data_notice": SYNTHETIC_NOTICE,
    }


def case_summary(db: Session, case: ClearanceCase) -> dict:
    worker, emp, term, _ = C.case_context(db, case)
    return {"clearance_id": case.id, "worker_id": worker.worker_id, "employment_id": emp.employment_id,
            "country": emp.country, "payroll_profile": case.profile_code, "status": case.status,
            "finance_state": FINANCE_STATE[case.status], "termination_ref": term.termination_ref,
            "hold_reason": case.hold_reason, "settlement_reference": case.settlement_reference,
            "created_at": iso(case.created_at), "updated_at": iso(case.updated_at)}


def callback_view(e: CallbackEvent) -> dict:
    return {"event_id": e.event_id, "source": e.source_code, "operation_id": e.processing_pk, "state": e.state,
            "event_version": e.event_version, "outcome": e.outcome, "reason": e.reason, "received_at": iso(e.received_at)}


def audit_view(e: AuditEvent) -> dict:
    return {"seq": e.seq, "audit_id": e.id, "actor": e.actor, "actor_type": e.actor_type, "action": e.action,
            "clearance_id": e.case_ref, "target_ref": e.target_ref, "prev_state": e.prev_state,
            "new_state": e.new_state, "correlation_id": e.correlation_id, "result": e.result,
            "error_code": e.error_code, "detail": loads(e.detail_json, {}), "created_at": iso(e.created_at),
            "supportflo_case_id": e.supportflo_case_id}


def verification_view(rec) -> dict | None:
    if rec is None:
        return None
    return {"verification_id": rec.id, "outcome": rec.outcome, "checks": loads(rec.checks_json, []),
            "requested_by": rec.requested_by, "observed_at": iso(rec.observed_at)}


def clearance_report(db: Session, case: ClearanceCase) -> dict:
    view = case_view(db, case)
    ver = V.latest(db, case)
    obs = [obligation_view(o) for o in C.obligations(db, case)]
    inputs = case_inputs(db, case)
    appr = [approval_view(db, a, with_history=True) for a in C.approvals(db, case, include_superseded=True)]
    procs = [processing_view(db, pr) for pr in FP.list_for_case(db, case)]
    unresolved = [f"OBLIGATION:{o['obligation_ref']}" for o in obs if o["mandatory"] and o["status"] not in ("RESOLVED", "WAIVED")]
    unresolved += [f"APPROVAL:{a['approval_type']}:{a['status']}" for a in appr if a["status"] not in ("APPROVED", "SUPERSEDED")]
    unresolved += [f"INPUT:{i['input_ref']}:{i['end_request']['status']}" for i in inputs
                   if i.get("end_request") and i["end_request"]["status"] not in ("APPLIED", "EXTERNAL_CONFIRMED", "SUPERSEDED")]
    unresolved += view["residual_actions"]
    verified = case.status == C.COMPLETED and ver is not None and ver.outcome == "PASS"
    if verified:
        overall = "CLEARED"
    elif case.status == C.CANCELLED:
        overall = "CANCELLED"
    elif case.status in (C.REJECTED, C.FAILED, C.ON_HOLD):
        overall = "EXCEPTION"
    elif any(o["status"] in ("RESOLVED", "WAIVED") for o in obs) or any(a["status"] == "APPROVED" for a in appr):
        overall = "PARTIALLY_CLEARED"
    else:
        overall = "PENDING"
    by_type = {a["approval_type"]: a["status"] for a in appr if a["status"] != "SUPERSEDED"}
    proc = view["processing"]
    return {
        "report_type": "PAYROLL_FINANCE_CLEARANCE_SUMMARY", "generated_at": iso(clock.now()),
        "overall_clearance_status": overall, "final_report": verified,
        "final_report_note": None if verified else "Not final: clearance has not passed independent verification.",
        "clearance": {k: view[k] for k in ("clearance_id", "tenant_id", "worker_id", "employment_id", "country",
                                            "payroll_profile", "payroll_model", "termination_ref", "authority_ref",
                                            "termination_version", "termination_status", "termination_date",
                                            "pay_through_date", "status", "finance_state", "hr_finance_track")},
        "payroll_input_status": inputs,
        "payroll_approval_status": by_type.get("PAYROLL_CLEARANCE"),
        "finance_approval_status": by_type.get("FINANCE_CLEARANCE"),
        "hr_approval_status": by_type.get("HR_CLEARANCE"),
        "final_pay_processing_status": proc["status"] if proc and proc["mode"] == "NATIVE_ON_DEMAND" else None,
        "external_processing_status": proc["status"] if proc and proc["mode"] == "EXTERNAL_PROVIDER" else None,
        "processing_history": procs, "approvals": appr, "obligations": obs,
        "resolved_items": [f"OBLIGATION:{o['obligation_ref']}" for o in obs if o["status"] in ("RESOLVED", "WAIVED")],
        "unresolved_items": unresolved, "settlement_reference": case.settlement_reference,
        "verification_evidence": verification_view(ver),
        "callbacks": [callback_view(e) for e in CB.list_for_case(db, case)],
        "data_notice": SYNTHETIC_NOTICE,
    }


# ------------------------------------------------------------------ aggregate reports
def tenant_cases(db: Session, tenant_id: str) -> list[ClearanceCase]:
    return list(db.execute(select(ClearanceCase).where(ClearanceCase.tenant_id == tenant_id)
                           .order_by(ClearanceCase.created_at)).scalars())


def settlement_status_report(db: Session, tenant_id: str) -> dict:
    cases = tenant_cases(db, tenant_id)
    counts: dict[str, int] = {}
    for c in cases:
        counts[c.status] = counts.get(c.status, 0) + 1
    return {"report_type": "SETTLEMENT_STATUS", "generated_at": iso(clock.now()), "counts_by_status": counts,
            "clearances": [case_summary(db, c) for c in cases]}


def pending_approvals_report(db: Session, tenant_id: str) -> dict:
    rows = db.execute(select(ApprovalRequest).where(ApprovalRequest.tenant_id == tenant_id,
                                                    ApprovalRequest.status.in_(("PENDING", "INFO_REQUESTED")))
                      .order_by(ApprovalRequest.created_at)).scalars().all()
    return {"report_type": "PENDING_APPROVALS", "generated_at": iso(clock.now()), "count": len(rows),
            "approvals": [approval_view(db, a) for a in rows]}


def outstanding_obligations_report(db: Session, tenant_id: str) -> dict:
    rows = db.execute(select(FinancialObligation).where(FinancialObligation.tenant_id == tenant_id,
                                                        FinancialObligation.status.in_(("OPEN", "UNDER_REVIEW")))
                      .order_by(FinancialObligation.obligation_ref)).scalars().all()
    out = []
    for o in rows:
        v = obligation_view(o)
        v["employment_id"] = db.get(Employment, o.employment_pk).employment_id
        out.append(v)
    return {"report_type": "OUTSTANDING_OBLIGATIONS", "generated_at": iso(clock.now()), "count": len(out),
            "obligations": out}


def failed_delayed_report(db: Session, tenant_id: str, delay_hours: int = 24) -> dict:
    cutoff = clock.now() - timedelta(hours=delay_hours)
    out = []
    for c in tenant_cases(db, tenant_id):
        reason = None
        if c.status in (C.FAILED, C.REJECTED, C.ON_HOLD):
            reason = c.status
        elif c.status in (C.AW_EXTERNAL, C.AW_SETTLEMENT, C.PROCESSING) and c.updated_at < cutoff:
            reason = f"NO_PROGRESS_FOR_{delay_hours}H"
        elif c.discovery_status == "FAILED":
            reason = "DISCOVERY_FAILED"
        if reason:
            s = case_summary(db, c)
            s["reason"] = reason
            out.append(s)
    return {"report_type": "FAILED_AND_DELAYED_SETTLEMENTS", "generated_at": iso(clock.now()),
            "delay_threshold_hours": delay_hours, "count": len(out), "clearances": out}
