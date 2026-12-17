"""OAuth token, health, admin (scenario/fault/clock/provider) plane, QA oracle and UI session routes."""

import base64
import json
import secrets
import time

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select, text

from app.api import schemas as S
from app.api.deps import CSRF_COOKIE, UI_COOKIE, admin_principal, envelope, principal, reviewer_principal
from app.core import clock
from app.core.config import get_settings
from app.core.database import get_engine, unit_of_work
from app.core.errors import DENIED, DomainError, blocked, conflict, not_found
from app.core.security import callback_signature, ct_equals, sign_session, verify_secret
from app.models import (ApiClient, Employment, FaultRule, PayResult, ProcessingRequest, ProviderJob, Reviewer,
                        SimState, Tenant, Worker, ClearanceCase, RejectedCallback)
from app.services import callbacks as CB
from app.services import fixtures as FX
from app.services import provider as PV
from app.services import views as VW
from app.services.auth import OAuthError, issue_token
from app.services.common import Principal, audit, dumps, new_id

router = APIRouter()


# ------------------------------------------------------------- OAuth 2.0 client credentials
@router.post("/v1/oauth/token", tags=["Auth"], operation_id="issueToken")
async def token(request: Request, authorization: str | None = Header(default=None)):
    """Accepts application/x-www-form-urlencoded (RFC 6749) or JSON (AutomationEdge ARC raw body) and
    client_secret_basic. Simulator-specific token service; not Workday's OAuth endpoint."""
    ctype = request.headers.get("content-type", "")
    form: dict = {}
    if "application/json" in ctype:
        try:
            form = json.loads(await request.body() or b"{}")
        except ValueError:
            return JSONResponse(status_code=400, content={"error": "invalid_request", "error_description": "Malformed JSON"})
    else:
        form = dict(await request.form())
    cid, csec = form.get("client_id"), form.get("client_secret")
    if authorization and authorization.lower().startswith("basic "):
        try:
            cid, csec = base64.b64decode(authorization.split(" ", 1)[1]).decode().split(":", 1)
        except Exception:
            return JSONResponse(status_code=401, content={"error": "invalid_client", "error_description": "Bad Basic header"})
    try:
        with unit_of_work() as db:
            return issue_token(db, form.get("grant_type"), cid, csec, form.get("scope"))
    except OAuthError as exc:
        if exc.status == 401:
            with unit_of_work() as db:
                audit(db, tenant_id=None, actor=(cid or "unknown")[:64], actor_type="CLIENT", action="oauth.token",
                      result="REJECTED", error_code=exc.error)
        return JSONResponse(status_code=exc.status, content={"error": exc.error, "error_description": exc.description},
                            headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------- health
@router.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "workday-payroll-finance-clearance-simulator", "time": clock.real_now().isoformat()}


@router.get("/ready", tags=["Health"])
def ready():
    try:
        with get_engine().connect() as c:
            c.execute(text("SELECT 1"))
        with unit_of_work() as db:
            seeded = db.execute(select(Tenant)).first() is not None
        return {"status": "ready" if seeded else "not_seeded", "database": "ok"}
    except Exception as exc:  # pragma: no cover
        return JSONResponse(status_code=503, content={"status": "not_ready", "database": "error",
                                                      "detail": type(exc).__name__})


# ------------------------------------------------------------- admin plane
admin = APIRouter(prefix="/_admin", tags=["Admin (scenario plane; never for runtime agents)"])


@admin.get("/scenarios")
def scenarios(_: Principal = Depends(admin_principal)):
    with unit_of_work() as db:
        cur = db.get(SimState, "scenario")
    return {"current": cur.value if cur else None, "demo_base_date": get_settings().demo_base_date,
            "items": FX.SCENARIOS}


@admin.post("/scenarios/{scenario_id}/load")
def load(scenario_id: str, p: Principal = Depends(admin_principal)):
    sid = None if scenario_id.upper() == "BASELINE" else scenario_id.upper()
    try:
        with unit_of_work() as db:
            out = FX.load_scenario(db, sid)
    except ValueError as exc:
        raise not_found("scenario", scenario_id) from exc
    return envelope("COMPLETED", "SCENARIO_LOADED", **out)


@admin.post("/reset")
def reset(p: Principal = Depends(admin_principal)):
    with unit_of_work() as db:
        out = FX.load_scenario(db, None)
    return envelope("COMPLETED", "RESET_TO_BASELINE", **out)


@admin.get("/faults")
def faults(_: Principal = Depends(admin_principal)):
    with unit_of_work() as db:
        rows = db.execute(select(FaultRule).order_by(FaultRule.created_at)).scalars().all()
        return {"items": [{"fault_id": f.id, "operation": f.operation, "match_ref": f.match_ref, "mode": f.mode,
                           "remaining": f.remaining, "fired": f.fired} for f in rows]}


@admin.post("/faults", status_code=201)
def add_fault(body: S.FaultIn, p: Principal = Depends(admin_principal)):
    if body.mode not in PV.FAULT_MODES[body.operation]:
        raise blocked("INVALID_FAULT_MODE", f"Mode must be one of {sorted(PV.FAULT_MODES[body.operation])}.", http_status=400)
    with unit_of_work() as db:
        f = FaultRule(id=new_id("FLT"), tenant_id="TEN-DEMO", operation=body.operation, match_ref=body.match_ref,
                      mode=body.mode, remaining=body.remaining)
        db.add(f)
        audit(db, tenant_id="TEN-DEMO", actor=p.actor_id, actor_type="ADMIN", action="admin.fault_added",
              target_ref=f.id, detail=body.model_dump())
        return {"fault_id": f.id, **body.model_dump()}


@admin.delete("/faults")
def clear_faults(p: Principal = Depends(admin_principal)):
    with unit_of_work() as db:
        n = db.query(FaultRule).delete()
        audit(db, tenant_id="TEN-DEMO", actor=p.actor_id, actor_type="ADMIN", action="admin.faults_cleared")
    return {"cleared": n}


@admin.post("/clock")
def set_clock(body: S.ClockIn, p: Principal = Depends(admin_principal)):
    if body.reset:
        clock.set_offset(0)
    elif body.advance_seconds:
        clock.set_offset(clock.get_offset() + body.advance_seconds)
    with unit_of_work() as db:
        st = db.get(SimState, "clock_offset") or SimState(key="clock_offset", value="0")
        st.value = str(clock.get_offset())
        db.merge(st)
        audit(db, tenant_id="TEN-DEMO", actor=p.actor_id, actor_type="ADMIN", action="admin.clock",
              detail={"offset_seconds": clock.get_offset()})
    return {"logical_now": clock.now().isoformat(), "real_now": clock.real_now().isoformat(),
            "offset_seconds": clock.get_offset()}


def build_callback(db, proc: ProcessingRequest, state: str, version: int) -> dict:
    case = db.get(ClearanceCase, proc.case_pk)
    emp, worker = db.get(Employment, case.employment_pk), db.get(Worker, case.worker_pk)
    tenant = db.get(Tenant, case.tenant_id)
    body = {"event_id": f"cb-{proc.id}-{state.lower()}-v{version}", "tenant_id": tenant.slug, "operation_id": proc.id,
            "clearance_id": case.id, "worker_id": worker.worker_id, "employment_id": emp.employment_id,
            "state": state, "event_version": version, "occurred_at": clock.now().isoformat()}
    if proc.mode == "EXTERNAL_PROVIDER":
        body["external_reference"] = proc.external_ref
        job = db.execute(select(ProviderJob).where(ProviderJob.job_ref == proc.external_ref)).scalar_one_or_none()
        if job is not None and state == "COMPLETED":
            body["result_reference"], body["settlement_reference"] = job.result_reference, job.settlement_reference
        if job is not None and state == "FAILED":
            body["failure_reason"] = job.failure_reason
    else:
        res = db.get(PayResult, proc.pay_result_pk)
        if state == "COMPLETED":
            body["result_reference"], body["settlement_reference"] = res.result_ref, res.settlement_reference
    return body


@admin.post("/processing/{operation_id}/advance")
def advance(operation_id: str, body: S.AdvanceIn, p: Principal = Depends(admin_principal)):
    """Advance the payroll SOURCE OF TRUTH (partner job or native settlement run). Optionally deliver the
    corresponding signed callback through the same authenticated callback path."""
    with unit_of_work() as db:
        proc = db.get(ProcessingRequest, operation_id)
        if proc is None:
            raise not_found("operation", operation_id)
        if proc.mode == "EXTERNAL_PROVIDER":
            job = db.execute(select(ProviderJob).where(ProviderJob.job_ref == proc.external_ref)).scalar_one_or_none() \
                if proc.external_ref else PV.find_by_client_ref(db, proc.source_code, proc.id)
            if job is None:
                raise conflict("NO_PROVIDER_JOB", "The provider holds no job for this operation.")
            try:
                PV.advance_job(job, body.state, failure_reason=body.failure_reason)
            except ValueError as exc:
                raise conflict("PROVIDER_JOB_TERMINAL", str(exc)) from exc
            truth = {"provider_job": job.job_ref, "provider_status": job.status}
        else:
            res = db.get(PayResult, proc.pay_result_pk)
            if body.state != "COMPLETED" and body.state != "FAILED":
                raise blocked("INVALID_NATIVE_STATE", "Native settlement can only be COMPLETED or FAILED.", http_status=400)
            if body.state == "COMPLETED":
                if res.status != "COMPLETED":
                    raise conflict("RESULT_NOT_COMPLETED",
                                   "On Demand result must be approved (Completed) before payroll settlement.")
                res.settlement_status = "SETTLED"
                res.settlement_reference = res.settlement_reference or new_id("WD-STL")
            truth = {"pay_result": res.result_ref, "result_status": res.status, "settlement_status": res.settlement_status}
        version = proc.last_event_version + 1
        cb = build_callback(db, proc, body.state, version)
        audit(db, tenant_id=proc.tenant_id, actor=p.actor_id, actor_type="ADMIN", action="admin.processing_advanced",
              case_ref=proc.case_pk, target_ref=proc.id, new_state=body.state, detail=truth)
        source = proc.source_code
    delivered = None
    if body.deliver_callback:
        with unit_of_work() as db:
            client = db.execute(select(ApiClient).where(ApiClient.source_code == source)).scalars().first()
            tenant = db.get(Tenant, client.tenant_id)
            sp = Principal(tenant.id, tenant.slug, client.client_id, "CLIENT", {"finance.callbacks.write"}, source)
            code, out = CB.receive(db, sp, json.loads(json.dumps(cb)))
            delivered = {"http_status": code, **out}
    return {"truth": truth, "suggested_callback": cb, "delivered": delivered}


@admin.post("/callbacks/sign")
async def sign(request: Request, _: Principal = Depends(admin_principal), source: str = "SIM-PAYPARTNER-IN"):
    """Test helper: compute X-Callback-Signature for a raw body (development/test only)."""
    from app.api.runtime import _hmac_secret
    raw = await request.body()
    secret = _hmac_secret(source)
    if not secret:
        raise not_found("callback_source", source)
    ts = str(int(time.time()))
    return {"X-Callback-Timestamp": ts, "X-Callback-Signature": callback_signature(secret, ts, raw)}


@admin.get("/rejected-callbacks")
def rejected(_: Principal = Depends(admin_principal)):
    with unit_of_work() as db:
        rows = db.execute(select(RejectedCallback).order_by(RejectedCallback.received_at)).scalars().all()
        return {"items": [{"id": r.id, "tenant_id": r.tenant_id, "source": r.source_hint, "event_id": r.event_id,
                           "reason_code": r.reason_code, "detail": r.detail, "received_at": r.received_at.isoformat()}
                          for r in rows]}


@admin.get("/outbound-webhooks")
def outbound_webhooks(p: Principal = Depends(admin_principal), clearance_id: str | None = None, limit: int = 200):
    """Read-only delivery log of outbound completion webhooks (status, HTTP code, fault mode per attempt)."""
    from app.services import webhooks as WH
    with unit_of_work() as db:
        return {"items": WH.list_events(db, p.tenant_id, clearance_id, min(max(limit, 1), 1000)),
                "signing": "signed" if get_settings().outbound_webhook_secret else "unsigned"}


# ------------------------------------------------------------- QA oracle (fixture truth; separate key)
qa = APIRouter(prefix="/_qa", tags=["QA oracle (test runner only)"])


@qa.get("/clearances/{clearance_id}/truth")
def truth(clearance_id: str, x_qa_key: str | None = Header(default=None)):
    if not ct_equals(x_qa_key, get_settings().qa_oracle_key):
        raise DomainError(401, DENIED, "QA_AUTH_REQUIRED", "X-QA-Key required.")
    with unit_of_work() as db:
        case = db.get(ClearanceCase, clearance_id)
        if case is None:
            raise not_found("clearance", clearance_id)
        procs = db.execute(select(ProcessingRequest).where(ProcessingRequest.case_pk == case.id)).scalars().all()
        jobs = [db.execute(select(ProviderJob).where(ProviderJob.client_request_ref == x.id)).scalar_one_or_none()
                for x in procs]
        return {"case_status": case.status, "row_version": case.row_version,
                "processing": [{"id": x.id, "status": x.status, "attempt": x.attempt} for x in procs],
                "provider_jobs": [{"job_ref": j.job_ref, "status": j.status, "settlement_reference": j.settlement_reference}
                                  for j in jobs if j is not None],
                "provider_job_count": sum(1 for j in jobs if j is not None)}


# ------------------------------------------------------------- browser UI session (BFF)
ui = APIRouter(tags=["UI session"])


@ui.post("/_ui/auth/login")
def ui_login(body: S.UiLogin):
    cfg = get_settings()
    with unit_of_work() as db:
        tenant = db.execute(select(Tenant).where(Tenant.slug == body.tenant)).scalar_one_or_none()
        rv = db.execute(select(Reviewer).where(Reviewer.tenant_id == (tenant.id if tenant else ""),
                                               Reviewer.reviewer_id == body.reviewer_id)).scalar_one_or_none()
        ok = rv is not None and rv.ui_password_hash and verify_secret(body.password, rv.ui_password_hash)
        audit(db, tenant_id=tenant.id if tenant else None, actor=body.reviewer_id, actor_type="REVIEWER",
              action="ui.login", result="SUCCESS" if ok else "REJECTED", error_code=None if ok else "BAD_CREDENTIALS")
    if not ok:
        raise DomainError(401, DENIED, "BAD_CREDENTIALS", "Invalid reviewer or password.")
    csrf = secrets.token_urlsafe(24)
    resp = JSONResponse({"status": "ok", "reviewer_id": rv.reviewer_id, "roles": rv.roles.split(","), "tenant": body.tenant})
    resp.set_cookie(UI_COOKIE, sign_session(cfg.ui_session_secret, f"{body.tenant}:{rv.reviewer_id}", cfg.ui_session_ttl_seconds),
                    httponly=True, samesite="lax", secure=cfg.cookie_secure, max_age=cfg.ui_session_ttl_seconds)
    resp.set_cookie(CSRF_COOKIE, csrf, httponly=False, samesite="lax", secure=cfg.cookie_secure,
                    max_age=cfg.ui_session_ttl_seconds)
    return resp


@ui.post("/_ui/auth/logout")
def ui_logout():
    resp = JSONResponse({"status": "logged_out"})
    resp.delete_cookie(UI_COOKIE)
    resp.delete_cookie(CSRF_COOKIE)
    return resp


@ui.get("/_ui/me")
def ui_me(p: Principal = Depends(principal)):
    if p.actor_type != "REVIEWER":
        raise DomainError(403, DENIED, "UI_SESSION_REQUIRED", "UI session required.")
    with unit_of_work() as db:
        rv = db.execute(select(Reviewer).where(Reviewer.tenant_id == p.tenant_id,
                                               Reviewer.reviewer_id == p.reviewer_id)).scalar_one()
        return {"reviewer_id": rv.reviewer_id, "display_name": rv.display_name, "roles": rv.roles.split(","),
                "tenant": p.tenant_slug, "is_admin": p.has("sim.admin"), "logical_now": clock.now().isoformat()}


@ui.get("/_ui/workers")
def ui_workers(p: Principal = Depends(principal)):
    with unit_of_work() as db:
        rows = db.execute(select(Worker).where(Worker.tenant_id == p.tenant_id).order_by(Worker.worker_id)).scalars().all()
        return {"items": [VW.worker_view(db, w) for w in rows]}


@ui.get("/_ui/audit")
def ui_audit(p: Principal = Depends(principal), limit: int = 200, supportflo_case_id: str | None = None):
    from app.models import AuditEvent
    with unit_of_work() as db:
        q = select(AuditEvent).where(AuditEvent.tenant_id == p.tenant_id)
        if supportflo_case_id:
            q = q.where(AuditEvent.supportflo_case_id == supportflo_case_id)
        rows = db.execute(q.order_by(AuditEvent.seq.desc()).limit(min(limit, 1000))).scalars().all()
        return {"items": [VW.audit_view(e) for e in rows], "supportflo_case_id": supportflo_case_id}


@ui.get("/_ui/provider-jobs")
def ui_provider_jobs(p: Principal = Depends(principal)):
    with unit_of_work() as db:
        rows = db.execute(select(ProviderJob).where(ProviderJob.tenant_id == p.tenant_id)
                          .order_by(ProviderJob.updated_at.desc())).scalars().all()
        return {"items": [{"job_ref": j.job_ref, "provider": j.provider_code, "operation_id": j.client_request_ref,
                           "worker_id": j.worker_id, "employment_id": j.employment_id, "status": j.status,
                           "result_reference": j.result_reference, "settlement_reference": j.settlement_reference,
                           "failure_reason": j.failure_reason, "updated_at": j.updated_at.isoformat()} for j in rows]}


@ui.get("/_ui/callbacks")
def ui_callbacks(p: Principal = Depends(principal)):
    from app.models import CallbackEvent
    with unit_of_work() as db:
        rows = db.execute(select(CallbackEvent).where(CallbackEvent.tenant_id == p.tenant_id)
                          .order_by(CallbackEvent.received_at.desc())).scalars().all()
        rej = db.execute(select(RejectedCallback).where(RejectedCallback.tenant_id == p.tenant_id)
                         .order_by(RejectedCallback.received_at.desc())).scalars().all()
        from app.services import webhooks as WH
        return {"items": [dict(VW.callback_view(e), clearance_id=e.case_pk) for e in rows],
                "rejected": [{"event_id": r.event_id, "source": r.source_hint, "reason_code": r.reason_code,
                              "detail": r.detail, "received_at": r.received_at.isoformat()} for r in rej],
                "outbound": WH.list_events(db, p.tenant_id)}


@ui.get("/")
def root():
    return RedirectResponse("/ui/")
