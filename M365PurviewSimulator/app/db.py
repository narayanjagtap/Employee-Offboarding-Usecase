"""Database engine, ORM models and the simulator clock."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterator

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import get_settings

_settings = get_settings()
engine = create_engine(_settings.database_url, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def _utc() -> datetime:
    return datetime.now(timezone.utc)


class Worker(Base):
    __tablename__ = "workers"
    worker_id: Mapped[str] = mapped_column(String, primary_key=True)
    display_name: Mapped[str] = mapped_column(String)
    upn: Mapped[str] = mapped_column(String, unique=True)
    department: Mapped[str] = mapped_column(String, default="")
    status: Mapped[str] = mapped_column(String, default="ACTIVE")


class Resource(Base):
    """A mailbox, OneDrive, Team or SharePoint site. `worker_id` is the data subject / primary owner."""

    __tablename__ = "resources"
    resource_id: Mapped[str] = mapped_column(String, primary_key=True)
    kind: Mapped[str] = mapped_column(String)  # MAILBOX | ONEDRIVE | TEAM | SHAREPOINT_SITE
    name: Mapped[str] = mapped_column(String)
    worker_id: Mapped[str] = mapped_column(String, index=True)
    owners: Mapped[list] = mapped_column(JSON, default=list)
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)
    criticality: Mapped[str] = mapped_column(String, default="MEDIUM")
    preservation_state: Mapped[str] = mapped_column(String, default="NONE")  # NONE | PRESERVING | VERIFIED
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc)


class License(Base):
    __tablename__ = "licenses"
    assignment_id: Mapped[str] = mapped_column(String, primary_key=True)
    worker_id: Mapped[str] = mapped_column(String, index=True)
    sku: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String, default="ASSIGNED")  # ASSIGNED | REMOVED
    monthly_cost_usd: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc)


class Hold(Base):
    __tablename__ = "holds"
    hold_id: Mapped[str] = mapped_column(String, primary_key=True)
    case_name: Mapped[str] = mapped_column(String)
    worker_id: Mapped[str] = mapped_column(String, index=True)
    scope: Mapped[list] = mapped_column(JSON, default=list)  # resource kinds covered
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    legal_ref: Mapped[str] = mapped_column(String, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc)


class RetentionPolicy(Base):
    __tablename__ = "retention_policies"
    policy_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    scope: Mapped[list] = mapped_column(JSON, default=list)
    retain_days: Mapped[int] = mapped_column(Integer)


class Operation(Base):
    __tablename__ = "operations"
    operation_id: Mapped[str] = mapped_column(String, primary_key=True)
    op_type: Mapped[str] = mapped_column(String)
    target_id: Mapped[str] = mapped_column(String)
    worker_id: Mapped[str] = mapped_column(String)
    state: Mapped[str] = mapped_column(String, default="ACCEPTED")  # ACCEPTED | RUNNING | COMPLETED | FAILED
    fault_mode: Mapped[str | None] = mapped_column(String, nullable=True)
    execution_id: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    complete_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[dict] = mapped_column(JSON, default=dict)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String)
    status_code: Mapped[int] = mapped_column(Integer)
    body: Mapped[dict] = mapped_column(JSON)


class Fault(Base):
    __tablename__ = "faults"
    fault_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation: Mapped[str] = mapped_column(String)
    occurrence: Mapped[int] = mapped_column(Integer, default=1)
    mode: Mapped[str] = mapped_column(String)
    target_id: Mapped[str | None] = mapped_column(String, nullable=True)
    seen: Mapped[int] = mapped_column(Integer, default=0)
    fired: Mapped[bool] = mapped_column(Boolean, default=False)


class AccessToken(Base):
    __tablename__ = "tokens"
    token_hash: Mapped[str] = mapped_column(String, primary_key=True)
    client_id: Mapped[str] = mapped_column(String)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    target_id: Mapped[str] = mapped_column(String, default="")
    outcome: Mapped[str] = mapped_column(String, default="")
    request_id: Mapped[str] = mapped_column(String, default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


class Meta(Base):
    __tablename__ = "meta"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[str] = mapped_column(String)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as exc:
        # A deliberate simulator response (SimError) is raised before any domain mutation, so commit its
        # bookkeeping (fault counters, audit rows). The one exception is the injected TIMEOUT_AFTER_MUTATION,
        # where committing the applied change is the point. Anything else rolls back.
        if type(exc).__name__ == "SimError":
            db.commit()
            raise
        db.rollback()
        raise
    finally:
        db.close()


# ---- scenario clock (offset from real UTC; never changes host time) ----

def clock_offset(db: Session) -> int:
    row = db.get(Meta, "clock_offset_seconds")
    return int(row.value) if row else 0


def now(db: Session) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=clock_offset(db))


def as_utc(value: datetime | None) -> datetime | None:
    """SQLite drops tzinfo; normalise to aware UTC."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def iso(value: datetime | None) -> str | None:
    value = as_utc(value)
    return value.isoformat().replace("+00:00", "Z") if value else None
