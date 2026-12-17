"""Real-product behaviours added for the SupportFlo demo: calendar cancellation, M365 group ownership, scoped
OneDrive document sharing, deletion guard, hold-status freshness, timeout-after-mutation, preservation evidence,
tenant enforcement and additive seeding of an existing database."""
import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/test.db".replace("\\", "/"))
os.environ.setdefault("M365_PRESERVE_SECONDS", "2")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm.attributes import flag_modified  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import Resource, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import apply_seed_additions  # noqa: E402

S = get_settings()
ADMIN = {"X-Admin-Key": S.admin_api_key}
UI = {"X-Requested-With": "m365sim-ui"}
RAHUL, DECOY, ANITA, PRIYA = "EMP-10482", "EMP-10483", "EMP-20001", "EMP-20002"
CASE = "OFF-10482-68E3"
CANCEL = f"/v1/m365/workers/{RAHUL}/calendar/cancel-organized-meetings"


@pytest.fixture()
def c():
    with TestClient(app) as client:
        client.post("/_admin/reset", headers=ADMIN).raise_for_status()
        tok = client.post("/v1/oauth/token", data={"grant_type": "client_credentials",
                                                   "client_id": S.runtime_client_id,
                                                   "client_secret": S.runtime_client_secret}).json()["access_token"]
        client.headers["Authorization"] = f"Bearer {tok}"
        yield client


def _fault(c, op, mode, target=None):
    r = c.post("/_admin/faults", json={"operation": op, "mode": mode, "target_id": target}, headers=ADMIN)
    assert r.status_code == 200, r.text


def _events(c, action):
    return [e for e in c.get("/_admin/audit", headers=ADMIN).json()["events"] if e["action"] == action]


# ---------------- 1. calendar ----------------

def test_footprint_includes_meetings_group_and_documents(c):
    fp = c.get(f"/v1/m365/workers/{RAHUL}/footprint").json()
    kinds = {r["resource_id"]: r["kind"] for r in fp["resources"]}
    assert kinds["mtg-itops-weekly-cab"] == kinds["mtg-oncall-handover"] == "CALENDAR_EVENT"
    assert kinds["grp-itops-oncall"] == "M365_GROUP"
    assert fp["counts"]["meetings_organized_active"] == 2 and fp["counts"]["groups_owned"] == 1
    assert fp["counts"]["onedrive_documents"] == 3
    decoy = {r["resource_id"] for r in c.get(f"/v1/m365/workers/{DECOY}/footprint").json()["resources"]}
    assert not decoy & {"mtg-itops-weekly-cab", "grp-itops-oncall"}


def test_cancel_meetings_preview_then_execute_idempotent(c):
    pv = c.post(CANCEL, json={"expected_worker_id": RAHUL, "preview_only": True},
                headers={"Idempotency-Key": f"{CASE}-mtg-preview"})
    assert pv.status_code == 200 and pv.json()["preview_only"] is True
    assert sorted(pv.json()["would_cancel"]) == ["mtg-itops-weekly-cab", "mtg-oncall-handover"]
    assert all(m["state"] == "ACTIVE" for m in c.get(
        f"/v1/m365/workers/{RAHUL}/calendar/organized-meetings").json()["meetings"])  # preview changes nothing

    r = c.post(CANCEL, json={"expected_worker_id": RAHUL}, headers={"Idempotency-Key": f"{CASE}-mtg-cancel"})
    body = r.json()
    assert r.status_code == 200 and body["result_code"] == "COMPLETED"
    assert sorted(body["cancelled"]) == ["mtg-itops-weekly-cab", "mtg-oncall-handover"]
    assert body["hold_ids"] == ["hold-lit-2026-017"] and "Recoverable Items" in body["hold_note"]
    assert "cannot change a meeting's organiser" in body["limitation"]
    meetings = c.get(f"/v1/m365/workers/{RAHUL}/calendar/organized-meetings").json()["meetings"]
    assert all(m["state"] == "CANCELLED" and m["attendees_notified"] and m["organizer"] == RAHUL for m in meetings)

    again = c.post(CANCEL, json={"expected_worker_id": RAHUL})
    assert again.json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    ev = _events(c, "CALENDAR_MEETINGS_CANCELLED")
    done = [e for e in ev if e["outcome"] == "COMPLETED"][0]
    assert done["case_id"] == CASE and "attendees notified" in done["summary"]
    assert _events(c, "CALENDAR_CANCEL_PREVIEWED")[0]["outcome"] == "PREVIEW"


def test_cancel_meetings_identity_and_faults(c):
    assert c.post(CANCEL, json={}).status_code == 400
    r = c.post(CANCEL, json={"expected_worker_id": DECOY})
    assert r.status_code == 409 and r.json()["reason"] == "IDENTITY_MISMATCH"
    _fault(c, "cancel_meetings", "HTTP_503")
    assert c.post(CANCEL, json={"expected_worker_id": RAHUL}).status_code == 503
    assert c.post(CANCEL, json={"expected_worker_id": RAHUL}).json()["result_code"] == "COMPLETED"


def test_meeting_organiser_cannot_be_reassigned(c):
    r = c.post("/v1/m365/resources/mtg-itops-weekly-cab/transfer",
               json={"expected_worker_id": RAHUL, "successor_worker_id": ANITA, "approval_ref": "APR-1"})
    assert r.status_code == 400 and r.json()["reason"] == "ORGANIZER_CHANGE_NOT_SUPPORTED"
    assert c.get("/v1/m365/resources/mtg-itops-weekly-cab").json()["attributes"]["organizer"] == RAHUL


# ---------------- 2. M365 group ----------------

def test_group_ownership_transfer(c):
    r = c.post("/v1/m365/resources/grp-itops-oncall/transfer",
               json={"expected_worker_id": RAHUL, "successor_worker_id": ANITA, "approval_ref": "APR-GRP"})
    assert r.json()["result_code"] == "COMPLETED"
    assert c.get("/v1/m365/resources/grp-itops-oncall").json()["owners"] == [ANITA]


# ---------------- 3. scoped document transfer ----------------

def _share(c, ids, key=None):
    return c.post("/v1/m365/resources/od-10482/transfer",
                  json={"expected_worker_id": RAHUL, "successor_worker_id": ANITA, "approval_ref": "APR-DOC",
                        "document_ids": ids}, headers={"Idempotency-Key": key} if key else {})


def test_scoped_document_share(c):
    r = _share(c, ["doc-oncall-runbook", "doc-cab-tracker"], f"{CASE}-docs")
    assert r.status_code == 200 and r.json()["result_code"] == "COMPLETED"
    od = c.get("/v1/m365/resources/od-10482").json()
    docs = {d["document_id"]: d for d in od["attributes"]["documents"]}
    assert docs["doc-oncall-runbook"]["shared_with"] == [ANITA] == docs["doc-cab-tracker"]["shared_with"]
    assert docs["doc-personal-tax"]["shared_with"] == []
    assert od["attributes"]["shared_with"] == [] and od["owners"] == [RAHUL]  # folder not shared, owner kept
    assert _share(c, ["doc-oncall-runbook"]).json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    assert _events(c, "DOCUMENTS_SHARED")[-1]["case_id"] == CASE


def test_personal_document_refused(c):
    r = _share(c, ["doc-oncall-runbook", "doc-personal-tax"])
    assert r.status_code == 409 and r.json()["result_code"] == "POLICY_BLOCKED"
    assert r.json()["reason"] == "PERSONAL_CONTENT" and r.json()["document_ids"] == ["doc-personal-tax"]
    docs = c.get("/v1/m365/resources/od-10482").json()["attributes"]["documents"]
    assert all(d["shared_with"] == [] for d in docs)  # nothing shared
    assert _events(c, "DOCUMENT_SHARE_BLOCKED")[0]["outcome"] == "POLICY_BLOCKED"
    assert _share(c, ["doc-nope"]).status_code == 404


def test_default_onedrive_transfer_unchanged(c):
    r = c.post("/v1/m365/resources/od-10482/transfer",
               json={"expected_worker_id": RAHUL, "successor_worker_id": ANITA, "approval_ref": "APR"})
    od = r.json()["resource"]
    assert od["attributes"]["shared_with"] == [ANITA] and od["owners"] == [RAHUL]


# ---------------- 4. deletion guard ----------------

@pytest.mark.parametrize("rid,reason", [("mbx-10482", "LEGAL_HOLD_ACTIVE"), ("od-10482", "LEGAL_HOLD_ACTIVE"),
                                        ("site-itops-cab", "DELETION_NOT_AUTHORISED_IN_DEMO")])
def test_delete_is_always_blocked(c, rid, reason):
    r = c.post(f"/v1/m365/resources/{rid}/delete", json={"expected_worker_id": RAHUL},
               headers={"Idempotency-Key": f"{CASE}-del-{rid}"})
    assert r.status_code == 409 and r.json()["result_code"] == "POLICY_BLOCKED"
    assert r.json()["reason"] == reason and r.json()["deleted"] is False
    assert c.get(f"/v1/m365/resources/{rid}").status_code == 200
    ev = _events(c, "RESOURCE_DELETE_BLOCKED")[0]
    assert ev["target_id"] == rid and ev["case_id"] == CASE and ev["outcome"] == "POLICY_BLOCKED"


def test_delete_blocked_by_retention_after_hold_released(c):
    c.post("/_admin/holds", json={"hold_id": "hold-lit-2026-017", "worker_id": RAHUL, "case_name": "x",
                                  "active": False}, headers=ADMIN)
    r = c.post("/v1/m365/resources/mbx-10482/delete", json={"expected_worker_id": RAHUL})
    assert r.json()["reason"] == "RETENTION_POLICY" and r.json()["policy_ids"] == ["ret-mail-7y"]
    r = c.post("/v1/m365/resources/od-10482/delete", json={"expected_worker_id": RAHUL})
    assert r.json()["reason"] == "RETENTION_POLICY" and "cannot be deleted" in r.json()["reason_detail"]
    assert c.post("/v1/m365/resources/mbx-10483/delete",
                  json={"expected_worker_id": RAHUL}).json()["reason"] == "IDENTITY_MISMATCH"


# ---------------- 5. hold status freshness ----------------

def test_hold_status_unknown_blocks_reclaim(c):
    _fault(c, "get_holds", "HOLD_STATUS_UNKNOWN")
    h = c.get(f"/v1/purview/workers/{RAHUL}/holds").json()
    assert h["freshness"] == "UNKNOWN" and h["has_active_hold"] is None and h["holds"] == []
    assert c.get(f"/v1/purview/workers/{RAHUL}/holds").json()["freshness"] == "UNKNOWN"  # persistent, not one-shot
    r = c.post("/v1/m365/licenses/lic-10482-e5/reclaim", json={"expected_worker_id": RAHUL})
    assert r.status_code == 409 and r.json()["reason"] == "HOLD_STATUS_UNKNOWN"
    c.delete("/_admin/faults", headers=ADMIN)
    assert c.get(f"/v1/purview/workers/{RAHUL}/holds").json()["freshness"] == "LIVE"


def test_hold_status_stale_and_data_scope(c):
    _fault(c, "get_holds", "HOLD_STATUS_STALE", RAHUL)
    h = c.get(f"/v1/purview/workers/{RAHUL}/holds").json()
    assert h["freshness"] == "STALE" and h["has_active_hold"] is True
    assert h["observed_at"] < c.get(f"/v1/purview/workers/{PRIYA}/holds").json()["observed_at"]
    assert c.get(f"/v1/purview/workers/{PRIYA}/holds").json()["freshness"] == "LIVE"  # targeted rule
    r = c.post("/v1/m365/licenses/lic-10482-visio/reclaim", json={"expected_worker_id": RAHUL})
    assert r.json()["reason"] == "HOLD_STATUS_UNKNOWN" and r.json()["freshness"] == "STALE"
    c.delete("/_admin/faults", headers=ADMIN)
    mb = c.get(f"/v1/purview/workers/{RAHUL}/holds", params={"data_scope": "mailbox"}).json()
    assert mb["data_scope"] == ["MAILBOX"] and mb["restrictions"] == ["NO_DELETE_MAILBOX", "RETAIN_LICENSE"]
    assert [p["policy_id"] for p in mb["retention_policies"]] == ["ret-mail-7y"]
    assert mb["retention_policies"][0]["applies_to_resource_ids"] == ["mbx-10482"]
    team = c.get(f"/v1/purview/workers/{RAHUL}/holds", params={"data_scope": "TEAM"}).json()
    assert team["has_active_hold"] is False and team["holds"] == []
    assert c.get(f"/v1/purview/workers/{RAHUL}/holds", params={"data_scope": "BOGUS"}).status_code == 400


def test_fault_mode_validation(c):
    assert c.post("/_admin/faults", json={"operation": "transfer", "mode": "HOLD_STATUS_UNKNOWN"},
                  headers=ADMIN).status_code == 400
    assert c.post("/_admin/faults", json={"operation": "get_holds", "mode": "TIMEOUT_AFTER_MUTATION"},
                  headers=ADMIN).status_code == 400


# ---------------- 6. timeout after mutation ----------------

def test_timeout_after_mutation_applies_then_replay_is_already_done(c):
    _fault(c, "remove_delegation", "TIMEOUT_AFTER_MUTATION")
    key = {"Idempotency-Key": f"{CASE}-deleg-mbx-10482"}
    r = c.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL}, headers=key)
    assert r.status_code == 504 and r.json()["result_code"] == "UNKNOWN_OUTCOME"
    assert c.get("/v1/m365/resources/mbx-10482").json()["attributes"]["delegates"] == []  # change was applied
    r = c.post("/v1/m365/mailboxes/mbx-10482/remove-delegation", json={"expected_worker_id": RAHUL}, headers=key)
    assert r.status_code == 200 and r.json()["result_code"] == "ALREADY_IN_DESIRED_STATE"


def test_timeout_after_mutation_on_transfer_and_meetings(c):
    _fault(c, "transfer", "TIMEOUT_AFTER_MUTATION", "team-itops-monitoring")
    body = {"expected_worker_id": RAHUL, "successor_worker_id": ANITA, "approval_ref": "APR"}
    assert c.post("/v1/m365/resources/team-itops-monitoring/transfer", json=body).status_code == 504
    assert c.get("/v1/m365/resources/team-itops-monitoring").json()["owners"] == [ANITA]
    assert c.post("/v1/m365/resources/team-itops-monitoring/transfer",
                  json=body).json()["result_code"] == "ALREADY_IN_DESIRED_STATE"
    _fault(c, "cancel_meetings", "TIMEOUT_AFTER_MUTATION")
    assert c.post(CANCEL, json={"expected_worker_id": RAHUL}).status_code == 504
    assert c.post(CANCEL, json={"expected_worker_id": RAHUL}).json()["result_code"] == "ALREADY_IN_DESIRED_STATE"


# ---------------- 7. preservation evidence ----------------

def test_preservation_evidence(c):
    op = c.post("/v1/m365/resources/mbx-10482/preserve",
                json={"expected_worker_id": RAHUL, "policy_ref": "RET-OFFBOARDING-7Y"}).json()["operation_id"]
    c.post("/_admin/clock/advance", json={"seconds": 5}, headers=ADMIN)
    p = c.get(f"/v1/purview/workers/{RAHUL}/preservation").json()
    assert p["all_verified"] is False  # OneDrive not yet preserved
    items = {i["resource_id"]: i for i in p["resources"]}
    mbx = items["mbx-10482"]
    assert mbx["preservation_state"] == "VERIFIED" and mbx["operation_id"] == op
    assert mbx["policy_ref"] == "RET-OFFBOARDING-7Y" and mbx["verified_at"]
    assert mbx["hold_ids"] == ["hold-lit-2026-017"] and mbx["retention_policy_ids"] == ["ret-mail-7y"]
    assert items["od-10482"]["operation_id"] is None and items["od-10482"]["hold_ids"] == ["hold-lit-2026-017"]
    assert [i["resource_id"] for i in p["preserved"]] == ["mbx-10482"]


def test_ui_state_has_retention_policies_and_hold_status(c):
    c.post("/_ui/login", json={"password": S.ui_demo_password}, headers=UI).raise_for_status()
    st = c.get("/_ui/state").json()
    pol = {p["policy_id"]: p for p in st["retention_policies"]}
    assert "mbx-10482" in pol["ret-mail-7y"]["applies_to_resource_ids"]
    assert st["hold_status"][RAHUL] == "LIVE" and RAHUL in st["preservation"]
    r = c.post("/_ui/actions/delete", json={"resource_id": "mbx-10482"}, headers=UI)
    assert r.status_code == 409 and r.json()["reason"] == "LEGAL_HOLD_ACTIVE"
    r = c.post("/_ui/actions/cancel-meetings", json={"worker_id": RAHUL, "preview_only": True}, headers=UI)
    assert r.status_code == 200 and len(r.json()["would_cancel"]) == 2
    r = c.post("/_ui/actions/transfer", json={"resource_id": "od-10482", "successor_worker_id": ANITA,
                                              "approval_ref": "APR", "document_ids": ["doc-cab-tracker"]}, headers=UI)
    assert r.json()["shared_document_ids"] == ["doc-cab-tracker"]


# ---------------- 8. tenant enforcement ----------------

def test_cross_tenant_forbidden(c):
    r = c.get(f"/v1/m365/workers/{RAHUL}/footprint", headers={"X-Tenant-Id": "other-tenant"})
    assert r.status_code == 403 and r.json()["result_code"] == "CROSS_TENANT_FORBIDDEN"
    assert "resources" not in r.json() and "worker" not in r.json()
    assert c.get(f"/v1/m365/workers/{RAHUL}/footprint", headers={"X-Tenant-Id": S.tenant_id}).status_code == 200
    assert c.get(f"/v1/m365/workers/{RAHUL}/footprint").status_code == 200  # no header: unchanged
    assert _events(c, "CROSS_TENANT_REJECTED")[0]["outcome"] == "CROSS_TENANT_FORBIDDEN"


# ---------------- additive seed on an existing database ----------------

def test_seed_additions_do_not_overwrite_existing_state(c):
    with SessionLocal() as db:
        db.delete(db.get(Resource, "grp-itops-oncall"))
        od = db.get(Resource, "od-10482")
        docs = od.attributes["documents"]
        docs[0] = {**docs[0], "shared_with": [ANITA]}
        od.attributes = {**od.attributes, "documents": docs}
        flag_modified(od, "attributes")
        db.commit()
        assert apply_seed_additions(db) == ["grp-itops-oncall"]  # only the missing record
        db.commit()
        assert db.get(Resource, "od-10482").attributes["documents"][0]["shared_with"] == [ANITA]  # kept
        assert apply_seed_additions(db) == []
