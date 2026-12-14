"""DEV-03 tests: Identity discovery, alias correlation, B2B guests, pagination, soft-deleted reads, and composite FK tenant isolation."""

from datetime import timedelta
from urllib.parse import quote

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from app.core import database as core_database
from app.domains.fixture_service import (
    DEFAULT_CLOCK_NOW,
    GUEST_ACCOUNT_ID,
    RAHUL_ACCOUNT_ID,
    TENANT_CONTOSO_ID,
    TENANT_FABRIKAM_ID,
    seed_base_tenants_and_identities,
)
from app.models.foundation import ScenarioClock, TenantCapabilityProfile
from app.models.identity import UserAlias


def _get_token(client: TestClient, client_id: str, secret: str) -> str:
    resp = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret},
    )
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_account_discovery_correlation_pagination_and_decoy_isolation(client: TestClient) -> None:
    """Verify ACT-01, ACT-02, ACT-16, #EXT# URL encoding, and EMP-10483 decoy isolation."""
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    tok = _get_token(client, "sf-contoso-client", "simsec-contoso-dev-001")
    headers = {"Authorization": f"Bearer {tok}"}

    # ACT-02: Correlate by worker_id=EMP-10482 -> Member + Guest only, never decoy EMP-10483.
    r_worker = client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers=headers)
    assert r_worker.status_code == 200
    body = r_worker.json()
    assert body["total_count"] == 2
    returned_workers = {item["worker_id"] for item in body["items"]}
    assert returned_workers == {"EMP-10482"}
    returned_ids = {item["account_id"] for item in body["items"]}
    assert returned_ids == {RAHUL_ACCOUNT_ID, GUEST_ACCOUNT_ID}

    # ACT-02: Correlate by alias samAccountName=rmehta -> only Rahul Member.
    r_alias = client.get("/v1/apps/entra/accounts?alias=rmehta", headers=headers)
    assert r_alias.status_code == 200
    assert r_alias.json()["total_count"] == 1
    assert r_alias.json()["items"][0]["account_id"] == RAHUL_ACCOUNT_ID

    # ACT-16: Discover associated Guest account cleanly.
    r_guest_list = client.get("/v1/apps/entra/accounts?account_type=Guest&worker_id=EMP-10482", headers=headers)
    assert r_guest_list.status_code == 200
    assert r_guest_list.json()["total_count"] == 1
    assert r_guest_list.json()["items"][0]["account_id"] == GUEST_ACCOUNT_ID

    # Pagination cursor traversal across all 3 active Contoso accounts (Member + Decoy + Guest).
    page1 = client.get("/v1/apps/entra/accounts?limit=2", headers=headers).json()
    assert len(page1["items"]) == 2
    assert page1["total_count"] == 3
    assert page1["next_cursor"] is not None
    page2 = client.get(f"/v1/apps/entra/accounts?limit=2&cursor={page1['next_cursor']}", headers=headers).json()
    assert len(page2["items"]) == 1
    assert page2["next_cursor"] is None
    assert len({x["account_id"] for x in page1["items"] + page2["items"]}) == 3

    # ACT-01: Detail lookup by UUID and URL-encoded #EXT# UPN.
    detail_uuid = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers)
    assert detail_uuid.status_code == 200
    d_json = detail_uuid.json()
    assert d_json["on_premises_sync_enabled"] is True
    assert d_json["on_premises_immutable_id"] == "imm-emp-10482-ad-guid=="
    assert d_json["external_home_authority_managed"] is False
    assert {a["alias_value"] for a in d_json["aliases"]} == {"rmehta", "r.mehta@contoso.sim"}

    encoded_guest_upn = quote("rahul.mehta_partner.com#EXT#@contoso.sim", safe="")
    detail_guest = client.get(f"/v1/apps/entra/accounts/{encoded_guest_upn}", headers=headers)
    assert detail_guest.status_code == 200
    g_json = detail_guest.json()
    assert g_json["account_id"] == GUEST_ACCOUNT_ID
    assert g_json["user_type"] == "Guest"
    assert g_json["external_user_state"] == "Accepted"
    assert g_json["external_home_authority_managed"] is False


def test_soft_deleted_read_capability_and_retention_window(client: TestClient) -> None:
    """Verify ACT-03 soft_deleted query, 30-day retention window, and deleted_account_read capability gate."""
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    tok = _get_token(client, "sf-contoso-client", "simsec-contoso-dev-001")
    headers = {"Authorization": f"Bearer {tok}"}

    r_deleted = client.get("/v1/apps/entra/accounts?lifecycle_state=soft_deleted", headers=headers)
    assert r_deleted.status_code == 200
    assert r_deleted.json()["total_count"] == 1
    assert r_deleted.json()["items"][0]["lifecycle_state"] == "soft_deleted"

    # Advance scenario clock +31 days -> beyond 30-day retention window.
    def _advance_clock(db):
        clk = db.get(ScenarioClock, TENANT_CONTOSO_ID)
        clk.logical_now = DEFAULT_CLOCK_NOW + timedelta(days=31)

    core_database.run_in_immediate_tx(core_database.SessionLocal, _advance_clock)
    r_expired = client.get("/v1/apps/entra/accounts?lifecycle_state=soft_deleted", headers=headers)
    assert r_expired.status_code == 200
    assert r_expired.json()["total_count"] == 0

    # Disable deleted_account_read capability -> HTTP 403 CAPABILITY_DISABLED (DEC-03).
    def _disable_cap(db):
        cap = db.get(TenantCapabilityProfile, TENANT_CONTOSO_ID)
        cap.deleted_account_read = False

    core_database.run_in_immediate_tx(core_database.SessionLocal, _disable_cap)
    r_denied = client.get("/v1/apps/entra/accounts?lifecycle_state=soft_deleted", headers=headers)
    assert r_denied.status_code == 403
    assert r_denied.json()["message_code"] == "CAPABILITY_DISABLED"


def test_cross_tenant_api_and_sqlite_composite_fk_isolation(client: TestClient) -> None:
    """Verify tenant isolation at both REST API and SQLite composite FK constraint layers."""
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    tok_fabrikam = _get_token(client, "sf-fabrikam-client", "simsec-fabrikam-dev-002")
    headers_fab = {"Authorization": f"Bearer {tok_fabrikam}"}

    # Fabrikam queries worker_id=EMP-10482 and sees only Fabrikam's own account, never Contoso's.
    r_fab = client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers=headers_fab)
    assert r_fab.status_code == 200
    assert r_fab.json()["total_count"] == 1
    assert r_fab.json()["items"][0]["tenant_id"] == TENANT_FABRIKAM_ID

    # Direct read of Contoso account UUID with Fabrikam token -> 404.
    r_not_found = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}", headers=headers_fab)
    assert r_not_found.status_code == 404
    assert r_not_found.json()["message_code"] == "ACCOUNT_NOT_FOUND"

    # Composite FK guard: inserting UserAlias in Fabrikam pointing to Contoso account fails IntegrityError.
    def _bad_fk(db):
        db.add(
            UserAlias(
                tenant_id=TENANT_FABRIKAM_ID,
                account_id=RAHUL_ACCOUNT_ID,
                alias_type="spoof",
                alias_value="cross-tenant",
            )
        )

    with pytest.raises(IntegrityError):
        core_database.run_in_immediate_tx(core_database.SessionLocal, _bad_fk)
