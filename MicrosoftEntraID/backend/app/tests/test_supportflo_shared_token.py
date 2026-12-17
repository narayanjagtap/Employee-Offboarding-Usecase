"""SupportFlo Demo V1: optional shared demo bearer token (SIM_SHARED_DEMO_TOKEN) aliases sf-contoso-client."""

import pytest
from fastapi.testclient import TestClient

from app.core import config as core_config
from app.core import database as core_database
from app.domains.fixture_service import seed_base_tenants_and_identities

SHARED = "sf-demo-shared-token-for-tests-0123456789"


def _accounts(client: TestClient, token: str):
    return client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers={"Authorization": f"Bearer {token}"})


def test_shared_token_disabled_by_default(client: TestClient) -> None:
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    assert _accounts(client, SHARED).status_code == 401


def test_shared_token_aliases_contoso_client(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    monkeypatch.setattr(core_config.get_settings(), "sim_shared_demo_token", SHARED)
    r = _accounts(client, SHARED)
    assert r.status_code == 200, r.text
    body = r.json()
    items = body.get("items") or body.get("accounts") or body.get("data") or []
    assert items and all(a.get("worker_id") == "EMP-10482" for a in items)  # tenant-scoped to contoso, decoy excluded
    assert _accounts(client, "not-the-shared-token-value-xyz").status_code == 401


def test_shared_token_too_short_is_ignored(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_base_tenants_and_identities)
    monkeypatch.setattr(core_config.get_settings(), "sim_shared_demo_token", "short")
    assert _accounts(client, "short").status_code == 401
