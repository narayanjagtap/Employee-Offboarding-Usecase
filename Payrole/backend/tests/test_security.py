"""Authentication, authorisation, tenant isolation, segregation of duties and secret hygiene."""

import base64

from tests.conftest import Sim


def test_missing_and_invalid_authentication(sim):
    r = sim.c.get("/v1/finance/clearances")
    assert r.status_code == 401 and r.json()["message_code"] == "UNAUTHENTICATED"
    r = sim.c.get("/v1/finance/clearances", headers={"Authorization": "Bearer paysim_forged"})
    assert r.status_code == 401 and r.json()["message_code"] == "INVALID_TOKEN"
    r = sim.c.post("/v1/oauth/token", data={"grant_type": "client_credentials", "client_id": "ae-finance-runtime",
                                            "client_secret": "wrong"})
    assert r.status_code == 401 and r.json()["error"] == "invalid_client"
    r = sim.c.post("/v1/oauth/token", data={"grant_type": "password", "client_id": "x", "client_secret": "y"})
    assert r.status_code == 400 and r.json()["error"] == "unsupported_grant_type"
    r = sim.c.post("/v1/oauth/token", data={"grant_type": "client_credentials", "client_id": "ae-finance-runtime",
                                            "client_secret": Sim.SECRETS["ae-finance-runtime"],
                                            "scope": "finance.approvals.decide"})
    assert r.status_code == 400 and r.json()["error"] == "invalid_scope"


def test_token_endpoint_accepts_json_and_basic(sim):
    r = sim.c.post("/v1/oauth/token", json={"grant_type": "client_credentials", "client_id": "ae-finance-runtime",
                                            "client_secret": Sim.SECRETS["ae-finance-runtime"]})
    assert r.status_code == 200 and r.json()["token_type"] == "Bearer"
    basic = base64.b64encode(f"ae-finance-runtime:{Sim.SECRETS['ae-finance-runtime']}".encode()).decode()
    r = sim.c.post("/v1/oauth/token", data={"grant_type": "client_credentials"}, headers={"Authorization": f"Basic {basic}"})
    assert r.status_code == 200


def test_insufficient_scope(sim):
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN",
                                                   "authority_ref": "HRAPP-1001-IN"},
                   headers=sim.h("finance-approval-channel"))
    assert r.status_code == 403 and r.json()["message_code"] == "INSUFFICIENT_SCOPE"
    r = sim.c.post("/v1/finance/hr-events", json={"event_id": "x", "event_type": "TERMINATION_RESCINDED",
                                                  "termination_ref": "TERM-1001-IN", "worker_id": "EMP-1001",
                                                  "employment_id": "EMPLOYMENT-1001-IN", "version": 9},
                   headers=sim.h())
    assert r.status_code == 403
    r = sim.c.get("/v1/finance/clearances", headers=sim.h("payroll-partner-in", key=False))
    assert r.status_code == 403


def test_unauthorised_approval(sim):
    cid = sim.initiate(1003, "IN").json()["clearance"]["clearance_id"]
    fin = sim.approval_of(cid, "FINANCE_CLEARANCE")["approval_id"]
    # runtime (AutomationEdge) client cannot approve
    r = sim.c.post(f"/v1/finance/approvals/{fin}/decision", json={"decision": "APPROVE", "reviewer_id": "REV-FIN-01"},
                   headers=sim.h())
    assert r.status_code == 403 and r.json()["message_code"] == "INSUFFICIENT_SCOPE"
    # reviewer without the role
    r = sim.decide(fin, "APPROVE", "REV-PAY-01")
    assert r.status_code == 403 and r.json()["message_code"] == "REVIEWER_ROLE_REQUIRED"
    r = sim.decide(fin, "APPROVE", "REV-UNKNOWN")
    assert r.status_code == 403 and r.json()["message_code"] == "REVIEWER_NOT_AUTHORISED"
    r = sim.decide(fin, "APPROVE", None)
    assert r.status_code == 400 and r.json()["message_code"] == "REVIEWER_REQUIRED"
    r = sim.decide(fin, "APPROVE", "REV-FIN-X")  # other tenant's reviewer
    assert r.status_code == 403
    audit = sim.c.get(f"/v1/finance/clearances/{cid}/audit", headers=sim.h(key=False)).json()["items"]
    assert sim.approval_of(cid, "FINANCE_CLEARANCE")["status"] == "PENDING"


def test_self_approval_forbidden(sim):
    cid = sim.initiate(1001, "IN").json()["clearance"]["clearance_id"]
    sim.resolve_all_obligations(cid)
    fin = sim.approval_of(cid, "FINANCE_CLEARANCE")["approval_id"]
    r = sim.decide(fin, "APPROVE", "REV-SELF-1001")
    assert r.status_code == 403 and r.json()["message_code"] == "SELF_APPROVAL_FORBIDDEN"


def test_tenant_isolation(sim):
    cid = sim.initiate(1001, "IN").json()["clearance"]["clearance_id"]
    other = sim.h("other-tenant-runtime", key=False)
    assert sim.c.get(f"/v1/finance/clearances/{cid}", headers=other).status_code == 404
    assert sim.c.get(f"/v1/finance/clearances/{cid}/report", headers=other).status_code == 404
    lst = sim.c.get("/v1/finance/clearances", headers=other).json()
    assert lst["total"] == 0
    # same worker/employment IDs exist in the other tenant but are a separate record
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN",
                                                   "authority_ref": "HRAPP-1001-IN"},
                   headers=sim.h("other-tenant-runtime"))
    assert r.status_code == 201 and r.json()["clearance"]["clearance_id"] != cid
    assert r.json()["clearance"]["tenant_id"] == "other-enterprise"
    r = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1002", "employment_id": "EMPLOYMENT-1002-US",
                                                   "authority_ref": "HRAPP-1002-US", "tenant_id": "demo-enterprise"},
                   headers=sim.h("other-tenant-runtime"))
    assert r.status_code == 403 and r.json()["message_code"] == "TENANT_MISMATCH"


def test_admin_and_qa_planes_isolated(sim):
    assert sim.c.get("/_admin/scenarios").status_code == 401
    assert sim.c.get("/_admin/scenarios", headers={"Authorization": f"Bearer {sim.token('ae-finance-runtime')}"}).status_code == 401
    assert sim.c.get("/_admin/scenarios", headers={"X-Admin-Key": "dev_payroll_qa_oracle_key_change_me_min_32_chars_02"}).status_code == 401
    assert sim.c.get("/_qa/clearances/x/truth", headers=sim.ADMIN).status_code == 401


def test_unauthorised_callback_paths(sim):
    body = {"event_id": "u1", "tenant_id": "demo-enterprise", "operation_id": "FPO-X", "clearance_id": "FCL-X",
            "worker_id": "EMP-1001", "employment_id": "EMPLOYMENT-1001-IN", "state": "COMPLETED", "event_version": 1,
            "occurred_at": "2026-12-14T00:00:00Z"}
    r = sim.c.post("/v1/finance/callbacks/settlement", json=body)
    assert r.status_code == 401
    r = sim.callback(body, token=sim.token("ae-finance-runtime"))  # runtime client is not a callback source
    assert r.status_code == 403
    r = sim.callback(body, sig="")
    assert r.status_code == 401


def test_no_secrets_in_responses_or_audit(sim, capsys):
    cid = sim.initiate(1001, "IN").json()["clearance"]["clearance_id"]
    tok = sim.token("ae-finance-runtime")
    blob = sim.c.get(f"/v1/finance/clearances/{cid}/audit", headers=sim.h(key=False)).text
    blob += sim.c.get("/_ui/audit", headers=sim.h(key=False)).text
    for secret in list(Sim.SECRETS.values()) + list(Sim.HMAC.values()) + [tok]:
        assert secret not in blob
    from app.core.database import unit_of_work
    from app.models import AccessToken, ApiClient
    with unit_of_work() as db:
        assert all(t.token_hash != tok for t in db.query(AccessToken).all())
        assert all(c.secret_hash.startswith("$argon2") for c in db.query(ApiClient).all())
    out = capsys.readouterr().out
    assert tok not in out


def test_ui_session_csrf_and_reviewer_identity(sim):
    r = sim.c.post("/_ui/auth/login", json={"reviewer_id": "REV-FIN-01", "password": "wrong"})
    assert r.status_code == 401
    r = sim.c.post("/_ui/auth/login", json={"reviewer_id": "REV-FIN-01", "password": "DemoPass!2026"})
    assert r.status_code == 200
    csrf = sim.c.cookies.get("paysim_csrf")
    cid = sim.c.post("/v1/finance/clearances", json={"worker_id": "EMP-1003", "employment_id": "EMPLOYMENT-1003-IN",
                                                     "authority_ref": "HRAPP-1003-IN"},
                     headers={"Idempotency-Key": "ui-1", "X-CSRF-Token": csrf})
    assert cid.status_code == 403  # reviewer session cannot initiate clearances
    obs = sim.c.get("/v1/finance/obligations/OBL-1003-IN-01")
    assert obs.status_code == 200
    r = sim.c.post("/v1/finance/obligations/OBL-1003-IN-01/assign", json={}, headers={"Idempotency-Key": "ui-2"})
    assert r.status_code == 403 and r.json()["message_code"] == "CSRF_TOKEN_INVALID"
    r = sim.c.post("/v1/finance/obligations/OBL-1003-IN-01/assign", json={"reviewer_id": "REV-FIN-01"},
                   headers={"Idempotency-Key": "ui-3", "X-CSRF-Token": csrf})
    assert r.status_code == 200 and r.json()["obligation"]["assigned_reviewer"] == "REV-FIN-01"
    r = sim.c.post("/v1/finance/obligations/OBL-1003-IN-02/assign", json={"reviewer_id": "REV-PAY-01"},
                   headers={"Idempotency-Key": "ui-4", "X-CSRF-Token": csrf})
    assert r.status_code == 403 and r.json()["message_code"] == "REVIEWER_IDENTITY_MISMATCH"
    assert sim.c.get("/_admin/scenarios").status_code == 401  # non-admin reviewer
