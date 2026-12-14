"""DEV-09 tests: Admin/QA plane controls, active scenario locks, fault injection, and 16-thread WAL concurrency."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.domains.fixture_service import PHONE_MOBILE_METHOD_ID, RAHUL_ACCOUNT_ID
from app.domains.operation_service import execute_idempotent_operation
from app.domains.session_service import disable_account_domain
from app.schemas.auth import CapabilityFlags, TenantContext
from app.schemas.operations import DisableAccountRequest


def _admin_headers() -> dict[str, str]:
    return {"X-Admin-Api-Key": get_settings().entra_admin_api_key}


def _qa_headers() -> dict[str, str]:
    return {"X-QA-Oracle-Key": get_settings().entra_qa_oracle_key}


def _auth_headers(client: TestClient) -> dict[str, str]:
    tok = client.post(
        "/v1/oauth/token",
        data={
            "grant_type": "client_credentials",
            "client_id": "sf-contoso-client",
            "client_secret": "simsec-contoso-dev-001",
        },
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_admin_lock_qa_oracle_and_fault_rules_via_http(client: TestClient) -> None:
    """Verify /_admin/scenarios/seed lock guard, /_admin/faults HTTP 429 Retry-After, and /_qa truth oracle."""
    # Seed with active_lock=True -> subsequent reset without force fails 409; force=True succeeds.
    r_seed = client.post(
        "/_admin/scenarios/seed",
        headers=_admin_headers(),
        json={"scenario_id": "demo-locked", "active_lock": True},
    )
    assert r_seed.status_code == 200
    assert r_seed.json()["active_lock"] is True

    r_blocked_reset = client.post("/_admin/scenarios/reset", headers=_admin_headers())
    assert r_blocked_reset.status_code == 409
    assert r_blocked_reset.json()["message_code"] == "SCENARIO_ACTIVE_LOCKED"

    r_force_reset = client.post("/_admin/scenarios/reset", headers=_admin_headers(), json={"force": True})
    assert r_force_reset.status_code == 200
    assert r_force_reset.json()["reset"] is True

    # Configure HTTP 429 occurrence 1 via /_admin/faults -> attempt 1 gets 429 + Retry-After: 2; retry gets 200.
    r_fault = client.put(
        "/_admin/faults",
        headers=_admin_headers(),
        json={
            "rules": [
                {
                    "operation_name": "getAccountDetail",
                    "target_account_id": RAHUL_ACCOUNT_ID,
                    "occurrence_no": 1,
                    "fault_mode": "HTTP_429",
                    "retry_after_seconds": 2,
                }
            ]
        },
    )
    assert r_fault.status_code == 200

    headers = _auth_headers(client)
    r_429 = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers)
    assert r_429.status_code == 429
    assert r_429.headers["Retry-After"] == "2"

    r_200 = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers)
    assert r_200.status_code == 200

    # QA Oracle truth exposes internal is_default_azure_mfa flag hidden from runtime API.
    r_qa = client.get(f"/_qa/accounts/{RAHUL_ACCOUNT_ID}/truth", headers=_qa_headers())
    assert r_qa.status_code == 200
    oracle_methods = r_qa.json()["auth_methods_oracle"]
    mobile = [m for m in oracle_methods if m["method_id"] == PHONE_MOBILE_METHOD_ID][0]
    assert mobile["is_default_azure_mfa"] is True


def test_sqlite_wal_16_thread_idempotent_disable_race(client: TestClient) -> None:
    """Verify 16 concurrent threads invoking execute_idempotent_operation converge cleanly via BEGIN IMMEDIATE."""
    seed = client.post("/_admin/scenarios/seed", headers=_admin_headers()).json()
    tenant_id = seed["identities"]["contoso_tenant_id"]

    ctx = TenantContext(
        tenant_id=tenant_id,
        tenant_slug="demo-enterprise",
        client_pk="cpk-race",
        client_id="sf-contoso-client",
        token_id="tok-race",
        scopes=frozenset({"entra.accounts.disable", "entra.accounts.read"}),
        capabilities=CapabilityFlags(
            pim_directory_roles=True,
            sign_in_telemetry=True,
            audit_read=True,
            deleted_account_read=True,
        ),
    )
    req = DisableAccountRequest(
        case_id="OFF-RACE-01",
        task_id="t-race",
        execution_id="exec-race-01",
        idempotency_key="idem-race-16-threads",
        expected_owner="rahul.mehta@contoso.sim",
        exit_authority_ref="wd-exit-10482",
    )

    def _worker(idx: int):
        resp = execute_idempotent_operation(
            ctx=ctx,
            operation_name="disableAccount",
            http_method="POST",
            route_path=f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/disable",
            request_model=req,
            target_account_hint=RAHUL_ACCOUNT_ID,
            domain_handler=lambda db, now, op_id, delay: disable_account_domain(
                db, ctx, RAHUL_ACCOUNT_ID, req, now, op_id, delay
            ),
        )
        return resp.status_code, resp.body

    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(_worker, range(16)))

    assert all(code == 200 for code, _ in results)
    # Exactly 1 mutation incremented version (1 -> 2) and created 1 operation audit record!
    r_qa = client.get(f"/_qa/accounts/{RAHUL_ACCOUNT_ID}/truth", headers=_qa_headers()).json()
    assert r_qa["raw_sign_in_allowed"] is False
    assert r_qa["version"] == 2
    assert r_qa["audit_events_count"] == 1
