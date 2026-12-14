"""Tier 1 isolated simulator authentication ORM models."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def _uuid_str() -> str:
    return str(uuid.uuid4())


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SimulatorClient(Base):
    """Tenant-bound runtime service client registration (salted Argon2id secret hash)."""

    __tablename__ = "simulator_clients"
    __table_args__ = (
        UniqueConstraint("client_id", name="uq_sim_clients_client_id"),
        UniqueConstraint("tenant_id", "client_pk", name="uq_sim_clients_tenant_client_pk"),
        Index("ix_sim_clients_tenant_status", "tenant_id", "status"),
    )

    client_pk: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False
    )
    client_id: Mapped[str] = mapped_column(String(96), nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    allowed_scopes: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)


class OAuthAccessToken(Base):
    """Issued opaque Bearer access token tracked by SHA-256 digest only."""

    __tablename__ = "oauth_access_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_oauth_tokens_hash"),
        ForeignKeyConstraint(
            ["tenant_id", "client_pk"],
            ["simulator_clients.tenant_id", "simulator_clients.client_pk"],
            name="fk_oauth_tokens_tenant_client",
            ondelete="CASCADE",
        ),
        Index("ix_oauth_tokens_tenant_expires", "tenant_id", "expires_at"),
    )

    token_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid_str)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    client_pk: Mapped[str] = mapped_column(String(36), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    granted_scopes: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=_utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
