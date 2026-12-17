"""WDT-SEC: authentication, authorization order, CSRF, session cookie flags, secret handling, QA isolation, audit immutability."""
import base64

import pytest
from sqlalchemy import select, text

from app.core.db import new_session
from app.models import IdempotencyRecord, OAuthClient, OAuthToken
from tests.conftest import SECRET


def test_token_errors(env):
    c = env.c
    assert c.post("/auth/v1/token", data={"grant_type": "client_credentials"}).status_code == 401
    r = c.post("/auth/v1/token", data={"grant_type": "client_credentials"}, auth=("supportflo-ae", "wrong"))
    assert r.status_code == 401 and r.json() == {"error": "invalid_client"}
    r = c.post("/auth/v1/token", data={"grant_type": "password"}, auth=("supportflo-ae", SECRET["client"]))
    assert r.status_code == 400 and r.json()["error"] == "unsupported_grant_type"
    r = c.post("/auth/v1/token", data={"grant_type": "client_credentials", "scope": "supportflo.sensitive.read"},
               auth=("supportflo-ae", SECRET["client"]))
    assert r.status_code == 400 and r.json()["error"] == "invalid_scope"
    # body credentials are refused by the demo profile; the ID scheme is accepted
    r = c.post("/auth/v1/token", data={"grant_type": "client_credentials", "client_id": "supportflo-ae", "client_secret": SECRET["client"]})
    assert r.status_code == 401
    idh = "ID " + base64.b64encode(f"supportflo-ae:{SECRET['client']}".encode()).decode()
    r = c.post("/auth/v1/token", data={"grant_type": "client_credentials"}, headers={"Authorization": idh})
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert c.post("/auth/v1/token", json={"grant_type": "client_credentials"}, auth=("supportflo-ae", SECRET["client"])).status_code in (400, 415)


def test_tokens_hashed_at_rest_and_secrets_never_plain(env):
    tok = env.token()
    db = new_session()
    try:
        rows = db.execute(select(OAuthToken)).scalars().all()
        assert rows and all(tok.encode() != bytes(r.token_sha256) and len(bytes(r.token_sha256)) == 32 for r in rows)
        for c in db.execute(select(OAuthClient)).scalars():
            assert c.secret_hash.startswith("$argon2id$")
        dump = db.execute(text("SELECT string_agg(row_to_json(a)::text, '') FROM audit_events a")).scalar() or ""
        assert tok not in dump and SECRET["client"] not in dump and SECRET["isu"] not in dump
    finally:
        db.close()


def test_bearer_required_and_scopes(env):
    assert env.c.get("/v1/workday/workers/EMP-10482").status_code == 401
    r = env.c.get("/v1/workday/workers/EMP-10482", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401 and r.headers.get("WWW-Authenticate") == "Bearer"
    # restricted client lacks supportflo.events.read
    assert env.get("/v1/workday/events", "restricted").status_code == 403
    # constrained ISU: out-of-scope worker is indistinguishable from a missing one
    assert env.get("/v1/workday/workers/EMP-10482", "restricted").status_code == 404
    assert env.get("/v1/workday/workers/EMP-40001", "restricted").status_code == 200
    # write scope + domain + BP policy, in that order
    r = env.post("/v1/workday/workers/EMP-10482/manager-role-transfers", "restricted", idem="x", json={})
    assert r.status_code == 403


def test_idempotency_rules(env):
    tasks = env.get("/v1/workday/workers/EMP-30001/pending-tasks").json()["data"]
    tid = next(t["task_id"] for t in tasks if t["subject_worker_id"] == "EMP-80040")
    body = {"from_worker_id": "EMP-30001", "to_worker_id": "EMP-30002", "reason": "cover"}
    r = env.post(f"/v1/workday/tasks/{tid}/reassign", json=body)
    assert r.status_code == 400 and r.json()["code"] == "SIM-IDEMPOTENCY-KEY-REQUIRED"
    env.post(f"/v1/workday/tasks/{tid}/reassign", idem="k1", json=body)
    r = env.post(f"/v1/workday/tasks/{tid}/reassign", idem="k1", json={**body, "reason": "different"})
    assert r.status_code == 422 and r.json()["code"] == "SIM-IDEMPOTENCY-KEY-REUSED"


def test_console_login_cookie_csrf_and_roles(env):
    r = env.c.post("/console/v1/auth/login", json={"username": "viewer", "password": "wrong"})
    assert r.status_code == 401
    info = env.login("viewer")
    cookie = env.c.cookies.get("wdsim_session")
    assert cookie and "csrf_token" in info
    raw = [h for h in env.c.post("/console/v1/auth/login", json={"username": "viewer", "password": SECRET["user"]}).headers.get_list("set-cookie")
           if h.startswith("wdsim_session=")][0].lower()
    assert "httponly" in raw and "samesite=strict" in raw
    env.csrf = env.c.post("/console/v1/auth/login", json={"username": "viewer", "password": SECRET["user"]}).json()["csrf_token"]
    # viewer cannot initiate; and any mutation without CSRF is refused before role checks
    r = env.c.post("/console/v1/terminations", json={}, headers={"Idempotency-Key": "a"})
    assert r.status_code == 403
    r = env.cpost("/console/v1/terminations", {"worker_wid": "x"})
    assert r.status_code == 403 and r.json()["code"] == "SIM-ROLE-REQUIRED"
    assert env.c.get("/console/v1/audit-events").status_code == 403
    assert env.c.get("/console/v1/admin/oauth-clients").status_code == 403


def test_console_lockout(env):
    for _ in range(5):
        env.c.post("/console/v1/auth/login", json={"username": "auditor", "password": "wrong"})
    r = env.c.post("/console/v1/auth/login", json={"username": "auditor", "password": SECRET["user"]})
    assert r.status_code in (401, 423)


def test_runtime_token_cannot_use_console_and_vice_versa(env):
    assert env.c.get("/console/v1/workers", headers=env.h()).status_code == 401
    env.login("hr.admin")
    env.c.cookies.clear()
    env.login("hr.admin")
    assert env.c.get("/v1/workday/workers/EMP-10482").status_code == 401  # cookie is not a runtime credential


def test_qa_plane_requires_key(env):
    assert env.c.get("/qa/v1/oracle/workers/EMP-10482").status_code == 401
    assert env.c.get("/qa/v1/oracle/workers/EMP-10482", headers={"X-QA-Api-Key": "wdqa_bad_bad"}).status_code == 401
    env.login("scenario.admin")
    assert env.c.get("/qa/v1/oracle/workers/EMP-10482").status_code == 401  # console session is not a QA credential


def test_secret_shown_once_and_redacted_in_idempotency_store(env):
    import uuid
    cid = f"pytest-{uuid.uuid4().hex[:8]}"
    env.login("security.admin")
    r = env.cpost("/console/v1/admin/oauth-clients", {"client_id": cid, "isu": "ISU_SupportFlo_AE",
                                                       "scopes": ["supportflo.exits.read"]}, idem=f"create-{cid}")
    assert r.status_code == 201, r.text
    secret = r.json()["client_secret"]
    replay = env.cpost("/console/v1/admin/oauth-clients", {"client_id": cid, "isu": "ISU_SupportFlo_AE",
                                                            "scopes": ["supportflo.exits.read"]}, idem=f"create-{cid}")
    assert replay.headers.get("Idempotent-Replayed") == "true" and secret not in replay.text and "REDACTED" in replay.text
    db = new_session()
    try:
        stored = " ".join(str(x.response_body) for x in db.execute(select(IdempotencyRecord)).scalars())
        assert secret not in stored
    finally:
        db.close()
    assert env.c.post("/auth/v1/token", data={"grant_type": "client_credentials"}, auth=(cid, secret)).status_code == 200
    listing = env.c.get("/console/v1/admin/oauth-clients").text
    assert secret not in listing and "secret_hash" not in listing


def test_audit_table_is_append_only_for_app_role(env):
    db = new_session()
    try:
        with pytest.raises(Exception):
            db.execute(text("UPDATE audit_events SET action = 'X' WHERE id = (SELECT min(id) FROM audit_events)"))
            db.flush()
        db.rollback()
        with pytest.raises(Exception):
            db.execute(text("DELETE FROM audit_events"))
            db.flush()
        db.rollback()
    finally:
        db.close()


def test_security_headers(env):
    r = env.get("/v1/workday/workers/EMP-10482")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and "no-store" in r.headers["Cache-Control"]
    assert r.headers["X-Request-ID"].startswith("req-wd-")
    r = env.c.get("/v1/workday/workers/EMP-10482", headers={"X-Request-ID": "<script>"})
    assert "<script>" not in r.headers["X-Request-ID"]
