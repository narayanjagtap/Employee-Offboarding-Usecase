"""Application configuration and non-production safety guards."""

from functools import lru_cache
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for the isolated Microsoft Entra ID simulator."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    allow_real_microsoft_endpoints: bool = False

    entra_api_host: str = "0.0.0.0"
    entra_api_port: int = 8030

    database_url: str = "sqlite:///./data/entra_simulator.db"
    sqlite_busy_timeout_ms: int = 5000

    entra_admin_api_key: str = "dev_admin_key_change_before_staging_min_32_chars_001"
    entra_qa_oracle_key: str = "dev_qa_oracle_key_change_before_staging_min_32_chars_002"

    sim_token_ttl_seconds: int = 3600
    admin_session_ttl_seconds: int = 3600
    sim_cookie_secure: bool = False
    sim_default_capabilities: str = (
        "pim_directory_roles,sign_in_telemetry,audit_read,deleted_account_read"
    )
    sim_seed_fixture_version: str = "rahul-mehta-v1"
    entra_default_tenant_slug: str = "demo-enterprise"
    # SupportFlo Demo V1: optional static bearer token (P_Sim_API_Auth_Token). Empty = disabled.
    # Authenticates as the named existing simulator client with exactly that client's allowed scopes.
    sim_shared_demo_token: str = ""
    sim_shared_demo_client_id: str = "sf-contoso-client"

    log_level: str = "INFO"
    log_format: str = "json"

    @model_validator(mode="after")
    def validate_safety_guards(self) -> "Settings":
        """Enforce non-production isolation and distinct Admin/QA keys."""
        if self.app_env.lower() == "production":
            raise ValueError("Simulator refuses to run when APP_ENV=production.")
        if self.allow_real_microsoft_endpoints:
            raise ValueError(
                "ALLOW_REAL_MICROSOFT_ENDPOINTS must remain false in simulator runtime."
            )
        if not self.entra_admin_api_key or not self.entra_qa_oracle_key:
            raise ValueError("Admin and QA keys must both be non-empty.")
        if self.entra_admin_api_key == self.entra_qa_oracle_key:
            raise ValueError("ENTRA_ADMIN_API_KEY and ENTRA_QA_ORACLE_KEY must differ.")
        return self

    @property
    def default_capabilities_set(self) -> set[str]:
        return {item.strip() for item in self.sim_default_capabilities.split(",") if item.strip()}


@lru_cache
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()
