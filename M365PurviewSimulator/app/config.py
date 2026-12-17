"""Runtime settings, read from environment variables (or a local .env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    database_url: str
    tenant_id: str
    runtime_client_id: str
    runtime_client_secret: str
    admin_api_key: str
    ui_demo_password: str
    session_secret: str
    token_ttl_seconds: int
    preserve_seconds: int
    allow_real_microsoft_endpoints: bool
    shared_demo_token: str


@lru_cache
def get_settings() -> Settings:
    _load_dotenv()
    data_dir = BASE_DIR / "data"
    data_dir.mkdir(exist_ok=True)
    settings = Settings(
        host=os.getenv("M365_SIM_HOST", "127.0.0.1"),
        port=int(os.getenv("M365_SIM_PORT", "8020")),
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{(data_dir / 'm365_purview_sim.db').as_posix()}"),
        tenant_id=os.getenv("SIM_TENANT_ID", "demo-enterprise"),
        runtime_client_id=os.getenv("M365_RUNTIME_CLIENT_ID", "ae-m365-runtime"),
        runtime_client_secret=os.getenv("M365_RUNTIME_CLIENT_SECRET", "dev-m365-runtime-secret-change-me"),
        admin_api_key=os.getenv("M365_ADMIN_API_KEY", "dev-m365-admin-key-change-me-min-32-chars"),
        ui_demo_password=os.getenv("UI_DEMO_PASSWORD", "DemoPass!2026"),
        session_secret=os.getenv("M365_SESSION_SECRET", "dev-m365-session-secret-change-me-32chars"),
        token_ttl_seconds=int(os.getenv("SIM_TOKEN_TTL_SECONDS", "3600")),
        preserve_seconds=int(os.getenv("M365_PRESERVE_SECONDS", "3")),
        allow_real_microsoft_endpoints=os.getenv("ALLOW_REAL_MICROSOFT_ENDPOINTS", "false").lower() == "true",
        # SupportFlo Demo V1 shared token (P_Sim_API_Auth_Token). Empty or < 24 chars = disabled.
        shared_demo_token=os.getenv("SIM_SHARED_DEMO_TOKEN", ""),
    )
    if settings.allow_real_microsoft_endpoints:
        raise RuntimeError("ALLOW_REAL_MICROSOFT_ENDPOINTS must stay false: this is an isolated simulator.")
    return settings
