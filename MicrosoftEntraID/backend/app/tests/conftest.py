"""Shared pytest fixtures configuring isolated temporary SQLite WAL databases."""

from pathlib import Path
from typing import Generator

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest

from app.core import config as core_config
from app.core import database as core_database


@pytest.fixture
def temp_db_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Provision an isolated temp SQLite WAL database with Alembic migrations applied."""
    db_file = tmp_path / "test_entra.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("ALLOW_REAL_MICROSOFT_ENDPOINTS", "false")
    core_config.get_settings.cache_clear()

    cfg = core_config.get_settings()
    test_engine = core_database.build_engine(cfg)
    monkeypatch.setattr(core_database, "engine", test_engine)
    monkeypatch.setattr(
        core_database,
        "SessionLocal",
        core_database.sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False),
    )

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    yield db_file
    test_engine.dispose()
    core_config.get_settings.cache_clear()


@pytest.fixture
def client(temp_db_env: Path) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated temporary migrated SQLite database."""
    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c
