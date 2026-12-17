"""Control Centre deep links into each system's own UI (navigation only)."""
from __future__ import annotations

import json
import os

os.environ["ORCH_NO_APP"] = "1"
os.environ.setdefault("ORCH_SMTP_ENABLED", "false")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ui_links  # noqa: E402
from app.config import Settings, set_settings  # noqa: E402
from app.engine import Engine  # noqa: E402
from app.store import Store  # noqa: E402

CTX = {"Employee_ID": "EMP-10482", "Exit_ID": "exit-2026-482", "Entra_Account_ID": "acc-1", "Clearance_ID": "FCL-1",
       "Ticket_Sys_ID": "tsys", "KT_Approval_Sys_ID": "asys"}


@pytest.fixture
def settings():
    s = Settings()
    s.smtp_enabled, s.api_token = False, "t" * 40
    s.sn_url, s.sn_user, s.sn_password = "https://sn.example", "u", "super-secret-pw"
    s.sim_token = "shared-demo-token-should-never-appear"
    set_settings(s)
    return s


def link(system, step, case_id="OFF-1"):
    return ui_links.event_link({"system": system, "step": step, "case_id": case_id}, CTX)


@pytest.mark.parametrize("system,step,expected", [
    ("Workday", "Step 1 - Fetch offboarding request", "http://127.0.0.1:3040/terminations/exit-2026-482"),
    ("Workday", "Step 12b - Workday Offboarding_Status = Completed", "http://127.0.0.1:3040/terminations/exit-2026-482"),
    ("Entra ID", "Entra - Block sign-in (accountEnabled=false)", "http://127.0.0.1:8030/ui/users/acc-1"),
    ("Entra ID", "Entra - Verify containment (read-back)", "http://127.0.0.1:8030/ui/users/acc-1"),
    ("Purview", "Purview - Check legal holds", "http://127.0.0.1:8020/ui#holds"),
    ("Purview", "Purview - Preservation operation", "http://127.0.0.1:8020/ui#operations"),
    ("Purview", "Purview - Apply retention / preserve mailbox", "http://127.0.0.1:8020/ui#audit/OFF-1"),
    ("M365", "M365 - Remove mailbox delegates & forwarding", "http://127.0.0.1:8020/ui#mailboxes"),
    ("M365", "M365 - Delegate onedrive to manager", "http://127.0.0.1:8020/ui#collab"),
    ("M365", "M365 - Reclaim licences", "http://127.0.0.1:8020/ui#licenses"),
    ("Intune", "Intune - remoteLock CORP-LAP-10482", "http://127.0.0.1:5001/#ops"),
    ("Intune", "Intune - Device state cross-check", "http://127.0.0.1:5001/#devices/EMP-10482"),
    ("Payroll", "Payroll - Open finance clearance", "http://127.0.0.1:8060/ui/#case/FCL-1"),
    ("Payroll", "Step 11 - Check final payment status", "http://127.0.0.1:8060/ui/#finalpay/EMP-10482"),
    ("Payroll", "Pay Remaining Amount (Payroll portal action, API path)", "http://127.0.0.1:8060/ui/#finalpay/EMP-10482"),
    ("ServiceNow", "Step 3b - Create offboarding ticket", "https://sn.example/nav_to.do?uri=sc_req_item.do?sys_id=tsys"),
    ("ServiceNow", "Step 7 - Fetch manager KT approval", "https://sn.example/nav_to.do?uri=sysapproval_approver.do?sys_id=asys"),
    ("SMTP", "Send email T2 (Kt Initiation)", "/inbox"),
    ("Active Directory", "AD - Disable account rmehta", "http://127.0.0.1:5000/#user/rmehta"),
    ("Active Directory", "AD - Verify rmehta-admin (read-back)", "http://127.0.0.1:5000/#user/rmehta-admin"),
    ("Active Directory", "Step 10 - Discover AD accounts", "http://127.0.0.1:5000/#audit/OFF-1"),
])
def test_event_links_point_at_the_changed_record(settings, system, step, expected):
    assert link(system, step)["url"] == expected


def test_no_link_for_internal_or_unconfigured_rows(settings):
    assert link(None, "Stage started - Intake") is None
    settings.ad_url = ""  # AD opted out (P_AD_BASEURL empty): Step 10 is NOT_CONFIGURED and has nothing to open
    assert link("Active Directory", "Step 10 - Deactivate on-prem AD account") is None
    assert all(p["name"] != "Active Directory" for p in ui_links.portals())


def test_ui_urls_are_configurable(settings):
    settings.entra_ui_url = "http://demo-host:9030/ui/"
    assert link("Entra ID", "Entra - Revoke sign-in sessions")["url"] == "http://demo-host:9030/ui/users/acc-1"


def test_links_and_portals_never_carry_secrets(settings):
    blob = json.dumps(ui_links.portals()) + json.dumps(ui_links.case_links({"case_id": "OFF-1", "context": CTX}))
    for secret in ("super-secret-pw", "shared-demo-token-should-never-appear", "simsec-", "DemoPass"):
        assert secret not in blob


def test_api_returns_links_on_events_case_and_meta(settings):
    from app.main import create_app
    store = Store(":memory:")
    eng = Engine(store, workers=1)
    try:
        client = TestClient(create_app(store, eng, start_background=False))
        store.create_case("OFF-1", "EMP-10482", "Rahul Mehta", "exit-2026-482", "python", CTX)
        store.add_event({"case_id": "OFF-1", "system": "Entra ID", "step": "Entra - Block sign-in", "status": "SUCCESS"})
        ev = client.get("/api/events", params={"case_id": "OFF-1"}).json()["events"][-1]
        assert ev["link"]["url"].endswith("/users/acc-1")
        detail = client.get("/api/cases/OFF-1").json()
        assert detail["events"][-1]["link"]["label"] == "Open user in Entra"
        systems = {l["system"] for l in detail["links"]}
        assert {"Workday", "Entra ID", "M365", "Purview", "Intune", "Payroll", "ServiceNow"} <= systems
        names = {p["name"] for p in client.get("/api/meta").json()["portals"]}
        assert {"Workday", "Entra ID", "M365 + Purview", "Intune", "Payroll", "ServiceNow"} <= names
    finally:
        eng.stop()


def test_live_stream_events_are_enriched(settings):
    from app.main import create_app
    store = Store(":memory:")
    eng = Engine(store, workers=1)
    try:
        create_app(store, eng, start_background=False)
        store.create_case("OFF-2", "EMP-10482", "Rahul Mehta", "exit-2026-482", "python", CTX)
        published = store.add_event({"case_id": "OFF-2", "system": "Workday", "step": "Step 1 - Fetch", "status": "SUCCESS"})
        assert published["link"]["url"].endswith("/terminations/exit-2026-482")
    finally:
        eng.stop()
