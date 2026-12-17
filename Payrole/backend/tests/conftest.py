"""Test harness: each test gets its own copy of a migrated + seeded SQLite database file."""

import json
import os
import shutil
import time
import uuid

import pytest

os.environ.setdefault("APP_ENV", "test")
TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), ".template")


def _settings_reset():
    from app.core.config import get_settings
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def template_db():
    shutil.rmtree(TEMPLATE_DIR, ignore_errors=True)
    os.makedirs(TEMPLATE_DIR)
    path = os.path.join(TEMPLATE_DIR, "template.db")
    os.environ["DATABASE_URL"] = f"sqlite:///{path}"
    _settings_reset()
    from app.core.database import init_engine, unit_of_work, dispose_engine
    from app.core.migrate import upgrade_head
    upgrade_head(os.environ["DATABASE_URL"])
    init_engine(os.environ["DATABASE_URL"])
    from app.services.fixtures import load_scenario
    with unit_of_work() as db:
        load_scenario(db, None)
    dispose_engine()
    yield path
    shutil.rmtree(TEMPLATE_DIR, ignore_errors=True)


class Sim:
    SECRETS = {"ae-finance-runtime": "dev-secret-ae-finance-runtime-0001",
               "finance-approval-channel": "dev-secret-finance-approval-channel-0002",
               "workday-hr-source": "dev-secret-workday-hr-source-0003",
               "payroll-partner-in": "dev-secret-payroll-partner-in-0004",
               "workday-native-payroll": "dev-secret-workday-native-payroll-0005",
               "other-tenant-runtime": "dev-secret-other-tenant-runtime-0006"}
    HMAC = {"payroll-partner-in": "dev-hmac-partner-in-callback-key-0007",
            "workday-native-payroll": "dev-hmac-native-payroll-callback-key-0008"}
    ADMIN = {"X-Admin-Key": "dev_payroll_admin_key_change_me_min_32_chars_0001"}

    def __init__(self, client):
        self.c = client
        self._tok = {}

    def token(self, client_id):
        if client_id not in self._tok:
            r = self.c.post("/v1/oauth/token", data={"grant_type": "client_credentials", "client_id": client_id,
                                                      "client_secret": self.SECRETS[client_id]})
            assert r.status_code == 200, r.text
            self._tok[client_id] = r.json()["access_token"]
        return self._tok[client_id]

    def h(self, client_id="ae-finance-runtime", key=True):
        hd = {"Authorization": f"Bearer {self.token(client_id)}"}
        if key:
            hd["Idempotency-Key"] = key if isinstance(key, str) else uuid.uuid4().hex
        return hd

    # --- runtime helpers
    def initiate(self, n, country, key=None, **extra):
        body = {"worker_id": f"EMP-{n}", "employment_id": f"EMPLOYMENT-{n}-{country}",
                "authority_ref": f"HRAPP-{n}-{country}", **extra}
        return self.c.post("/v1/finance/clearances", json=body, headers=self.h(key=key or True))

    def case(self, cid):
        r = self.c.get(f"/v1/finance/clearances/{cid}", headers=self.h(key=False))
        assert r.status_code == 200, r.text
        return r.json()

    def approvals(self, cid, status="PENDING"):
        r = self.c.get(f"/v1/finance/approvals?clearance_id={cid}&status={status}", headers=self.h(key=False))
        return r.json()["items"]

    def approval_of(self, cid, typ, status="PENDING"):
        return next(a for a in self.approvals(cid, status) if a["approval_type"] == typ)

    def decide(self, approval_id, decision, reviewer, comment=None, key=True):
        body = {"decision": decision, "reviewer_id": reviewer}
        if comment:
            body["comment"] = comment
        return self.c.post(f"/v1/finance/approvals/{approval_id}/decision", json=body,
                           headers=self.h("finance-approval-channel", key=key))

    def resolve_all_obligations(self, cid):
        for o in self.c.get(f"/v1/finance/clearances/{cid}/obligations", headers=self.h(key=False)).json()["items"]:
            if o["status"] in ("OPEN", "UNDER_REVIEW"):
                rt = "CONFIRMED_REFERENCE" if o["direction"] == "REFERENCE_ONLY" else "SETTLED_SEPARATELY"
                r = self.c.post(f"/v1/finance/obligations/{o['obligation_ref']}/resolve",
                                json={"reviewer_id": "REV-FIN-01", "resolution_type": rt,
                                      "resolution_ref": f"EVID-{o['obligation_ref']}"},
                                headers=self.h("finance-approval-channel"))
                assert r.status_code == 200, r.text

    def approve_all(self, cid):
        """Drive a case through payroll input review and all clearance approvals."""
        c = self.case(cid)
        if "SUBMIT_PAYROLL_INPUT_END_REQUESTS" in c["next_actions"]:
            r = self.c.post(f"/v1/finance/clearances/{cid}/payroll-input-end-requests/submit", headers=self.h())
            assert r.status_code == 202, r.text
            assert self.decide(r.json()["approval"]["approval_id"], "APPROVE", "REV-PAY-01").status_code == 200
        self.resolve_all_obligations(cid)
        for typ, rv in (("PAYROLL_CLEARANCE", "REV-PAY-01"), ("FINANCE_CLEARANCE", "REV-FIN-01"), ("HR_CLEARANCE", "REV-HR-01")):
            r = self.decide(self.approval_of(cid, typ)["approval_id"], "APPROVE", rv)
            assert r.status_code == 200, r.text
        assert self.case(cid)["status"] == "APPROVED"

    def final_pay(self, cid, **body):
        return self.c.post(f"/v1/finance/clearances/{cid}/final-pay", json=body, headers=self.h())

    def advance(self, op, state, deliver=False):
        r = self.c.post(f"/_admin/processing/{op}/advance", json={"state": state, "deliver_callback": deliver},
                        headers=self.ADMIN)
        assert r.status_code == 200, r.text
        return r.json()

    def callback(self, body, source="payroll-partner-in", ts=None, sig=None, token=None):
        raw = json.dumps(body).encode()
        ts = ts or str(int(time.time()))
        if sig is None:
            from app.core.security import callback_signature
            sig = callback_signature(self.HMAC.get(source, "x"), ts, raw)
        hd = {"Content-Type": "application/json", "X-Callback-Timestamp": ts, "X-Callback-Signature": sig,
              "Authorization": f"Bearer {token or self.token(source)}"}
        return self.c.post("/v1/finance/callbacks/settlement", content=raw, headers=hd)

    def verify(self, cid):
        return self.c.post(f"/v1/finance/clearances/{cid}/verify", headers=self.h(key=False))

    def complete_external(self, cid):
        op = self.case(cid)["processing"]["operation_id"]
        cb = self.advance(op, "COMPLETED")["suggested_callback"]
        r = self.callback(cb)
        assert r.status_code == 202, r.text
        return op, cb


def make_client(db_path):
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    os.environ["PAYSIM_SKIP_MIGRATIONS"] = "1"
    _settings_reset()
    from fastapi.testclient import TestClient
    from app.main import create_app
    return TestClient(create_app())


@pytest.fixture
def db_path(template_db, tmp_path):
    p = tmp_path / "sim.db"
    shutil.copy(template_db, p)
    return str(p)


@pytest.fixture
def sim(db_path):
    with make_client(db_path) as client:
        yield Sim(client)
