"""SupportFlo Orchestrator API (port 8000) and the Control Centre host.

/api/...   Control Centre (bound to 127.0.0.1; the demo runs on one laptop)
/v1/...    AutomationEdge callbacks (Bearer P_Orchestrator_Token)
/api/stream  Server-Sent Events for real-time execution
"""
from __future__ import annotations

import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import Body, Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import mailer, scenario
from app.ae_client import AEClient
from app.bus import bus
from app.clients import CallError
from app.config import get_settings
from app.engine import Engine, ExecutionRefused
from app.stages import HITL_DEFS, STAGES, handle_intune_callback, record_intune_callback
from app.store import Store
from app.ui_links import EventEnricher, case_links, portals

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("orchestrator")


def create_app(store: Store | None = None, engine: Engine | None = None, start_background: bool = True) -> FastAPI:
    s = get_settings()
    store = store or Store(s.db_path)
    engine = engine or Engine(store)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        bus.bind(asyncio.get_running_loop())
        ctl = None
        if start_background:
            try:
                ctl = mailer.start_catcher(store)
            except OSError as e:
                log.error("mail catcher could not start on port %s: %s", s.smtp_port, e)
            engine.start_ticker(int(__import__("os").getenv("ORCH_RECHECK_SECONDS", "30")))
        yield
        if ctl:
            ctl.stop()
        engine.stop()

    app = FastAPI(title="SupportFlo Orchestrator", version="1.0.0", lifespan=lifespan)
    app.state.store, app.state.engine = store, engine

    @app.exception_handler(CallError)
    async def call_error(_: Request, e: CallError):
        return JSONResponse(status_code=502, content={"error": str(e), "system": e.system, "status": e.status})

    @app.exception_handler(KeyError)
    async def key_error(_: Request, e: KeyError):
        return JSONResponse(status_code=404, content={"error": f"Not found: {e}"})

    @app.exception_handler(ValueError)
    async def value_error(_: Request, e: ValueError):
        return JSONResponse(status_code=400, content={"error": str(e)})

    @app.exception_handler(ExecutionRefused)
    async def refused(_: Request, e: ExecutionRefused):
        return JSONResponse(status_code=403, content={"error": str(e), "monitoring_only": True})

    @app.exception_handler(RuntimeError)
    async def runtime_error(_: Request, e: RuntimeError):
        return JSONResponse(status_code=409, content={"error": str(e)})

    def ae_auth(authorization: str | None = Header(default=None)) -> None:
        tok = s.api_token
        if not tok or not authorization or not authorization.startswith("Bearer ") or \
                not hmac.compare_digest(authorization[7:].encode(), tok.encode()):
            raise HTTPException(401, "Invalid orchestrator token")

    def monitor_only() -> None:
        """AE-only mode: the Control Centre is read-only. Anything that starts, decides, re-runs or changes something
        (or reads a platform for the offboarding) belongs to AutomationEdge."""
        if s.ae_only:
            raise ExecutionRefused("Monitoring only: execution and approvals run in AutomationEdge / ServiceNow")

    guard = [Depends(monitor_only)]
    enrich = EventEnricher(store)
    store.enrich_event = enrich

    def case_view(c: dict) -> dict:
        return {**c, "runs": store.runs(c["case_id"]), "hitl": store.hitl_list(case_id=c["case_id"])}

    # ------------------------------------------------------------------ Control Centre API
    @app.get("/api/health")
    def health():
        return {"status": "ok", "executor_default": s.default_executor, "gating_mode": s.gating_mode,
                "execution_engine": s.execution_engine,
                "smtp": f"{s.smtp_host}:{s.smtp_port}" if s.smtp_enabled else "disabled"}

    @app.get("/api/meta")
    def meta():
        return {"stages": STAGES, "hitl": HITL_DEFS, "gating_mode": s.gating_mode, "default_executor": s.default_executor,
                "executors": ["ae_staged", "ae_e2e"] if s.ae_only else ["python", "ae_staged", "ae_e2e"],
                "execution_engine": s.execution_engine, "monitoring_only": s.ae_only,
                "servicenow_url": s.sn_url, "ticket_table": s.sn_table,
                "portals": portals()}

    @app.get("/api/systems")
    def systems():
        checks = {"Workday": (s.workday_url, "/health"), "Entra ID": (s.entra_url, "/health"),
                  "M365 + Purview": (s.m365_url, "/health"), "Intune": (s.intune_url, "/api/intune/health"),
                  "Payroll": (s.payroll_url, "/health")}
        if s.ad_url:
            checks["Active Directory"] = (s.ad_url, "/health")
        if s.cyberark_url:
            checks["CyberArk"] = (s.cyberark_url, "/health")
        out = []
        with httpx.Client(timeout=4) as c:
            for name, (base, path) in checks.items():
                try:
                    r = c.get(base + path)
                    out.append({"name": name, "url": base, "ok": r.status_code < 400, "status": r.status_code})
                except httpx.HTTPError as e:
                    out.append({"name": name, "url": base, "ok": False, "status": type(e).__name__})
            if s.sn_configured:
                try:
                    r = c.get(f"{s.sn_url}/api/now/table/sys_user", params={"sysparm_limit": 1, "sysparm_fields": "sys_id"},
                              auth=(s.sn_user, s.sn_password), headers={"Accept": "application/json"}, timeout=10)
                    out.append({"name": "ServiceNow", "url": s.sn_url, "ok": r.status_code == 200, "status": r.status_code})
                except httpx.HTTPError as e:
                    out.append({"name": "ServiceNow", "url": s.sn_url, "ok": False, "status": type(e).__name__})
            else:
                out.append({"name": "ServiceNow", "url": "", "ok": False, "status": "not configured"})
        return {"systems": out}

    @app.get("/api/automationedge")
    def automationedge():
        return AEClient().status()

    @app.get("/api/cases")
    def cases():
        return {"cases": [case_view(c) for c in store.cases()]}

    @app.get("/api/cases/{case_id}")
    def case(case_id: str):
        c = store.case(case_id)
        if c is None:
            raise KeyError(case_id)
        return {**case_view(c), "events": enrich.many(store.events(case_id)), "emails": store.emails(case_id),
                "links": case_links(c)}

    @app.post("/api/cases", dependencies=guard)
    def start_case(body: dict = Body(...)):
        emp = str(body.get("employee_id") or "").strip()
        if not emp:
            raise ValueError("employee_id is required")
        return engine.start_case(emp, body.get("executor"))

    @app.post("/api/intake/scan", dependencies=guard)
    def intake_scan(body: dict = Body(default={})):
        return {"cases": engine.intake_scan(body.get("executor"))}

    @app.post("/api/cases/{case_id}/recheck", dependencies=guard)
    def recheck(case_id: str):
        return {"rerun": engine.recheck(case_id)}

    @app.post("/api/cases/{case_id}/stages/{stage}/run", dependencies=guard)
    def run_stage(case_id: str, stage: str):
        if stage not in STAGES:
            raise ValueError(f"Unknown stage {stage}")
        r = engine.run_stage(case_id, stage)
        return {"run": r, "note": None if r else "Stage already completed or running"}

    @app.get("/api/workday/requests", dependencies=guard)
    def workday_requests(status: str = "pending"):
        from app.clients import Systems
        return {"data": Systems().workday_requests(status)}

    @app.get("/api/events")
    def events(after: int = 0, case_id: str | None = None, limit: int = 300):
        return {"events": enrich.many(store.events(case_id, after, limit))}

    @app.get("/api/hitl")
    def hitl(status: str | None = "PENDING"):
        items = store.hitl_list(status or None)
        cases_by_id = {c["case_id"]: c for c in store.cases()}
        return {"tasks": [{**t, "case": {k: cases_by_id.get(t["case_id"], {}).get(k) for k in
                                         ("employee_id", "employee_name", "ticket_number")}} for t in items]}

    @app.post("/api/hitl/{task_id}/decision", dependencies=guard)
    def hitl_decide(task_id: str, body: dict = Body(...)):
        return engine.decide(task_id, str(body.get("decision", "")), str(body.get("by") or "Control Centre reviewer"),
                             body.get("comment"))

    @app.get("/api/emails")
    def emails(case_id: str | None = None):
        return {"emails": store.emails(case_id)}

    @app.get("/api/stream")
    async def stream(request: Request):
        q = bus.subscribe()

        async def gen():
            try:
                yield "event: hello\ndata: {}\n\n"
                while not await request.is_disconnected():
                    try:
                        msg = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"data: {msg}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keep-alive\n\n"
            finally:
                bus.unsubscribe(q)
        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    # ------------------------------------------------------------------ scenario (demo operator controls)
    @app.post("/api/scenario/reset", dependencies=guard)
    def scenario_reset(body: dict = Body(default={})):
        return scenario.reset_all(store, notice_complete=body.get("notice_complete", True))

    @app.post("/api/scenario/workday/prepare-exit", dependencies=guard)
    def wd_prepare(body: dict = Body(default={})):
        return scenario.workday_prepare_exit(body.get("employee_id", "EMP-10482"), make_effective=body.get("make_effective", True))

    @app.post("/api/scenario/servicenow/setup", dependencies=guard)
    def sn_setup():
        return scenario.sn_setup()

    @app.get("/api/scenario/servicenow/status", dependencies=guard)
    def sn_status():
        return scenario.sn_status()

    @app.post("/api/scenario/cases/{case_id}/kt/{decision}", dependencies=guard)
    def kt(case_id: str, decision: str):
        c = store.case(case_id)
        if c is None or not c.get("ticket_sys_id"):
            raise RuntimeError("Case has no ServiceNow ticket yet")
        return scenario.sn_kt_decision(c["ticket_sys_id"], decision)

    @app.post("/api/scenario/devices/{state}", dependencies=guard)
    def devices(state: str, body: dict = Body(default={})):
        return {"assets": scenario.sn_devices(state == "returned", body.get("only"))}

    @app.post("/api/scenario/payroll/{employee_id}/approve-clearance", dependencies=guard)
    def payroll_approve(employee_id: str):
        return scenario.payroll_approve_clearance(employee_id)

    @app.post("/api/scenario/payroll/{employee_id}/complete-payment", dependencies=guard)
    def payroll_complete(employee_id: str):
        return scenario.payroll_complete_payment(employee_id)

    @app.post("/api/scenario/intune/{device_id}/{state}", dependencies=guard)
    def intune(device_id: str, state: str):
        return scenario.intune_set_online(device_id, state == "online")

    # ------------------------------------------------------------------ system callbacks
    @app.post("/api/scenario/cyberark/unknown-consumer/{state}", dependencies=guard)
    def cyberark_unknown(state: str):
        return scenario.cyberark_unknown_consumer(state == "on")

    @app.post("/api/callbacks/intune")
    def intune_callback(body: dict = Body(...)):
        """Intune device-command completion. Only operations a case issued are accepted, and each is verified by an
        independent read of the operation before it is recorded (the callback alone changes nothing)."""
        if s.ae_only:  # the monitor never reads Intune: the callback is recorded; AE verifies by reading the operation
            return record_intune_callback(store, body)
        return handle_intune_callback(store, engine.systems_factory(), body)

    # ------------------------------------------------------------------ AutomationEdge callbacks (Bearer token)
    @app.post("/v1/events", dependencies=[Depends(ae_auth)])
    def ae_event(body: dict = Body(...)):
        """Structured step log from AE: Timestamp, Workflow_Name, Employee_ID, Ticket_Number, Step_Name, HITL_Stage, Status, Error_Details."""
        ev = {"case_id": body.get("case_id") or body.get("Case_ID"), "run_id": body.get("run_id") or body.get("Run_ID"),
              "workflow": body.get("Workflow_Name") or body.get("workflow"), "stage": body.get("stage") or body.get("Current_Step"),
              "step": body.get("Step_Name") or body.get("step"), "system": body.get("system") or body.get("System"),
              "hitl_stage": body.get("HITL_Stage") or body.get("hitl_stage"), "status": (body.get("Status") or body.get("status") or "INFO").upper(),
              "detail": body.get("detail") or body.get("Detail"), "error": body.get("Error_Details") or body.get("error"),
              "employee_id": body.get("Employee_ID") or body.get("employee_id"),
              "ticket_number": body.get("Ticket_Number") or body.get("ticket_number"), "data": body.get("data")}
        return store.add_event(ev)

    @app.post("/v1/cases", dependencies=[Depends(ae_auth)])
    def ae_case_register(body: dict = Body(...)):
        """AE discovered the approved exit in Workday (Step 1) and registers the case: {employee_id, exit_id,
        employee_name, executor: ae_staged|ae_e2e, context}. Returns the existing open case for the same exit."""
        return engine.register_case(body)

    @app.get("/v1/cases/{case_id}/context", dependencies=[Depends(ae_auth)])
    def ae_context(case_id: str):
        c = store.case(case_id)
        if c is None:
            raise KeyError(case_id)
        return {"case_id": case_id, "employee_id": c["employee_id"], "exit_id": c["exit_id"], "status": c["status"], **c["context"]}

    @app.patch("/v1/cases/{case_id}/context", dependencies=[Depends(ae_auth)])
    def ae_context_update(case_id: str, body: dict = Body(...)):
        cols: dict[str, Any] = {}
        if body.get("Ticket_Number"):
            cols["ticket_number"] = body["Ticket_Number"]
        if body.get("Ticket_Sys_ID"):
            cols["ticket_sys_id"] = body["Ticket_Sys_ID"]
        return store.update_case(case_id, context=body, **cols)["context"]

    @app.post("/v1/cases/{case_id}/stage-runs", dependencies=[Depends(ae_auth)])
    def ae_stage_start(case_id: str, body: dict = Body(...)):
        return engine.ae_stage_started(case_id, body["stage"])

    @app.post("/v1/stage-runs/{run_id}/result", dependencies=[Depends(ae_auth)])
    def ae_stage_result(run_id: str, body: dict = Body(...)):
        """outcome: NEXT | HITL_1..5 | WAITING_NOTICE_PERIOD | HALTED_* | FAILED; optional hitl {payload}."""
        return engine.handle_result(run_id, body)

    @app.post("/v1/cases/{case_id}/hitl", dependencies=[Depends(ae_auth)])
    def ae_hitl_create(case_id: str, body: dict = Body(...)):
        n = int(body["checkpoint"])
        d = HITL_DEFS[n]
        t = store.create_hitl(case_id, n, d["title"], d["role"], body.get("approver") or s.hitl_reviewer_email,
                              body.get("payload") or {}, d["resume"])
        if body.get("external_ref"):
            t = store.set_hitl_external(t["task_id"], body["external_ref"])
        if t["status"] == "PENDING":
            store.update_case(case_id, status="AWAITING_REVIEW")
        return t

    @app.post("/v1/hitl/{task_id}/decision", dependencies=[Depends(ae_auth)])
    def ae_hitl_decision(task_id: str, body: dict = Body(...)):
        """AE reports the decision it read from the ServiceNow approval: {decision: APPROVED|REJECTED, by, comment}."""
        return engine.decide(task_id, str(body.get("decision", "")), str(body.get("by") or "ServiceNow approver"),
                             body.get("comment"), source="ae")

    @app.get("/v1/hitl/{task_id}", dependencies=[Depends(ae_auth)])
    def ae_hitl_get(task_id: str):
        t = store.hitl(task_id)
        if t is None:
            raise KeyError(task_id)
        return {"task_id": task_id, "status": t["status"], "decision_by": t["decision_by"], "comment": t["comment"],
                "external_ref": t.get("external_ref")}

    # ------------------------------------------------------------------ Control Centre static files
    ui = Path(s.ui_dir)
    if ui.exists():
        app.mount("/assets", StaticFiles(directory=ui / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            f = ui / path
            if path and f.is_file():
                return FileResponse(f)
            return FileResponse(ui / "index.html")

    return app


app = create_app() if __name__ != "__main__" and __import__("os").getenv("ORCH_NO_APP") != "1" else None
