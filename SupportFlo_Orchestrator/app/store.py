"""SQLite store for cases, stage runs, step events, HITL tasks, captured emails and evidence.

One connection guarded by a lock; every write publishes a change on the event bus so the Control Centre updates live.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.bus import bus

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
  case_id TEXT PRIMARY KEY, employee_id TEXT, employee_name TEXT, exit_id TEXT, status TEXT, phase TEXT,
  executor TEXT, ticket_number TEXT, ticket_sys_id TEXT, context TEXT, tracks TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS stage_runs (
  run_id TEXT PRIMARY KEY, case_id TEXT, stage TEXT, workflow TEXT, executor TEXT, status TEXT, outcome TEXT,
  ae_request_id TEXT, detail TEXT, started_at TEXT, ended_at TEXT);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, case_id TEXT, run_id TEXT, workflow TEXT, stage TEXT, step TEXT,
  system TEXT, hitl_stage TEXT, status TEXT, detail TEXT, error TEXT, employee_id TEXT, ticket_number TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS hitl_tasks (
  task_id TEXT PRIMARY KEY, case_id TEXT, checkpoint INTEGER, title TEXT, role TEXT, reviewer_email TEXT,
  status TEXT, payload TEXT, decision_by TEXT, comment TEXT, created_at TEXT, decided_at TEXT, resume_stage TEXT);
CREATE TABLE IF NOT EXISTS emails (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, case_id TEXT, template TEXT, sender TEXT, recipients TEXT,
  cc TEXT, subject TEXT, body TEXT, raw_size INTEGER);
CREATE INDEX IF NOT EXISTS ix_events_case ON events(case_id, id);
CREATE INDEX IF NOT EXISTS ix_hitl_case ON hitl_tasks(case_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _row(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in ("context", "tracks", "payload", "data", "detail", "recipients", "cc", "external_ref"):
        if k in d and isinstance(d[k], str) and d[k][:1] in "[{":
            try:
                d[k] = json.loads(d[k])
            except ValueError:
                pass
    return d


class Store:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        # additive migration: where the approval lives outside the monitor (ServiceNow sc_task / approval), AE-only mode
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(hitl_tasks)").fetchall()}
        if "external_ref" not in cols:
            self.db.execute("ALTER TABLE hitl_tasks ADD COLUMN external_ref TEXT")
        self.lock = threading.RLock()
        self.enrich_event = None  # optional hook (Control Centre deep links); set by the API layer

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.lock:
            return [_row(r) for r in self.db.execute(sql, args).fetchall()]

    def _x(self, sql: str, args: tuple = ()) -> int:
        with self.lock:
            return self.db.execute(sql, args).lastrowid

    # ---------------- cases
    def create_case(self, case_id: str, employee_id: str, employee_name: str, exit_id: str, executor: str, context: dict) -> dict:
        t = now()
        tracks = {"continuity": "PENDING", "security": "PENDING", "devices": "PENDING", "identity": "PENDING",
                  "pam": "PENDING", "finance": "PENDING", "closure": "PENDING"}
        self._x("INSERT INTO cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (case_id, employee_id, employee_name, exit_id, "OPEN", "INTAKE", executor, None, None,
                 json.dumps(context), json.dumps(tracks), t, t))
        c = self.case(case_id)
        bus.publish("case", c)
        return c

    def case(self, case_id: str) -> dict | None:
        r = self._q("SELECT * FROM cases WHERE case_id=?", (case_id,))
        return r[0] if r else None

    def case_by_exit(self, exit_id: str) -> dict | None:
        r = self._q("SELECT * FROM cases WHERE exit_id=? ORDER BY created_at DESC", (exit_id,))
        return r[0] if r else None

    def cases(self) -> list[dict]:
        return self._q("SELECT * FROM cases ORDER BY created_at DESC")

    def update_case(self, case_id: str, *, context: dict | None = None, tracks: dict | None = None, **cols: Any) -> dict:
        with self.lock:
            c = self.case(case_id)
            if c is None:
                raise KeyError(case_id)
            if context:
                cols["context"] = json.dumps({**c["context"], **context})
            if tracks:
                cols["tracks"] = json.dumps({**c["tracks"], **tracks})
            cols["updated_at"] = now()
            self._x(f"UPDATE cases SET {', '.join(f'{k}=?' for k in cols)} WHERE case_id=?", (*cols.values(), case_id))
            c = self.case(case_id)
        bus.publish("case", c)
        return c

    # ---------------- stage runs
    def start_run(self, case_id: str, stage: str, workflow: str, executor: str) -> dict:
        rid = f"run-{uuid.uuid4().hex[:12]}"
        self._x("INSERT INTO stage_runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (rid, case_id, stage, workflow, executor, "RUNNING", None, None, None, now(), None))
        r = self.run(rid)
        bus.publish("stage", r)
        return r

    def run(self, run_id: str) -> dict | None:
        r = self._q("SELECT * FROM stage_runs WHERE run_id=?", (run_id,))
        return r[0] if r else None

    def runs(self, case_id: str) -> list[dict]:
        return self._q("SELECT * FROM stage_runs WHERE case_id=? ORDER BY started_at", (case_id,))

    def finish_run(self, run_id: str, status: str, outcome: str, detail: Any = None, ae_request_id: str | None = None) -> dict:
        self._x("UPDATE stage_runs SET status=?, outcome=?, detail=?, ended_at=?, ae_request_id=COALESCE(?, ae_request_id) WHERE run_id=?",
                (status, outcome, json.dumps(detail) if detail is not None else None, now(), ae_request_id, run_id))
        r = self.run(run_id)
        bus.publish("stage", r)
        return r

    def set_run_ae_request(self, run_id: str, ae_request_id: str) -> None:
        self._x("UPDATE stage_runs SET ae_request_id=? WHERE run_id=?", (ae_request_id, run_id))

    def stage_done(self, case_id: str, stage: str) -> dict | None:
        r = self._q("SELECT * FROM stage_runs WHERE case_id=? AND stage=? AND status='COMPLETED' ORDER BY ended_at DESC", (case_id, stage))
        return r[0] if r else None

    def stage_running(self, case_id: str, stage: str) -> bool:
        return bool(self._q("SELECT 1 FROM stage_runs WHERE case_id=? AND stage=? AND status='RUNNING'", (case_id, stage)))

    # ---------------- events
    def add_event(self, ev: dict) -> dict:
        ev = {"ts": now(), **ev}
        eid = self._x("INSERT INTO events (ts, case_id, run_id, workflow, stage, step, system, hitl_stage, status, detail, error,"
                      " employee_id, ticket_number, data) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (ev["ts"], ev.get("case_id"), ev.get("run_id"), ev.get("workflow"), ev.get("stage"), ev.get("step"),
                       ev.get("system"), ev.get("hitl_stage"), ev.get("status"), ev.get("detail"), ev.get("error"),
                       ev.get("employee_id"), ev.get("ticket_number"), json.dumps(ev.get("data")) if ev.get("data") is not None else None))
        out = self._q("SELECT * FROM events WHERE id=?", (eid,))[0]
        if self.enrich_event is not None:
            out = self.enrich_event(dict(out))
        bus.publish("event", out)
        return out

    def events(self, case_id: str | None = None, after: int = 0, limit: int = 500) -> list[dict]:
        if case_id:
            return self._q("SELECT * FROM events WHERE case_id=? AND id>? ORDER BY id LIMIT ?", (case_id, after, limit))
        return self._q("SELECT * FROM (SELECT * FROM events WHERE id>? ORDER BY id DESC LIMIT ?) ORDER BY id", (after, limit))

    # ---------------- HITL
    def create_hitl(self, case_id: str, checkpoint: int, title: str, role: str, reviewer: str, payload: dict, resume_stage: str | None) -> dict:
        # one live task per checkpoint: a pending or approved task is reused; a rejected one allows a new review
        existing = self._q("SELECT * FROM hitl_tasks WHERE case_id=? AND checkpoint=? AND status IN ('PENDING','APPROVED')"
                           " ORDER BY created_at DESC", (case_id, checkpoint))
        if existing:
            return existing[0]
        tid = f"hitl-{uuid.uuid4().hex[:10]}"
        self._x("INSERT INTO hitl_tasks (task_id, case_id, checkpoint, title, role, reviewer_email, status, payload, decision_by,"
                " comment, created_at, decided_at, resume_stage) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tid, case_id, checkpoint, title, role, reviewer, "PENDING", json.dumps(payload), None, None, now(), None, resume_stage))
        t = self.hitl(tid)
        bus.publish("hitl", t)
        return t

    def set_hitl_external(self, task_id: str, ref: dict) -> dict:
        """Where the approval is actually decided (e.g. ServiceNow sc_task + sysapproval_approver), for display only."""
        with self.lock:
            self._x("UPDATE hitl_tasks SET external_ref=? WHERE task_id=?", (json.dumps(ref), task_id))
            t = self.hitl(task_id)
        bus.publish("hitl", t)
        return t

    def hitl(self, task_id: str) -> dict | None:
        r = self._q("SELECT * FROM hitl_tasks WHERE task_id=?", (task_id,))
        return r[0] if r else None

    def hitl_list(self, status: str | None = None, case_id: str | None = None) -> list[dict]:
        sql, args = "SELECT * FROM hitl_tasks WHERE 1=1", []
        if status:
            sql += " AND status=?"; args.append(status)
        if case_id:
            sql += " AND case_id=?"; args.append(case_id)
        return self._q(sql + " ORDER BY created_at DESC", tuple(args))

    def hitl_approved(self, case_id: str, checkpoint: int) -> bool:
        return bool(self._q("SELECT 1 FROM hitl_tasks WHERE case_id=? AND checkpoint=? AND status='APPROVED'", (case_id, checkpoint)))

    def decide_hitl(self, task_id: str, decision: str, by: str, comment: str | None) -> dict:
        with self.lock:
            t = self.hitl(task_id)
            if t is None:
                raise KeyError(task_id)
            if t["status"] != "PENDING":
                return t
            self._x("UPDATE hitl_tasks SET status=?, decision_by=?, comment=?, decided_at=? WHERE task_id=?",
                    (decision, by, comment, now(), task_id))
            t = self.hitl(task_id)
        bus.publish("hitl", t)
        return t

    # ---------------- emails
    def add_email(self, case_id: str | None, template: str | None, sender: str, to: list[str], cc: list[str],
                  subject: str, body: str, raw_size: int) -> dict:
        eid = self._x("INSERT INTO emails (ts, case_id, template, sender, recipients, cc, subject, body, raw_size) VALUES (?,?,?,?,?,?,?,?,?)",
                      (now(), case_id, template, sender, json.dumps(to), json.dumps(cc), subject, body, raw_size))
        e = self._q("SELECT * FROM emails WHERE id=?", (eid,))[0]
        bus.publish("email", e)
        return e

    def emails(self, case_id: str | None = None) -> list[dict]:
        if case_id:
            return self._q("SELECT * FROM emails WHERE case_id=? ORDER BY id DESC", (case_id,))
        return self._q("SELECT * FROM emails ORDER BY id DESC LIMIT 300")

    def wipe(self) -> None:
        with self.lock:
            for t in ("cases", "stage_runs", "events", "hitl_tasks", "emails"):
                self.db.execute(f"DELETE FROM {t}")
        bus.publish("reset", {})
