"""Deterministic synthetic fixture: Rahul Mehta (EMP-10482) offboarding, contoso.sim.

All people, accounts, hosts and secrets here are fictional. Secret values do not exist: retrieval returns a
SIMULATED-SECRET-v<n> placeholder.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.config import get_settings
from app.core import hash_secret
from app.db import (
    Account, Activity, AppAuth, Application, Base, DependentAccount, LiveSession, Meta, Recording, Safe, SafeMember,
    VaultGroup, VaultUser, now,
)
from app.services import full_permissions, perms

SCENARIO_ID = "planned-manager-v1"
SEED_VERSION = "cyberark-rahul-mehta-v1"
DAY = 86400

PREDEFINED = ["Master", "Batch", "Backup Users", "DR Users", "Auditors", "Notification Engines", "PasswordManager"]
INTEGRATION_PERMS = perms("listAccounts", "viewSafeMembers", "manageSafeMembers",
                          "initiateCPMAccountManagementOperations", "viewAuditLog", "accessWithoutConfirmation")


def _uid(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{name}.cyberark.contoso.sim"))


def reset_and_seed(db: Session, keep_tokens: bool = True) -> dict:
    s = get_settings()
    for table in reversed(Base.metadata.sorted_tables):
        if keep_tokens and table.name == "tokens":
            continue
        db.execute(table.delete())
    db.flush()
    t0 = now()

    def user(i, username, source, first="", last="", dept="", email="", dn="", auth=None, utype="EPVUser",
             component=False, password=None, desc=""):
        return VaultUser(id=i, username=username, source=source, first_name=first, last_name=last, department=dept,
                         email=email, user_dn=dn, vault_authorization=auth or [], user_type=utype,
                         component_user=component, password_hash=hash_secret(password) if password else None,
                         description=desc, last_login=t0 - 2 * DAY if source == "LDAP" else None)

    db.add_all([
        user(1, "Administrator", "CyberArk", desc="Built-in Vault administrator",
             auth=["AddUpdateUsers", "AddSafes", "AddNetworkAreas", "ManageServerFileCategories", "AuditUsers",
                   "BackupAllSafes", "RestoreAllSafes", "ResetUsersPasswords", "ActivateUsers"], utype="Built-InAdmins"),
        user(2, "svc-supportflo", "CyberArk", "SupportFlo", "Integration", "Automation",
             desc="SupportFlo / AutomationEdge integration user (shared demo token)",
             auth=["AuditUsers", "AddUpdateUsers", "ActivateUsers"], password=s.svc_password),
        user(3, "pam.admin", "CyberArk", "PAM", "Administrator", "Security Operations", "pam.admin@contoso.sim",
             desc="PAM administrator (portal login)",
             auth=["AddUpdateUsers", "AuditUsers", "ActivateUsers", "AddSafes"], password=s.ui_demo_password),
        user(10, "rmehta", "LDAP", "Rahul", "Mehta", "IT Operations", "rahul.mehta@contoso.sim",
             "CN=Rahul Mehta,OU=Users,OU=IT Operations,DC=contoso,DC=sim"),
        user(11, "rmehta-admin", "LDAP", "Rahul", "Mehta", "IT Operations", "rahul.mehta@contoso.sim",
             "CN=Rahul Mehta (Admin),OU=Admin Accounts,OU=Tier1,DC=contoso,DC=sim"),
        user(12, "rmehta2", "LDAP", "Rahul", "Mehta", "Finance", "rahul.mehta2@contoso.sim",
             "CN=Rahul S. Mehta,OU=Users,OU=Finance,DC=contoso,DC=sim"),
        user(13, "adesai", "LDAP", "Anita", "Desai", "IT Operations", "anita.desai@contoso.sim",
             "CN=Anita Desai,OU=Users,OU=IT Operations,DC=contoso,DC=sim"),
        user(14, "pnair", "LDAP", "Priya", "Nair", "IT Operations", "priya.nair@contoso.sim",
             "CN=Priya Nair,OU=Users,OU=IT Operations,DC=contoso,DC=sim"),
        user(20, "PasswordManager", "CyberArk", desc="CPM component user", utype="CPM", component=True),
        user(21, "PSMApp_srv", "CyberArk", desc="PSM application user", utype="PSMApp", component=True),
        user(22, "PSMGw_srv", "CyberArk", desc="PSM gateway user", utype="PSMGW", component=True),
    ])
    db.add_all([
        VaultGroup(id=100, group_name="Vault Admins", group_type="Vault", description="Built-in Vault administrators",
                   members=["Administrator", "pam.admin"]),
        VaultGroup(id=101, group_name="ITOps-PAM-Users", group_type="Directory", directory="contoso.sim",
                   dn="CN=GG-IT-Operations,OU=Groups,DC=contoso,DC=sim",
                   description="LDAP-mapped from AD group GG-IT-Operations", members=["rmehta", "adesai", "pnair"]),
    ])
    db.add_all([
        Application(app_id="APP-Monitoring-Nagios", description="Nagios monitoring server (srv-nagios-01)",
                    bo_fname="Anita", bo_lname="Desai", bo_email="anita.desai@contoso.sim"),
        Application(app_id="APP-AE-WF77-ProdMonitor",
                    description="AutomationEdge production monitoring job WF-77",
                    bo_fname="Anita", bo_lname="Desai", bo_email="anita.desai@contoso.sim"),
        Application(app_id="APP-Finance-Reporting", description="Finance month-end reporting service",
                    bo_fname="Rahul", bo_lname="Mehta", bo_email="rahul.mehta2@contoso.sim"),
        AppAuth(app_id="APP-Monitoring-Nagios", auth_type="machineAddress", auth_value="10.10.20.11"),
        AppAuth(app_id="APP-Monitoring-Nagios", auth_type="osUser", auth_value="CONTOSO\\svc-nagios"),
        AppAuth(app_id="APP-AE-WF77-ProdMonitor", auth_type="machineAddress", auth_value="10.10.20.15"),
        AppAuth(app_id="APP-AE-WF77-ProdMonitor", auth_type="path",
                auth_value="C:\\AutomationEdge\\agent\\bin\\ae-agent.exe"),
        AppAuth(app_id="APP-Finance-Reporting", auth_type="machineAddress", auth_value="10.20.5.40"),
    ])

    safes = [
        (21, "ITOps-Monitoring-Shared", "Shared monitoring service credential (svc-monitoring)"),
        (22, "Tier1-Admin-rmehta", "Personal Tier-1 privileged account of Rahul Mehta"),
        (23, "ITOps-Windows-Servers", "Local Administrator accounts of IT Ops monitoring servers"),
        (24, "Finance-Shared", "Finance reporting service credential"),
    ]
    for num, name, desc in safes:
        db.add(Safe(safe_number=num, safe_name=name, description=desc, created_time=t0 - 400 * DAY))

    def member(safe, name, p, mtype="User", predefined=False, mid=None):
        db.add(SafeMember(safe_name=safe, member_name=name, member_type=mtype, permissions=p, is_predefined=predefined,
                          member_id=mid or name))

    user_ids = {"rmehta": "10", "rmehta2": "12", "adesai": "13", "pnair": "14", "svc-supportflo": "2",
                "PasswordManager": "20"}
    for _, safe, _ in safes:
        for p in PREDEFINED:
            member(safe, p, full_permissions() if p != "Auditors" else perms("listAccounts", "viewAuditLog",
                                                                              "viewSafeMembers"),
                   mtype="Group" if p in {"Backup Users", "DR Users", "Auditors", "Notification Engines"} else "User",
                   predefined=True, mid=user_ids.get(p, p))
        member(safe, "Vault Admins", full_permissions(), mtype="Group", mid="100")
        member(safe, "svc-supportflo", INTEGRATION_PERMS, mid="2")

    member("ITOps-Monitoring-Shared", "rmehta", perms("useAccounts", "retrieveAccounts", "listAccounts"), mid="10")
    member("ITOps-Monitoring-Shared", "adesai", perms("listAccounts", "useAccounts"), mid="13")
    member("ITOps-Monitoring-Shared", "APP-Monitoring-Nagios", perms("retrieveAccounts", "listAccounts"))
    member("ITOps-Monitoring-Shared", "APP-AE-WF77-ProdMonitor", perms("retrieveAccounts", "listAccounts"))
    member("Tier1-Admin-rmehta", "rmehta", perms("useAccounts", "retrieveAccounts", "listAccounts"), mid="10")
    member("ITOps-Windows-Servers", "rmehta", perms("useAccounts", "listAccounts"), mid="10")
    member("ITOps-Windows-Servers", "ITOps-PAM-Users", perms("useAccounts", "listAccounts"), mtype="Group", mid="101")
    member("Finance-Shared", "rmehta2", perms("useAccounts", "retrieveAccounts", "listAccounts"), mid="12")
    member("Finance-Shared", "APP-Finance-Reporting", perms("retrieveAccounts", "listAccounts"))

    def account(aid, name, user_name, address, platform, safe, props, age_days=30):
        return Account(id=aid, name=name, user_name=user_name, address=address, platform_id=platform, safe_name=safe,
                       platform_props=props, status="succeeded", last_modified=t0 - age_days * DAY,
                       last_verified=t0 - DAY, last_reconciled=None, created_time=t0 - 380 * DAY, secret_version=1)

    db.add_all([
        account("21_5", "svc-monitoring", "svc-monitoring", "contoso.sim", "WinDomain", "ITOps-Monitoring-Shared",
                {"LogonDomain": "CONTOSO"}, age_days=88),
        account("22_3", "rmehta-admin", "rmehta-admin", "contoso.sim", "WinDomain", "Tier1-Admin-rmehta",
                {"LogonDomain": "CONTOSO", "Owner": "EMP-10482"}, age_days=25),
        account("23_1", "Administrator-srv-mon-01", "Administrator", "srv-mon-01.contoso.sim", "WinServerLocal",
                "ITOps-Windows-Servers", {"LogonDomain": "srv-mon-01"}, age_days=7),
        account("23_2", "Administrator-srv-mon-02", "Administrator", "srv-mon-02.contoso.sim", "WinServerLocal",
                "ITOps-Windows-Servers", {"LogonDomain": "srv-mon-02"}, age_days=7),
        account("24_1", "svc-fin-reporting", "svc-fin-reporting", "contoso.sim", "WinDomain", "Finance-Shared",
                {"LogonDomain": "CONTOSO"}, age_days=40),
        DependentAccount(id="31_1", master_account_id="21_5", name="MonitoringAgentSvc-srv-mon-01",
                         platform_id="WinService", address="srv-mon-01.contoso.sim",
                         platform_props={"ServiceName": "MonitoringAgentSvc"}, last_modified=t0 - 88 * DAY),
        DependentAccount(id="31_2", master_account_id="21_5", name="NightlyHealthCheck-srv-mon-02",
                         platform_id="WinScheduledTask", address="srv-mon-02.contoso.sim",
                         platform_props={"TaskName": "NightlyHealthCheck"}, last_modified=t0 - 88 * DAY),
    ])

    def act(aid, date, user_, action, client="PVWA", reason="", more=""):
        from app.services import ACTION_IDS
        db.add(Activity(account_id=aid, date=date, user=user_, action=action, action_id=ACTION_IDS.get(action, 0),
                        client_id=client, reason=reason, more_info=more))

    for d in range(1, 8):
        act("21_5", t0 - d * DAY + 300, "APP-Monitoring-Nagios", "Retrieve password", "AIMWebService",
            "CCP request", "Client address 10.10.20.11")
        act("21_5", t0 - d * DAY + 1800, "APP-AE-WF77-ProdMonitor", "Retrieve password", "AIMWebService",
            "CCP request", "Client address 10.10.20.15")
        act("24_1", t0 - d * DAY + 900, "APP-Finance-Reporting", "Retrieve password", "AIMWebService",
            "CCP request", "Client address 10.20.5.40")
    act("21_5", t0 - 3 * DAY, "rmehta", "Retrieve password", reason="Troubleshooting monitoring agent INC0041177")
    act("21_5", t0 - DAY, "PasswordManager", "CPM Verify Password", "CPM")
    act("22_3", t0 - 1 * DAY, "rmehta", "Use password", "PSM", "Patch window CHG0030112")
    act("22_3", t0 - DAY, "PasswordManager", "CPM Verify Password", "CPM")
    act("23_1", t0 - 25 * 60, "rmehta", "Use password", "PSM", "PSM-RDP connection to srv-mon-01")

    db.add_all([
        LiveSession(session_id="psm-7f3a91", guid=_uid("psm-7f3a91"), user="rmehta", from_ip="10.10.40.23",
                    remote_machine="srv-mon-01.contoso.sim", account_username="Administrator",
                    account_address="srv-mon-01.contoso.sim", account_id="23_1", safe_name="ITOps-Windows-Servers",
                    protocol="RDP", connection_component="PSM-RDP", start=t0 - 25 * 60, risk_score=12.0),
        LiveSession(session_id="psm-5c2e04", guid=_uid("psm-5c2e04"), user="rmehta2", from_ip="10.20.7.14",
                    remote_machine="srv-fin-01.contoso.sim", account_username="svc-fin-reporting",
                    account_address="contoso.sim", account_id="24_1", safe_name="Finance-Shared", protocol="RDP",
                    connection_component="PSM-RDP", start=t0 - 10 * 60, risk_score=4.0),
        Recording(session_id="psm-41b7d2", user="rmehta", account_username="rmehta-admin",
                  remote_machine="dc-01.contoso.sim", start=t0 - DAY - 3600, end=t0 - DAY - 1200, protocol="RDP",
                  safe_name="Tier1-Admin-rmehta", risk_score=18.0),
        Recording(session_id="psm-39a0c8", user="adesai", account_username="Administrator",
                  remote_machine="srv-mon-02.contoso.sim", start=t0 - 2 * DAY - 1800, end=t0 - 2 * DAY - 600,
                  protocol="RDP", safe_name="ITOps-Windows-Servers", risk_score=3.0),
    ])
    db.add_all([Meta(key="scenario_id", value=SCENARIO_ID), Meta(key="seed_version", value=SEED_VERSION),
                Meta(key="seeded_at", value=str(t0)), Meta(key="unknown_consumer", value="false"),
                Meta(key="cpm_cycle_seconds", value=str(s.cpm_cycle_seconds))])
    db.flush()
    return {"reset": True, "scenario_id": SCENARIO_ID, "seed_version": SEED_VERSION, "seeded_at": t0}


def seed_if_empty(db: Session) -> None:
    if db.query(VaultUser).count() == 0:
        reset_and_seed(db)
