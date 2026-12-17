"""CyberArk PAM simulator for the SupportFlo offboarding demo (port 8070).

Mirrors a subset of the CyberArk PAM REST API (PVWA v2 /PasswordVault/API, legacy PIMServices.svc Applications,
Central Credential Provider /AIMWebService/api/Accounts, PSM LiveSessions/Recordings). Synthetic data only.
Routes under /_sim, /_admin and /_ui are simulator-only and are NOT CyberArk API.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Body, Cookie, Depends, FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import services as svc
from app.config import get_settings
from app.core import (
    CPM_ONLY_MODES, FAULT_MODES, FAULT_OPS, SimError, audit, case_id, error_response, logoff, logon, request_id,
    require_admin, require_runtime, sign_session, verify_session,
)
from app.db import (
    Account, Application, AuditEvent, CpmOperation, Fault, LiveSession, Recording, Safe, SafeMember, SessionLocal, VaultGroup, VaultUser, get_db,
    init_db, meta_get,
)
from app.seed import SCENARIO_ID, SEED_VERSION, reset_and_seed, seed_if_empty

settings = get_settings()
WEB_DIR = Path(__file__).resolve().parent / "web"
PV = "/PasswordVault/API"
PIM = "/PasswordVault/WebServices/PIMServices.svc"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
        db.commit()
    yield


app = FastAPI(title="CyberArk PAM Simulator (SupportFlo demo)", version="1.0.0", lifespan=lifespan)


@app.exception_handler(SimError)
async def _sim_error(request: Request, exc: SimError):
    return error_response(request, exc)


@app.exception_handler(StarletteHTTPException)
async def _http_error(request: Request, exc: StarletteHTTPException):
    code = "SIM_NOT_FOUND" if exc.status_code == 404 else "SIM_HTTP_ERROR"
    return error_response(request, SimError(exc.status_code, code, str(exc.detail)))


@app.exception_handler(RequestValidationError)
async def _validation_error(request: Request, exc: RequestValidationError):
    return error_response(request, SimError(400, "SIM_VALIDATION", f"Invalid request: {exc.errors()[:3]}"))


@app.middleware("http")
async def _request_id(request: Request, call_next):
    rid = request_id(request)
    response = await call_next(request)
    response.headers["X-Request-Id"] = rid
    return response


def _ctx(request: Request, actor: str, audit_actor: str | None = None) -> svc.Ctx:
    return svc.Ctx(actor=actor, audit_actor=audit_actor or actor, rid=request_id(request), case=case_id(request))


# ======================= health =======================

@app.get("/health", tags=["Simulator health (not CyberArk)"])
def health():
    return {"status": "ok", "service": "cyberark-pam-sim"}


@app.get("/ready", tags=["Simulator health (not CyberArk)"])
def ready(db: Session = Depends(get_db)):
    return {"status": "ready", "database": "ok", "vault_users": db.query(VaultUser).count()}


# ======================= PVWA authentication =======================

@app.post(f"{PV}/auth/CyberArk/Logon", tags=["PVWA auth"])
@app.post(f"{PV}/Auth/CyberArk/Logon", include_in_schema=False)
def pvwa_logon(request: Request, body: dict = Body(default_factory=dict), db: Session = Depends(get_db)):
    try:
        token = logon(db, body.get("username"), body.get("password"))
    except SimError:
        audit(db, str(body.get("username")), "LOGON", str(body.get("username")), "FAILED", rid=request_id(request),
              case=case_id(request))
        raise
    audit(db, body["username"], "LOGON", body["username"], "OK", rid=request_id(request), case=case_id(request))
    return JSONResponse(content=token)  # PVWA returns the session token as a JSON string


@app.post(f"{PV}/Auth/Logoff", tags=["PVWA auth"])
@app.post(f"{PV}/auth/Logoff", include_in_schema=False)
def pvwa_logoff(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    logoff(db, authorization)
    return Response(status_code=200)


# ======================= PVWA runtime (Authorization: <token>) =======================

rt = APIRouter(dependencies=[Depends(require_runtime)])


def _actor(request: Request) -> str:
    return request.state.vault_user


# ---- users & groups ----
@rt.get(f"{PV}/Users", tags=["Users"])
def users(request: Request, search: str | None = None, ExtendedDetails: bool = False, db: Session = Depends(get_db)):
    return svc.search_users(db, _actor(request), search, ExtendedDetails)


@rt.get(f"{PV}/Users/{{user_id}}", tags=["Users"])
def user(request: Request, user_id: str, db: Session = Depends(get_db)):
    svc.require_vault_auth(db, _actor(request), "AuditUsers", "AddUpdateUsers")
    return svc.ser_user_detail(db, svc.get_user(db, user_id))


@rt.post(f"{PV}/Users/{{user_id}}/disable", tags=["Users"])
@rt.post(f"{PV}/Users/{{user_id}}/Disable", include_in_schema=False)
def user_disable(request: Request, user_id: str, db: Session = Depends(get_db)):
    return svc.set_user_enabled(db, _ctx(request, _actor(request)), user_id, enable=False)


@rt.post(f"{PV}/Users/{{user_id}}/enable", tags=["Users"])
@rt.post(f"{PV}/Users/{{user_id}}/Enable", include_in_schema=False)
def user_enable(request: Request, user_id: str, db: Session = Depends(get_db)):
    return svc.set_user_enabled(db, _ctx(request, _actor(request)), user_id, enable=True)


@rt.post(f"{PV}/Users/{{user_id}}/Activate", tags=["Users"])
def user_activate(request: Request, user_id: str, db: Session = Depends(get_db)):
    return svc.activate_user(db, _ctx(request, _actor(request)), user_id)


@rt.delete(f"{PV}/Users/{{user_id}}", tags=["Users"])
def user_delete(request: Request, user_id: str, db: Session = Depends(get_db)):
    svc.delete_user_blocked(db, _ctx(request, _actor(request)), user_id)


@rt.get(f"{PV}/UserGroups", tags=["Users"])
def user_groups(search: str | None = None, includeMembers: bool = False, db: Session = Depends(get_db)):
    return svc.list_groups(db, search, includeMembers)


# ---- safes & members ----
@rt.get(f"{PV}/Safes", tags=["Safes"])
def safes(request: Request, search: str | None = None, db: Session = Depends(get_db)):
    return svc.list_safes(db, _actor(request), search)


@rt.get(f"{PV}/Safes/{{safe_url_id}}", tags=["Safes"])
def safe(request: Request, safe_url_id: str, db: Session = Depends(get_db)):
    s = svc.get_safe(db, safe_url_id)
    if s not in svc.visible_safes(db, _actor(request)):
        raise SimError(403, "SIM_PERMISSION_DENIED", f"User [{_actor(request)}] is not a member of Safe [{s.safe_name}]")
    return svc.ser_safe(s)


@rt.get(f"{PV}/Safes/{{safe_url_id}}/Members", tags=["Safe members"])
def members(request: Request, safe_url_id: str, filter: str | None = None, db: Session = Depends(get_db)):
    return svc.list_members(db, _actor(request), safe_url_id, filter)


@rt.get(f"{PV}/Safes/{{safe_url_id}}/Members/{{member_name}}", tags=["Safe members"])
def member(request: Request, safe_url_id: str, member_name: str, db: Session = Depends(get_db)):
    s = svc.get_safe(db, safe_url_id)
    svc.require_perm(db, _actor(request), s.safe_name, "viewSafeMembers")
    m = svc.find_member(db, s.safe_name, member_name)
    if not m:
        raise SimError(404, "SFWS0007", f"Member [{member_name}] was not found in Safe [{s.safe_name}]")
    return {**svc.ser_member(m), "safeNumber": s.safe_number}


@rt.post(f"{PV}/Safes/{{safe_url_id}}/Members", tags=["Safe members"], status_code=201)
def member_add(request: Request, safe_url_id: str, body: dict = Body(...), db: Session = Depends(get_db)):
    return svc.add_member(db, _ctx(request, _actor(request)), safe_url_id, body)


@rt.put(f"{PV}/Safes/{{safe_url_id}}/Members/{{member_name}}", tags=["Safe members"])
def member_update(request: Request, safe_url_id: str, member_name: str, body: dict = Body(...),
                  db: Session = Depends(get_db)):
    return svc.update_member(db, _ctx(request, _actor(request)), safe_url_id, member_name, body)


@rt.delete(f"{PV}/Safes/{{safe_url_id}}/Members/{{member_name}}", tags=["Safe members"], status_code=204)
def member_delete(request: Request, safe_url_id: str, member_name: str, db: Session = Depends(get_db)):
    svc.remove_member(db, _ctx(request, _actor(request)), safe_url_id, member_name)
    return Response(status_code=204)


# ---- accounts ----
@rt.get(f"{PV}/Accounts", tags=["Accounts"])
def accounts(request: Request, search: str | None = None, filter: str | None = None, offset: int = 0, limit: int = 50,
             db: Session = Depends(get_db)):
    return svc.list_accounts(db, _actor(request), search, filter, offset, limit)


@rt.get(f"{PV}/Accounts/{{account_id}}", tags=["Accounts"])
def account(request: Request, account_id: str, db: Session = Depends(get_db)):
    return svc.read_account(db, _actor(request), account_id)


def _cpm(request: Request, account_id: str, op: str, db: Session) -> Response:
    svc.request_cpm(db, _ctx(request, _actor(request)), account_id, op)
    return Response(status_code=200)


@rt.post(f"{PV}/Accounts/{{account_id}}/Change", tags=["Accounts - CPM"])
def account_change(request: Request, account_id: str, body: dict = Body(default_factory=dict),
                   db: Session = Depends(get_db)):
    return _cpm(request, account_id, "change", db)


@rt.post(f"{PV}/Accounts/{{account_id}}/Verify", tags=["Accounts - CPM"])
def account_verify(request: Request, account_id: str, db: Session = Depends(get_db)):
    return _cpm(request, account_id, "verify", db)


@rt.post(f"{PV}/Accounts/{{account_id}}/Reconcile", tags=["Accounts - CPM"])
def account_reconcile(request: Request, account_id: str, db: Session = Depends(get_db)):
    return _cpm(request, account_id, "reconcile", db)


@rt.post(f"{PV}/Accounts/{{account_id}}/Password/Retrieve", tags=["Accounts"])
def account_retrieve(request: Request, account_id: str, body: dict = Body(default_factory=dict),
                     db: Session = Depends(get_db)):
    return JSONResponse(content=svc.retrieve_password(db, _ctx(request, _actor(request)), account_id,
                                                      body.get("reason")))


@rt.get(f"{PV}/Accounts/{{account_id}}/Activities", tags=["Accounts"])
def account_activities(request: Request, account_id: str, db: Session = Depends(get_db)):
    return svc.list_activities(db, _actor(request), account_id)


@rt.get(f"{PV}/Accounts/{{account_id}}/dependentAccounts", tags=["Dependent accounts"])
def account_dependents(request: Request, account_id: str, db: Session = Depends(get_db)):
    return svc.list_dependents(db, _actor(request), account_id)


@rt.get(f"{PV}/dependentAccounts", tags=["Dependent accounts"])
def dependents(request: Request, MasterAccountId: str | None = None, db: Session = Depends(get_db)):
    return svc.list_all_dependents(db, _actor(request), MasterAccountId)


# ---- PSM ----
@rt.get(f"{PV}/LiveSessions", tags=["PSM"])
def live_sessions(Search: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    return svc.list_live_sessions(db, Search or search)


@rt.get(f"{PV}/LiveSessions/{{session_id}}", tags=["PSM"])
def live_session(session_id: str, db: Session = Depends(get_db)):
    return svc.ser_session(svc.get_session(db, session_id))


@rt.post(f"{PV}/LiveSessions/{{session_id}}/Terminate", tags=["PSM"])
def live_session_terminate(request: Request, session_id: str, db: Session = Depends(get_db)):
    svc.terminate_session(db, _ctx(request, _actor(request)), session_id)
    return Response(status_code=200)


@rt.get(f"{PV}/Recordings", tags=["PSM"])
def recordings(Search: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    return svc.list_recordings(db, Search or search)


# ---- legacy Applications (AAM) ----
@rt.get(f"{PIM}/Applications", tags=["Applications (legacy)"])
@rt.get(f"{PIM}/Applications/", include_in_schema=False)
def applications(AppID: str | None = None, Location: str | None = None, db: Session = Depends(get_db)):
    rows = db.query(Application).order_by(Application.app_id).all()
    if AppID:
        rows = [a for a in rows if AppID.lower() in a.app_id.lower()]
    return {"application": [svc.ser_app(a) for a in rows]}


@rt.get(f"{PIM}/Applications/{{app_id}}", tags=["Applications (legacy)"])
def application(app_id: str, db: Session = Depends(get_db)):
    return {"application": svc.ser_app(svc.get_app(db, app_id))}


@rt.get(f"{PIM}/Applications/{{app_id}}/Authentications", tags=["Applications (legacy)"])
@rt.get(f"{PIM}/Applications/{{app_id}}/Authentications/", include_in_schema=False)
def application_auths(app_id: str, db: Session = Depends(get_db)):
    return svc.list_auths(db, app_id)


# ---- simulator audit (runtime token; NOT CyberArk) ----
@rt.get("/_sim/audit", tags=["Simulator audit (not CyberArk)"])
def sim_audit(case_id: str | None = None, limit: int = 500, db: Session = Depends(get_db)):
    return {"events": _audit_rows(db, case_id=case_id, limit=limit)}


app.include_router(rt)


# ======================= Central Credential Provider (no Authorization) =======================

@app.get("/AIMWebService/api/Accounts", tags=["Central Credential Provider"])
def ccp(request: Request, AppID: str | None = None, Safe: str | None = None, Object: str | None = None,
        x_sim_client_address: str | None = Header(default=None), db: Session = Depends(get_db)):
    svc.advance_cpm(db)
    addr = x_sim_client_address or (request.client.host if request.client else None)
    return svc.ccp_retrieve(db, request_id(request), case_id(request), AppID, Safe, Object, addr)


# ======================= shared helpers =======================

def _audit_rows(db: Session, case_id: str | None = None, limit: int = 500, q: str | None = None) -> list[dict]:
    query = db.query(AuditEvent)
    if case_id:
        query = query.filter(AuditEvent.case_id == case_id)
    rows = query.order_by(AuditEvent.event_id.desc()).limit(2000).all()
    out = [{"id": e.event_id, "at": e.at, "actor": e.actor, "action": e.action, "target": e.target,
            "result": e.result, "case_id": e.case_id, "before": e.before, "after": e.after,
            "request_id": e.request_id, "detail": e.detail} for e in rows]
    if q:
        n = q.lower()
        out = [r for r in out if n in " ".join(str(v) for v in r.values()).lower()]
    return out[:limit]


def _faults(db: Session) -> list[dict]:
    return [{"fault_id": f.fault_id, "operation": f.operation, "mode": f.mode, "occurrence": f.occurrence,
             "target_id": f.target_id, "seen": f.seen, "fired": f.fired} for f in db.query(Fault).all()]


def _add_fault(db: Session, body: dict, actor: str) -> dict:
    op, mode = body.get("operation"), body.get("mode")
    if op not in FAULT_OPS or mode not in FAULT_MODES:
        raise SimError(422, "SIM_VALIDATION", f"operation must be one of {sorted(FAULT_OPS)}, "
                                              f"mode one of {sorted(FAULT_MODES)}")
    if mode in CPM_ONLY_MODES and op != "change":
        raise SimError(422, "SIM_VALIDATION", f"{mode} applies to operation 'change' only")
    try:
        occ = max(int(body.get("occurrence", 1)), 1)
    except (TypeError, ValueError):
        raise SimError(422, "SIM_VALIDATION", "occurrence must be an integer >= 1")
    f = Fault(operation=op, mode=mode, occurrence=occ, target_id=body.get("target_id") or None)
    db.add(f)
    db.flush()
    audit(db, actor, "FAULT_CONFIGURED", f.target_id or "*", "OK", after=body)
    return {"fault_id": f.fault_id, "operation": op, "mode": mode, "occurrence": occ, "target_id": f.target_id}


def _clear_faults(db: Session, actor: str) -> dict:
    n = db.query(Fault).delete()
    audit(db, actor, "FAULTS_CLEARED", "*", "OK", detail=f"{n} rule(s)")
    return {"cleared": n}


def _run_cycle(db: Session, actor: str) -> dict:
    n = svc.advance_cpm(db, force=True)
    audit(db, actor, "CPM_RUN_CYCLE", "cpm", "OK", detail=f"{n} operation(s) completed")
    return {"completed": n}


def _reset(db: Session, actor: str) -> dict:
    out = reset_and_seed(db)
    audit(db, actor, "SIM_RESET", "simulator", "OK")
    return out


# ======================= admin plane (X-Admin-Key; NOT CyberArk) =======================

adm = APIRouter(prefix="/_admin", dependencies=[Depends(require_admin)], tags=["Simulator admin (not CyberArk)"])


@adm.post("/reset")
def admin_reset(db: Session = Depends(get_db)):
    return _reset(db, "admin")


@adm.get("/faults")
def admin_faults(db: Session = Depends(get_db)):
    return {"faults": _faults(db)}


@adm.post("/faults")
def admin_add_fault(body: dict = Body(...), db: Session = Depends(get_db)):
    return _add_fault(db, body, "admin")


@adm.delete("/faults")
def admin_clear_faults(db: Session = Depends(get_db)):
    return _clear_faults(db, "admin")


@adm.post("/cpm/run-cycle")
def admin_run_cycle(db: Session = Depends(get_db)):
    return _run_cycle(db, "admin")


@adm.get("/scenario")
def admin_scenario(db: Session = Depends(get_db)):
    return svc.get_scenario(db)


@adm.put("/scenario")
def admin_set_scenario(body: dict = Body(...), db: Session = Depends(get_db)):
    return svc.set_scenario(db, body, "admin")


app.include_router(adm)


# ======================= browser portal (HttpOnly cookie; NOT CyberArk) =======================

COOKIE = "cyberarksim_session"
UI_HEADER = "cyberarksim-ui"
PORTAL_USER = "pam.admin"


def _ui_user(cyberarksim_session: str | None = Cookie(default=None)) -> str:
    user = verify_session(cyberarksim_session)
    if not user:
        raise SimError(401, "SIM_UI_LOGIN_REQUIRED", "Sign in to the simulator portal")
    return user


def _ui_write_guard(x_requested_with: str | None = Header(default=None)) -> None:
    if x_requested_with != UI_HEADER:
        raise SimError(403, "SIM_CSRF_REJECTED", "Missing UI request header")


@app.post("/_ui/login", tags=["Portal (not CyberArk)"])
def ui_login(request: Request, response: Response, body: dict = Body(...), _g=Depends(_ui_write_guard),
             db: Session = Depends(get_db)):
    if body.get("username") != PORTAL_USER or body.get("password") != settings.ui_demo_password:
        audit(db, f"portal:{body.get('username')}", "PORTAL_LOGIN", "portal", "FAILED", rid=request_id(request))
        raise SimError(401, "ITATS004E", f"Authentication failure for User [{body.get('username')}].")
    response.set_cookie(COOKIE, sign_session(PORTAL_USER), httponly=True, samesite="strict", max_age=8 * 3600)
    audit(db, f"portal:{PORTAL_USER}", "PORTAL_LOGIN", "portal", "OK", rid=request_id(request))
    return {"user": PORTAL_USER}


@app.post("/_ui/logout", tags=["Portal (not CyberArk)"])
def ui_logout(response: Response):
    response.delete_cookie(COOKIE)
    return {"ok": True}


ui = APIRouter(prefix="/_ui", dependencies=[Depends(_ui_user)], tags=["Portal (not CyberArk)"])


@ui.get("/state")
def ui_state(db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    svc.advance_cpm(db)
    groups = svc.list_groups(db, None, True)["value"]
    return {
        "user": user, "scenario_id": meta_get(db, "scenario_id", SCENARIO_ID), "seed_version": SEED_VERSION,
        "seeded_at": int(meta_get(db, "seeded_at", "0") or 0), "scenario": svc.get_scenario(db),
        "users": [svc.ser_user_detail(db, u) for u in db.query(VaultUser).order_by(VaultUser.id).all()],
        "groups": groups,
        "safes": [svc.ser_safe(s) for s in db.query(Safe).order_by(Safe.safe_number).all()],
        "members": [svc.ser_member(m) for m in db.query(SafeMember).order_by(SafeMember.id).all()],
        "accounts": [svc.ser_account(a) for a in db.query(Account).order_by(Account.id).all()],
        "dependents": svc.list_all_dependents(db, user, None)["dependentAccounts"],
        "applications": [{**svc.ser_app(a), "auths": svc.list_auths(db, a.app_id)["authentication"]}
                         for a in db.query(Application).all()],
        "sessions": [svc.ser_session(s) for s in db.query(LiveSession).order_by(LiveSession.start).all()],
        "recordings": svc.list_recordings(db, None)["Recordings"],
        "faults": _faults(db),
        "pending_cpm": [{"id": o.id, "account_id": o.account_id, "op_type": o.op_type, "due_at": o.due_at,
                         "requested_by": o.requested_by, "fault_mode": o.fault_mode}
                        for o in db.query(CpmOperation)
                        .filter_by(state="pending").all()],
    }


@ui.get("/accounts/{account_id}/activities")
def ui_activities(account_id: str, db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return svc.list_activities(db, user, account_id)


@ui.get("/consumers/{account_id}")
def ui_consumers(account_id: str, db: Session = Depends(get_db)):
    svc.advance_cpm(db)
    return svc.consumer_map(db, account_id)


@ui.get("/audit")
def ui_audit(case_id: str | None = None, q: str | None = None, db: Session = Depends(get_db)):
    return {"events": _audit_rows(db, case_id=case_id, q=q)}


def _pctx(request: Request, user: str) -> svc.Ctx:
    return _ctx(request, user, f"portal:{user}")


@ui.post("/actions/users/{user_id}/{op}", dependencies=[Depends(_ui_write_guard)])
def ui_user_action(request: Request, user_id: str, op: str, db: Session = Depends(get_db),
                   user: str = Depends(_ui_user)):
    if op in ("disable", "enable"):
        return svc.set_user_enabled(db, _pctx(request, user), user_id, enable=op == "enable")
    if op == "activate":
        return svc.activate_user(db, _pctx(request, user), user_id)
    if op == "delete":
        svc.delete_user_blocked(db, _pctx(request, user), user_id)
    raise SimError(404, "SIM_NOT_FOUND", f"Unknown action {op}")


@ui.post("/actions/members/remove", dependencies=[Depends(_ui_write_guard)])
def ui_remove_member(request: Request, body: dict = Body(...), db: Session = Depends(get_db),
                     user: str = Depends(_ui_user)):
    svc.remove_member(db, _pctx(request, user), body.get("safeName") or "", body.get("memberName") or "")
    return {"removed": True}


@ui.post("/actions/accounts/{account_id}/{op}", dependencies=[Depends(_ui_write_guard)])
def ui_account_action(request: Request, account_id: str, op: str, db: Session = Depends(get_db),
                      user: str = Depends(_ui_user)):
    if op not in ("change", "verify", "reconcile"):
        raise SimError(404, "SIM_NOT_FOUND", f"Unknown action {op}")
    svc.request_cpm(db, _pctx(request, user), account_id, op)
    return svc.ser_account(svc.get_account(db, account_id))


@ui.post("/actions/sessions/{session_id}/terminate", dependencies=[Depends(_ui_write_guard)])
def ui_terminate(request: Request, session_id: str, db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    svc.terminate_session(db, _pctx(request, user), session_id)
    return {"terminated": True}


@ui.post("/faults", dependencies=[Depends(_ui_write_guard)])
def ui_add_fault(body: dict = Body(...), db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return _add_fault(db, body, f"portal:{user}")


@ui.delete("/faults", dependencies=[Depends(_ui_write_guard)])
def ui_clear_faults(db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return _clear_faults(db, f"portal:{user}")


@ui.put("/scenario", dependencies=[Depends(_ui_write_guard)])
def ui_scenario(body: dict = Body(...), db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return svc.set_scenario(db, body, f"portal:{user}")


@ui.post("/cpm/run-cycle", dependencies=[Depends(_ui_write_guard)])
def ui_run_cycle(db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return _run_cycle(db, f"portal:{user}")


@ui.post("/reset", dependencies=[Depends(_ui_write_guard)])
def ui_reset(db: Session = Depends(get_db), user: str = Depends(_ui_user)):
    return _reset(db, f"portal:{user}")


app.include_router(ui)

app.mount("/ui/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/ui")


@app.get("/ui", include_in_schema=False)
@app.get("/ui/{path:path}", include_in_schema=False)
def ui_index(path: str = ""):
    return FileResponse(WEB_DIR / "index.html")
