"""Application settings (environment variables prefixed WD_SIM_)."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


def _default_wsdl_dir() -> str:
    for cand in (BACKEND_DIR / "wsdl", REPO_DIR / "docs" / "Official documentation links" / "specifications" / "soap" / "v47.1"):
        if cand.exists():
            return str(cand)
    return str(BACKEND_DIR / "wsdl")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WD_SIM_", env_file=None, extra="ignore")

    mode: str = Field("development", pattern="^(development|demo|production-like|test)$")
    database_url: str = "postgresql+psycopg://wdsim_app@127.0.0.1:5440/workday_sim"  # password is supplied via environment
    migration_database_url: str | None = None
    data_key: str = ""
    session_pepper: str = "dev-pepper"
    bootstrap_admin_password: str = ""
    qa_api_enabled: bool = False
    cookie_secure: bool = False
    allow_reset: bool = True
    allow_faults: bool = True
    public_base_url: str = "http://localhost:8040"
    cors_origins: str = ""
    backup_dir: str = str(REPO_DIR / "backups")
    local_secrets_dir: str = str(REPO_DIR / ".local")  # one-time generated dev credentials (git-ignored; a private volume in Docker)
    wsdl_dir: str = Field(default_factory=_default_wsdl_dir)
    log_level: str = "INFO"
    log_bodies: bool = False
    worker_poll_seconds: float = 1.0
    session_idle_minutes: int = 30
    session_absolute_hours: int = 8
    # SupportFlo Demo V1: optional static bearer token (P_Sim_API_Auth_Token). Empty = disabled.
    # It authenticates as the named existing OAuth client, with exactly that client's scopes and ISU permissions.
    shared_demo_token: str = ""
    shared_demo_client_id: str = "supportflo-ae"

    @property
    def production_like(self) -> bool:
        return self.mode == "production-like"

    @property
    def effective_migration_url(self) -> str:
        return self.migration_database_url or self.database_url


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.production_like and s.qa_api_enabled:
        raise RuntimeError("WD_SIM_QA_API_ENABLED=true is refused in production-like mode")
    return s
