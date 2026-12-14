"""Tier 0 foundational ORM models (tenants, capabilities, clocks, fixtures, fault rules)."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Tenant(Base):
    """Synthetic simulator tenant boundary."""

    __tablename__ = "tenants"

    tenant_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    primary_domain: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")


class TenantCapabilityProfile(Base):
    """Configurable tenant simulator capability flags per DEC-03 (not real MSFT SKUs)."""

    __tablename__ = "tenant_capability_profiles"

    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), primary_key=True
    )
    pim_directory_roles: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sign_in_telemetry: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    audit_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deleted_account_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)


class ScenarioClock(Base):
    """Per-tenant logical demo clock supporting T-notice -> T0 -> +24h/+7d/+30d."""

    __tablename__ = "scenario_clocks"

    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), primary_key=True
    )
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False, default="default")
    clock_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="scenario")
    logical_now: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)


class ScenarioFixture(Base):
    """Deterministic seed metadata and active-run reset lock guard."""

    __tablename__ = "scenario_fixtures"
    __table_args__ = (UniqueConstraint("tenant_id", "scenario_id", name="uq_scenario_fixtures_tenant_scen"),)

    fixture_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False)
    seed_version: Mapped[str] = mapped_column(String(64), nullable=False)
    seeded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    active_lock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class FaultRule(Base):
    """Deterministic SupportFlo Section 14.5 fault-injection configuration."""

    __tablename__ = "fault_rules"
    __table_args__ = (Index("ix_fault_rules_lookup", "tenant_id", "operation_name", "is_active"),)

    rule_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False, default="default")
    operation_name: Mapped[str] = mapped_column(String(64), nullable=False)
    target_account_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    occurrence_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    trigger_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    fault_mode: Mapped[str] = mapped_column(String(48), nullable=False)
    retry_after_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    delay_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
