"""Environment-based settings with non-production safety guards."""

from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"  # development | test | staging (production is refused)
    allow_real_payments: bool = False
    allow_real_workday_endpoints: bool = False

    api_host: str = "0.0.0.0"
    api_port: int = 8060
    database_url: str = "sqlite:///./data/payroll_simulator.db"
    sqlite_busy_timeout_ms: int = 10000

    admin_api_key: str = "dev_payroll_admin_key_change_me_min_32_chars_0001"
    qa_oracle_key: str = "dev_payroll_qa_oracle_key_change_me_min_32_chars_02"
    ui_session_secret: str = "dev_payroll_ui_session_secret_change_me_min_32_c03"

    token_ttl_seconds: int = 3600
    callback_tolerance_seconds: int = 300
    ui_session_ttl_seconds: int = 3600
    cookie_secure: bool = False

    # Seeded simulator client secrets (development defaults only; override in .env)
    client_secret_ae_runtime: str = "dev-secret-ae-finance-runtime-0001"
    client_secret_approval_channel: str = "dev-secret-finance-approval-channel-0002"
    client_secret_hr_source: str = "dev-secret-workday-hr-source-0003"
    client_secret_partner_in: str = "dev-secret-payroll-partner-in-0004"
    client_secret_native_payroll: str = "dev-secret-workday-native-payroll-0005"
    client_secret_other_tenant: str = "dev-secret-other-tenant-runtime-0006"
    callback_hmac_partner_in: str = "dev-hmac-partner-in-callback-key-0007"
    callback_hmac_native_payroll: str = "dev-hmac-native-payroll-callback-key-0008"
    ui_demo_password: str = "DemoPass!2026"

    demo_base_date: str = "2026-12-11"  # scenario anchor date; fixtures use offsets from this
    default_tenant_slug: str = "demo-enterprise"
    # SupportFlo Demo V1: optional static bearer token (P_Sim_API_Auth_Token). Empty or < 24 chars = disabled.
    # It authenticates as the named existing API client, with exactly that client's scopes.
    sim_shared_demo_token: str = ""
    sim_shared_demo_client_id: str = "ae-finance-runtime"
    # Outbound completion webhook (sent to the callback_url given at initiate). Empty secret = unsigned delivery
    # with header X-Signature-Status: unsigned. Signature = same HMAC-SHA256 scheme as inbound callbacks.
    outbound_webhook_secret: str = ""
    outbound_webhook_timeout_seconds: float = 3.0
    outbound_webhook_async: bool = True  # deliver on a background thread after commit (tests set false)
    # Retry-After (seconds) returned by injected HTTP_503 / HTTP_429 runtime faults
    fault_retry_after_seconds: int = 5
    auto_seed: bool = True
    log_level: str = "INFO"

    @model_validator(mode="after")
    def _guards(self) -> "Settings":
        if self.app_env.lower() == "production":
            raise ValueError("Simulator refuses to run with APP_ENV=production.")
        if self.allow_real_payments:
            raise ValueError("ALLOW_REAL_PAYMENTS must remain false: the simulator never executes payments.")
        if self.allow_real_workday_endpoints:
            raise ValueError("ALLOW_REAL_WORKDAY_ENDPOINTS must remain false.")
        keys = [self.admin_api_key, self.qa_oracle_key, self.ui_session_secret]
        if any(len(k) < 32 for k in keys) or len(set(keys)) != 3:
            raise ValueError("Admin, QA and UI session secrets must be distinct and >= 32 chars.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
