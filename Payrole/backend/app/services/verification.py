"""Independent clearance verification: read every mandatory item back from its own source of truth.

A callback only reports completion. Completion is accepted when the payroll result / provider job truth,
inputs, approvals, obligations and termination context are re-read and all agree. Unknown != success.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import conflict
from app.models import ClearanceCase, PayResult, PayrollInput, VerificationRecord
from app.services import cases as C
from app.services import provider
from app.services.common import Principal, audit_p, dumps, loads, new_id


def _check(name: str, ok: bool | None, evidence: dict) -> dict:
    return {"check": name, "result": "UNKNOWN" if ok is None else ("PASS" if ok else "FAIL"), "evidence": evidence}


def run(db: Session, p: Principal, case: ClearanceCase) -> tuple[VerificationRecord, bool]:
    if case.status == C.COMPLETED:
        last = latest(db, case)
        return last, True
    if case.status == C.CANCELLED:
        raise conflict("CASE_CLOSED", "Cancelled clearance cannot be verified as complete.")
    worker, emp, term, profile = C.case_context(db, case)
    checks = []
    checks.append(_check("termination_current", term.status == "APPROVED" and term.version == case.termination_version
                         and not case.revalidation_required,
                         {"termination_ref": term.termination_ref, "status": term.status, "version": term.version,
                          "case_version": case.termination_version}))
    checks.append(_check("discovery_complete", case.discovery_status == "COMPLETED",
                         {"discovery_status": case.discovery_status}))
    reqs = C.end_requests(db, case)
    native_reqs = [r for r in reqs if r.handling == "NATIVE_END_PAYROLL_INPUTS"]
    native_ev, native_ok = [], True
    for r in native_reqs:
        inp = db.get(PayrollInput, r.input_pk)
        good = r.status == "APPLIED" and inp.status == "ENDED" and inp.end_date == r.proposed_end_date
        native_ok &= good
        native_ev.append({"input_ref": inp.input_ref, "request_status": r.status, "observed_end_date": str(inp.end_date),
                          "expected_end_date": r.proposed_end_date.isoformat()})
    checks.append(_check("native_payroll_inputs_ended", native_ok, {"inputs": native_ev}))
    appr = {a.approval_type: a.status for a in C.approvals(db, case)}
    needed = C.required_approval_types(profile)
    checks.append(_check("required_approvals_approved", all(appr.get(t) == "APPROVED" for t in needed),
                         {"required": needed, "observed": appr}))
    open_obs = [o.obligation_ref for o in C.obligations(db, case) if o.mandatory and o.status not in ("RESOLVED", "WAIVED")]
    checks.append(_check("mandatory_obligations_resolved", not open_obs, {"unresolved": open_obs}))
    proc = C.current_processing(db, case)
    checks.append(_check("completion_reported", proc is not None and proc.status == "COMPLETION_REPORTED",
                         {"operation_id": proc.id if proc else None, "processing_status": proc.status if proc else None}))
    readback: bool | None = False
    rb_ev: dict = {}
    external_reqs = [r for r in reqs if r.handling == "EXTERNAL_PROVIDER"]
    if proc is not None and proc.mode == "NATIVE_ON_DEMAND":
        res = db.get(PayResult, proc.pay_result_pk)
        readback = (res.status == "COMPLETED" and res.settlement_status == "SETTLED"
                    and res.settlement_reference == proc.settlement_reference and res.result_ref == proc.result_reference)
        rb_ev = {"source": "workday_native_pay_result", "result_ref": res.result_ref, "result_status": res.status,
                 "settlement_status": res.settlement_status, "observed_settlement_ref": res.settlement_reference,
                 "reported_settlement_ref": proc.settlement_reference, "amount_basis": res.amount_basis}
    elif proc is not None and proc.mode == "EXTERNAL_PROVIDER" and proc.external_ref:
        try:
            job = provider.get_status(db, case.tenant_id, proc.source_code, proc.external_ref, emp.employment_id)
            readback = bool(job and job.status == "COMPLETED" and job.settlement_reference == proc.settlement_reference
                            and job.result_reference == proc.result_reference)
            rb_ev = {"source": f"provider_adapter:{proc.source_code}", "job_ref": proc.external_ref,
                     "provider_status": job.status if job else None,
                     "observed_settlement_ref": job.settlement_reference if job else None,
                     "reported_settlement_ref": proc.settlement_reference}
            stopped = set(loads(job.inputs_to_stop_json, [])) if job else set()
            ext_ok = True
            for r in external_reqs:
                ref = db.get(PayrollInput, r.input_pk).input_ref
                confirmed = readback and ref in stopped
                ext_ok &= confirmed
            checks.append(_check("external_payroll_inputs_handled_by_provider", ext_ok if external_reqs else True,
                                 {"inputs": [db.get(PayrollInput, r.input_pk).input_ref for r in external_reqs],
                                  "provider_confirmed": sorted(stopped)}))
        except provider.ProviderUnavailable as exc:
            readback = None
            rb_ev = {"source": f"provider_adapter:{proc.source_code}", "error": str(exc)}
    checks.append(_check("independent_settlement_readback", readback, rb_ev))
    pending_recalc = [r.result_ref for r in db.execute(select(PayResult).where(
        PayResult.employment_pk == emp.id, PayResult.status == "REQUIRES_RECALCULATION")).scalars()]
    checks.append(_check("no_results_requiring_recalculation", not pending_recalc, {"results": pending_recalc}))
    checks.append(_check("case_not_on_hold", case.hold_reason is None, {"hold_reason": case.hold_reason}))
    results = {c["result"] for c in checks}
    outcome = "PASS" if results == {"PASS"} else ("FAIL" if "FAIL" in results else "UNKNOWN")
    rec = VerificationRecord(id=new_id("VER"), tenant_id=case.tenant_id, case_pk=case.id, outcome=outcome,
                             checks_json=dumps(checks), requested_by=p.actor_id, observed_at=clock.now())
    db.add(rec)
    audit_p(db, p, "clearance.verified", case_ref=case.id, target_ref=rec.id, result="SUCCESS",
            detail={"outcome": outcome, "failed": [c["check"] for c in checks if c["result"] != "PASS"]})
    if outcome == "PASS":
        proc.status = "VERIFIED"
        for r in external_reqs:
            r.status = "EXTERNAL_CONFIRMED"
        case.settlement_reference = proc.settlement_reference
        case.completed_at = clock.now()
        C.set_status(db, p, case, C.COMPLETED, "independent verification passed")
    db.flush()
    return rec, False


def latest(db: Session, case: ClearanceCase) -> VerificationRecord | None:
    return db.execute(select(VerificationRecord).where(VerificationRecord.case_pk == case.id)
                      .order_by(VerificationRecord.observed_at.desc())).scalars().first()
