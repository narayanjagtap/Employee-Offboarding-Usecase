"""Background worker: job queue (SKIP LOCKED), webhook delivery and a periodic temporal sweep. Run: python -m app.worker"""
import logging
import signal
import time

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import new_session
from app.core.logging import configure_logging
from app.models import Tenant
from app.services import jobs, outbox

logger = logging.getLogger("wdsim.worker")
_stop = False


def _handle(_sig, _frm):
    global _stop
    _stop = True


def tick(db, last_sweep: float, sweep_every: float = 30.0) -> float:
    """One iteration; returns the time of the last sweep. Exceptions are logged by the caller and never swallowed silently."""
    ran = 0
    while ran < 50 and jobs.run_one(db):
        ran += 1
    outbox.deliver_due(db)
    if time.monotonic() - last_sweep >= sweep_every:
        for (tid,) in db.execute(select(Tenant.id).where(Tenant.status == "ACTIVE")).all():
            jobs.temporal_sweep(db, tid)
        return time.monotonic()
    return last_sweep


def main() -> None:
    configure_logging()
    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)
    poll = get_settings().worker_poll_seconds
    last = 0.0
    logger.info("worker started")
    while not _stop:
        db = new_session()
        try:
            last = tick(db, last)
        except Exception:
            db.rollback()
            logger.exception("worker iteration failed")
        finally:
            db.close()
        time.sleep(poll)
    logger.info("worker stopped")


if __name__ == "__main__":
    main()
