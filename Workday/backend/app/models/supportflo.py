"""SupportFlo Demo V1 additive model: offboarding completion status per exit (owned by the SupportFlo flow)."""
from datetime import datetime

from sqlalchemy import DateTime, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, created_at, pk, tenant_fk


class SupportfloOffboardingStatus(Base):
    __tablename__ = "supportflo_offboarding_status"
    __table_args__ = (UniqueConstraint("tenant_id", "exit_id"),)
    id: Mapped[int] = pk()
    tenant_id: Mapped[int] = tenant_fk()
    exit_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)  # PENDING | IN_PROGRESS | COMPLETED
    ticket_number: Mapped[str | None] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(String(500))
    updated_by: Mapped[str] = mapped_column(String(128), nullable=False)
    logical_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = created_at()
