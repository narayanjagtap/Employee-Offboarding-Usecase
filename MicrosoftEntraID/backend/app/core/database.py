"""SQLAlchemy 2.0 database engine, SQLite WAL pragmas, UTC type, and write serialization."""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Callable, Generator, TypeVar

from sqlalchemy import Engine, MetaData, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import DateTime, TypeDecorator

from app.core.config import Settings, get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base declarative ORM class using deterministic Alembic naming."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UTCDateTime(TypeDecorator):
    """Store UTC datetimes cleanly in SQLite and return timezone-aware UTC datetimes."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def build_engine(settings: Settings | None = None) -> Engine:
    """Create SQLAlchemy engine with enforced SQLite WAL pragmas."""
    cfg = settings or get_settings()
    url = make_url(cfg.database_url)
    is_sqlite = url.drivername.startswith("sqlite")

    connect_args = {}
    if is_sqlite:
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        connect_args = {
            "check_same_thread": False,
            "timeout": max(1.0, cfg.sqlite_busy_timeout_ms / 1000.0),
        }

    engine = create_engine(
        cfg.database_url,
        connect_args=connect_args,
        future=True,
        pool_pre_ping=True,
    )

    if is_sqlite:
        busy_ms = int(cfg.sqlite_busy_timeout_ms)

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            if url.database != ":memory:":
                cursor.execute("PRAGMA journal_mode=WAL;")
                cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute(f"PRAGMA busy_timeout={busy_ms};")
            cursor.close()

    return engine


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding an ORM session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


T = TypeVar("T")


def run_in_immediate_tx(
    session_factory: sessionmaker[Session],
    fn: Callable[[Session], T],
    retries: int = 5,
) -> T:
    """Execute a mutating unit of work inside SQLite BEGIN IMMEDIATE with bounded lock retry."""
    for attempt in range(retries):
        with session_factory() as db:
            try:
                if db.bind and db.bind.dialect.name == "sqlite":
                    db.execute(text("BEGIN IMMEDIATE"))
                result = fn(db)
                db.commit()
                return result
            except OperationalError as exc:
                db.rollback()
                if "locked" in str(exc).lower() and attempt < retries - 1:
                    time.sleep(0.02 * (attempt + 1))
                    continue
                raise
            except Exception:
                db.rollback()
                raise
    raise RuntimeError("Exhausted write retries")


@contextmanager
def db_health_session() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
