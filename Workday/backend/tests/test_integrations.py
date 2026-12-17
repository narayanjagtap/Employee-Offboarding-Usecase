"""WDT-INT: webhooks (signed, ordered, retried), console HR mutations (correct / rescind / end additional job / rehire), CSV import,
reconciliation, fault injection and the admin clock. These are the flows SupportFlo consumes."""
import hashlib
import hmac
import json

import httpx

from app.core.db import new_session
from app.services import outbox
from tests.conftest import drain

EMP = "EMPLOYMENT-10482-IN"


def _approve_all(env, subject: str):
    env.login("hr.admin")
    while True:
        tasks = [t for t in env.c.get("/console/v1/tasks?scope=all").json()["data"] if t["event"]["subject_worker_id"] == subject]
        if not tasks:
            return
        r = env.cpost(f"/console/v1/tasks/{tasks[0]['step_wid']}/approve", {"comment": "ok"})
        assert r.status_code == 200, r.text


def _initiate(env, worker_id: str, **extra):
    env.login("hr.admin")
    w = env.c.get(f"/console/v1/workers?search={worker_id}").json()["data"][0]
    body = {"worker_wid": w["wid"], "termination_date": "2026-12-18", "primary_reason": "TERM_VOLUNTARY_RESIGNATION", **extra}
    r = env.cpost("/console/v1/terminations", body)
    assert r.status_code == 201, r.text
    return r.json()


def test_webhook_signed_delivery_and_retry(env):
    env.login("integration.admin")
    for old in env.c.get("/console/v1/webhook-subscriptions").json()["data"]:  # subscriptions are config and survive reseeds
        assert env.cpost(f"/console/v1/webhook-subscriptions/{old['id']}", method="DELETE").status_code == 200
    r = env.cpost("/console/v1/webhook-subscriptions", {"name": "supportflo", "url": "http://hooks.test/workday",
                                                        "event_types": ["EXIT_APPROVED", "EXIT_UPDATED", "EXIT_RESCINDED"]})
    assert r.status_code == 201
    secret = r.json()["secret"]
    dup = env.cpost("/console/v1/webhook-subscriptions", {"name": "supportflo", "url": "http://hooks.test/other"})
    assert dup.status_code == 409
    assert secret not in env.c.get("/console/v1/webhook-subscriptions").text
    t = _initiate(env, "EMP-10482")
    _approve_all(env, "EMP-10482")
    seen, calls = [], {"n": 0}

    def handler(req: httpx.Request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503)
        ts, sig = req.headers["X-WDSim-Timestamp"], req.headers["X-WDSim-Signature"]
        expected = "v1=" + hmac.new(secret.encode(), ts.encode() + b"." + req.content, hashlib.sha256).hexdigest()
        assert expected in sig.split(",")
        seen.append(json.loads(req.content))
        return httpx.Response(204)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    db = new_session()
    try:
        assert outbox.deliver_due(db, client=client) == 1          # first attempt -> 503 -> retry scheduled (backoff)
        far = lambda _tid: __import__("datetime").datetime(2030, 1, 1, tzinfo=__import__("datetime").timezone.utc)  # noqa: E731
        assert outbox.deliver_due(db, client=client, now_fn=far) == 1
    finally:
        db.close()
    assert [e["event_type"] for e in seen] == ["EXIT_APPROVED"] and seen[0]["exit_id"] == t["exit_id"]
    env.login("integration.admin")
    ev = env.c.get(f"/console/v1/integration-events?exit_id={t['exit_id']}").json()["data"][0]
    assert [d["status"] for d in ev["deliveries"]] == ["RETRIED", "SUCCEEDED"]


def test_correction_and_rescind_emit_versioned_events(env):
    t = _initiate(env, "EMP-10482", termination_date="2026-12-18")
    _approve_all(env, "EMP-10482")
    detail = env.c.get(f"/console/v1/terminations/{t['exit_id']}").json()
    v = detail["source_version"]
    r = env.cpost(f"/console/v1/terminations/{t['exit_id']}/correct", {"expected_source_version": v, "termination_date": "2026-12-20",
                                                                     "comment": "date corrected"})
    assert r.status_code == 200, r.text
    stale = env.cpost(f"/console/v1/terminations/{t['exit_id']}/correct", {"expected_source_version": v, "termination_date": "2026-12-21",
                                                                         "comment": "stale"})
    assert stale.status_code == 409
    ex = env.get(f"/v1/workday/exits/{t['exit_id']}?employment_id={EMP}").json()
    assert ex["termination_date"] == "2026-12-20" and ex["source_version"] > v
    vers = env.get(f"/v1/workday/exits/{t['exit_id']}/versions?employment_id={EMP}").json()
    assert [x["change_kind"] for x in vers["data"]][-1] == "CORRECTED"
    r = env.cpost(f"/console/v1/terminations/{t['exit_id']}/rescind", {"comment": "employee stays"})
    assert r.status_code == 200 and r.json()["status"] == "RESCINDED"
    types = [e["event"]["event_type"] for e in env.get(f"/v1/workday/events?exit_id={t['exit_id']}").json()["data"]]
    assert types == ["EXIT_APPROVED", "EXIT_UPDATED", "EXIT_RESCINDED"]
    acc = env.get("/v1/workday/workers/EMP-10482/account").json()
    assert acc["account_expires_at"] is None and acc["state"] == "ENABLED"


def test_concurrent_employment_end_additional_job_T07(env):
    env.login("hr.admin")
    kavya = env.c.get("/console/v1/workers?search=EMP-50010").json()["data"][0]
    jobs = env.c.get(f"/console/v1/workers/{kavya['wid']}/jobs").json()["data"]
    extra = next(j for j in jobs if not j["is_primary"])
    r = env.cpost(f"/console/v1/workers/{kavya['wid']}/jobs/{extra['job_wid']}/end", {"end_date": "2026-12-15"})
    assert r.status_code == 201, r.text
    _approve_all(env, "EMP-50010")
    env.qa("POST", "/qa/v1/clock/advance", json={"duration": "P10D"})
    emps = env.get("/v1/workday/workers/EMP-50010/employments").json()["data"]
    st = {e["employment_id"]: e["status"] for e in emps}
    assert st == {"EMPLOYMENT-50010-IN": "ACTIVE", "EMPLOYMENT-50010-IN-2": "ENDED"}
    assert env.get("/v1/workday/workers/EMP-50010").json()["active"] is True
    assert env.get("/v1/workday/workers/EMP-50010/account").json()["state"] == "ENABLED"  # additional-job end never touches the account


def test_rehire_after_exit(env):
    env.login("hr.admin")
    omar = env.get("/v1/workday/workers/EMP-60020/employments").json()["data"]
    assert {e["status"] for e in omar} == {"ENDED", "ACTIVE"}
    ex = env.get("/v1/workday/exits/exit-2025-120?employment_id=EMPLOYMENT-60020-GB").json()
    assert ex["employment_checks"]["rehired_after_exit"] is True and ex["status"] == "EFFECTIVE"


def test_csv_import_via_console(env):
    env.login("hr.admin")
    csv_text = ("worker_id,termination_date,primary_reason_ref_id\n"
                "EMP-80042,2026-12-31,TERM_INVOLUNTARY_REDUNDANCY\nEMP-80043,2026-12-31,TERM_INVOLUNTARY_REDUNDANCY\n"
                "EMP-99999,2026-12-31,TERM_INVOLUNTARY_REDUNDANCY\n")
    r = env.c.post("/console/v1/imports", files={"file": ("bulk.csv", csv_text, "text/csv")},
                   headers={"X-CSRF-Token": env.csrf, "Idempotency-Key": "csv-1"})
    assert r.status_code == 202 and r.json()["status"] == "QUEUED", r.text
    wid = r.json()["wid"]
    drain()
    d = env.c.get(f"/console/v1/imports/{wid}/items").json()
    assert d["import"]["status"] == "COMPLETED_WITH_ERRORS" and d["import"]["failed_items"] == 1
    # SUBMITTED = a BP was started; it is NOT a completed termination (each still awaits its approvals)
    assert sorted(i["status"] for i in d["items"]) == ["FAILED", "SUBMITTED", "SUBMITTED"]
    assert {i["bp_status"] for i in d["items"] if i["status"] == "SUBMITTED"} == {"IN_PROGRESS"}
    bad = "worker_id,termination_date,primary_reason_ref_id\n=cmd|' /C calc'!A0,2026-12-31,X\n"
    r = env.c.post("/console/v1/imports", files={"file": ("bad.csv", bad, "text/csv")},
                   headers={"X-CSRF-Token": env.csrf, "Idempotency-Key": "csv-2"})
    assert r.status_code == 400


def test_reconciliation_runs(env):
    env.login("integration.admin")
    for rt in ("EVENT_DELIVERY", "STATUS_CONSISTENCY", "ROSTER_SNAPSHOT"):
        r = env.cpost("/console/v1/reconciliation-runs", {"run_type": rt})
        assert r.status_code == 202, r.text
    drain()
    runs = env.c.get("/console/v1/reconciliation-runs").json()["data"]
    assert {x["status"] for x in runs[:3]} == {"COMPLETED"}
    one = env.c.get(f"/console/v1/reconciliation-runs/{runs[0]['id']}").json()
    assert "findings" in one


def test_fault_injection_outage(env):
    env.login("scenario.admin")
    rules = env.c.get("/console/v1/admin/fault-rules").json()["data"]
    outage = next(r for r in rules if r["scenario_key"] == "workday-outage")
    assert env.cpost(f"/console/v1/admin/fault-rules/{outage['id']}", {"enabled": True}, method="PATCH").status_code == 200
    r = env.get("/v1/workday/workers/EMP-10482")
    assert r.status_code == 503 and r.json()["result_code"] == "RETRYABLE_ERROR"
    s = env.soap("Human_Resources", '<wd:Get_Workers_Request wd:version="v47.1"/>')
    assert s.status_code == 500 and b"Fault" in s.content
    assert env.cpost(f"/console/v1/admin/fault-rules/{outage['id']}", {"enabled": False}, method="PATCH").status_code == 200
    assert env.get("/v1/workday/workers/EMP-10482").status_code == 200
    assert env.qa("GET", "/qa/v1/fault-log").json()["data"]


def test_admin_clock_and_reset(env):
    env.login("scenario.admin")
    before = env.c.get("/console/v1/admin/clock").json()
    r = env.cpost("/console/v1/admin/clock/advance", {"duration": "PT2H", "reason": "test"})
    assert r.status_code == 200 and r.json()["logical_now"] != before["logical_now"]
    tok = env.cpost("/console/v1/admin/reset", {}).json()
    assert tok["result_code"] == "CONFIRMATION_REQUIRED"
    r = env.cpost("/console/v1/admin/reset", {"confirm_token": tok["confirm_token"], "fixture_id": "planned-manager-v1"})
    assert r.status_code == 200, r.text
    assert env.c.get("/console/v1/admin/clock").json()["logical_now"].startswith("2026-12-09T09:00")
    bad = env.cpost("/console/v1/admin/reset", {"confirm_token": "1.bogus"})
    assert bad.status_code == 400
