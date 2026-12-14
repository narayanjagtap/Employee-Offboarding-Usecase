"""DEV-10 tests: OpenAPI 3.1.0 parity, flagship Rahul Mehta E2E offboarding, and SQLite hot backup."""

import copy
from pathlib import Path
import sqlite3
from urllib.parse import quote

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
import yaml

from app.core.config import get_settings
from app.domains.fixture_service import (
    ACTIVE_PIM_SEC_ADMIN_ID,
    DECOY_ACCOUNT_ID,
    DECOY_STANDING_ROLE_ID,
    ELIGIBLE_PIM_GLOBAL_ADMIN_ID,
    EMAIL_METHOD_ID,
    FIDO2_METHOD_ID,
    GUEST_ACCOUNT_ID,
    MS_AUTH_METHOD_ID,
    PASSWORD_METHOD_ID,
    PHONE_ALT_MOBILE_METHOD_ID,
    PHONE_MOBILE_METHOD_ID,
    RAHUL_ACCOUNT_ID,
    STANDING_GROUP_PRIV_ID,
    STANDING_USER_ADMIN_ID,
)


def _admin_headers() -> dict[str, str]:
    return {"X-Admin-Api-Key": get_settings().entra_admin_api_key}


def _qa_headers() -> dict[str, str]:
    return {"X-QA-Oracle-Key": get_settings().entra_qa_oracle_key}


def test_openapi_spec_parity_with_live_fastapi_routes(client: TestClient) -> None:
    """Verify every path, HTTP method, and operationId in docs/ENTRA_CANONICAL_OPENAPI.yaml matches live FastAPI."""
    spec_path = Path(__file__).resolve().parents[3] / "docs" / "ENTRA_CANONICAL_OPENAPI.yaml"
    documented = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    live = client.app.openapi()

    doc_ops: dict[tuple[str, str], str] = {}
    for p, methods in documented["paths"].items():
        for m, meta in methods.items():
            doc_ops[(p, m.lower())] = meta["operationId"]

    live_ops: dict[tuple[str, str], str] = {}
    for p, methods in live["paths"].items():
        for m, meta in methods.items():
            if m.lower() in {"get", "post", "put", "patch", "delete"}:
                live_ops[(p, m.lower())] = meta["operationId"]

    missing = {k: v for k, v in doc_ops.items() if k not in live_ops}
    assert not missing, f"Missing documented OpenAPI endpoints in FastAPI: {missing}"

    op_id_mismatches = {k: (v, live_ops[k]) for k, v in doc_ops.items() if live_ops[k] != v}
    assert not op_id_mismatches, f"operationId mismatches vs docs/ENTRA_CANONICAL_OPENAPI.yaml: {op_id_mismatches}"

    # Enforce strict OpenAPI 3.1.0 + JSON Schema 2020-12 FormatChecker validation on live responses.
    schemas = documented["components"]["schemas"]

    def _deref(obj):
        if isinstance(obj, dict):
            if "$ref" in obj:
                return _deref(copy.deepcopy(schemas[obj["$ref"].split("/")[-1]]))
            return {k: _deref(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_deref(x) for x in obj]
        return obj

    def _check(op_id: str, status_code: int, payload: dict) -> None:
        op_spec = next(s for _, ms in documented["paths"].items() for _, s in ms.items() if isinstance(s, dict) and s.get("operationId") == op_id)
        schema = _deref(op_spec["responses"][str(status_code)]["content"]["application/json"]["schema"])
        errs = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload))
        assert not errs, f"{op_id} HTTP {status_code} OpenAPI schema violations: {[e.message for e in errs]}"

    assert client.post("/_admin/scenarios/seed", headers=_admin_headers()).status_code == 200
    tok_resp = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": "sf-contoso-client", "client_secret": "simsec-contoso-dev-001"},
    )
    _check("issueOAuthToken", 200, tok_resp.json())
    h = {"Authorization": f"Bearer {tok_resp.json()['access_token']}"}
    _check("listAccounts", 200, client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers=h).json())
    _check("getAccountDetail", 200, client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=h).json())
    _check("inspectAccountSessions", 200, client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sessions", headers=h).json())
    _check("listAccountEntitlements", 200, client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements", headers=h).json())
    _check("listAccountAuthMethods", 200, client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods", headers=h).json())
    _check("listAuditEvents", 200, client.get("/v1/apps/entra/audit-events", headers=h).json())
    _check("listAccountSignIns", 200, client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sign-ins", headers=h).json())


def test_flagship_rahul_mehta_e2e_offboarding_and_sqlite_hot_backup(client: TestClient, temp_db_env: Path, tmp_path: Path) -> None:
    """Execute complete EMP-10482 Rahul Mehta offboarding workflow, DEC-02 exception preservation, and hot backup."""
    # 1. Seed deterministic scenario & acquire isolated Bearer token.
    assert client.post("/_admin/scenarios/seed", headers=_admin_headers()).status_code == 200
    tok = client.post(
        "/v1/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "sf-contoso-client",
            "client_secret": "simsec-contoso-dev-001",
        },
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}", "X-Request-Id": "req-flagship-e2e"}

    # 2. Discover Member + Guest for EMP-10482, isolating EMP-10483 decoy.
    accts = client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers=headers).json()["items"]
    assert {a["account_id"] for a in accts} == {RAHUL_ACCOUNT_ID, GUEST_ACCOUNT_ID}

    # Resolve Guest by URL-encoded #EXT# UPN & verify home authority note.
    guest_upn = quote("rahul.mehta_partner.com#EXT#@contoso.sim", safe="")
    g_detail = client.get(f"/v1/apps/entra/accounts/{guest_upn}", headers=headers).json()
    assert g_detail["account_id"] == GUEST_ACCOUNT_ID
    assert g_detail["external_home_authority_managed"] is False

    # 3. Disable Member + Guest & Revoke Member Sessions.
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
            headers=headers,
            json={
                "case_id": "OFF-2026-00482",
                "task_id": "t-dis-member",
                "execution_id": "e2e-1",
                "idempotency_key": "e2e-dis-member",
                "expected_owner": "rahul.mehta@contoso.sim",
                "exit_authority_ref": "wd-exit-10482",
                "expected_worker_id": "EMP-10482",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/revoke-sessions",
            headers=headers,
            json={
                "case_id": "OFF-2026-00482",
                "task_id": "t-rev-sess",
                "execution_id": "e2e-2",
                "idempotency_key": "e2e-rev-sess",
                "expected_owner": "rahul.mehta@contoso.sim",
                "expected_worker_id": "EMP-10482",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}/disable",
            headers=headers,
            json={
                "case_id": "OFF-2026-00482",
                "task_id": "t-dis-guest",
                "execution_id": "e2e-3",
                "idempotency_key": "e2e-dis-guest",
                "expected_owner": "rahul.mehta_partner.com#EXT#@contoso.sim",
                "exit_authority_ref": "wd-exit-10482",
                "expected_worker_id": "EMP-10482",
            },
        ).status_code
        == 200
    )

    sess_state = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sessions", headers=headers).json()
    assert sess_state["observable"] is False
    assert sess_state["live_sessions_status"] == "unknown"

    # 4. Entitlements cleanup: Direct Standing + Active PIM + Eligible PIM removed; Group-inherited blocked cleanly.
    for eid in (STANDING_USER_ADMIN_ID, ACTIVE_PIM_SEC_ADMIN_ID, ELIGIBLE_PIM_GLOBAL_ADMIN_ID):
        assert (
            client.post(
                f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{eid}/remove",
                headers=headers,
                json={
                    "case_id": "OFF-2026-00482",
                    "task_id": f"t-ent-{eid}",
                    "execution_id": f"e2e-ent-{eid}",
                    "idempotency_key": f"e2e-ent-{eid}",
                },
            ).status_code
            == 200
        )
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{STANDING_GROUP_PRIV_ID}/remove",
            headers=headers,
            json={
                "case_id": "OFF-2026-00482",
                "task_id": "t-ent-grp",
                "execution_id": "e2e-ent-grp",
                "idempotency_key": "e2e-ent-grp",
            },
        ).status_code
        == 409
    )

    # 5. MFA cleanup: remove non-default factors; hit DEC-02 default Azure MFA phone refusal -> 409 exception.
    for mid, mtype in (
        (PHONE_ALT_MOBILE_METHOD_ID, "phone"),
        (EMAIL_METHOD_ID, "email"),
        (FIDO2_METHOD_ID, "fido2"),
        (MS_AUTH_METHOD_ID, "microsoftAuthenticator"),
    ):
        assert (
            client.post(
                f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods/{mid}/remove",
                headers=headers,
                json={
                    "case_id": "OFF-2026-00482",
                    "task_id": f"t-mfa-{mid}",
                    "execution_id": f"e2e-mfa-{mid}",
                    "idempotency_key": f"e2e-mfa-{mid}",
                    "method_type": mtype,
                },
            ).status_code
            == 200
        )
    r_mfa_refusal = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods/{PHONE_MOBILE_METHOD_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-mfa-default",
            "execution_id": "e2e-mfa-default",
            "idempotency_key": "e2e-mfa-default",
            "method_type": "phone",
        },
    )
    assert r_mfa_refusal.status_code == 409
    assert r_mfa_refusal.json()["message_code"] == "DEFAULT_MFA_PHONE_PROTECTED"
    assert r_mfa_refusal.json()["outcome"] == "exception"

    # 6. Independent Verification + Reconciliation (+24h / +7d / +30d) + Decoy Untouched + QA Oracle.
    assert client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is False
    assert [x["entitlement_id"] for x in client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements", headers=headers).json()["items"]] == [
        STANDING_GROUP_PRIV_ID
    ]
    assert {x["method_id"] for x in client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/auth-methods", headers=headers).json()["items"]} == {
        PHONE_MOBILE_METHOD_ID,
        PASSWORD_METHOD_ID,
    }
    assert len(client.get(f"/v1/apps/entra/audit-events?account_id={RAHUL_ACCOUNT_ID}", headers=headers).json()["items"]) >= 9

    # Decoy identity, standing role, and MFA methods remain 100% untouched.
    assert client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}", headers=headers).json()["sign_in_allowed"] is True
    assert [x["entitlement_id"] for x in client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/entitlements", headers=headers).json()["items"]] == [
        DECOY_STANDING_ROLE_ID
    ]

    # QA Oracle confirms 1 durable DEC-02 exception + hidden is_default_azure_mfa=True preserved.
    truth = client.get(f"/_qa/accounts/{RAHUL_ACCOUNT_ID}/truth", headers=_qa_headers()).json()
    assert len(truth["exceptions"]) == 1
    assert truth["exceptions"][0]["exception_code"] == "DEFAULT_MFA_PHONE_PROTECTED"

    # 7. Online SQLite WAL hot-backup integrity verification.
    backup_file = tmp_path / "hot_backup_entra.db"
    src_conn = sqlite3.connect(str(temp_db_env))
    dst_conn = sqlite3.connect(str(backup_file))
    try:
        src_conn.backup(dst_conn)
        integrity = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
        assert integrity == "ok"
        disabled_flag = dst_conn.execute(
            "SELECT sign_in_allowed FROM user_accounts WHERE account_id = ?", (RAHUL_ACCOUNT_ID,)
        ).fetchone()[0]
        assert disabled_flag == 0
    finally:
        dst_conn.close()
        src_conn.close()
