"""SQLAlchemy engine/session management. SQLite: WAL + foreign keys + BEGIN IMMEDIATE writer serialisation."""

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


class UTCDateTime(TypeDecorator):
    """Stores naive UTC, returns timezone-aware UTC datetimes on every backend."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc)


_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def build_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        path = url.split("///", 1)[-1]
        if path and path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        eng = create_engine(url, connect_args={"check_same_thread": False,
                                               "timeout": get_settings().sqlite_busy_timeout_ms / 1000})

        @event.listens_for(eng, "connect")
        def _on_connect(dbapi_conn, _rec):  # pragma: no cover - driver hook
            dbapi_conn.isolation_level = None  # let us emit BEGIN ourselves
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute(f"PRAGMA busy_timeout={get_settings().sqlite_busy_timeout_ms}")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()

        @event.listens_for(eng, "begin")
        def _on_begin(conn):  # pragma: no cover - driver hook
            conn.exec_driver_sql("BEGIN IMMEDIATE")

        return eng
    return create_engine(url, pool_pre_ping=True)


def init_engine(url: str | None = None) -> Engine:
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = build_engine(url or get_settings().database_url)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=True, expire_on_commit=False)
    return _engine


def get_engine() -> Engine:
    if _engine is None:
        init_engine()
    return _engine  # type: ignore[return-value]


def dispose_engine() -> None:
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


@contextmanager
def unit_of_work() -> Iterator[Session]:
    """One serialised transaction: commit on success, roll back on any exception.

    Callables appended to ``db.info["after_commit"]`` run only after a successful commit and after the session is
    closed; their failures are logged and never affect the (already committed) request outcome."""
    get_engine()
    db: Session = _SessionLocal()  # type: ignore[misc]
    hooks: list = []
    try:
        yield db
        db.commit()
        hooks = db.info.pop("after_commit", [])
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    for hook in hooks:
        try:
            hook()
        except Exception:  # pragma: no cover - defensive
            import logging
            logging.getLogger("payroll.sim").exception("after-commit hook failed")


def utcnow() -> datetime:
    from app.core import clock
    return clock.now()
