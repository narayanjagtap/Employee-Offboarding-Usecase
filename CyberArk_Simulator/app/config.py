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
    admin_api_key: str
    ui_demo_password: str
    session_secret: str
    svc_password: str
    token_ttl_seconds: int
    cpm_cycle_seconds: int
    shared_demo_token: str


@lru_cache
def get_settings() -> Settings:
    _load_dotenv()
    data_dir = BASE_DIR / "data"
    data_dir.mkdir(exist_ok=True)
    return Settings(
        host=os.getenv("CYBERARK_SIM_HOST", "127.0.0.1"),
        port=int(os.getenv("CYBERARK_SIM_PORT", "8070")),
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{(data_dir / 'cyberark_sim.db').as_posix()}"),
        admin_api_key=os.getenv("CYBERARK_ADMIN_KEY", "dev-cyberark-admin-key-change-me-min-32-chars"),
        ui_demo_password=os.getenv("UI_DEMO_PASSWORD", "DemoPass!2026"),
        session_secret=os.getenv("UI_SESSION_SECRET", "dev-cyberark-session-secret-change-me-32c"),
        # Password of the vault integration user svc-supportflo for POST /API/auth/CyberArk/Logon.
        svc_password=os.getenv("SVC_SUPPORTFLO_PASSWORD", "SupportFloSvc!2026"),
        token_ttl_seconds=int(os.getenv("SIM_TOKEN_TTL_SECONDS", "3600")),
        cpm_cycle_seconds=int(os.getenv("CPM_CYCLE_SECONDS", "3")),
        # SupportFlo Demo V1 shared token. Empty or < 24 chars = disabled. Acts as vault user svc-supportflo.
        shared_demo_token=os.getenv("SIM_SHARED_DEMO_TOKEN", ""),
    )
