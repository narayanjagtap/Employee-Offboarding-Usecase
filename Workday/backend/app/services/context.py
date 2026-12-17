"""Per-request service context: DB session, tenant, actor, surface, correlation and logical time."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import Tenant


@dataclass
class Ctx:
    db: Session
    tenant: Tenant
    actor_type: str            # ISU | OAUTH_CLIENT | CONSOLE_USER | QA_KEY | SYSTEM | IMPORT
    actor_ref: str
    surface: str               # REST_NATIVE | SOAP | CANONICAL | CONSOLE | QA | WORKER | SYSTEM
    request_id: str
    correlation_id: str | None = None
    external_request_id: str | None = None
    principal: Any = None
    _now: datetime | None = field(default=None, repr=False)

    @property
    def tenant_id(self) -> int:
        return self.tenant.id

    def now(self) -> datetime:
        if self._now is None:
            from app.services import clock
            self._now = clock.now(self.db, self.tenant.id)
        return self._now

    def refresh_now(self) -> datetime:
        self._now = None
        return self.now()
