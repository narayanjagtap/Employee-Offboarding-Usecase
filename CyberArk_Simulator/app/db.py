"""Database engine, ORM models and the simulator clock (epoch seconds, like PVWA)."""
from __future__ import annotations

import time
from typing import Iterator

from sqlalchemy import JSON, Boolean, Float, Integer, String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import get_settings


def _make_engine(url: str):
    eng = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - driver hook
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    return eng


engine = _make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def use_database(url: str) -> None:
    """Rebind the app to another database (tests use a fresh temp file per test)."""
    global engine
    engine.dispose()
    engine = _make_engine(url)
    SessionLocal.configure(bind=engine)


class Base(DeclarativeBase):
    pass


class VaultUser(Base):
    __tablename__ = "vault_users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String, unique=True)
    source: Mapped[str] = mapped_column(String, default="CyberArk")  # CyberArk | LDAP
    user_type: Mapped[str] = mapped_column(String, default="EPVUser")
    component_user: Mapped[bool] = mapped_column(Boolean, default=False)
    enable_user: Mapped[bool] = mapped_column(Boolean, default=True)
    suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    location: Mapped[str] = mapped_column(String, default="\\")
    first_name: Mapped[str] = mapped_column(String, default="")
    last_name: Mapped[str] = mapped_column(String, default="")
    department: Mapped[str] = mapped_column(String, default="")
    email: Mapped[str] = mapped_column(String, default="")
    user_dn: Mapped[str] = mapped_column(String, default="")
    description: Mapped[str] = mapped_column(String, default="")
    vault_authorization: Mapped[list] = mapped_column(JSON, default=list)
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    last_login: Mapped[int | None] = mapped_column(Integer, nullable=True)


class VaultGroup(Base):
    __tablename__ = "vault_groups"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_name: Mapped[str] = mapped_column(String, unique=True)
    group_type: Mapped[str] = mapped_column(String, default="Vault")  # Vault | Directory
    directory: Mapped[str] = mapped_column(String, default="")
    dn: Mapped[str] = mapped_column(String, default="")
    description: Mapped[str] = mapped_column(String, default="")
    members: Mapped[list] = mapped_column(JSON, default=list)  # usernames


class Safe(Base):
    __tablename__ = "safes"
    safe_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    safe_name: Mapped[str] = mapped_column(String, unique=True)
    description: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="\\")
    managing_cpm: Mapped[str] = mapped_column(String, default="PasswordManager")
    retention_days: Mapped[int] = mapped_column(Integer, default=7)
    creator_id: Mapped[str] = mapped_column(String, default="1")
    creator_name: Mapped[str] = mapped_column(String, default="Administrator")
    created_time: Mapped[int] = mapped_column(Integer, default=0)


class SafeMember(Base):
    __tablename__ = "safe_members"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    safe_name: Mapped[str] = mapped_column(String, index=True)
    member_name: Mapped[str] = mapped_column(String)
    member_type: Mapped[str] = mapped_column(String, default="User")  # User | Group
    member_id: Mapped[str] = mapped_column(String, default="")
    is_predefined: Mapped[bool] = mapped_column(Boolean, default=False)
    expiration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    permissions: Mapped[dict] = mapped_column(JSON, default=dict)


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    address: Mapped[str] = mapped_column(String)
    user_name: Mapped[str] = mapped_column(String)
    platform_id: Mapped[str] = mapped_column(String)
    safe_name: Mapped[str] = mapped_column(String, index=True)
    platform_props: Mapped[dict] = mapped_column(JSON, default=dict)
    auto_mgmt: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String, default="succeeded")
    last_modified: Mapped[int] = mapped_column(Integer, default=0)
    last_reconciled: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_verified: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_time: Mapped[int] = mapped_column(Integer, default=0)
    secret_version: Mapped[int] = mapped_column(Integer, default=1)
    cpm_error: Mapped[str | None] = mapped_column(String, nullable=True)


class DependentAccount(Base):
    __tablename__ = "dependent_accounts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    master_account_id: Mapped[str] = mapped_column(String, index=True)
    name: Mapped[str] = mapped_column(String)
    platform_id: Mapped[str] = mapped_column(String)  # WinService | WinScheduledTask | IISAppPool
    address: Mapped[str] = mapped_column(String)
    platform_props: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String, default="succeeded")
    last_modified: Mapped[int] = mapped_column(Integer, default=0)
    cpm_error: Mapped[str | None] = mapped_column(String, nullable=True)


class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String, index=True)
    date: Mapped[int] = mapped_column(Integer)
    user: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    action_id: Mapped[int] = mapped_column(Integer, default=0)
    client_id: Mapped[str] = mapped_column(String, default="PVWA")
    alert: Mapped[bool] = mapped_column(Boolean, default=False)
    reason: Mapped[str] = mapped_column(String, default="")
    more_info: Mapped[str] = mapped_column(String, default="")
    sim_tag: Mapped[str | None] = mapped_column(String, nullable=True)


class Application(Base):
    __tablename__ = "applications"
    app_id: Mapped[str] = mapped_column(String, primary_key=True)
    description: Mapped[str] = mapped_column(String, default="")
    location: Mapped[str] = mapped_column(String, default="\\Applications")
    disabled: Mapped[bool] = mapped_column(Boolean, default=False)
    bo_fname: Mapped[str] = mapped_column(String, default="")
    bo_lname: Mapped[str] = mapped_column(String, default="")
    bo_email: Mapped[str] = mapped_column(String, default="")


class AppAuth(Base):
    __tablename__ = "app_auths"
    auth_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[str] = mapped_column(String, index=True)
    auth_type: Mapped[str] = mapped_column(String)  # machineAddress | path | osUser | hash
    auth_value: Mapped[str] = mapped_column(String)


class CpmOperation(Base):
    __tablename__ = "cpm_operations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String, index=True)
    op_type: Mapped[str] = mapped_column(String)  # change | verify | reconcile
    requested_by: Mapped[str] = mapped_column(String)
    requested_at: Mapped[int] = mapped_column(Integer)
    due_at: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String, default="pending")  # pending | succeeded | failed
    fault_mode: Mapped[str | None] = mapped_column(String, nullable=True)
    case_id: Mapped[str | None] = mapped_column(String, nullable=True)
    completed_at: Mapped[int | None] = mapped_column(Integer, nullable=True)


class LiveSession(Base):
    __tablename__ = "live_sessions"
    session_id: Mapped[str] = mapped_column(String, primary_key=True)
    guid: Mapped[str] = mapped_column(String)
    user: Mapped[str] = mapped_column(String)
    from_ip: Mapped[str] = mapped_column(String)
    remote_machine: Mapped[str] = mapped_column(String)
    account_username: Mapped[str] = mapped_column(String)
    account_address: Mapped[str] = mapped_column(String)
    account_id: Mapped[str] = mapped_column(String)
    safe_name: Mapped[str] = mapped_column(String)
    protocol: Mapped[str] = mapped_column(String, default="RDP")
    connection_component: Mapped[str] = mapped_column(String, default="PSM-RDP")
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_live: Mapped[bool] = mapped_column(Boolean, default=True)
    can_terminate: Mapped[bool] = mapped_column(Boolean, default=True)
    can_suspend: Mapped[bool] = mapped_column(Boolean, default=True)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)


class Recording(Base):
    __tablename__ = "recordings"
    session_id: Mapped[str] = mapped_column(String, primary_key=True)
    user: Mapped[str] = mapped_column(String)
    account_username: Mapped[str] = mapped_column(String)
    remote_machine: Mapped[str] = mapped_column(String)
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int] = mapped_column(Integer)
    protocol: Mapped[str] = mapped_column(String)
    safe_name: Mapped[str] = mapped_column(String)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    terminated_by: Mapped[str | None] = mapped_column(String, nullable=True)


class SessionToken(Base):
    __tablename__ = "tokens"
    token_hash: Mapped[str] = mapped_column(String, primary_key=True)
    username: Mapped[str] = mapped_column(String)
    expires: Mapped[int] = mapped_column(Integer)


class Fault(Base):
    __tablename__ = "faults"
    fault_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation: Mapped[str] = mapped_column(String)
    occurrence: Mapped[int] = mapped_column(Integer, default=1)
    mode: Mapped[str] = mapped_column(String)
    target_id: Mapped[str | None] = mapped_column(String, nullable=True)
    seen: Mapped[int] = mapped_column(Integer, default=0)
    fired: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[int] = mapped_column(Integer)
    actor: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    target: Mapped[str] = mapped_column(String, default="")
    result: Mapped[str] = mapped_column(String, default="")
    case_id: Mapped[str | None] = mapped_column(String, nullable=True)
    before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    request_id: Mapped[str] = mapped_column(String, default="")
    detail: Mapped[str] = mapped_column(String, default="")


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
        # A deliberate simulator error (SimError) commits its bookkeeping (fault counters, audit rows, and the
        # applied change for TIMEOUT_AFTER_MUTATION). Anything else rolls back.
        if type(exc).__name__ == "SimError":
            db.commit()
        else:
            db.rollback()
        raise
    finally:
        db.close()


def now() -> int:
    return int(time.time())


def meta_get(db: Session, key: str, default: str | None = None) -> str | None:
    row = db.get(Meta, key)
    return row.value if row else default


def meta_set(db: Session, key: str, value: str) -> None:
    db.merge(Meta(key=key, value=str(value)))
    db.flush()
