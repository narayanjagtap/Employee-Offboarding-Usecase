"""Offboarding demo hardening: delayed-event cursor safety, time-windowed faults (T17), exit event variants (emergency,
contract end, backdated T05, correct-then-rescind T33) and the activity 76-77 handover fields."""
from datetime import datetime, timedelta

from tests.test_integrations import _approve_all, _initiate
from tests.test_supportflo_demo import _approve_rahul_exit

RAHUL_EXIT = "exit-2026-482"


def _events(env, query: str = "") -> dict:
    r = env.get(f"/v1/workday/events?limit=500{query}")
    assert r.status_code == 200, r.text
    return r.json()


def _logical_now(env) -> datetime:
    return datetime.fromisoformat(env.c.get("/console/v1/admin/clock").json()["logical_now"].replace("Z", "+00:00"))


def _advance(env, duration: str):
    assert env.qa("POST", "/qa/v1/clock/advance", json={"duration": duration}).status_code == 200


# ------------------------------------------------------------------ event feed cursor vs delayed events
def test_delayed_event_is_not_skipped_by_cursor_poller(env):
    env.login("scenario.admin")
    r = env.cpost("/console/v1/admin/fault-rules", {"surface": "OUTBOX", "operation": "EXIT_APPROVED", "mode": "EVENT_DELAY",
                                                    "target_match": {"worker_id": "EMP-10482"}, "params": {"seconds": 900}})
    assert r.status_code == 201, r.text
    start = _events(env)["next_after_sequence"]

    delayed = _initiate(env, "EMP-10482")
    _approve_all(env, "EMP-10482")
    later = _initiate(env, "EMP-80042")
    _approve_all(env, "EMP-80042")

    seq = {e["event"]["exit_id"]: e["sequence"] for e in _events(env, "&event_type=EXIT_APPROVED&exit_id=" + later["exit_id"])["data"]}
    later_seq = seq[later["exit_id"]]  # an exit_id filter is not held back by another exit's delayed event

    page = _events(env, f"&after_sequence={start}")
    got = [e["sequence"] for e in page["data"]]
    assert later_seq not in got, "an event after the delayed one must not be served before it"
    assert page["delayed_events_pending"] is True
    assert page["next_after_sequence"] < later_seq
    cursor = page["next_after_sequence"]
    assert _events(env, f"&after_sequence={cursor}")["data"] == []  # still held, cursor does not move

    _advance(env, "PT20M")  # past the 900 s delay
    page = _events(env, f"&after_sequence={cursor}")
    order = [(e["event"]["exit_id"], e["event"]["event_type"]) for e in page["data"]]
    assert order == [(delayed["exit_id"], "EXIT_APPROVED"), (later["exit_id"], "EXIT_APPROVED")]
    assert page["delayed_events_pending"] is False and page["next_after_sequence"] == later_seq


# ------------------------------------------------------------------ time-windowed faults ("Workday outage at T0", T17)
def test_fault_rule_active_only_inside_logical_window(env):
    env.login("scenario.admin")
    now = _logical_now(env)
    bad = env.cpost("/console/v1/admin/fault-rules", {"surface": "CANONICAL", "operation": "hr.get_worker", "mode": "HTTP_503", "every": True,
                                                      "params": {"active_from_logical": "not-a-date"}})
    assert bad.status_code in (400, 422)
    inverted = env.cpost("/console/v1/admin/fault-rules", {
        "surface": "CANONICAL", "operation": "hr.get_worker", "mode": "HTTP_503", "every": True,
        "params": {"active_from_logical": (now + timedelta(hours=2)).isoformat(), "active_until_logical": (now + timedelta(hours=1)).isoformat()}})
    assert inverted.status_code in (400, 422)
    r = env.cpost("/console/v1/admin/fault-rules", {
        "surface": "CANONICAL", "operation": "hr.get_worker", "mode": "HTTP_503", "every": True,
        "params": {"active_from_logical": (now + timedelta(hours=1)).isoformat(), "active_until_logical": (now + timedelta(hours=2)).isoformat()}})
    assert r.status_code == 201, r.text
    rid = r.json()["id"]

    assert env.get("/v1/workday/workers/EMP-10482").status_code == 200   # before the window
    _advance(env, "PT90M")
    out = env.get("/v1/workday/workers/EMP-10482")
    assert out.status_code == 503 and out.json()["result_code"] == "RETRYABLE_ERROR"  # inside: outage at T0
    _advance(env, "PT1H")
    assert env.get("/v1/workday/workers/EMP-10482").status_code == 200   # after the window
    env.login("scenario.admin")
    rule = next(x for x in env.c.get("/console/v1/admin/fault-rules").json()["data"] if x["id"] == rid)
    assert rule["fired_count"] == 1 and rule["match_count"] == 1  # out-of-window calls are not counted


# ------------------------------------------------------------------ exit event variants
def test_emergency_exit_emits_emergency_event(env):
    t = _initiate(env, "EMP-80042", urgency="EMERGENCY", primary_reason="TERM_INVOLUNTARY_MISCONDUCT", risk_flag="HIGH",
                  confidentiality="RESTRICTED")
    _approve_all(env, "EMP-80042")
    ev = [e["event"] for e in _events(env, f"&exit_id={t['exit_id']}")["data"]]
    assert [e["event_type"] for e in ev] == ["EMERGENCY_EXIT_APPROVED"]
    assert ev[0]["risk_flag"] == "HIGH" and ev[0]["confidentiality"] == "RESTRICTED" and ev[0]["exit_type"] == "TERMINATION"


def test_invalid_risk_flag_is_rejected(env):
    env.login("hr.admin")
    w = env.c.get("/console/v1/workers?search=EMP-80042").json()["data"][0]
    r = env.cpost("/console/v1/terminations", {"worker_wid": w["wid"], "termination_date": "2026-12-18",
                                               "primary_reason": "TERM_VOLUNTARY_RESIGNATION", "risk_flag": "HIGH_RISK"})
    assert r.status_code in (400, 422) and "risk_flag" in r.text


def test_contractor_contract_end_emits_contract_end_event(env):
    t = _initiate(env, "CW-70030", primary_reason="TERM_CONTRACT_END_COMPLETED", termination_date="2026-12-20")
    assert t["kind"] == "CONTRACT_END"
    _approve_all(env, "CW-70030")
    ev = [e["event"] for e in _events(env, f"&exit_id={t['exit_id']}")["data"]]
    assert [e["event_type"] for e in ev] == ["CONTRACT_END_APPROVED"]
    assert ev[0]["worker_id"] == "CW-70030" and ev[0]["exit_type"] == "CONTRACT_END" and ev[0]["country"] == "DE"


def test_backdated_exit_warns_then_is_evaluated_immediately_T05(env):
    env.login("hr.admin")
    w = env.c.get("/console/v1/workers?search=EMP-80042").json()["data"][0]
    body = {"worker_wid": w["wid"], "termination_date": "2026-10-15", "primary_reason": "TERM_VOLUNTARY_RESIGNATION"}
    warn = env.cpost("/console/v1/terminations", body)
    assert warn.status_code == 400 and "SIM-WARN-BACKDATED" in warn.text  # console asks first
    r = env.cpost("/console/v1/terminations", {**body, "acknowledge_warnings": True})
    assert r.status_code == 201, r.text
    exit_id = r.json()["exit_id"]
    _approve_all(env, "EMP-80042")
    now = _logical_now(env)
    ex = env.get(f"/v1/workday/exits/{exit_id}?employment_id=EMPLOYMENT-80042-IN").json()
    assert ex["status"] == "EFFECTIVE"  # past effective instant -> effective immediately on approval
    assert ex["employment_checks"]["employment_status"] == "ENDED"
    ev = [e["event"] for e in _events(env, f"&exit_id={exit_id}")["data"]]
    assert [e["event_type"] for e in ev] == ["EXIT_APPROVED"]  # available at once, no waiting for a past instant
    occurred = datetime.fromisoformat(ev[0]["occurred_at"].replace("Z", "+00:00"))
    effective = datetime.fromisoformat(ev[0]["effective_at"].replace("Z", "+00:00"))
    assert effective < occurred and abs((now - occurred).total_seconds()) < 3600  # actual (logical) timestamp, not backdated


def test_correct_then_rescind_versions_increase_T33(env):
    t = _initiate(env, "EMP-10482", termination_date="2026-12-18")
    _approve_all(env, "EMP-10482")
    v = env.c.get(f"/console/v1/terminations/{t['exit_id']}").json()["source_version"]
    assert env.cpost(f"/console/v1/terminations/{t['exit_id']}/correct", {"expected_source_version": v, "termination_date": "2026-12-22",
                                                                        "comment": "moved"}).status_code == 200
    assert env.cpost(f"/console/v1/terminations/{t['exit_id']}/rescind", {"comment": "stays"}).status_code == 200
    ev = [e["event"] for e in _events(env, f"&exit_id={t['exit_id']}")["data"]]
    assert [e["event_type"] for e in ev] == ["EXIT_APPROVED", "EXIT_UPDATED", "EXIT_RESCINDED"]
    versions = [e["source_version"] for e in ev]
    assert versions == sorted(versions) and len(set(versions)) == 3, versions
    assert ev[1]["effective_at"].startswith("2026-12-22")
    ex = env.get(f"/v1/workday/exits/{t['exit_id']}?employment_id=EMPLOYMENT-10482-IN").json()
    assert ex["status"] == "RESCINDED" and ex["source_version"] == versions[-1]


# ------------------------------------------------------------------ activities 76-77
def test_handover_personal_email_verified_and_exit_documents(env):
    _approve_rahul_exit(env)
    req = next(d for d in env.get("/v1/workday/offboarding-requests").json()["data"] if d["exit_id"] == RAHUL_EXIT)
    assert req["personal_email"] == "rahul.mehta@personal.example"
    assert req["personal_email_verified"] is True and req["personal_email_verified_at"]
    docs = {d["code"]: d for d in req["exit_documents"]}
    assert set(docs) == {"RELIEVING_LETTER", "EXPERIENCE_LETTER", "FINAL_SETTLEMENT_STATEMENT_REF", "BENEFITS_PF_TRANSFER",
                         "STATUTORY_EXIT_FORM"}
    assert docs["BENEFITS_PF_TRANSFER"]["status"] == "GENERATED" and docs["BENEFITS_PF_TRANSFER"]["document_ref"]
    assert docs["RELIEVING_LETTER"]["status"] == "PENDING"  # generated once the exit is effective
    assert docs["FINAL_SETTLEMENT_STATEMENT_REF"]["source"] == "PAYROLL_SIMULATOR"

    _advance(env, "P3D")
    req = next(d for d in env.get("/v1/workday/offboarding-requests").json()["data"] if d["exit_id"] == RAHUL_EXIT)
    docs = {d["code"]: d["status"] for d in req["exit_documents"]}
    assert docs["RELIEVING_LETTER"] == docs["EXPERIENCE_LETTER"] == "GENERATED"
    assert docs["FINAL_SETTLEMENT_STATEMENT_REF"] == "PENDING"  # Payroll owns it; Workday only references it

    env.login("hr.partner")
    card = env.c.get(f"/console/v1/terminations/{RAHUL_EXIT}/supportflo-offboarding").json()
    assert card["personal_email_verified"] is True and len(card["exit_documents"]) == 5


def test_handover_fields_default_for_unmapped_worker(env):
    t = _initiate(env, "EMP-80042")
    _approve_all(env, "EMP-80042")
    req = next(d for d in env.get("/v1/workday/offboarding-requests").json()["data"] if d["exit_id"] == t["exit_id"])
    assert req["personal_email_verified"] is False and req["personal_email_verified_at"] is None and req["exit_documents"] == []


# ------------------------------------------------------------------ demo-clock banner (read-only for every signed-in role)
def test_logical_clock_readable_by_every_role_but_only_scenario_admin_changes_it(env):
    for user in ("viewer", "auditor", "manager.anita", "hr.partner", "integration.admin"):
        env.login(user)
        r = env.c.get("/console/v1/admin/clock")
        assert r.status_code == 200 and r.json()["logical_now"].startswith("2026-12-09"), (user, r.text)
    env.login("viewer")
    assert env.cpost("/console/v1/admin/clock/advance", {"duration": "PT1H"}).status_code == 403
