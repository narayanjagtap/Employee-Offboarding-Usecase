"""SupportFlo finance additions: Rahul's recoverable advance (activity 74), outbound completion webhook (§15.2),
runtime fault injection on initiate / final-pay, SupportFlo case id on audit, and the additive 0002 migration."""

import json


import pytest

from app.core.security import callback_signature

SECRET = "outbound-webhook-test-secret-0123456789"
URL = "http://subscriber.test/hooks/finance"


@pytest.fixture
def hooks(sim, monkeypatch):
    """Synchronous delivery to an in-memory receiver. status_code is mutable per test."""
    from app.core.config import get_settings
    from app.services import webhooks
    monkeypatch.setattr(get_settings(), "outbound_webhook_async", False)
    box = {"calls": [], "status": 200}

    def fake_post(url, raw, headers, timeout):
        box["calls"].append({"url": url, "body": json.loads(raw), "raw": raw, "headers": headers, "timeout": timeout})
        return (box["status"], None) if box["status"] else (None, "ConnectError: refused")
    monkeypatch.setattr(webhooks, "http_post", fake_post)
    return box


def _initiate(sim, n=1001, **extra):
    r = sim.initiate(n, "IN", **extra)
    assert r.status_code == 201, r.text
    return r.json()["clearance"]["clearance_id"]


def _complete(sim, cid):
    sim.approve_all(cid)
    assert sim.final_pay(cid).status_code == 202
    sim.complete_external(cid)
    r = sim.verify(cid)
    assert r.status_code == 200 and r.json()["clearance"]["status"] == "COMPLETED", r.text


def _fault(sim, operation, mode, match_ref=None, remaining=1):
    r = sim.c.post("/_admin/faults", json={"operation": operation, "mode": mode, "match_ref": match_ref,
                                          "remaining": remaining}, headers=sim.ADMIN)
    assert r.status_code == 201, r.text


# ------------------------------------------------------------------ 1. Rahul advance (activity 74)
def test_rahul_salary_advance_seeded_and_reconcilable(sim):
    ob = sim.c.get("/v1/finance/obligations/ADV-10482", headers=sim.h(key=False)).json()
    assert ob["obligation_type"] == "ADVANCE" and ob["direction"] == "RECOVERABLE_FROM_EMPLOYEE"
    assert ob["amount"] == 15000.0 and ob["currency"] == "INR" and ob["status"] == "OPEN" and ob["mandatory"]
    rep = sim.c.get("/v1/finance/reports/outstanding-obligations", headers=sim.h(key=False)).json()
    assert "ADV-10482" in {o["obligation_ref"] for o in rep["obligations"]}

    s = sim.c.get("/v1/finance/workers/EMP-10482/final-pay-summary", headers=sim.h(key=False)).json()
    assert s["pending_amount"] == 6200.0 and s["settlement_amount"] == 6200.0  # unchanged meaning: payables only
    assert s["recoverable_amount"] == 23450.0  # 15000 advance + 8450 card balance
    assert s["net_settlement_amount"] == -17250.0
    assert {i["obligation_ref"] for i in s["recoverable_items"]} >= {"ADV-10482"}

    r = sim.c.post("/v1/finance/obligations/ADV-10482/resolve",
                   json={"reviewer_id": "REV-FIN-01", "resolution_type": "RECOVERED_IN_FINAL_PAY",
                         "resolution_ref": "FNF-DED-10482"}, headers=sim.h("finance-approval-channel"))
    assert r.status_code == 200 and r.json()["obligation"]["status"] == "RESOLVED", r.text
    s = sim.c.get("/v1/finance/workers/EMP-10482/final-pay-summary", headers=sim.h(key=False)).json()
    assert s["recoverable_amount"] == 23450.0  # still deducted: it is recovered IN the final settlement


# ------------------------------------------------------------------ 2. outbound completion webhook
def test_webhook_cleared_unsigned_and_polling_truth(sim, hooks):
    cid = _initiate(sim, callback_url=URL, supportflo_case_id="SFC-1001", execution_id="EXE-1001")
    assert sim.case(cid)["callback_url"] == URL
    _complete(sim, cid)
    assert len(hooks["calls"]) == 1
    call = hooks["calls"][0]
    b, h = call["body"], call["headers"]
    assert call["url"] == URL and call["timeout"] <= 5
    assert b["state"] == "CLEARED" and b["case_status"] == "COMPLETED" and b["clearance_id"] == cid
    assert b["supportflo_case_id"] == "SFC-1001" and b["execution_id"] == "EXE-1001" and b["event_version"] == 1
    assert b["operation_id"].startswith("FPO-") and b["tenant_id"] == "demo-enterprise" and b["occurred_at"]
    assert h["X-Signature-Status"] == "unsigned" and "X-Callback-Signature" not in h and h["X-Event-Id"] == b["event_id"]
    op = sim.c.get(f"/v1/operations/{b['operation_id']}", headers=sim.h(key=False)).json()
    assert op["status"] == "COMPLETED"

    log = sim.c.get(f"/v1/finance/clearances/{cid}/outbound-webhooks", headers=sim.h(key=False)).json()["items"]
    assert log[0]["delivery_status"] == "DELIVERED" and log[0]["attempt_log"][0]["http_status"] == 200
    adm = sim.c.get("/_admin/outbound-webhooks", headers=sim.ADMIN).json()
    assert adm["items"][0]["event_id"] == b["event_id"]


def test_webhook_signed_when_secret_set(sim, hooks, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "outbound_webhook_secret", SECRET)
    cid = _initiate(sim, callback_url=URL)
    _complete(sim, cid)
    call = hooks["calls"][0]
    h = call["headers"]
    assert h["X-Signature-Status"] == "signed"
    assert h["X-Callback-Signature"] == callback_signature(SECRET, h["X-Callback-Timestamp"], call["raw"])


def test_webhook_failure_never_changes_case_state(sim, hooks):
    hooks["status"] = 500
    cid = _initiate(sim, callback_url=URL)
    _complete(sim, cid)
    assert sim.case(cid)["status"] == "COMPLETED"
    ev = sim.c.get(f"/v1/finance/clearances/{cid}/outbound-webhooks", headers=sim.h(key=False)).json()["items"][0]
    assert ev["delivery_status"] == "FAILED" and ev["last_http_status"] == 500
    hooks["status"] = None  # network error
    cid2 = _initiate(sim, 1006, callback_url=URL)
    _complete(sim, cid2)
    ev = sim.c.get(f"/v1/finance/clearances/{cid2}/outbound-webhooks", headers=sim.h(key=False)).json()["items"][0]
    assert ev["delivery_status"] == "FAILED" and ev["attempt_log"][0]["outcome"] == "NETWORK_ERROR"
    assert sim.case(cid2)["status"] == "COMPLETED"


def test_webhook_exception_then_cleared_monotonic_versions(sim, hooks):
    cid = _initiate(sim, callback_url=URL, supportflo_case_id="SFC-MONO")
    assert sim.c.post(f"/v1/finance/clearances/{cid}/hold", json={"reason": "awaiting ledger"},
                      headers=sim.h()).status_code == 200
    assert sim.c.post(f"/v1/finance/clearances/{cid}/resume", json={}, headers=sim.h()).status_code == 200
    _complete(sim, cid)
    states = [(c["body"]["state"], c["body"]["event_version"]) for c in hooks["calls"]]
    assert states == [("EXCEPTION", 1), ("CLEARED", 2)]


def test_no_webhook_without_callback_url(sim, hooks):
    cid = _initiate(sim)
    _complete(sim, cid)
    assert hooks["calls"] == []


def test_webhook_fault_drop_and_duplicate(sim, hooks):
    _fault(sim, "webhook.outbound", "DROP", "EMPLOYMENT-1001-IN")
    cid = _initiate(sim, callback_url=URL)
    _complete(sim, cid)
    assert hooks["calls"] == []
    ev = sim.c.get(f"/v1/finance/clearances/{cid}/outbound-webhooks", headers=sim.h(key=False)).json()["items"][0]
    assert ev["delivery_status"] == "DROPPED" and ev["attempt_log"][0]["outcome"] == "DROPPED_BY_FAULT"
    assert sim.case(cid)["status"] == "COMPLETED"

    _fault(sim, "webhook.outbound", "DUPLICATE")
    cid2 = _initiate(sim, 1006, callback_url=URL)
    _complete(sim, cid2)
    assert len(hooks["calls"]) == 2
    assert hooks["calls"][0]["body"]["event_id"] == hooks["calls"][1]["body"]["event_id"]
    ev = sim.c.get(f"/v1/finance/clearances/{cid2}/outbound-webhooks", headers=sim.h(key=False)).json()["items"][0]
    assert ev["attempts"] == 2 and ev["delivery_status"] == "DELIVERED"


def test_callback_url_must_be_http(sim):
    assert sim.initiate(1001, "IN", callback_url="ftp://x/y").status_code == 400


# ------------------------------------------------------------------ 3. runtime fault injection
@pytest.mark.parametrize("mode,code", [("HTTP_503", 503), ("HTTP_429", 429)])
def test_initiate_fault_has_no_side_effect(sim, mode, code):
    _fault(sim, "clearance.initiate", mode, "EMPLOYMENT-1001-IN")
    r = sim.initiate(1001, "IN", key="init-1001-fault")
    assert r.status_code == code and r.headers["Retry-After"] == "5", r.text
    assert r.json()["status"] == "RETRYABLE_ERROR" and r.json()["injected_fault"] is True
    lst = sim.c.get("/v1/finance/clearances?employment_id=EMPLOYMENT-1001-IN", headers=sim.h(key=False)).json()
    assert lst["total"] == 0
    f = sim.c.get("/_admin/faults", headers=sim.ADMIN).json()["items"][0]
    assert f["remaining"] == 0 and f["fired"] == 1
    r = sim.initiate(1001, "IN", key="init-1001-fault")  # same key after the fault: clean first execution
    assert r.status_code == 201, r.text


def test_fault_scoped_to_other_employment_does_not_fire(sim):
    _fault(sim, "clearance.initiate", "HTTP_503", "EMPLOYMENT-9999-IN")
    assert sim.initiate(1001, "IN").status_code == 201


@pytest.mark.parametrize("mode,code", [("HTTP_503", 503), ("HTTP_429", 429)])
def test_final_pay_fault_has_no_side_effect(sim, mode, code):
    cid = _initiate(sim)
    sim.approve_all(cid)
    _fault(sim, "final_pay.submit", mode, cid, remaining=2)
    for _ in range(2):
        r = sim.final_pay(cid)
        assert r.status_code == code and int(r.headers["Retry-After"]) > 0, r.text
    fp = sim.c.get(f"/v1/finance/clearances/{cid}/final-pay", headers=sim.h(key=False)).json()
    assert fp["history"] == [] and sim.case(cid)["status"] == "APPROVED"
    r = sim.final_pay(cid)
    assert r.status_code == 202, r.text


def test_invalid_runtime_fault_mode_rejected(sim):
    r = sim.c.post("/_admin/faults", json={"operation": "final_pay.submit", "mode": "DROP"}, headers=sim.ADMIN)
    assert r.status_code == 400


# ------------------------------------------------------------------ 4. audit carries the SupportFlo case id
def test_audit_filter_by_supportflo_case_id(sim):
    cid = _initiate(sim, supportflo_case_id="SFC-AUD-1")
    _initiate(sim, 1006, supportflo_case_id="SFC-AUD-2")
    r = sim.c.get("/v1/finance/audit-events?supportflo_case_id=SFC-AUD-1", headers=sim.h(key=False))
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert items and all(i["supportflo_case_id"] == "SFC-AUD-1" and i["clearance_id"] == cid for i in items)
    assert "clearance.initiated" in {i["action"] for i in items}
    assert all(i["detail"]["supportflo_case_id"] == "SFC-AUD-1" for i in items)
    ui = sim.c.get("/_ui/audit?supportflo_case_id=SFC-AUD-2", headers=sim.h(key=False)).json()["items"]
    assert ui and all(i["supportflo_case_id"] == "SFC-AUD-2" for i in ui)
    case_rows = sim.c.get(f"/v1/finance/clearances/{cid}/audit", headers=sim.h(key=False)).json()["items"]
    assert all(i["supportflo_case_id"] == "SFC-AUD-1" for i in case_rows)


# ------------------------------------------------------------------ 5. migration 0001 -> 0002 on a populated DB
def test_migration_0002_upgrades_populated_db(tmp_path):
    import sqlalchemy as sa
    from alembic import command
    from app.core.migrate import alembic_config
    url = f"sqlite:///{tmp_path / 'old.db'}"
    cfg = alembic_config(url)
    command.upgrade(cfg, "0001")
    eng = sa.create_engine(url)
    with eng.begin() as c:
        c.execute(sa.text("INSERT INTO tenants (id, slug, name) VALUES ('T1','t1','T1')"))
        c.execute(sa.text("INSERT INTO audit_events (id, seq, tenant_id, actor, actor_type, action, correlation_id, "
                          "result, detail_json, created_at) VALUES ('A1',1,'T1','x','SYSTEM','old','-','SUCCESS','{}',"
                          "'2026-12-01 00:00:00')"))
    command.upgrade(cfg, "head")
    insp = sa.inspect(eng)
    assert "callback_url" in {c["name"] for c in insp.get_columns("clearance_cases")}
    assert "supportflo_case_id" in {c["name"] for c in insp.get_columns("audit_events")}
    assert {"outbound_webhook_events", "outbound_webhook_attempts"} <= set(insp.get_table_names())
    with eng.connect() as c:
        assert c.execute(sa.text("SELECT action, supportflo_case_id FROM audit_events")).all() == [("old", None)]
    eng.dispose()


def test_webhook_async_delivery_after_commit(sim, hooks, monkeypatch):
    import threading
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "outbound_webhook_async", True)
    cid = _initiate(sim, callback_url=URL)
    _complete(sim, cid)  # the verify response returns without waiting for delivery
    for t in [t for t in threading.enumerate() if t.name.startswith("webhook-")]:
        t.join(timeout=5)
    assert [c["body"]["state"] for c in hooks["calls"]] == ["CLEARED"]
