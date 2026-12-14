"""DEV-01 Engineering Foundation verification tests."""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from app.core import config as core_config
from app.core import database as core_database
from app.core.logging import RedactingJsonFormatter, redact_sensitive_text


def test_health_and_readiness(client: TestClient) -> None:
    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json() == {"status": "ok"}
    assert "X-Request-Id" in r_health.headers

    r_ready = client.get("/ready")
    assert r_ready.status_code == 200
    body = r_ready.json()
    assert body["status"] == "ready"
    assert body["foreign_keys_on"] is True
    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    expected_head = ScriptDirectory.from_config(alembic_cfg).get_current_head()
    assert body["alembic_revision"] == expected_head


def test_alembic_upgrade_and_downgrade_safe(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_cycle.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    core_config.get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")
    eng = core_database.build_engine(core_config.get_settings())
    tables = set(inspect(eng).get_table_names())
    assert {"tenants", "tenant_capability_profiles", "scenario_clocks", "scenario_fixtures", "fault_rules"} <= tables
    eng.dispose()

    command.downgrade(alembic_cfg, "base")
    eng2 = core_database.build_engine(core_config.get_settings())
    assert inspect(eng2).get_table_names() == ["alembic_version"]
    eng2.dispose()
    core_config.get_settings.cache_clear()


def test_log_redaction_strips_tokens_and_secrets() -> None:
    sample = 'Authorization: Bearer simtok_secretvalue12345 client_secret="simsec_xyz987654" X-Admin-Api-Key=super_secret_admin_key_value_999'
    scrubbed = redact_sensitive_text(sample, extra_secrets=("super_secret_admin_key_value_999",))
    assert "simtok_secretvalue12345" not in scrubbed
    assert "simsec_xyz987654" not in scrubbed
    assert "super_secret_admin_key_value_999" not in scrubbed
    assert "[REDACTED]" in scrubbed

    formatter = RedactingJsonFormatter(admin_key="admin_secret_123456")
    rec = logging.LogRecord("test", logging.INFO, __file__, 1, "Failed with key admin_secret_123456", (), None)
    formatted = formatter.format(rec)
    assert "admin_secret_123456" not in formatted


def test_settings_reject_production_and_real_microsoft_endpoints() -> None:
    try:
        core_config.Settings(app_env="production")
        assert False, "Expected ValueError for APP_ENV=production"
    except ValueError:
        pass
    try:
        core_config.Settings(allow_real_microsoft_endpoints=True)
        assert False, "Expected ValueError for ALLOW_REAL_MICROSOFT_ENDPOINTS=true"
    except ValueError:
        pass
    try:
        core_config.Settings(entra_admin_api_key="same_key", entra_qa_oracle_key="same_key")
        assert False, "Expected ValueError for identical Admin and QA keys"
    except ValueError:
        pass
