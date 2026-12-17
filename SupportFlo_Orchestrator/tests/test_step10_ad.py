"""Step 10 (on-prem AD deactivation) against an in-process fake AD + Entra: discovery, idempotent writes, read-back
verification (a false success must fail the stage), and the NOT_CONFIGURED opt-out."""
from __future__ import annotations

import json
import os

os.environ["ORCH_NO_APP"] = "1"
os.environ.setdefault("ORCH_SMTP_ENABLED", "false")

import httpx  # noqa: E402
import pytest  # noqa: E402

from app import stages  # noqa: E402
from app.clients import Systems  # noqa: E402
from app.config import Settings, set_settings  # noqa: E402
from app.stages import AD_DISABLED_OU, StageCtx, StageFailed  # noqa: E402
from app.store import Store  # noqa: E402

START_OU = "OU=Users,OU=IT Operations,DC=contoso,DC=sim"


class FakeAD:
    def __init__(self, no_mutation: bool = False):
        self.no_mutation = no_mutation
        self.calls: list[tuple[str, str, dict, dict]] = []
        self.accts = {
            "rmehta": {"sAMAccountName": "rmehta", "employeeID": "EMP-10482", "owner_worker_id": "EMP-10482",
                       "account_type": "PRIMARY", "enabled": True, "userAccountControl": 512, "ou": START_OU,
                       "distinguishedName": f"CN=Rahul Mehta,{START_OU}", "primaryGroup": "Domain Users",
                       "memberOf": ["Domain Users", "GG-IT-Operations", "GG-VPN-Users"]},
            "rmehta-admin": {"sAMAccountName": "rmehta-admin", "employeeID": "", "owner_worker_id": "EMP-10482",
                             "account_type": "ADMIN", "enabled": True, "userAccountControl": 512, "ou": START_OU,
                             "distinguishedName": f"CN=Rahul Mehta (Admin),{START_OU}", "primaryGroup": "Domain Users",
                             "memberOf": ["Domain Users", "GG-Server-Admins"]},
            "rmehta2": {"sAMAccountName": "rmehta2", "employeeID": "EMP-10483", "account_type": "PRIMARY", "enabled": True,
                        "memberOf": ["Domain Users"], "ou": START_OU, "primaryGroup": "Domain Users"},
        }

    def __call__(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path
        body = json.loads(req.content or b"{}")
        self.calls.append((req.method, path, body, dict(req.headers)))
        if path == "/v1/ad/accounts":
            w = req.url.params.get("worker_id")
            items = [{**a, "match_method": "EMPLOYEE_ID" if a["employeeID"] == w else "PAM_OWNER_ATTRIBUTE"}
                     for a in self.accts.values() if w in (a.get("employeeID"), a.get("owner_worker_id"))]
            return httpx.Response(200, json={"worker_id": w, "coverage": "COMPLETE", "items": items})
        parts = path.split("/")  # /v1/ad/accounts/{sam}[/op]
        a = self.accts[parts[4]]
        if req.method == "GET":
            return httpx.Response(200, json=a)
        assert body["expected_worker_id"] in (a["employeeID"], a.get("owner_worker_id"))
        op = parts[5]
        if not self.no_mutation:
            if op == "disable":
                a.update(enabled=False, userAccountControl=514)
            elif op == "remove-groups":
                a["memberOf"] = ["Domain Users"]
            elif op == "move":
                a.update(ou=AD_DISABLED_OU, distinguishedName=a["distinguishedName"].split(",")[0] + "," + AD_DISABLED_OU)
        return httpx.Response(200, json={"result_code": "COMPLETED", "account": a, "removed": [], "retained": [],
                                         "from_ou": START_OU, "to_ou": AD_DISABLED_OU})


def make_ctx(ad: FakeAD | None, ad_url: str = "http://ad.test"):
    s = Settings()
    s.smtp_enabled, s.api_token, s.ad_url, s.entra_url, s.sn_url = False, "t" * 40, ad_url, "http://entra.test", ""
    set_settings(s)

    def route(req: httpx.Request) -> httpx.Response:
        if req.url.host == "ad.test":
            return ad(req)
        if req.url.host == "entra.test":
            return httpx.Response(200, json={"sign_in_allowed": False, "lifecycle_state": "DISABLED"})
        return httpx.Response(404, json={})

    sysm = Systems(transport=httpx.MockTransport(route))
    store = Store(":memory:")
    case = store.create_case("OFF-10482-TEST", "EMP-10482", "Rahul Mehta", "exit-2026-482", "python",
                             {"Employee_ID": "EMP-10482", "Exit_ID": "exit-2026-482", "Approval_Ref": "HR-APP-482",
                              "Entra_Account_ID": "acc-1"})
    run = store.start_run(case["case_id"], "W2_S4_Identity_Final", "WF2", "python")
    return StageCtx(store, sysm, case, run, "W2_S4_Identity_Final"), store


def test_step10_disables_both_accounts_and_never_touches_the_decoy():
    ad = FakeAD()
    x, store = make_ctx(ad)
    res = stages.w2_s4_identity_final(x)
    assert res["outcome"] == "HITL_4"
    assert res["tracks"] == {"identity": "AD_DISABLED_VERIFIED"}
    assert {a["sam"] for a in res["hitl"]["payload"]["ad_accounts"]} == {"rmehta", "rmehta-admin"}
    assert all(a["verified"] for a in res["hitl"]["payload"]["ad_accounts"])
    writes = [(m, p) for m, p, *_ in ad.calls if m == "POST"]
    assert len(writes) == 6 and not any("rmehta2" in p for _, p in writes)
    keys = {h["idempotency-key"] for m, _, _, h in ad.calls if m == "POST"}
    assert "OFF-10482-TEST-ad-rmehta-disable" in keys and len(keys) == 6
    body = next(b for m, _, b, _ in ad.calls if m == "POST")
    assert body["exit_authority_ref"] == "HR-APP-482" and body["case_id"] == "OFF-10482-TEST"
    assert x.c["AD_Coverage"] == "COMPLETE" and x.c["Identity_Verified"] is True


def test_false_success_is_caught_by_read_back():
    x, _ = make_ctx(FakeAD(no_mutation=True))
    with pytest.raises(StageFailed, match="still enabled"):
        stages.w2_s4_identity_final(x)


def test_ad_opt_out_keeps_not_configured():
    x, _ = make_ctx(None, ad_url="")
    assert x.sys.ad is None
    res = stages.w2_s4_identity_final(x)
    assert res["outcome"] == "HITL_4" and "tracks" not in res
    assert res["hitl"]["payload"]["ad_coverage"] == "NOT_CONFIGURED"
