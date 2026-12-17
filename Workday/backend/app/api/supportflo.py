"""SupportFlo Demo V1 additive canonical endpoints (SIMULATOR_SPECIFIC).

GET /v1/workday/offboarding-requests            - approved exits joined with the data the offboarding workflow needs
PUT /v1/workday/exits/{exit_id}/offboarding-status - record SupportFlo offboarding progress (does not change the exit itself)

Final payment status / pending amount are NOT served here: Payroll is the authoritative source for finance data.
"""
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select

from app.api.common import fault_gate, iso, mutate, runtime_ctx
from app.api.native import _json, _post_faults
from app.core.errors import conflict, not_found, validation
from app.models import BpEvent, SupportfloOffboardingStatus, Termination, Worker
from app.security.principal import require_scope
from app.services import audit, terminations as ts, workers as wsvc
from app.services.context import Ctx

router = APIRouter(prefix="/v1/workday", tags=["supportflo-demo"])
HANDOVER_FILE = Path(__file__).resolve().parent.parent / "supportflo" / "handover.json"
STATUSES = ("PENDING", "IN_PROGRESS", "COMPLETED")
APPROVED_EXIT_STATUSES = ("APPROVED", "EFFECTIVE")


@lru_cache
def _handover() -> dict:
    return json.loads(HANDOVER_FILE.read_text(encoding="utf-8"))


def _personal_email(w: Worker) -> str:
    h = _handover()
    mapped = h["workers"].get(w.worker_number, {}).get("personal_email")
    return mapped or f"{w.legal_first_name.lower()}.{w.legal_last_name.lower()}@{h['personal_email_domain']}"


def _exit_documents(w: Worker, term: Termination, exit_status: str) -> list[dict]:
    """Offboarding to-do: exit documents the termination BP generates (activity 76). A document is GENERATED once the exit
    reaches the status named by generate_on; reference-only items (generate_on null, e.g. Payroll's settlement) stay PENDING."""
    reached = {"APPROVED": exit_status in APPROVED_EXIT_STATUSES, "EFFECTIVE": exit_status == "EFFECTIVE"}
    out = []
    for d in _handover()["workers"].get(w.worker_number, {}).get("exit_documents", []):
        generated = bool(d.get("generate_on")) and reached.get(d["generate_on"], False)
        out.append({"code": d["code"], "name": d["name"], "status": "GENERATED" if generated else "PENDING",
                    "source": d.get("source", "WORKDAY"), "generate_on": d.get("generate_on"),
                    "document_ref": f"DOC-{term.exit_id}-{d['code']}" if generated else None})
    return out


def _status_row(ctx: Ctx, exit_id: str) -> SupportfloOffboardingStatus | None:
    return ctx.db.execute(select(SupportfloOffboardingStatus).where(SupportfloOffboardingStatus.tenant_id == ctx.tenant_id,
                                                                    SupportfloOffboardingStatus.exit_id == exit_id)).scalar_one_or_none()


def _request_view(ctx: Ctx, term: Termination) -> dict:
    now = ctx.now()
    ev = ctx.db.get(BpEvent, term.bp_event_id)
    w = ctx.db.get(Worker, term.worker_id)
    job = term.job
    mgr = wsvc.manager_of(ctx, w)
    ho = _handover()["workers"].get(w.worker_number, {})
    succ_id = ho.get("successor_worker_id")
    succ = wsvc.find_worker(ctx, "ANY_NUMBER", succ_id) if succ_id else None
    exit_status = ts.canonical_status(term, ev, now)
    row = _status_row(ctx, term.exit_id)
    hr = _handover()["hr_partner"]
    return {
        "exit_id": term.exit_id, "approval_ref": term.approval_ref, "source_version": term.current_version,
        "exit_status": exit_status,
        "employee_id": w.worker_number, "employment_id": job.employment_id, "employee_name": w.display_name,
        "employee_email": w.work_email, "personal_email": _personal_email(w),
        # Personal contact data (activity 77): exit documents may only go to a verified personal channel.
        "personal_email_verified": bool(ho.get("personal_email_verified")),
        "personal_email_verified_at": ho.get("personal_email_verified_at"),
        "exit_documents": _exit_documents(w, term, exit_status),
        "department": job.position.sup_org.name, "designation": job.position.business_title,
        "last_working_day": (term.last_day_of_work or term.termination_date).isoformat(),
        "effective_at": iso(ts.effective_at_of(term)), "effective_timezone": term.effective_timezone,
        # Notice period is complete once the approved exit is effective (the last working day has passed).
        "notice_period_completed": exit_status == "EFFECTIVE",
        "manager_id": mgr.worker_number if mgr else None, "manager_name": mgr.display_name if mgr else None,
        "manager_email": mgr.work_email if mgr else None,
        "hr_name": hr["name"], "hr_email": hr["email"],
        "new_employee_id": succ.worker_number if succ else None, "new_employee_name": succ.display_name if succ else None,
        "new_employee_email": succ.work_email if succ else None,
        "offboarding_status": row.status if row else "PENDING",
        "offboarding_ticket_number": row.ticket_number if row else None,
        "offboarding_status_updated_at": iso(row.logical_at) if row else None,
        "finance_source": "PAYROLL_SIMULATOR",  # Final_Payment_Status / Pending_Amount come from Payroll, not Workday
        "observed_at": iso(now),
    }


@router.get("/offboarding-requests")
def offboarding_requests(ctx: Ctx = Depends(runtime_ctx), status: str = Query("pending"),
                         employee_id: str | None = None):
    require_scope(ctx.principal, "supportflo.exits.read")
    fault_gate(ctx, "hr.list_offboarding_requests", {"employee_id": employee_id} if employee_id else {})
    if status not in ("pending", "all"):
        raise validation("SIM-VAL-ENUM", "status must be pending or all.", "status")
    q = select(Termination).where(Termination.tenant_id == ctx.tenant_id).order_by(Termination.id)
    data = []
    for term in ctx.db.execute(q).scalars():
        w = ctx.db.get(Worker, term.worker_id)
        if not wsvc.can_see(ctx, w) or (employee_id and w.worker_number != employee_id):
            continue
        view = _request_view(ctx, term)
        if view["exit_status"] not in APPROVED_EXIT_STATUSES:
            continue  # only approved exits are offboarding requests (pending approval, denied, rescinded are excluded)
        if status == "pending" and view["offboarding_status"] == "COMPLETED":
            continue
        data.append(view)
    return {"data": data, "count": len(data), "observed_at": iso(ctx.now())}


@router.put("/exits/{exit_id}/offboarding-status")
async def set_offboarding_status(exit_id: str, request: Request, ctx: Ctx = Depends(runtime_ctx)):
    body = await _json(request)
    require_scope(ctx.principal, "supportflo.tasks.write")
    rule = fault_gate(ctx, "hr.set_offboarding_status", {"exit_id": exit_id})

    def fn():
        new = body.get("status")
        if new not in STATUSES:
            raise validation("SIM-VAL-ENUM", f"status must be one of {', '.join(STATUSES)}.", "status")
        if not body.get("employment_id"):
            raise validation("SIM-VAL-REQUIRED", "employment_id is required.", "employment_id")
        term = ts.get_by_exit_id(ctx, exit_id)
        if not wsvc.can_see(ctx, term.worker):
            raise not_found("Exit", "exit_id")
        if term.job.employment_id != body["employment_id"]:
            raise conflict("SIM-EMPLOYMENT-MISMATCH", "Employment does not belong to exit.", "employment_id")
        exit_status = ts.canonical_status(term, ctx.db.get(BpEvent, term.bp_event_id), ctx.now())
        if exit_status not in APPROVED_EXIT_STATUSES:
            raise conflict("SIM-EXIT-NOT-APPROVED", f"Exit is {exit_status}; offboarding status cannot be recorded.", "exit_id")
        if new == "COMPLETED" and exit_status != "EFFECTIVE":
            raise conflict("SIM-EXIT-NOT-EFFECTIVE", "Offboarding cannot be completed before the exit is effective.", "status")
        row = _status_row(ctx, exit_id)
        before = {"status": row.status} if row else {"status": "PENDING"}
        if row and row.status == new:
            return 200, {"result_code": "ALREADY_IN_DESIRED_STATE", "exit_id": exit_id, "offboarding_status": new,
                         "observed_at": iso(ctx.now())}
        if row is None:
            row = SupportfloOffboardingStatus(tenant_id=ctx.tenant_id, exit_id=exit_id, status=new, updated_by=ctx.actor_ref,
                                              logical_at=ctx.now())
            ctx.db.add(row)
        row.status, row.updated_by, row.logical_at = new, ctx.actor_ref, ctx.now()
        row.ticket_number = (body.get("ticket_number") or row.ticket_number or None)
        row.note = (body.get("note") or "")[:500] or None
        ctx.db.flush()
        audit.record(ctx, "SUPPORTFLO_OFFBOARDING_STATUS_SET", "EXIT", exit_id, before=before,
                     after={"status": new, "ticket_number": row.ticket_number})
        return 200, {"result_code": "COMPLETED", "exit_id": exit_id, "offboarding_status": new,
                     "ticket_number": row.ticket_number, "observed_at": iso(ctx.now())}
    return mutate(ctx, request, "API-SF-OFFB-STATUS", body, lambda: _post_faults(ctx, rule, fn), idem_required=False)
