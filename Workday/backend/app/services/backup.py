"""Database backup via pg_dump (custom format) into WD_SIM_BACKUP_DIR. Restore is a CLI/script operation."""
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from app.core.config import get_settings


def _conn_args() -> tuple[list[str], dict]:
    u = urlparse(get_settings().effective_migration_url.replace("postgresql+psycopg", "postgresql"))
    env = dict(os.environ, PGPASSWORD=u.password or "")
    return ["-h", u.hostname or "localhost", "-p", str(u.port or 5432), "-U", u.username or "postgres", "-d", u.path.lstrip("/")], env


def available() -> bool:
    return shutil.which("pg_dump") is not None


def run_backup(label: str = "manual") -> dict:
    if not available():
        raise RuntimeError("pg_dump is not installed in this runtime; use scripts/backup.sh (docker compose) instead")
    d = Path(get_settings().backup_dir)
    d.mkdir(parents=True, exist_ok=True)
    safe = "".join(ch for ch in label if ch.isalnum() or ch in "-_")[:32] or "manual"
    path = d / f"wdsim-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{safe}.dump"
    args, env = _conn_args()
    subprocess.run(["pg_dump", "-Fc", "--no-owner", "-f", str(path), *args], check=True, env=env, capture_output=True, timeout=600)
    return {"file": path.name, "size_bytes": path.stat().st_size, "completed_at": datetime.now(timezone.utc).isoformat()}


def list_backups() -> list[dict]:
    d = Path(get_settings().backup_dir)
    if not d.exists():
        return []
    files = sorted(d.glob("wdsim-*.dump"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"file": p.name, "size_bytes": p.stat().st_size,
             "completed_at": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()} for p in files]
