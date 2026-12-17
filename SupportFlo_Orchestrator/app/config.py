"""SupportFlo Orchestrator settings. Secrets come only from the git-ignored .env (never logged, never returned by the API)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass
class Settings:
    # simulators (P_*_BaseURL)
    workday_url: str = field(default_factory=lambda: _env("P_WORKDAY_BASEURL", "http://127.0.0.1:8040"))
    entra_url: str = field(default_factory=lambda: _env("P_ENTRAID_BASEURL", "http://127.0.0.1:8030"))
    m365_url: str = field(default_factory=lambda: _env("P_M365_BASEURL", "http://127.0.0.1:8020"))
    intune_url: str = field(default_factory=lambda: _env("P_INTUNE_BASEURL", "http://127.0.0.1:5001"))
    payroll_url: str = field(default_factory=lambda: _env("P_PAYROLL_BASEURL", "http://127.0.0.1:8060"))
    # on-prem Active Directory simulator (Step 10). Set P_AD_BASEURL= (empty) to run Step 10 as NOT_CONFIGURED.
    ad_url: str = field(default_factory=lambda: _env("P_AD_BASEURL", "http://127.0.0.1:5000"))
    # CyberArk PAM simulator (Step 8 vault containment, Steps 8b/8c shared-credential rotation). Empty = NOT_CONFIGURED.
    cyberark_url: str = field(default_factory=lambda: _env("P_CYBERARK_BASEURL", "http://127.0.0.1:8070"))
    sim_token: str = field(default_factory=lambda: _env("SIM_SHARED_DEMO_TOKEN"))
    # each simulator's own portal, for the Control Centre's "open in system" deep links (navigation only)
    workday_ui_url: str = field(default_factory=lambda: _env("WORKDAY_UI_URL", "http://127.0.0.1:3040"))
    entra_ui_url: str = field(default_factory=lambda: _env("ENTRA_UI_URL", "http://127.0.0.1:8030/ui"))
    m365_ui_url: str = field(default_factory=lambda: _env("M365_UI_URL", "http://127.0.0.1:8020/ui"))
    intune_ui_url: str = field(default_factory=lambda: _env("INTUNE_UI_URL", "http://127.0.0.1:5001"))
    payroll_ui_url: str = field(default_factory=lambda: _env("PAYROLL_UI_URL", "http://127.0.0.1:8060/ui"))
    ad_ui_url: str = field(default_factory=lambda: _env("AD_UI_URL", "http://127.0.0.1:5000"))
    cyberark_ui_url: str = field(default_factory=lambda: _env("CYBERARK_UI_URL", "http://127.0.0.1:8070/ui"))
    # simulator admin/demo-only credentials (scenario controls; local dev defaults of each simulator)
    entra_admin_key: str = field(default_factory=lambda: _env("ENTRA_ADMIN_KEY", "dev_admin_key_change_before_staging_min_32_chars_001"))
    m365_admin_key: str = field(default_factory=lambda: _env("M365_ADMIN_KEY", "dev-m365-admin-key-change-me-min-32-chars"))
    payroll_admin_key: str = field(default_factory=lambda: _env("PAYROLL_ADMIN_KEY", "dev_payroll_admin_key_change_me_min_32_chars_0001"))
    cyberark_admin_key: str = field(default_factory=lambda: _env("CYBERARK_ADMIN_KEY", "dev-cyberark-admin-key-change-me-min-32-chars"))
    # how long a stage waits for the CPM to finish an asynchronous credential change before reporting it as pending
    cpm_wait_seconds: int = field(default_factory=lambda: int(_env("CYBERARK_CPM_WAIT_SECONDS", "20")))
    payroll_hr_source_secret: str = field(default_factory=lambda: _env("PAYROLL_HR_SOURCE_SECRET", "dev-secret-workday-hr-source-0003"))
    payroll_approval_secret: str = field(default_factory=lambda: _env("PAYROLL_APPROVAL_SECRET", "dev-secret-finance-approval-channel-0002"))
    wd_hr_partner_pw: str = field(default_factory=lambda: _env("WD_CONSOLE_HR_PARTNER_PASSWORD"))
    wd_manager_pw: str = field(default_factory=lambda: _env("WD_CONSOLE_MANAGER_ANITA_PASSWORD"))
    wd_scenario_pw: str = field(default_factory=lambda: _env("WD_CONSOLE_SCENARIO_ADMIN_PASSWORD"))
    # real ServiceNow
    sn_url: str = field(default_factory=lambda: _env("SN_BASE_URL").rstrip("/"))
    sn_user: str = field(default_factory=lambda: _env("SN_USERNAME"))
    sn_password: str = field(default_factory=lambda: _env("SN_PASSWORD"))
    sn_table: str = field(default_factory=lambda: _env("SN_TICKET_TABLE", "sc_req_item"))  # approvals are allowed on RITMs only
    # AutomationEdge
    ae_url: str = field(default_factory=lambda: _env("AE_BASE_URL", "https://t3.automationedge.com").rstrip("/"))
    ae_user: str = field(default_factory=lambda: _env("AE_USERNAME"))
    ae_password: str = field(default_factory=lambda: _env("AE_PASSWORD"))
    ae_org: str = field(default_factory=lambda: _env("AE_ORG_CODE", "NARAYAN_JAGTAP"))
    # the one published Process Studio project; P_Run_Mode=STAGE runs one stage, E2E runs Steps 1-12
    ae_workflow_name: str = field(default_factory=lambda: _env("AE_WORKFLOW_NAME", "Offboarding_E2E_Orchestrator"))
    # orchestrator
    port: int = field(default_factory=lambda: int(_env("ORCH_PORT", "8000")))
    public_url: str = field(default_factory=lambda: _env("ORCH_PUBLIC_URL", "http://127.0.0.1:8000"))
    # where simulators call back (Intune). In Docker this is the orchestrator's service name; AE on the laptop keeps
    # using public_url. Empty = public_url.
    callback_base_url: str = field(default_factory=lambda: _env("ORCH_CALLBACK_BASE_URL"))

    @property
    def callback_base(self) -> str:
        return (self.callback_base_url or self.public_url).rstrip("/")
    api_token: str = field(default_factory=lambda: _env("ORCH_API_TOKEN"))  # P_Orchestrator_Token used by AE
    db_path: str = field(default_factory=lambda: _env("ORCH_DB_PATH", str(BASE_DIR / "data" / "orchestrator.db")))
    smtp_host: str = field(default_factory=lambda: _env("P_SMTP_HOST", "127.0.0.1"))
    smtp_port: int = field(default_factory=lambda: int(_env("P_SMTP_PORT", "2525")))
    smtp_enabled: bool = field(default_factory=lambda: _env("ORCH_SMTP_ENABLED", "true").lower() == "true")
    sender_email: str = field(default_factory=lambda: _env("P_SENDER_EMAIL", "offboarding@demo-enterprise.example"))
    hitl_reviewer_email: str = field(default_factory=lambda: _env("P_HITL_REVIEWER_EMAIL", "hr.coordinator@demo-enterprise.example"))
    default_executor: str = field(default_factory=lambda: _env("ORCH_DEFAULT_EXECUTOR", "python"))  # python | ae_staged | ae_e2e
    # ae = AutomationEdge is the only execution engine (user requirement 16 Dec): the orchestrator never calls a platform
    # for the offboarding, the Control Centre is monitoring-only, HITL decisions come from ServiceNow via AE.
    # python = the in-process reference executor (automated tests and development only).
    execution_engine: str = field(default_factory=lambda: _env("ORCH_EXECUTION_ENGINE", "python").lower())
    gating_mode: str = field(default_factory=lambda: _env("ORCH_GATING_MODE", "design_safe"))  # design_safe (user decision 14 Dec)
    ui_dir: str = field(default_factory=lambda: _env("ORCH_UI_DIR", str(BASE_DIR / "control_centre" / "dist")))

    @property
    def sn_configured(self) -> bool:
        return bool(self.sn_url and self.sn_user and self.sn_password)

    @property
    def ae_only(self) -> bool:
        return self.execution_engine == "ae"

    @property
    def ae_configured(self) -> bool:
        return bool(self.ae_user and self.ae_password)


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def set_settings(s: Settings) -> None:  # tests
    global _settings
    _settings = s
