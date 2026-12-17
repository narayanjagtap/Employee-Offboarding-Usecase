"""Orchestration engine: case state, stage sequencing (design-safe gating), HITL resume, re-checks.

Three executors run the same nine stages:
  python     - built-in test executor (app/stages.py), for testing without AutomationEdge
  ae_staged  - the orchestrator triggers each AE stage workflow; AE reports the stage result back (stage split + resume)
  ae_e2e     - one AE master workflow runs Steps 1-12 itself; the orchestrator only records events and serves HITL tasks

Design-safe gating (user decision, 14 Dec 2026):
  C1 security containment starts as soon as the exit is effective and the ticket exists; it never waits for KT or HITL
  C2 notice period incomplete -> WAITING_NOTICE_PERIOD, re-evaluated (not discarded)
  C3 licence reclaim blocked by a legal hold is shown as RETAINED
  C4 device handover gates settlement and closure only, never identity containment
"""
from __future__ import annotations

import logging
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from app.ae_client import AEClient, AEError
from app.clients import Systems
from app.config import get_settings
from app.stages import HITL_DEFS, IMPL, PYTHON_NATIVE_STAGES, STAGES, StageCtx, StageFailed, new_case_id

log = logging.getLogger("orchestrator.engine")

HALTED_PREFIXES = ("HALTED_", "WAITING_")


class ExecutionRefused(RuntimeError):
    """AE-only mode: the orchestrator was asked to execute or decide something that belongs to AutomationEdge."""
E2E_WORKFLOW = "Offboarding_E2E_Orchestrator"  # default of AE_WORKFLOW_NAME (kept for imports)

# what each finished stage leads to, in design-safe mode
NEXT_AFTER = {
    "W1_S3_KT_Approval_Request": ["W2_S2_KT_Check"],
    "W2_S1_Security_Containment": ["W2_S4_Identity_Final", "W2_S1b_PAM_Credentials"],
    "W2_S2_KT_Check": ["W2_S3_Device_Handover"],
    "W2_S6_Close": [],
}

TRACK_UPDATES = {
    ("W1_S1_Intake_Ticket", "HITL_1"): {"continuity": "TICKET_REVIEW"},
    ("W1_S1_Intake_Ticket", "WAITING_NOTICE_PERIOD"): {"continuity": "WAITING_NOTICE_PERIOD"},
    ("W1_S2_KT_Initiation", "HITL_2"): {"continuity": "KT_INITIATED"},
    ("W1_S3_KT_Approval_Request", "NEXT"): {"continuity": "AWAITING_KT_APPROVAL"},
    ("W2_S1_Security_Containment", "NEXT"): {"security": "CONTAINED", "finance": "CLEARANCE_OPEN"},
    ("W2_S2_KT_Check", "NEXT"): {"continuity": "KT_APPROVED"},
    ("W2_S2_KT_Check", "HALTED_KT"): {"continuity": "HALTED_KT_NOT_APPROVED"},
    ("W2_S3_Device_Handover", "HITL_3"): {"devices": "RETURNED_INSPECTION"},
    ("W2_S3_Device_Handover", "HALTED_DEVICE"): {"devices": "PENDING_HANDOVER"},
    ("W2_S4_Identity_Final", "HITL_4"): {"identity": "VERIFIED_AD_NOT_CONFIGURED"},
    ("W2_S5_Settlement", "NEXT"): {"finance": "PAID_VERIFIED"},
    ("W2_S5_Settlement", "HALTED_FINANCE"): {"finance": "AWAITING_PAYROLL_APPROVALS"},
    ("W2_S5_Settlement", "HALTED_PAYMENT_VERIFICATION"): {"finance": "PAYMENT_SUBMITTED"},
    ("W2_S6_Close", "NEXT"): {"closure": "CLOSED"},
    ("W2_S6_Close", "HALTED_PAM_ROTATION"): {"closure": "WAITING_PAM_ROTATION"},
}


class Engine:
    def __init__(self, store, systems_factory=Systems, ae_factory=AEClient, workers: int = 4):
        self.store = store
        self.systems_factory = systems_factory
        self.ae_factory = ae_factory
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="stage")
        self.lock = threading.RLock()
        self._stop = threading.Event()
        self._ticker: threading.Thread | None = None
        self._hitl_checked: dict[str, float] = {}

    # ------------------------------------------------------------------ cases
    def start_case(self, employee_id: str, executor: str | None = None, wait: bool = False) -> dict:
        if get_settings().ae_only:
            raise ExecutionRefused("Cases are started by AutomationEdge (P_Run_Mode STAGE or E2E); the monitor does not read Workday.")
        executor = executor or get_settings().default_executor
        sysx = self.systems_factory()
        rows = [r for r in sysx.workday_requests("all", employee_id) if r.get("offboarding_status") != "COMPLETED"]
        if not rows:
            raise ValueError(f"No approved, open Workday exit for {employee_id}. Initiate and approve the exit in Workday first.")
        row = rows[0]
        existing = self.store.case_by_exit(row["exit_id"])
        if existing and existing["status"] not in ("CLOSED", "CANCELLED"):
            return existing
        case = self.store.create_case(new_case_id(employee_id), employee_id, row["employee_name"], row["exit_id"], executor,
                                      {"Employee_ID": employee_id, "Exit_ID": row["exit_id"], "Gating_Mode": get_settings().gating_mode})
        self.store.add_event({"case_id": case["case_id"], "workflow": "Orchestrator", "step": "Case created", "status": "INFO",
                              "detail": f"Exit {row['exit_id']} ({row['exit_status']}), executor={executor}", "employee_id": employee_id})
        if executor == "ae_e2e":
            self._launch_e2e(case)
        else:
            self.run_stage(case["case_id"], "W1_S1_Intake_Ticket", wait=wait)
        return self.store.case(case["case_id"])

    def register_case(self, body: dict) -> dict:
        """AE-only mode: AE has discovered the approved Workday exit (Step 1) and registers the case for monitoring.
        Idempotent per exit: an open case for the same exit is returned instead of a new one."""
        emp, exit_id = str(body.get("employee_id") or "").strip(), str(body.get("exit_id") or "").strip()
        if not emp or not exit_id:
            raise ValueError("employee_id and exit_id are required")
        executor = body.get("executor") or "ae_staged"
        if executor not in ("ae_staged", "ae_e2e"):
            raise ValueError("executor must be ae_staged or ae_e2e")
        existing = self.store.case_by_exit(exit_id)
        if existing and existing["status"] not in ("CLOSED", "CANCELLED"):
            return existing
        ctx = {"Employee_ID": emp, "Exit_ID": exit_id, "Gating_Mode": get_settings().gating_mode, **(body.get("context") or {})}
        case = self.store.create_case(new_case_id(emp), emp, body.get("employee_name") or emp, exit_id, executor, ctx)
        self.store.add_event({"case_id": case["case_id"], "workflow": "Orchestrator", "step": "Case registered by AutomationEdge",
                              "status": "INFO", "system": "AutomationEdge", "employee_id": emp,
                              "detail": f"Exit {exit_id}, executor={executor}"})
        return case

    def intake_scan(self, executor: str | None = None) -> list[dict]:
        """Workflow 1 Step 1 for every pending Workday request; waiting cases are re-evaluated (C2)."""
        if get_settings().ae_only:
            raise ExecutionRefused("Intake runs in AutomationEdge (WF_W1_S1_Intake_Ticket); the monitor does not read Workday.")
        out = []
        for r in self.systems_factory().workday_requests("pending"):
            c = self.store.case_by_exit(r["exit_id"])
            if c is None:
                out.append(self.start_case(r["employee_id"], executor))
            elif c["status"] == "WAITING_NOTICE_PERIOD":
                self.run_stage(c["case_id"], "W1_S1_Intake_Ticket")
                out.append(c)
        return out

    # ------------------------------------------------------------------ stages
    def run_stage(self, case_id: str, stage: str, wait: bool = False):
        with self.lock:
            case = self.store.case(case_id)
            if case is None or case["status"] in ("CLOSED", "CANCELLED"):
                return None
            if self.store.stage_done(case_id, stage):
                return None  # never re-run a completed stage
            if self.store.stage_running(case_id, stage):
                return None
            run = self.store.start_run(case_id, stage, STAGES[stage]["workflow"], case["executor"])
            self.store.update_case(case_id, phase=stage, status="RUNNING" if case["status"] != "ATTENTION" else "RUNNING")
        fut = self.pool.submit(self._execute, case_id, run, stage)
        if wait:
            fut.result()
        return run

    def _execute(self, case_id: str, run: dict, stage: str) -> None:
        case = self.store.case(case_id)
        try:
            ae_only = get_settings().ae_only
            if ae_only and case["executor"] not in ("ae_staged", "ae_e2e"):
                raise ExecutionRefused(f"Executor {case['executor']} is disabled: AutomationEdge is the only execution engine")
            if case["executor"] == "python" or (case["executor"] == "ae_staged" and stage in PYTHON_NATIVE_STAGES and not ae_only):
                x = StageCtx(self.store, self.systems_factory(), case, run, stage)
                x.event(f"Stage started - {STAGES[stage]['title']}", "STARTED", f"Prompt step(s) {STAGES[stage]['steps']}")
                result = IMPL[stage](x)
                self.handle_result(run["run_id"], result)
            elif case["executor"] == "ae_staged":
                ae = self.ae_factory()
                params = self.ae_params(case, run, stage)
                rid = ae.execute(get_settings().ae_workflow_name, params)
                self.store.set_run_ae_request(run["run_id"], rid)
                self.store.add_event({"case_id": case_id, "run_id": run["run_id"], "workflow": STAGES[stage]["workflow"],
                                      "stage": stage, "step": "AE workflow triggered", "status": "STARTED", "system": "AutomationEdge",
                                      "detail": f"{get_settings().ae_workflow_name} (STAGE {stage}) request {rid}",
                                      "employee_id": case["employee_id"]})
                # AE posts the stage result to /v1/stage-runs/{run_id}/result when it finishes
        except StageFailed as e:
            self.handle_result(run["run_id"], {"outcome": "FAILED", "detail": {"error": str(e)}})
        except ExecutionRefused as e:
            self.store.add_event({"case_id": case_id, "run_id": run["run_id"], "stage": stage, "step": "Execution refused",
                                  "status": "FAILED", "system": "Orchestrator", "error": str(e)})
            self.handle_result(run["run_id"], {"outcome": "FAILED", "detail": {"error": str(e)}})
        except AEError as e:
            self.store.add_event({"case_id": case_id, "run_id": run["run_id"], "stage": stage, "step": "AE workflow trigger",
                                  "status": "FAILED", "system": "AutomationEdge", "error": str(e)})
            self.handle_result(run["run_id"], {"outcome": "FAILED", "detail": {"error": str(e)}})
        except Exception as e:  # noqa: BLE001
            log.exception("stage %s crashed", stage)
            self.store.add_event({"case_id": case_id, "run_id": run["run_id"], "stage": stage, "step": "Stage crashed",
                                  "status": "FAILED", "error": f"{type(e).__name__}: {e}", "data": {"trace": traceback.format_exc()[-1500:]}})
            self.handle_result(run["run_id"], {"outcome": "FAILED", "detail": {"error": str(e)}})

    def ae_params(self, case: dict, run: dict, stage: str, mode: str = "STAGE") -> dict:
        s = get_settings()
        c = case["context"]
        return {"P_Run_Mode": mode, "P_Case_ID": case["case_id"], "P_Run_ID": run["run_id"], "P_Current_Step": stage,
                "P_Employee_ID": case["employee_id"], "P_Exit_ID": case["exit_id"], "P_Ticket_Number": c.get("Ticket_Number"),
                "P_Ticket_Sys_ID": c.get("Ticket_Sys_ID"), "P_Orchestrator_BaseURL": s.public_url}

    def handle_result(self, run_id: str, result: dict) -> dict:
        run = self.store.run(run_id)
        if run is None:
            raise KeyError(run_id)
        if run["status"] != "RUNNING":
            return run  # duplicate callback: idempotent
        outcome = result.get("outcome", "FAILED")
        status = "FAILED" if outcome == "FAILED" else "HALTED" if outcome.startswith(HALTED_PREFIXES) else "COMPLETED"
        run = self.store.finish_run(run_id, status, outcome, result.get("detail"))
        case_id, stage = run["case_id"], run["stage"]
        case = self.store.case(case_id)
        self.store.add_event({"case_id": case_id, "run_id": run_id, "workflow": STAGES[stage]["workflow"], "stage": stage,
                              "step": f"Stage result - {outcome}", "status": "FAILED" if status == "FAILED" else "HALTED" if status == "HALTED" else "SUCCESS",
                              "detail": STAGES[stage]["title"], "employee_id": case["employee_id"],
                              "ticket_number": case["context"].get("Ticket_Number")})
        tracks = {**TRACK_UPDATES.get((stage, outcome), {}), **(result.get("tracks") or {})}  # a stage may refine its track
        if status == "FAILED":
            self.store.update_case(case_id, status="ATTENTION", tracks=tracks)
            return run
        if outcome == "WAITING_NOTICE_PERIOD":
            self.store.update_case(case_id, status="WAITING_NOTICE_PERIOD", tracks=tracks)
            return run
        if outcome.startswith("HITL_"):
            n = int(outcome.split("_")[1])
            h = result.get("hitl") or {}
            d = HITL_DEFS[n]
            self.store.create_hitl(case_id, n, h.get("title", d["title"]), h.get("role", d["role"]),
                                   get_settings().hitl_reviewer_email, h.get("payload", {}), h.get("resume_stage", d["resume"]))
        self.store.update_case(case_id, status=self._case_status(case_id), tracks=tracks)
        if case["executor"] != "ae_e2e":
            self._advance(case_id, stage, outcome)
        return run

    def _advance(self, case_id: str, stage: str, outcome: str) -> None:
        if stage == "W1_S1_Intake_Ticket" and outcome == "HITL_1":
            self.run_stage(case_id, "W2_S1_Security_Containment")  # C1: containment at T0, not after KT/HITL
        for nxt in NEXT_AFTER.get(stage, []) if outcome == "NEXT" else []:
            self.run_stage(case_id, nxt)
        if stage == "W2_S5_Settlement" and outcome == "NEXT":
            self.run_stage(case_id, "W2_S6_Close")
        if stage in PYTHON_NATIVE_STAGES and outcome == "NEXT":
            self._maybe_close(case_id)
        if stage == "W2_S6_Close" and outcome == "NEXT":
            self.store.update_case(case_id, status="CLOSED", phase="CLOSED")
            self.store.add_event({"case_id": case_id, "workflow": "Orchestrator", "step": "Case closed", "status": "SUCCESS",
                                  "detail": "All tracks complete"})

    def _maybe_close(self, case_id: str) -> None:
        """Closure halted only because of CyberArk: run it again once the rotation is verified or declined."""
        r = self._latest_runs(case_id).get("W2_S6_Close")
        if r and r["status"] == "HALTED":
            self.run_stage(case_id, "W2_S6_Close")

    def _case_status(self, case_id: str) -> str:
        if self.store.hitl_list("PENDING", case_id):
            return "AWAITING_REVIEW"
        runs = self.store.runs(case_id)
        if any(r["status"] == "RUNNING" for r in runs):
            return "RUNNING"
        if any(r["status"] == "HALTED" for r in self._latest_runs(case_id).values()):
            return "HALTED"
        return "OPEN"

    def _latest_runs(self, case_id: str) -> dict[str, dict]:
        latest: dict[str, dict] = {}
        for r in self.store.runs(case_id):
            latest[r["stage"]] = r
        return latest

    # ------------------------------------------------------------------ HITL
    def decide(self, task_id: str, decision: str, by: str, comment: str | None, source: str = "control_centre") -> dict:
        if get_settings().ae_only and source != "ae":
            raise ExecutionRefused("HITL decisions are made in ServiceNow (My Approvals); AutomationEdge reports them.")
        decision = decision.upper()
        if decision not in ("APPROVED", "REJECTED"):
            raise ValueError("decision must be APPROVED or REJECTED")
        t = self.store.hitl(task_id)
        if t is None:
            raise KeyError(task_id)
        if t["status"] != "PENDING":
            return t
        t = self.store.decide_hitl(task_id, decision, by, comment)
        case = self.store.case(t["case_id"])
        self.store.add_event({"case_id": t["case_id"], "workflow": "ServiceNow approval (via AE)" if source == "ae" else "Control Centre",
                              "step": f"HITL #{t['checkpoint']} - {t['title']}",
                              "hitl_stage": f"HITL_{t['checkpoint']}", "status": decision, "detail": f"by {by}: {comment or ''}".strip(),
                              "employee_id": case["employee_id"], "ticket_number": case["context"].get("Ticket_Number")})
        if decision == "REJECTED" and t["checkpoint"] == 5:
            # declining the rotation is a recorded risk exception, not a case failure: containment stays in force
            self.store.update_case(t["case_id"], context={"PAM_Status": "DECLINED"}, tracks={"pam": "ROTATION_DECLINED_EXCEPTION"})
            self.store.add_event({"case_id": t["case_id"], "workflow": "Control Centre", "step": "CyberArk rotation declined - exception recorded",
                                  "status": "INFO", "system": "CyberArk", "employee_id": case["employee_id"],
                                  "detail": "Shared credential stays unrotated by decision of the PAM owner; vault user disabled and "
                                            "memberships removed remain in force", "ticket_number": case["context"].get("Ticket_Number")})
            self.store.update_case(t["case_id"], status=self._case_status(t["case_id"]))
            if case["executor"] != "ae_e2e":
                self._maybe_close(t["case_id"])
            return t
        if decision == "REJECTED":
            self.store.update_case(t["case_id"], status="ATTENTION",
                                   tracks={"continuity" if t["checkpoint"] <= 2 else "closure": f"REJECTED_AT_HITL_{t['checkpoint']}"})
            return t
        self.store.update_case(t["case_id"], status=self._case_status(t["case_id"]))
        if case["executor"] == "ae_e2e":
            return t  # the AE master workflow polls the task and continues by itself
        if t["checkpoint"] in (1, 2, 5):
            self.run_stage(t["case_id"], t["resume_stage"])
        else:
            self._maybe_settlement(t["case_id"])
        return t

    def _maybe_settlement(self, case_id: str) -> None:
        # C4: device handover (HITL 3) and pre-settlement clearance (HITL 4) both gate settlement; neither gates containment
        if self.store.hitl_approved(case_id, 3) and self.store.hitl_approved(case_id, 4):
            self.run_stage(case_id, "W2_S5_Settlement")

    # ------------------------------------------------------------------ re-checks / retries
    def recheck(self, case_id: str) -> list[str]:
        """Re-run halted or failed stages (KT pending, device pending, finance, waiting notice, failures)."""
        rerun = []
        for stage, r in self._latest_runs(case_id).items():
            if r["status"] in ("HALTED", "FAILED") and not self.store.stage_done(case_id, stage):
                if self.run_stage(case_id, stage):
                    rerun.append(stage)
        return rerun

    def start_ticker(self, seconds: int) -> None:
        if seconds <= 0 or self._ticker:
            return

        def loop():
            while not self._stop.wait(seconds):
                try:
                    for c in self.store.cases():
                        if c["executor"] in ("python", "ae_staged") and c["status"] in ("HALTED",):
                            self.recheck(c["case_id"])
                    if get_settings().ae_only:
                        self.poll_hitl_in_ae()
                except Exception:  # noqa: BLE001
                    log.exception("ticker")
        self._ticker = threading.Thread(target=loop, name="recheck-ticker", daemon=True)
        self._ticker.start()

    def poll_hitl_in_ae(self, now: float | None = None) -> list[str]:
        """STAGE mode, AE-only: a stage run opens its ServiceNow approval and ends (no AE job blocks for hours). This asks
        AutomationEdge to read each pending approval once (P_Current_Step=HITL_CHECK); AE reports a decision through
        /v1/hitl/{id}/decision. The orchestrator itself never reads ServiceNow. E2E runs wait in place instead."""
        now = time.monotonic() if now is None else now
        every = max(int(__import__("os").getenv("ORCH_HITL_CHECK_SECONDS", "60")), 10)
        sent = []
        for t in self.store.hitl_list(status="PENDING"):
            ref = t.get("external_ref") or {}
            case = self.store.case(t["case_id"])
            if not ref.get("task_sys_id") or case is None or case["executor"] != "ae_staged":
                continue
            if now - self._hitl_checked.get(t["task_id"], -1e9) < every:
                continue
            self._hitl_checked[t["task_id"]] = now
            c = case["context"]
            params = {"P_Run_Mode": "STAGE", "P_Current_Step": "HITL_CHECK", "P_Case_ID": case["case_id"], "P_Run_ID": "",
                      "P_Employee_ID": case["employee_id"], "P_Exit_ID": case["exit_id"], "P_Ticket_Number": c.get("Ticket_Number"),
                      "P_Ticket_Sys_ID": c.get("Ticket_Sys_ID"), "P_Orchestrator_BaseURL": get_settings().public_url,
                      "P_Checkpoint": str(t["checkpoint"]), "P_HITL_Task_ID": t["task_id"], "P_HITL_SN_Task": ref["task_sys_id"],
                      "P_HITL_SN_Task_No": ref.get("task_number") or ""}
            try:
                self.ae_factory().execute(get_settings().ae_workflow_name, params)
                sent.append(t["task_id"])
            except AEError as e:
                log.warning("HITL check for %s not triggered: %s", t["task_id"], e)
        return sent

    def stop(self) -> None:
        self._stop.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------------ AE end-to-end mode
    def _launch_e2e(self, case: dict) -> None:
        run = self.store.start_run(case["case_id"], "W1_S1_Intake_Ticket", "E2E master workflow", "ae_e2e")
        try:
            rid = self.ae_factory().execute(get_settings().ae_workflow_name, self.ae_params(case, run, "W1_S1_Intake_Ticket", "E2E"))
            self.store.set_run_ae_request(run["run_id"], rid)
            self.store.add_event({"case_id": case["case_id"], "workflow": "Orchestrator", "step": "AE E2E workflow triggered",
                                  "status": "STARTED", "system": "AutomationEdge", "detail": f"{get_settings().ae_workflow_name} (E2E) request {rid}"})
        except AEError as e:
            self.handle_result(run["run_id"], {"outcome": "FAILED", "detail": {"error": str(e)}})

    def ae_stage_started(self, case_id: str, stage: str) -> dict:
        """E2E mode: the AE master workflow registers each stage it starts (returns the run id to report against)."""
        case = self.store.case(case_id)
        if case is None:
            raise KeyError(case_id)
        for r in self.store.runs(case_id):
            if r["stage"] == stage and r["status"] == "RUNNING":
                return r
        run = self.store.start_run(case_id, stage, STAGES[stage]["workflow"], case["executor"])
        self.store.update_case(case_id, phase=stage, status="RUNNING")
        return run
