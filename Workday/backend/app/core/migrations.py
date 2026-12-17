"""Alembic helpers (head lookup and programmatic upgrade)."""
from functools import lru_cache

from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.config import BACKEND_DIR


def alembic_config(url: str | None = None) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    if url:
        cfg.attributes["url"] = url
    return cfg


@lru_cache
def expected_head() -> str:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def upgrade(url: str) -> None:
    from alembic import command
    command.upgrade(alembic_config(url), "head")
