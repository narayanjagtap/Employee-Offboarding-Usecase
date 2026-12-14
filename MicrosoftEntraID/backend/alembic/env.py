"""Alembic migration environment configured for SQLite batch alterations and UTC models."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from app.core.config import get_settings
from app.core.database import Base, build_engine
import app.models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    override = config.get_main_option("sqlalchemy.url")
    if override and not override.endswith("entra_simulator.db"):
        return override
    return get_settings().database_url


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    cfg = get_settings()
    override_url = config.get_main_option("sqlalchemy.url")
    if override_url and override_url != "sqlite:///./data/entra_simulator.db":
        from sqlalchemy import create_engine, event
        from sqlalchemy.engine import make_url
        u = make_url(override_url)
        connectable = create_engine(override_url, poolclass=pool.NullPool)
        if u.drivername.startswith("sqlite"):
            @event.listens_for(connectable, "connect")
            def _fk(c, _):
                cur = c.cursor()
                cur.execute("PRAGMA foreign_keys=ON;")
                cur.close()
    else:
        connectable = build_engine(cfg)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
