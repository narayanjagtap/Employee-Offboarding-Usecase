"""DEV-05 tests: standing roles, active PIM, eligible PIM, group-inherited guards, DEC-03/DEC-06 compliance."""

from fastapi.testclient import TestClient

from app.core import database as core_database
from app.domains.fixture_service import (
    ACTIVE_PIM_SEC_ADMIN_ID,
    DECOY_ACCOUNT_ID,
    DECOY_STANDING_ROLE_ID,
    ELIGIBLE_PIM_GLOBAL_ADMIN_ID,
    RAHUL_ACCOUNT_ID,
    STANDING_GROUP_PRIV_ID,
    STANDING_USER_ADMIN_ID,
    TENANT_CONTOSO_ID,
    seed_base_tenants_and_identities,
    seed_roles_and_pim_fixtures,
)
from app.models.foundation import TenantCapabilityProfile


def _seed_all() -> None:
    def _op(db):
        seed_base_tenants_and_identities(db)
        seed_roles_and_pim_fixtures(db)

    core_database.run_in_immediate_tx(core_database.SessionLocal, _op)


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


def test_discover_and_remove_standing_active_pim_and_eligible_pim(client: TestClient) -> None:
    """Verify ACT-07..12 lifecycle separation, scheduleInfo exclusion (DEC-06), group-inherited refusal, and decoy isolation."""
    _seed_all()
    headers = _auth_headers(client)

    # ACT-07 / ACT-08: Discover all 4 entitlements (2 standing, 1 active PIM, 1 eligible PIM).
    all_ent = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements", headers=headers)
    assert all_ent.status_code == 200
    items = all_ent.json()["items"]
    assert len(items) == 4
    kinds = {i["entitlement_id"]: i["assignment_kind"] for i in items}
    assert kinds[STANDING_USER_ADMIN_ID] == "standing_directory_role"
    assert kinds[STANDING_GROUP_PRIV_ID] == "standing_directory_role"
    assert kinds[ACTIVE_PIM_SEC_ADMIN_ID] == "active_pim_directory_role"
    assert kinds[ELIGIBLE_PIM_GLOBAL_ADMIN_ID] == "eligible_pim_directory_role"

    # Filtered eligible PIM discovery (ACT-08).
    elig_only = client.get(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements?assignment_kind=eligible_pim_directory_role",
        headers=headers,
    )
    assert elig_only.status_code == 200
    assert [x["entitlement_id"] for x in elig_only.json()["items"]] == [ELIGIBLE_PIM_GLOBAL_ADMIN_ID]

    # DEC-06 guard: supplying Graph-only scheduleInfo field must be rejected by strict canonical schema (400 INVALID_REQUEST_PAYLOAD).
    bad_graph_field = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{ACTIVE_PIM_SEC_ADMIN_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-bad",
            "execution_id": "exec-bad",
            "idempotency_key": "idem-bad-scheduleinfo",
            "scheduleInfo": {"startDateTime": "2026-12-14T09:00:00Z"},
        },
    )
    assert bad_graph_field.status_code == 400
    assert bad_graph_field.json()["message_code"] == "INVALID_REQUEST_PAYLOAD"

    # ACT-09: Revoke Direct standing role cleanly.
    r_stand = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{STANDING_USER_ADMIN_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-stand",
            "execution_id": "exec-r1",
            "idempotency_key": "idem-stand-1",
            "expected_assignment_kind": "standing_directory_role",
        },
    )
    assert r_stand.status_code == 200
    assert r_stand.json()["status"] == "COMPLETED"

    # Attempting to remove Group-inherited role via user endpoint -> 409 POLICY_BLOCKED (DEC-03/04).
    r_group = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{STANDING_GROUP_PRIV_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-grp",
            "execution_id": "exec-r2",
            "idempotency_key": "idem-grp-1",
        },
    )
    assert r_group.status_code == 409
    assert r_group.json()["status"] == "POLICY_BLOCKED"
    assert r_group.json()["message_code"] == "GROUP_INHERITED_ROLE_IMMUTABLE"

    # ACT-10: Revoke Active PIM role -> preserves partial-verification caveat on Graph wire ref (DEC-06).
    # Also verifies eligible schedule remains intact until explicitly removed!
    r_active = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{ACTIVE_PIM_SEC_ADMIN_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-apim",
            "execution_id": "exec-r3",
            "idempotency_key": "idem-apim-1",
            "expected_assignment_kind": "active_pim_directory_role",
            "justification": "Employee offboarding T0",
        },
    )
    assert r_active.status_code == 200
    assert r_active.json()["status"] == "COMPLETED"
    assert any("PARTIALLY VERIFIED" in lim for lim in r_active.json()["limitations"])

    # Eligible PIM still present after removing Active PIM!
    mid_check = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements", headers=headers).json()["items"]
    assert {x["entitlement_id"] for x in mid_check} == {STANDING_GROUP_PRIV_ID, ELIGIBLE_PIM_GLOBAL_ADMIN_ID}

    # ACT-11: Revoke Eligible PIM role separately.
    r_elig = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{ELIGIBLE_PIM_GLOBAL_ADMIN_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-epim",
            "execution_id": "exec-r4",
            "idempotency_key": "idem-epim-1",
            "expected_assignment_kind": "eligible_pim_directory_role",
            "justification": "Employee offboarding T0",
        },
    )
    assert r_elig.status_code == 200
    assert r_elig.json()["status"] == "COMPLETED"

    # Repeat removal with new key -> ALREADY_IN_DESIRED_STATE.
    r_dup = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{ELIGIBLE_PIM_GLOBAL_ADMIN_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-epim-2",
            "execution_id": "exec-r5",
            "idempotency_key": "idem-epim-2",
        },
    )
    assert r_dup.status_code == 200
    assert r_dup.json()["status"] == "ALREADY_IN_DESIRED_STATE"

    # ACT-12: Verify zero direct/active/eligible PIM remain on Rahul while Decoy standing role untouched.
    final_items = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements", headers=headers).json()["items"]
    assert [x["entitlement_id"] for x in final_items] == [STANDING_GROUP_PRIV_ID]
    decoy_items = client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/entitlements", headers=headers).json()["items"]
    assert [x["entitlement_id"] for x in decoy_items] == [DECOY_STANDING_ROLE_ID]


def test_pim_capability_disabled_denies_pim_operations_dec03(client: TestClient) -> None:
    """Verify DEC-03 configurable pim_directory_roles=False denies PIM discovery/removal with 403 CAPABILITY_DISABLED."""
    _seed_all()
    headers = _auth_headers(client)

    def _disable_pim(db):
        cap = db.get(TenantCapabilityProfile, TENANT_CONTOSO_ID)
        cap.pim_directory_roles = False

    core_database.run_in_immediate_tx(core_database.SessionLocal, _disable_pim)

    # Filtered PIM discovery -> 403 CAPABILITY_DISABLED.
    r_pim_list = client.get(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements?assignment_kind=active_pim_directory_role",
        headers=headers,
    )
    assert r_pim_list.status_code == 403
    assert r_pim_list.json()["message_code"] == "CAPABILITY_DISABLED"

    # Removing active PIM when capability disabled -> 403 CAPABILITY_DISABLED.
    r_pim_del = client.post(
        f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/entitlements/{ACTIVE_PIM_SEC_ADMIN_ID}/remove",
        headers=headers,
        json={
            "case_id": "OFF-2026-00482",
            "task_id": "t-cap",
            "execution_id": "exec-cap",
            "idempotency_key": "idem-cap-1",
        },
    )
    assert r_pim_del.status_code == 403
    assert r_pim_del.json()["message_code"] == "CAPABILITY_DISABLED"
