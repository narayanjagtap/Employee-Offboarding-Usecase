"""Test harness. Requires the local Postgres (compose service `db`) and env from `. scripts/devenv.sh test`.
Every test that uses `env` gets a freshly seeded synthetic tenant; principals get per-session random secrets (never printed)."""
import os
import secrets
import uuid

import pytest

os.environ.setdefault("WD_SIM_MODE", "test")
os.environ["WD_SIM_QA_API_ENABLED"] = "true"
os.environ.setdefault("WD_SIM_SESSION_PEPPER", secrets.token_urlsafe(16))
if "workday_sim_test" not in os.environ.get("WD_SIM_DATABASE_URL", ""):
    raise RuntimeError("Refusing to run tests outside workday_sim_test. Source scripts/devenv.sh test first.")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.db import new_session, reset_engine  # noqa: E402
from app.core.migrations import upgrade  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import ConsoleUser, IntegrationSystemUser, OAuthClient  # noqa: E402
from app.security import qa_keys, ratelimit  # noqa: E402
from app.security.hashing import hash_secret  # noqa: E402
from app.services import scenario  # noqa: E402

TENANT = "demo-enterprise"
SECRET = {"isu": secrets.token_urlsafe(18), "client": secrets.token_urlsafe(24), "user": secrets.token_urlsafe(12)}


@pytest.fixture(scope="session", autouse=True)
def _migrated():
    get_settings.cache_clear()
    upgrade(get_settings().effective_migration_url)
    reset_engine()
    yield


@pytest.fixture(scope="session")
def app():
    return create_app()


@pytest.fixture()
def client(app):
    ratelimit.reset()
    with TestClient(app, base_url="http://testserver") as c:
        yield c


class Env:
    def __init__(self, client: TestClient, seed_result: dict, qa_key: str):
        self.c = client
        self.seed = seed_result
        self.qa_key = qa_key
        self._tokens: dict[str, str] = {}

    # ---- runtime
    def token(self, client_id: str = "supportflo-ae", scope: str | None = None) -> str:
        k = f"{client_id}:{scope}"
        if k not in self._tokens:
            data = {"grant_type": "client_credentials"}
            if scope:
                data["scope"] = scope
            r = self.c.post("/auth/v1/token", data=data, auth=(client_id, SECRET["client"]))
            assert r.status_code == 200, r.text
            self._tokens[k] = r.json()["access_token"]
        return self._tokens[k]

    def h(self, client_id: str = "supportflo-ae", **extra) -> dict:
        return {"Authorization": f"Bearer {self.token(client_id)}", **extra}

    def get(self, path, client_id="supportflo-ae", **kw):
        return self.c.get(path, headers={**self.h(client_id), **kw.pop("headers", {})}, **kw)

    def post(self, path, client_id="supportflo-ae", idem: str | None = None, **kw):
        headers = {**self.h(client_id), **kw.pop("headers", {})}
        if idem:
            headers["Idempotency-Key"] = idem
        return self.c.post(path, headers=headers, **kw)

    # ---- SOAP
    def soap(self, service: str, body: str, user: str = "ISU_HR_Integration", password: str | None = None, headers: dict | None = None,
             tenant: str = TENANT):
        pw = SECRET["isu"] if password is None else password
        env = (f'<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:wd="urn:com.workday/bsvc">'
               f'<soapenv:Header><wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">'
               f'<wsse:UsernameToken><wsse:Username>{user}@{tenant}</wsse:Username>'
               f'<wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">{pw}</wsse:Password>'
               f'</wsse:UsernameToken></wsse:Security></soapenv:Header><soapenv:Body>{body}</soapenv:Body></soapenv:Envelope>')
        return self.c.post(f"/ccx/service/{tenant}/{service}/v47.1", content=env.encode(),
                           headers={"Content-Type": "text/xml; charset=utf-8", **(headers or {})})

    # ---- console
    def login(self, username: str) -> dict:
        r = self.c.post("/console/v1/auth/login", json={"username": username, "password": SECRET["user"]})
        assert r.status_code == 200, r.text
        self.csrf = r.json()["csrf_token"]
        return r.json()

    def cpost(self, path, json=None, idem: str | None = None, method="POST"):
        headers = {"X-CSRF-Token": self.csrf, "Idempotency-Key": idem or uuid.uuid4().hex}
        return self.c.request(method, path, json=json if json is not None else {}, headers=headers)

    # ---- QA
    def qa(self, method: str, path: str, **kw):
        return self.c.request(method, path, headers={"X-QA-Api-Key": self.qa_key}, **kw)


def _seed(fixture_id: str) -> dict:
    db = new_session()
    try:
        res = scenario.seed(db, fixture_id, f"t-{uuid.uuid4().hex[:12]}", actor="pytest")
        for isu in db.execute(select(IntegrationSystemUser)).scalars():
            isu.password_hash, isu.failed_logins, isu.locked_until, isu.disabled = hash_secret(SECRET["isu"]), 0, None, False
        for cl in db.execute(select(OAuthClient)).scalars():
            cl.secret_hash, cl.disabled = hash_secret(SECRET["client"]), False
        for u in db.execute(select(ConsoleUser)).scalars():
            u.password_hash, u.failed_logins, u.locked_until, u.disabled, u.must_change_password = hash_secret(SECRET["user"]), 0, None, False, False
        db.execute(text("DELETE FROM oauth_tokens"))
        db.execute(text("DELETE FROM console_sessions"))
        db.commit()
        return res
    finally:
        db.close()


_QA_KEY: dict[str, str] = {}


def _qa_key() -> str:
    if "k" not in _QA_KEY:
        from app.models import Tenant
        db = new_session()
        try:
            t = db.execute(select(Tenant).where(Tenant.tenant_alias == TENANT)).scalar_one()
            _QA_KEY["k"] = qa_keys.create(db, [t.id], ["oracle.read", "seed", "clock"], 1)
        finally:
            db.close()
    return _QA_KEY["k"]


@pytest.fixture()
def env(client) -> Env:
    res = _seed("planned-manager-v1")
    return Env(client, res, _qa_key())


@pytest.fixture()
def bulk_env(client) -> Env:
    res = _seed("bulk-500-v1")
    return Env(client, res, _qa_key())


def drain():
    """Run queued background jobs and due webhook deliveries synchronously (what app.worker does)."""
    from app.services import jobs
    db = new_session()
    try:
        jobs.drain(db)
    finally:
        db.close()
