"""Groups, enterprise-app SSO assignments, sponsors, guest revoke rule, new faults, and 0008 data migration."""

from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest

from app.core import database as core_database
from app.core.config import get_settings
from app.domains.fixture_groups_apps import (
    ASSIGN_DECOY_SERVICENOW_ID,
    ASSIGN_RAHUL_AWS_ID,
    ASSIGN_RAHUL_SALESFORCE_ID,
    GROUP_ALL_EMPLOYEES_DYNAMIC_ID,
    GROUP_IT_OPS_ADMINS_ID,
    GROUP_ITOPS_ALL_ID,
    GROUP_VPN_USERS_ID,
    NEW_RUNTIME_SCOPES,
    PRIYA_ACCOUNT_ID,
    VENDOR_GUEST_ACCOUNT_ID,
)
from app.domains.fixture_service import (
    DECOY_ACCOUNT_ID,
    GUEST_ACCOUNT_ID,
    RAHUL_ACCOUNT_ID,
    TENANT_CONTOSO_ID,
    seed_full_scenario,
)
from app.models.foundation import FaultRule

RAHUL_UPN = "rahul.mehta@contoso.sim"
NOTE = "Removes the SSO assignment in Entra only; the account inside the target application is not deactivated"


def _seed() -> None:
    core_database.run_in_immediate_tx(core_database.SessionLocal, seed_full_scenario)


def _headers(client: TestClient, client_id: str = "sf-contoso-client", secret: str = "simsec-contoso-dev-001") -> dict:
    r = client.post(
        "/v1/oauth/token",
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret},
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _env(key: str, **extra) -> dict:
    return {
        "case_id": "OFF-2026-00482",
        "task_id": f"task-{key}",
        "execution_id": f"exec-{key}",
        "idempotency_key": f"idem-{key}",
        **extra,
    }


def _add_fault(op: str, mode: str, target: str | None = None) -> None:
    def _f(db):
        db.add(
            FaultRule(
                tenant_id=TENANT_CONTOSO_ID,
                operation_name=op,
                target_account_id=target,
                occurrence_no=1,
                fault_mode=mode,
                is_active=True,
            )
        )

    core_database.run_in_immediate_tx(core_database.SessionLocal, _f)


def test_group_membership_list_remove_idempotent_dynamic_and_decoy(client: TestClient) -> None:
    _seed()
    h = _headers(client)
    base = f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}"

    groups = client.get(f"{base}/groups", headers=h).json()["items"]
    by_name = {g["display_name"]: g for g in groups}
    assert set(by_name) == {"IT-Ops-Admins", "VPN-Users", "ITOps-All", "All-Employees-Dynamic"}
    assert by_name["ITOps-All"]["group_kind"] == "Microsoft365"
    assert by_name["All-Employees-Dynamic"]["membership_type"] == "Dynamic"
    assert by_name["All-Employees-Dynamic"]["removable"] is False

    # Ownership / worker guard -> 409, no change.
    r_bad = client.post(
        f"{base}/groups/{GROUP_VPN_USERS_ID}/remove", headers=h, json=_env("g-bad", expected_worker_id="EMP-10483")
    )
    assert r_bad.status_code == 409
    assert r_bad.json()["message_code"] == "EXPECTED_WORKER_ID_MISMATCH"

    body = _env("g-vpn", expected_owner=RAHUL_UPN, expected_worker_id="EMP-10482")
    r1 = client.post(f"{base}/groups/{GROUP_VPN_USERS_ID}/remove", headers=h, json=body)
    assert r1.status_code == 200, r1.text
    assert r1.json()["status"] == "COMPLETED"
    # Same key replay -> stored response; new key -> ALREADY_IN_DESIRED_STATE.
    assert client.post(f"{base}/groups/{GROUP_VPN_USERS_ID}/remove", headers=h, json=body).json()["status"] == "COMPLETED"
    r2 = client.post(f"{base}/groups/{GROUP_VPN_USERS_ID}/remove", headers=h, json=_env("g-vpn-2"))
    assert r2.json()["status"] == "ALREADY_IN_DESIRED_STATE"

    names_after = {g["display_name"] for g in client.get(f"{base}/groups", headers=h).json()["items"]}
    assert "VPN-Users" not in names_after and "IT-Ops-Admins" in names_after
    # Decoy EMP-10483 keeps its VPN-Users membership.
    decoy_names = {
        g["display_name"] for g in client.get(f"/v1/apps/entra/accounts/{DECOY_ACCOUNT_ID}/groups", headers=h).json()["items"]
    }
    assert "VPN-Users" in decoy_names

    # Dynamic group -> POLICY_BLOCKED / DYNAMIC_MEMBERSHIP, membership unchanged.
    r_dyn = client.post(f"{base}/groups/{GROUP_ALL_EMPLOYEES_DYNAMIC_ID}/remove", headers=h, json=_env("g-dyn"))
    assert r_dyn.status_code == 409
    assert r_dyn.json()["status"] == "POLICY_BLOCKED"
    assert r_dyn.json()["message_code"] == "DYNAMIC_MEMBERSHIP"
    assert "All-Employees-Dynamic" in {g["display_name"] for g in client.get(f"{base}/groups", headers=h).json()["items"]}

    # Priya is not a member of IT-Ops-Admins -> 404.
    r_nm = client.post(
        f"/v1/apps/entra/accounts/{PRIYA_ACCOUNT_ID}/groups/{GROUP_IT_OPS_ADMINS_ID}/remove", headers=h, json=_env("g-nm")
    )
    assert r_nm.status_code == 404
    assert r_nm.json()["message_code"] == "GROUP_MEMBERSHIP_NOT_FOUND"

    # Audit carries the case id.
    audit = client.get(f"/v1/apps/entra/audit-events?account_id={RAHUL_ACCOUNT_ID}", headers=h).json()["items"]
    group_audit = [a for a in audit if a["activity_name"] == "Remove member from group"]
    assert group_audit and all(a["case_id"] == "OFF-2026-00482" for a in group_audit)
    assert {"success", "policy_blocked"} <= {a["result"] for a in group_audit}


def test_app_assignment_removal_note_and_idempotency(client: TestClient) -> None:
    _seed()
    h = _headers(client)
    base = f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}"
    listing = client.get(f"{base}/app-assignments", headers=h).json()
    assert {a["resource_display_name"] for a in listing["items"]} == {
        "Salesforce (SSO)",
        "AWS IAM Identity Center (SSO)",
        "ServiceNow (SSO)",
    }
    assert listing["note"] == NOTE

    r = client.post(
        f"{base}/app-assignments/{ASSIGN_RAHUL_SALESFORCE_ID}/remove",
        headers=h,
        json=_env("a-sfdc", expected_owner=RAHUL_UPN, expected_worker_id="EMP-10482"),
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "COMPLETED"
    assert r.json()["note"] == NOTE
    r2 = client.post(f"{base}/app-assignments/{ASSIGN_RAHUL_SALESFORCE_ID}/remove", headers=h, json=_env("a-sfdc-2"))
    assert r2.json()["status"] == "ALREADY_IN_DESIRED_STATE"
    assert r2.json()["note"] == NOTE
    remaining = {a["assignment_id"] for a in client.get(f"{base}/app-assignments", headers=h).json()["items"]}
    assert ASSIGN_RAHUL_SALESFORCE_ID not in remaining and ASSIGN_RAHUL_AWS_ID in remaining

    # Decoy's assignment cannot be removed through Rahul's account path.
    r_x = client.post(f"{base}/app-assignments/{ASSIGN_DECOY_SERVICENOW_ID}/remove", headers=h, json=_env("a-x"))
    assert r_x.status_code == 404

    # Cross-tenant: Fabrikam token cannot see Contoso assignments.
    hf = _headers(client, "sf-fabrikam-client", "simsec-fabrikam-dev-002")
    assert client.get(f"{base}/app-assignments", headers=hf).status_code == 404


def test_sponsored_guests_filter_sponsor_replacement_and_guest_revoke_blocked(client: TestClient) -> None:
    _seed()
    h = _headers(client)

    r_filter = client.get("/v1/apps/entra/accounts?sponsor_worker_id=EMP-10482", headers=h).json()
    assert [i["account_id"] for i in r_filter["items"]] == [VENDOR_GUEST_ACCOUNT_ID]
    sg = client.get(f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}/sponsored-guests", headers=h).json()
    assert [i["account_id"] for i in sg["items"]] == [VENDOR_GUEST_ACCOUNT_ID]
    assert sg["items"][0]["worker_id"] != "EMP-10482"
    # worker_id=EMP-10482 correlation is unchanged (vendor guest is not Rahul's identity).
    assert client.get("/v1/apps/entra/accounts?worker_id=EMP-10482", headers=h).json()["total_count"] == 2

    gbase = f"/v1/apps/entra/accounts/{VENDOR_GUEST_ACCOUNT_ID}"
    # Guest: revokeSignInSessions not supported -> POLICY_BLOCKED, watermark unchanged.
    before = client.get(f"{gbase}/sessions", headers=h).json()["sign_in_sessions_valid_from"]
    r_rev = client.post(
        f"{gbase}/revoke-sessions",
        headers=h,
        json=_env("g-rev", expected_owner="vendor.consultant_fabrikam.com#EXT#@contoso.sim"),
    )
    assert r_rev.status_code == 409
    assert r_rev.json()["status"] == "POLICY_BLOCKED"
    assert r_rev.json()["message_code"] == "NOT_SUPPORTED_FOR_EXTERNAL_USERS"
    assert client.get(f"{gbase}/sessions", headers=h).json()["sign_in_sessions_valid_from"] == before
    # Rahul's own partner guest is blocked the same way; members still work.
    assert (
        client.post(
            f"/v1/apps/entra/accounts/{GUEST_ACCOUNT_ID}/revoke-sessions",
            headers=h,
            json=_env("g-rev2", expected_owner="rahul.mehta_partner.com#EXT#@contoso.sim"),
        ).json()["message_code"]
        == "NOT_SUPPORTED_FOR_EXTERNAL_USERS"
    )

    # Guest containment = block sign-in.
    r_dis = client.post(
        f"{gbase}/disable",
        headers=h,
        json=_env("g-dis", expected_owner="vendor.consultant@fabrikam.com", exit_authority_ref="wd-exit-10482"),
    )
    assert r_dis.status_code == 200 and r_dis.json()["status"] == "COMPLETED"

    # Sponsor replacement Rahul -> Priya (EMP-20002).
    body = _env("sp-1", successor_worker_id="EMP-20002", replace_sponsor_worker_id="EMP-10482")
    r_sp = client.post(f"{gbase}/sponsors", headers=h, json=body)
    assert r_sp.status_code == 200, r_sp.text
    assert r_sp.json()["status"] == "COMPLETED"
    sponsors = client.get(f"{gbase}/sponsors", headers=h).json()
    assert [s["worker_id"] for s in sponsors["items"]] == ["EMP-20002"]
    assert sponsors["max_sponsors"] == 5
    assert client.get("/v1/apps/entra/accounts?sponsor_worker_id=EMP-10482", headers=h).json()["total_count"] == 0
    r_sp2 = client.post(
        f"{gbase}/sponsors", headers=h, json=_env("sp-2", successor_worker_id="EMP-20002", replace_sponsor_worker_id="EMP-10482")
    )
    assert r_sp2.json()["status"] == "ALREADY_IN_DESIRED_STATE"
    r_missing = client.post(f"{gbase}/sponsors", headers=h, json=_env("sp-3", successor_worker_id="EMP-99999"))
    assert r_missing.status_code == 404


def test_new_faults_permission_denied_timeout_and_mode_validation(client: TestClient) -> None:
    _seed()
    h = _headers(client)
    base = f"/v1/apps/entra/accounts/{RAHUL_ACCOUNT_ID}"
    admin = {"X-Admin-Api-Key": get_settings().entra_admin_api_key}

    # Unknown fault mode rejected with 422; new modes accepted.
    bad = client.put("/_admin/faults", headers=admin, json={"rules": [{"operation_name": "disableAccount", "fault_mode": "EXPLODE"}]})
    assert bad.status_code == 422
    assert bad.json()["message_code"] == "UNSUPPORTED_FAULT_MODE"
    ok = client.put(
        "/_admin/faults",
        headers=admin,
        json={
            "rules": [
                {"operation_name": "removeAccountGroupMembership", "fault_mode": "PERMISSION_DENIED"},
                {"operation_name": "removeAccountAppAssignment", "fault_mode": "TIMEOUT_AFTER_MUTATION"},
            ]
        },
    )
    assert ok.status_code == 200

    r_pd = client.post(f"{base}/groups/{GROUP_ITOPS_ALL_ID}/remove", headers=h, json=_env("pd"))
    assert r_pd.status_code == 403
    assert r_pd.json()["status"] == "PERMISSION_DENIED"
    assert "ITOps-All" in {g["display_name"] for g in client.get(f"{base}/groups", headers=h).json()["items"]}

    body = _env("to")
    r_to = client.post(f"{base}/app-assignments/{ASSIGN_RAHUL_AWS_ID}/remove", headers=h, json=body)
    assert r_to.status_code == 504
    assert r_to.json()["status"] == "UNKNOWN_OUTCOME"
    # The mutation was committed before the timeout.
    assert ASSIGN_RAHUL_AWS_ID not in {a["assignment_id"] for a in client.get(f"{base}/app-assignments", headers=h).json()["items"]}
    # Retry with the same idempotency key returns the committed result; a fresh key reports desired state.
    assert client.post(f"{base}/app-assignments/{ASSIGN_RAHUL_AWS_ID}/remove", headers=h, json=body).json()["status"] == "COMPLETED"
    assert (
        client.post(f"{base}/app-assignments/{ASSIGN_RAHUL_AWS_ID}/remove", headers=h, json=_env("to-2")).json()["status"]
        == "ALREADY_IN_DESIRED_STATE"
    )


def test_0008_migration_preserves_existing_data_and_seeds_new_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Upgrade a DB seeded at 0007 (old schema) -> 0008: old rows intact, new fixture rows + scopes added."""
    from app.core import config as core_config

    db_file = tmp_path / "upgrade.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    core_config.get_settings.cache_clear()
    backend_dir = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "0007_audit_telemetry")

    con = sqlite3.connect(db_file)
    con.execute("INSERT INTO tenants (tenant_id, slug, display_name, primary_domain, status) VALUES "
                "(?, 'demo-enterprise', 'Contoso', 'contoso.sim', 'active')", (TENANT_CONTOSO_ID,))
    for acc_id, worker, upn in [
        (RAHUL_ACCOUNT_ID, "EMP-10482", RAHUL_UPN),
        (DECOY_ACCOUNT_ID, "EMP-10483", "rahul.mehta2@contoso.sim"),
    ]:
        con.execute(
            "INSERT INTO user_accounts (account_id, tenant_id, worker_id, user_principal_name, display_name, user_type, "
            "sign_in_allowed, sign_in_sessions_valid_from, lifecycle_state, version) VALUES "
            "(?, ?, ?, ?, ?, 'Member', 0, '2026-12-14 10:00:00', 'active', 7)",
            (acc_id, TENANT_CONTOSO_ID, worker, upn, upn),
        )
    con.execute(
        "INSERT INTO simulator_clients (client_pk, tenant_id, client_id, secret_hash, allowed_scopes, status, created_at) "
        "VALUES ('pk1', ?, 'sf-contoso-client', 'x', '[\"entra.accounts.read\"]', 'active', '2026-12-14 09:00:00')",
        (TENANT_CONTOSO_ID,),
    )
    con.commit()
    con.close()

    command.upgrade(cfg, "head")
    con = sqlite3.connect(db_file)
    # Existing state survived (Rahul was blocked, version 7).
    assert con.execute("SELECT sign_in_allowed, version FROM user_accounts WHERE account_id=?", (RAHUL_ACCOUNT_ID,)).fetchone() == (0, 7)
    assert con.execute("SELECT COUNT(*) FROM group_memberships WHERE account_id=?", (RAHUL_ACCOUNT_ID,)).fetchone()[0] == 4
    assert con.execute("SELECT COUNT(*) FROM app_role_assignments WHERE account_id=?", (RAHUL_ACCOUNT_ID,)).fetchone()[0] == 3
    assert con.execute("SELECT COUNT(*) FROM user_sponsors WHERE account_id=?", (VENDOR_GUEST_ACCOUNT_ID,)).fetchone()[0] == 1
    scopes = con.execute("SELECT allowed_scopes FROM simulator_clients WHERE client_pk='pk1'").fetchone()[0]
    assert "entra.accounts.read" in scopes and all(s in scopes for s in NEW_RUNTIME_SCOPES)
    con.close()
    # Running the data step again is a no-op (idempotent re-upgrade after downgrade of nothing).
    command.downgrade(cfg, "0007_audit_telemetry")
    con = sqlite3.connect(db_file)
    assert con.execute("SELECT version FROM user_accounts WHERE account_id=?", (RAHUL_ACCOUNT_ID,)).fetchone() == (7,)
    con.close()
    core_config.get_settings.cache_clear()
