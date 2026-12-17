"""M365 + Purview canonical simulator for SupportFlo offboarding (port 8020).

Canonical demo contract, not Microsoft Graph. Synthetic data only.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Cookie, Depends, FastAPI, Form, Header, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app import services as svc
from app.config import get_settings
from app.core import (
    PERSISTENT_MODES, SimError, audit, error_response, fingerprint, idem_lookup, idem_store, issue_token, parse_basic,
    request_id, require_admin, require_runtime, sign_session, verify_session,
)
from app.db import (
    AuditEvent, Fault, Hold, IdempotencyRecord, License, Meta, Operation, Resource, RetentionPolicy, SessionLocal, Worker,
    clock_offset, get_db,
    init_db, iso, now,
)
from app.seed import (
    SCENARIO_ID, SEED_VERSION, apply_data_fixes, apply_seed_additions, reset_and_seed, seed_if_empty,
)

settings = get_settings()
WEB_DIR = Path(__file__).resolve().parent / "web"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
        apply_data_fixes(db)  # idempotent corrections for databases seeded by an older version
        apply_seed_additions(db)  # adds missing newer seed records (meetings, group, documents); never overwrites
        db.commit()
    yield


app = FastAPI(title="M365 + Purview Simulator (SupportFlo canonical)", version="1.0.0", lifespan=lifespan)


@app.exception_handler(SimError)
async def _sim_error(request: Request, exc: SimError):
    return error_response(request, exc)


@app.middleware("http")
async def _request_id(request: Request, call_next):
    rid = request_id(request)
    response = await call_next(request)
    response.headers["X-Request-Id"] = rid
    return response


# ======================= health & auth =======================

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "m365-purview-sim"}


@app.get("/ready", tags=["Health"])
def ready(db: Session = Depends(get_db)):
    return {"status": "ready", "database": "ok", "workers": db.query(Worker).count()}


@app.post("/v1/oauth/token", tags=["Auth"])
def token(grant_type: str | None = Form(default=None), client_id: str | None = Form(default=None),
          client_secret: str | None = Form(default=None), authorization: str | None = Header(default=None),
          db: Session = Depends(get_db)):
    if grant_type != "client_credentials":
        raise SimError(400, "UNSUPPORTED_GRANT_TYPE", "Only client_credentials is supported")
    bid, bsec = parse_basic(authorization)
    return issue_token(db, client_id or bid, client_secret or bsec)


# ======================= runtime (Bearer) =======================

rt = APIRouter(dependencies=[Depends(require_runtime)])


def _idempotent(request: Request, db: Session, key: str | None, body: dict, fn) -> JSONResponse:
    fp = fingerprint(request.url.path, body)
    prior = idem_lookup(db, key, fp)
    if prior:
        return JSONResponse(status_code=prior.status_code, content={**prior.body, "idempotent_replay": True})
    status, payload = fn()
    idem_store(db, key, fp, status, payload)
    return JSONResponse(status_code=status, content=payload)


@rt.get("/v1/m365/workers/{worker_id}/footprint", tags=["M365 discovery"])
def m365_footprint(worker_id: str, request: Request, db: Session = Depends(get_db)):
    return {**svc.footprint(db, worker_id), "request_id": request_id(request)}


@rt.get("/v1/m365/resources/{resource_id}", tags=["M365 verify"])
def m365_resource(resource_id: str, request: Request, db: Session = Depends(get_db)):
    r = svc.get_resource(db, resource_id)
    return {**svc.ser_resource(r), "observed_at": iso(now(db)), "request_id": request_id(request)}


@rt.post("/v1/m365/resources/{resource_id}/preserve", tags=["M365 data protection"])
def m365_preserve(resource_id: str, request: Request, body: dict = Body(default_factory=dict),
                  idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    corr = svc.correlation(idempotency_key, body.get("execution_id"))
    return _idempotent(request, db, idempotency_key, body, lambda: svc.preserve(
        db, resource_id, body.get("expected_worker_id"), body.get("policy_ref"), body.get("execution_id"),
        request_id(request), corr=corr))


@rt.post("/v1/m365/resources/{resource_id}/transfer", tags=["M365 continuity"])
def m365_transfer(resource_id: str, request: Request, body: dict = Body(default_factory=dict),
                  idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    corr = svc.correlation(idempotency_key, body.get("execution_id"))
    return _idempotent(request, db, idempotency_key, body,
                       lambda: (200, svc.transfer(db, resource_id, body, request_id(request), corr=corr)))


@rt.post("/v1/m365/mailboxes/{resource_id}/remove-delegation", tags=["M365 data protection"])
def m365_remove_delegation(resource_id: str, request: Request, body: dict = Body(default_factory=dict),
                           idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    corr = svc.correlation(idempotency_key, body.get("execution_id"))
    return _idempotent(request, db, idempotency_key, body, lambda: (200, svc.remove_delegation(
        db, resource_id, body.get("expected_worker_id"), request_id(request), corr=corr)))


@rt.get("/v1/m365/workers/{worker_id}/licenses", tags=["M365 licences"])
def m365_licenses(worker_id: str, request: Request, db: Session = Depends(get_db)):
    svc.get_worker(db, worker_id)
    rows = db.query(License).filter(License.worker_id == worker_id).all()
    return {"worker_id": worker_id, "licenses": [svc.ser_license(x) for x in rows], "observed_at": iso(now(db)),
            "request_id": request_id(request)}


@rt.post("/v1/m365/licenses/{assignment_id}/reclaim", tags=["M365 licences"])
def m365_reclaim(assignment_id: str, request: Request, body: dict = Body(default_factory=dict),
                 idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    corr = svc.correlation(idempotency_key, body.get("execution_id"))
    return _idempotent(request, db, idempotency_key, body, lambda: (200, svc.reclaim_license(
        db, assignment_id, body.get("expected_worker_id"), request_id(request), corr=corr)))


@rt.get("/v1/m365/workers/{worker_id}/calendar/organized-meetings", tags=["M365 continuity"])
def m365_meetings(worker_id: str, request: Request, db: Session = Depends(get_db)):
    return {**svc.meetings_view(db, worker_id), "request_id": request_id(request)}


@rt.post("/v1/m365/workers/{worker_id}/calendar/cancel-organized-meetings", tags=["M365 continuity"])
def m365_cancel_meetings(worker_id: str, request: Request, body: dict = Body(default_factory=dict),
                         idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    corr = svc.correlation(idempotency_key, body.get("execution_id"))
    return _idempotent(request, db, idempotency_key, body, lambda: (200, svc.cancel_organized_meetings(
        db, worker_id, body, request_id(request), corr=corr)))


@rt.post("/v1/m365/resources/{resource_id}/delete", tags=["M365 data protection"])
def m365_delete(resource_id: str, request: Request, body: dict = Body(default_factory=dict),
                idempotency_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    """Deletion guard. Always 409 POLICY_BLOCKED: the prototype never deletes (hold, retention or demo policy)."""
    corr = svc.correlation(idempotency_key, body.get("execution_id"))
    svc.delete_resource(db, resource_id, body.get("expected_worker_id"), request_id(request), corr=corr)


@rt.get("/v1/purview/workers/{worker_id}/holds", tags=["Purview"])
def purview_holds(worker_id: str, request: Request, data_scope: str | None = None, db: Session = Depends(get_db)):
    return {**svc.holds_for(db, worker_id, data_scope), "request_id": request_id(request)}


@rt.get("/v1/purview/workers/{worker_id}/preservation", tags=["Purview"])
def purview_preservation(worker_id: str, request: Request, db: Session = Depends(get_db)):
    return {**svc.preservation_status(db, worker_id), "request_id": request_id(request)}


@rt.get("/v1/operations/{operation_id}", tags=["Operations"])
def operation(operation_id: str, request: Request, db: Session = Depends(get_db)):
    return {**svc.ser_operation(svc.get_operation(db, operation_id)), "request_id": request_id(request)}


app.include_router(rt)


# ======================= admin plane (X-Admin-Key) — never given to agents =======================

def _state(db: Session, effective_licenses: bool = False) -> dict[str, Any]:
    svc.advance_operations(db)
    return {
        "scenario_id": (db.get(Meta, "scenario_id").value if db.get(Meta, "scenario_id") else SCENARIO_ID),
        "seed_version": SEED_VERSION,
        "clock": {"now": iso(now(db)), "offset_seconds": clock_offset(db)},
        "workers": [svc.ser_worker(w) for w in db.query(Worker).all()],
        "resources": [svc.ser_resource(r) for r in db.query(Resource).order_by(Resource.resource_id).all()],
        "licenses": [(svc.license_effective(db, x) if effective_licenses else svc.ser_license(x))
                     for x in db.query(License).all()],
        "holds": [svc.ser_hold(h) for h in db.query(Hold).all()],
        "retention_policies": [svc.ser_policy(p, db.query(Resource).order_by(Resource.resource_id).all())
                               for p in db.query(RetentionPolicy).order_by(RetentionPolicy.policy_id).all()],
        "hold_status": {w.worker_id: svc.hold_status_mode(db, w.worker_id) for w in db.query(Worker).all()},
        "preservation": {wid: svc.preservation_status(db, wid)["resources"] for wid in
                         sorted({h.worker_id for h in db.query(Hold).all()})},
        "operations": [svc.ser_operation(o) for o in
                       db.query(Operation).order_by(Operation.created_at.desc()).limit(50).all()],
        "faults": [{"fault_id": f.fault_id, "operation": f.operation, "occurrence": f.occurrence, "mode": f.mode,
                    "target_id": f.target_id, "seen": f.seen, "fired": f.fired} for f in db.query(Fault).all()],
    }


def _audit_rows(db: Session, limit: int = 500, worker_id: str | None = None, q: str | None = None,
                ascending: bool = False) -> list[dict]:
    """Audit rows, newest first. Optional filters: worker_id (events on that worker's resources, licences and
    holds) and q (case-insensitive text over target, worker, case id, keys, actor, action and summary)."""
    names = {w.worker_id: w.display_name for w in db.query(Worker).all()}
    keys = {(r.body or {}).get("request_id"): r.key for r in db.query(IdempotencyRecord).all()}
    rows = [svc.ser_audit(e, names, keys) for e in db.query(AuditEvent).order_by(AuditEvent.event_id.desc()).all()]
    if worker_id:
        targets = svc.worker_target_ids(db, worker_id)
        rows = [r for r in rows if r["worker_id"] == worker_id or r["target_id"] in targets]
    if q:
        needle = q.strip().lower()
        rows = [r for r in rows if needle in " ".join(str(v) for v in (
            r["target_id"], r["worker_id"], names.get(r["worker_id"] or "", ""), r["case_id"], r["idempotency_key"],
            r["execution_id"], r["actor"], r["action"], r["outcome"], r["summary"], r["request_id"])).lower()]
    rows = rows[:limit]
    return list(reversed(rows)) if ascending else rows


FAULT_OPS = {"preserve", "transfer", "remove_delegation", "reclaim_license", "get_holds", "cancel_meetings"}
FAULT_MODES = {"HTTP_503", "HTTP_429", "PERMISSION_DENIED", "SUCCESS_NO_MUTATION", "DELAY", "TIMEOUT_AFTER_MUTATION",
               "HOLD_STATUS_UNKNOWN", "HOLD_STATUS_STALE"}
WRITE_ONLY_MODES = {"TIMEOUT_AFTER_MUTATION"}


def _add_fault(db: Session, body: dict) -> dict:
    allowed_ops, allowed_modes = FAULT_OPS, FAULT_MODES
    if body.get("operation") not in allowed_ops or body.get("mode") not in allowed_modes:
        raise SimError(400, "VALIDATION_ERROR", f"operation in {sorted(allowed_ops)}, mode in {sorted(allowed_modes)}")
    op, mode = body["operation"], body["mode"]
    if mode in PERSISTENT_MODES and op != "get_holds":
        raise SimError(400, "VALIDATION_ERROR", f"{mode} applies to operation get_holds only")
    if mode in WRITE_ONLY_MODES and op == "get_holds":
        raise SimError(400, "VALIDATION_ERROR", f"{mode} applies to write operations only")
    f = Fault(operation=body["operation"], mode=body["mode"], occurrence=int(body.get("occurrence", 1)),
              target_id=body.get("target_id"))
    db.add(f)
    db.flush()
    audit(db, "admin", "FAULT_CONFIGURED", f.target_id or "*", "OK", detail=body)
    return {"fault_id": f.fault_id}


def _advance_clock(db: Session, seconds: int) -> dict:
    row = db.get(Meta, "clock_offset_seconds") or Meta(key="clock_offset_seconds", value="0")
    row.value = str(int(row.value) + int(seconds))
    db.merge(row)
    db.flush()
    svc.advance_operations(db)
    audit(db, "admin", "CLOCK_ADVANCED", "clock", "OK", detail={"seconds": seconds})
    return {"now": iso(now(db)), "offset_seconds": int(row.value)}


def _add_hold(db: Session, body: dict) -> dict:
    svc.get_worker(db, body.get("worker_id", ""))
    h = Hold(hold_id=body.get("hold_id") or f"hold-{int(now(db).timestamp())}",
             case_name=body.get("case_name", "Ad-hoc hold"), worker_id=body["worker_id"],
             scope=body.get("scope", ["MAILBOX", "ONEDRIVE"]), active=bool(body.get("active", True)),
             legal_ref=body.get("legal_ref", ""), created_at=now(db))
    db.merge(h)
    audit(db, "admin", "HOLD_SET", h.hold_id, "OK", detail={"active": h.active})
    return svc.ser_hold(h)


adm = APIRouter(prefix="/_admin", dependencies=[Depends(require_admin)], tags=["Scenario admin"])


@adm.get("/state")
def admin_state(db: Session = Depends(get_db)):
    return _state(db)


@adm.post("/reset")
def admin_reset(db: Session = Depends(get_db)):
    return reset_and_seed(db)


@adm.post("/faults")
def admin_fault(body: dict = Body(...), db: Session = Depends(get_db)):
    return _add_fault(db, body)


@adm.delete("/faults")
def admin_clear_faults(db: Session = Depends(get_db)):
    db.query(Fault).delete()
    return {"cleared": True}


@adm.post("/clock/advance")
def admin_clock(body: dict = Body(...), db: Session = Depends(get_db)):
    return _advance_clock(db, int(body.get("seconds", 0)))


@adm.post("/holds")
def admin_hold(body: dict = Body(...), db: Session = Depends(get_db)):
    return _add_hold(db, body)


@adm.get("/audit")
def admin_audit(db: Session = Depends(get_db)):
    return {"events": _audit_rows(db)}


app.include_router(adm)


# ======================= browser UI (HttpOnly session cookie) =======================

COOKIE = "m365sim_session"


def _ui_user(m365sim_session: str | None = Cookie(default=None)) -> str:
    user = verify_session(m365sim_session)
    if not user:
        raise SimError(401, "UNAUTHENTICATED", "Sign in to the simulator portal")
    return user


def _ui_write_guard(x_requested_with: str | None = Header(default=None)) -> None:
    if x_requested_with != "m365sim-ui":
        raise SimError(403, "CSRF_REJECTED", "Missing UI request header")


@app.post("/_ui/login", tags=["UI"])
def ui_login(response: Response, body: dict = Body(...), _g=Depends(_ui_write_guard)):
    if body.get("password") != settings.ui_demo_password:
        raise SimError(401, "UNAUTHENTICATED", "Wrong password")
    user = body.get("username") or "sim.admin"
    response.set_cookie(COOKIE, sign_session(user), httponly=True, samesite="strict", max_age=8 * 3600)
    return {"user": user}


@app.post("/_ui/logout", tags=["UI"])
def ui_logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}


ui = APIRouter(prefix="/_ui", dependencies=[Depends(_ui_user)], tags=["UI"])


@ui.get("/state")
def ui_state(db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return {**_state(db, effective_licenses=True), "user": user}


@ui.get("/audit")
def ui_audit(worker_id: str | None = None, q: str | None = None, order: str = "desc",
             db: Session = Depends(get_db)):
    return {"events": _audit_rows(db, worker_id=worker_id, q=q, ascending=order == "asc")}


@ui.post("/reset", dependencies=[Depends(_ui_write_guard)])
def ui_reset(db: Session = Depends(get_db)):
    return reset_and_seed(db)


@ui.post("/faults", dependencies=[Depends(_ui_write_guard)])
def ui_fault(body: dict = Body(...), db: Session = Depends(get_db)):
    return _add_fault(db, body)


@ui.delete("/faults", dependencies=[Depends(_ui_write_guard)])
def ui_clear_faults(db: Session = Depends(get_db)):
    db.query(Fault).delete()
    return {"cleared": True}


@ui.post("/clock/advance", dependencies=[Depends(_ui_write_guard)])
def ui_clock(body: dict = Body(...), db: Session = Depends(get_db)):
    return _advance_clock(db, int(body.get("seconds", 0)))


@ui.post("/holds", dependencies=[Depends(_ui_write_guard)])
def ui_hold(body: dict = Body(...), db: Session = Depends(get_db)):
    return _add_hold(db, body)


# ---- portal admin actions: the SAME service functions as the runtime API, so the same policy applies ----
# (identity check, approval_ref, fault rules, legal-hold and preservation gates, async preserve). Actor is
# recorded as portal:<user>. Nothing here bypasses policy.

def _portal_resource(db: Session, resource_id: str | None) -> Resource:
    return svc.get_resource(db, resource_id or "")


def _portal_corr(user: str) -> dict:
    return {"portal_user": user}


@ui.post("/actions/preserve", dependencies=[Depends(_ui_write_guard)])
def ui_action_preserve(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                       user: str = Depends(_ui_user)):
    r = _portal_resource(db, body.get("resource_id"))
    status, payload = svc.preserve(db, r.resource_id, body.get("expected_worker_id") or r.worker_id,
                                   body.get("policy_ref") or "RET-OFFBOARDING-7Y", None, request_id(request),
                                   actor=f"portal:{user}", corr=_portal_corr(user))
    return JSONResponse(status_code=status, content=payload)


@ui.post("/actions/remove-delegation", dependencies=[Depends(_ui_write_guard)])
def ui_action_remove_delegation(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                                user: str = Depends(_ui_user)):
    r = _portal_resource(db, body.get("resource_id"))
    return svc.remove_delegation(db, r.resource_id, body.get("expected_worker_id") or r.worker_id,
                                 request_id(request), actor=f"portal:{user}", corr=_portal_corr(user))


@ui.post("/actions/transfer", dependencies=[Depends(_ui_write_guard)])
def ui_action_transfer(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                       user: str = Depends(_ui_user)):
    r = _portal_resource(db, body.get("resource_id"))
    payload = {"expected_worker_id": body.get("expected_worker_id") or r.worker_id,
               "successor_worker_id": body.get("successor_worker_id"), "approval_ref": body.get("approval_ref")}
    if body.get("document_ids") is not None:
        payload["document_ids"] = body.get("document_ids")
    return svc.transfer(db, r.resource_id, payload, request_id(request), actor=f"portal:{user}",
                        corr=_portal_corr(user))


@ui.post("/actions/cancel-meetings", dependencies=[Depends(_ui_write_guard)])
def ui_action_cancel_meetings(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                              user: str = Depends(_ui_user)):
    wid = body.get("worker_id") or ""
    payload = {"expected_worker_id": body.get("expected_worker_id") or wid,
               "preview_only": bool(body.get("preview_only", False))}
    return svc.cancel_organized_meetings(db, wid, payload, request_id(request), actor=f"portal:{user}",
                                         corr=_portal_corr(user))


@ui.post("/actions/delete", dependencies=[Depends(_ui_write_guard)])
def ui_action_delete(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                     user: str = Depends(_ui_user)):
    r = _portal_resource(db, body.get("resource_id"))
    svc.delete_resource(db, r.resource_id, body.get("expected_worker_id") or r.worker_id, request_id(request),
                        actor=f"portal:{user}", corr=_portal_corr(user))


@ui.post("/actions/reclaim", dependencies=[Depends(_ui_write_guard)])
def ui_action_reclaim(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                      user: str = Depends(_ui_user)):
    lic = db.get(License, body.get("assignment_id") or "")
    if not lic:
        raise SimError(404, "NOT_FOUND", f"Licence assignment {body.get('assignment_id')} not found")
    return svc.reclaim_license(db, lic.assignment_id, body.get("expected_worker_id") or lic.worker_id,
                               request_id(request), actor=f"portal:{user}", corr=_portal_corr(user))


app.include_router(ui)

app.mount("/ui/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui")


@app.get("/ui", include_in_schema=False)
@app.get("/ui/{path:path}", include_in_schema=False)
def ui_index(path: str = ""):
    return FileResponse(WEB_DIR / "index.html")


