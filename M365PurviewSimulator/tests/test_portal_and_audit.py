"""Portal refinements for the SupportFlo demo: manager rename, audit detail and correlation, licence effective
status, and portal admin actions that go through the same policy as the runtime API."""
import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/test.db".replace("\\", "/"))
os.environ.setdefault("M365_PRESERVE_SECONDS", "2")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, Worker  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import apply_data_fixes  # noqa: E402

S = get_settings()
ADMIN = {"X-Admin-Key": S.admin_api_key}
UI = {"X-Requested-With": "m365sim-ui"}
RAHUL, ANITA = "EMP-10482", "EMP-20001"
CASE = "OFF-10482-68E3"


@pytest.fixture()
def c():
    with TestClient(app) as client:
        client.post("/_admin/reset", headers=ADMIN).raise_for_status()
        tok = client.post("/v1/oauth/token", data={"grant_type": "client_credentials",
                                                   "client_id": S.runtime_client_id,
                                                   "client_secret": S.runtime_client_secret}).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {tok}"
        yield client


@pytest.fixture()
def ui(c):
    c.post("/_ui/login", json={"username": "sim.admin", "password": S.ui_demo_password}, headers=UI).raise_for_status()
    return c


def _audit(client, **params):
    return client.get("/_ui/audit", params=params).json()["events"]


# ---------------- rename ----------------

def test_manager_is_anita_desai(ui):
    workers = {w["worker_id"]: w for w in ui.get("/_ui/state").json()["workers"]}
    assert workers[ANITA]["display_name"] == "Anita Desai"
    assert workers[ANITA]["upn"] == "anita.desai@contoso.sim"
    assert all("Rao" not in w["display_name"] for w in workers.values())


def test_data_fix_renames_manager_in_an_existing_db(c):
    with SessionLocal() as db:
        w = db.get(Worker, ANITA)
        w.display_name, w.upn = "Anita Rao", "anita.rao@contoso.sim"  # as seeded by the older version
        db.commit()
        assert apply_data_fixes(db) == [ANITA]
        db.commit()
        assert apply_data_fixes(db) == []  # idempotent
        w = db.get(Worker, ANITA)
        assert (w.display_name, w.upn) == ("Anita Desai", "anita.desai@contoso.sim")


# ---------------- audit detail + correlation for runtime writes ----------------

def test_runtime_writes_record_summary_and_correlation(c):
    r = c.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL},
               headers={"Idempotency-Key": f"{CASE}-deleg-mbx-10482"})
    assert r.status_code == 200 and r.json()["result_code"] == "COMPLETED"
    assert set(r.json()) == {"result_code", "removed", "resource", "request_id"}  # contract unchanged
    r = c.post("/v1/m365/resources/team-itops-monitoring/transfer",
               json={"expected_worker_id": RAHUL, "successor_worker_id": ANITA, "approval_ref": "EXIT-1"},
               headers={"Idempotency-Key": f"{CASE}-xfer-team-itops-monitoring"})
    assert r.json()["result_code"] == "COMPLETED"
    r = c.post("/v1/m365/resources/mbx-10482/preserve",
               json={"expected_worker_id": RAHUL, "policy_ref": "RET-OFFBOARDING-7Y", "execution_id": "RUN-77"},
               headers={"Idempotency-Key": f"{CASE}-pres-mbx-10482"})
    assert r.status_code == 202
    c.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    r = c.post("/v1/m365/licenses/lic-10482-e5/reclaim", json={"expected_worker_id": RAHUL},
               headers={"Idempotency-Key": f"{CASE}-lic-lic-10482-e5"})
    assert r.status_code == 409 and r.json()["result_code"] == "POLICY_BLOCKED"

    events = {e["action"]: e for e in c.get("/_admin/audit", headers=ADMIN).json()["events"]}
    deleg = events["DELEGATION_REMOVED"]
    assert deleg["summary"].startswith("Removed 2 delegates (Priya Nair FullAccess, EXT-VENDOR-01 SendAs)")
    assert "external forwarding to rahul.personal@example.net" in deleg["summary"]
    assert deleg["case_id"] == CASE and deleg["idempotency_key"] == f"{CASE}-deleg-mbx-10482"
    assert deleg["actor"] == "runtime" and deleg["worker_id"] == RAHUL
    assert deleg["detail"]["after"] == {"delegates": [], "forwarding_address": None}

    xfer = events["OWNERSHIP_TRANSFERRED"]
    assert "Owner Rahul Mehta -> Anita Desai" in xfer["summary"]
    assert xfer["detail"]["before"] == [RAHUL] and xfer["detail"]["after"] == [ANITA]

    done = events["OPERATION_PRESERVE_COMPLETED"]
    assert "Preservation RET-OFFBOARDING-7Y applied" in done["summary"] and "-> VERIFIED" in done["summary"]
    assert done["case_id"] == CASE and done["execution_id"] == "RUN-77"

    blocked = events["LICENSE_RECLAIM_BLOCKED"]
    assert blocked["summary"].startswith("Reclaim blocked: LEGAL_HOLD_ACTIVE (hold-lit-2026-017)")
    assert blocked["case_id"] == CASE and blocked["outcome"] == "POLICY_BLOCKED"


def test_audit_filters_by_case_and_worker(ui):
    ui.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL},
            headers={"Idempotency-Key": f"{CASE}-deleg-mbx-10482"})
    ui.post("/v1/m365/licenses/lic-10482-visio/reclaim", json={"expected_worker_id": RAHUL},
            headers={"Idempotency-Key": f"{CASE}-lic-lic-10482-visio"})
    by_case = _audit(ui, q=CASE)
    assert {e["action"] for e in by_case} == {"DELEGATION_REMOVED", "LICENSE_RECLAIM_BLOCKED"}
    rahul = _audit(ui, worker_id=RAHUL, order="asc")
    assert [e["action"] for e in rahul] == ["DELEGATION_REMOVED", "LICENSE_RECLAIM_BLOCKED"]  # time order
    assert _audit(ui, worker_id="EMP-10483") == []


# ---------------- licence effective status ----------------

def test_licence_effective_status(ui):
    lic = {x["assignment_id"]: x for x in ui.get("/_ui/state").json()["licenses"]}
    e5 = lic["lic-10482-e5"]
    assert e5["state"] == "ASSIGNED" and e5["effective_status"] == "RETAINED_LEGAL_HOLD"
    assert e5["effective_label"] == "RETAINED — legal hold" and e5["active_hold_ids"] == ["hold-lit-2026-017"]
    assert e5["last_reclaim_attempt"] is None
    assert lic["lic-10483-e3"]["effective_status"] == "ASSIGNED"  # decoy has no hold

    ui.post("/v1/m365/licenses/lic-10482-e5/reclaim", json={"expected_worker_id": RAHUL},
            headers={"Idempotency-Key": f"{CASE}-lic-lic-10482-e5"})
    e5 = {x["assignment_id"]: x for x in ui.get("/_ui/state").json()["licenses"]}["lic-10482-e5"]
    att = e5["last_reclaim_attempt"]
    assert att["outcome"] == "POLICY_BLOCKED" and att["reason"] == "LEGAL_HOLD_ACTIVE"
    assert att["case_id"] == CASE and att["at"] and att["actor"] == "runtime"

    # Release the hold, preserve, then reclaim from the portal: the licence shows as RECLAIMED.
    ui.post("/_admin/holds", json={"hold_id": "hold-lit-2026-017", "worker_id": RAHUL, "case_name": "x",
                                   "active": False}, headers=ADMIN)
    for rid in ("mbx-10482", "od-10482"):
        assert ui.post("/_ui/actions/preserve", json={"resource_id": rid}, headers=UI).status_code == 202
    ui.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    r = ui.post("/_ui/actions/reclaim", json={"assignment_id": "lic-10482-e5"}, headers=UI)
    assert r.status_code == 200 and r.json()["result_code"] == "COMPLETED"
    e5 = {x["assignment_id"]: x for x in ui.get("/_ui/state").json()["licenses"]}["lic-10482-e5"]
    assert e5["effective_status"] == "RECLAIMED" and e5["last_reclaim_attempt"]["outcome"] == "COMPLETED"


def test_runtime_licence_contract_unchanged(c):
    rows = c.get(f"/v1/m365/workers/{RAHUL}/licenses").json()["licenses"]
    assert set(rows[0]) == {"assignment_id", "worker_id", "sku", "state", "monthly_cost_usd", "updated_at"}


# ---------------- portal admin actions ----------------

ACTIONS = [("/_ui/actions/preserve", {"resource_id": "mbx-10482"}),
           ("/_ui/actions/remove-delegation", {"resource_id": "mbx-10482"}),
           ("/_ui/actions/transfer", {"resource_id": "team-itops-monitoring", "successor_worker_id": ANITA,
                                      "approval_ref": "APR-1"}),
           ("/_ui/actions/reclaim", {"assignment_id": "lic-10482-e5"})]


@pytest.mark.parametrize("path,body", ACTIONS)
def test_portal_actions_require_session_and_csrf_header(c, path, body):
    assert c.post(path, json=body, headers=UI).status_code == 401  # no session cookie
    c.post("/_ui/login", json={"password": S.ui_demo_password}, headers=UI).raise_for_status()
    r = c.post(path, json=body)  # session but no UI header
    assert r.status_code == 403 and r.json()["result_code"] == "CSRF_REJECTED"
    # nothing changed
    assert c.get("/v1/m365/resources/mbx-10482").json()["preservation_state"] == "NONE"
    assert c.get("/v1/m365/resources/team-itops-monitoring").json()["owners"] == [RAHUL]


def test_portal_reclaim_is_blocked_by_legal_hold(ui):
    r = ui.post("/_ui/actions/reclaim", json={"assignment_id": "lic-10482-e5"}, headers=UI)
    assert r.status_code == 409 and r.json()["result_code"] == "POLICY_BLOCKED"
    assert r.json()["reason"] == "LEGAL_HOLD_ACTIVE"
    assert ui.get(f"/v1/m365/workers/{RAHUL}/licenses").json()["licenses"][0]["state"] == "ASSIGNED"
    ev = _audit(ui, q="LICENSE_RECLAIM_BLOCKED")[0]
    assert ev["actor"] == "portal:sim.admin" and "LEGAL_HOLD_ACTIVE (hold-lit-2026-017)" in ev["summary"]


def test_portal_preserve_is_async(ui):
    r = ui.post("/_ui/actions/preserve", json={"resource_id": "od-10482"}, headers=UI)
    assert r.status_code == 202 and r.json()["result_code"] == "ACCEPTED"
    assert ui.get("/v1/m365/resources/od-10482").json()["preservation_state"] == "PRESERVING"
    ui.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    assert ui.get("/v1/m365/resources/od-10482").json()["preservation_state"] == "VERIFIED"
    done = _audit(ui, q="OPERATION_PRESERVE_COMPLETED")[0]
    assert done["detail"]["requested_by"] == "portal:sim.admin"
    # Team is not preservable: same validation as the runtime API.
    assert ui.post("/_ui/actions/preserve", json={"resource_id": "team-itops-monitoring"},
                   headers=UI).status_code == 400


def test_portal_transfer_and_delegation_follow_policy(ui):
    no_ref = ui.post("/_ui/actions/transfer", json={"resource_id": "site-itops-cab", "successor_worker_id": ANITA},
                     headers=UI)
    assert no_ref.status_code == 400  # approval_ref required, as for the runtime API
    r = ui.post("/_ui/actions/transfer", json={"resource_id": "site-itops-cab", "successor_worker_id": ANITA,
                                               "approval_ref": "APR-PORTAL"}, headers=UI)
    assert r.json()["result_code"] == "COMPLETED" and r.json()["resource"]["owners"] == [ANITA]
    bad = ui.post("/_ui/actions/transfer", json={"resource_id": "od-10482", "successor_worker_id": "EMP-NOPE",
                                                 "approval_ref": "APR"}, headers=UI)
    assert bad.status_code == 409 and bad.json()["reason"] == "INVALID_SUCCESSOR"
    r = ui.post("/_ui/actions/remove-delegation", json={"resource_id": "mbx-10482"}, headers=UI)
    assert r.json()["result_code"] == "COMPLETED"
    again = ui.post("/_ui/actions/remove-delegation", json={"resource_id": "mbx-10482"}, headers=UI)
    assert again.json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    actors = {e["actor"] for e in _audit(ui, worker_id=RAHUL)}
    assert actors == {"portal:sim.admin"}
