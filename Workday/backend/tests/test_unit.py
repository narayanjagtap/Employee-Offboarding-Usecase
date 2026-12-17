"""WDT-UNIT: pure functions - Workday effective-time rule incl. DST, exact-instant validation, WQL grammar, XML hardening, IDs, audit chain."""
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text

from app.core.db import new_session
from app.core.errors import DomainError
from app.core.ids import det_wid, is_wid, new_wid
from app.services import audit, timecalc, wql
from app.soap.xml import SoapFault, dt, parse


@pytest.mark.parametrize("d,tz,expected", [
    (date(2026, 12, 11), "Asia/Kolkata", "2026-12-11T18:30:01+00:00"),
    (date(2026, 12, 11), "Europe/London", "2026-12-12T00:00:01+00:00"),
    (date(2026, 7, 1), "Europe/London", "2026-07-01T23:00:01+00:00"),        # BST
    (date(2026, 12, 11), "America/New_York", "2026-12-12T05:00:01+00:00"),
    (date(2026, 3, 7), "America/Havana", "2026-03-08T05:00:01+00:00"),     # midnight DST gap: first valid instant, 01:00:01 local
])
def test_native_effective_next_day_rule(d, tz, expected):
    got = timecalc.native_effective_at(d, tz)
    assert got.isoformat() == expected
    assert got != datetime(d.year, d.month, d.day, tzinfo=timezone.utc)   # never silently midnight UTC


def test_local_to_utc_rejects_dst_gap_and_fold():
    assert timecalc.local_to_utc("2026-12-11T18:00", "Asia/Kolkata").isoformat() == "2026-12-11T12:30:00+00:00"
    with pytest.raises(DomainError):
        timecalc.local_to_utc("2026-03-29T01:30", "Europe/London")   # gap
    with pytest.raises(DomainError):
        timecalc.local_to_utc("2026-10-25T01:30", "Europe/London")   # fold


def test_validate_exact_window():
    timecalc.validate_exact(datetime(2026, 12, 11, 12, 30, tzinfo=timezone.utc), date(2026, 12, 11), date(2026, 12, 11), "Asia/Kolkata")
    with pytest.raises(DomainError):
        timecalc.validate_exact(datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc), date(2026, 12, 11), None, "Asia/Kolkata")  # after native
    with pytest.raises(DomainError):
        timecalc.validate_exact(datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc), date(2026, 12, 11), date(2026, 12, 10), "Asia/Kolkata")


def test_soap_datetime_output_keeps_offset_and_millis():
    s = dt(datetime(2026, 12, 11, 12, 30, tzinfo=timezone.utc), "America/Los_Angeles")
    assert s == "2026-12-11T04:30:00.000-08:00"


@pytest.mark.parametrize("q", ["SELECT employeeID FROM allWorkers WHERE active = true AND workerType = 'Employee' LIMIT 5",
                               "SELECT worker, hireDate FROM allWorkers WHERE hireDate >= '2020-01-01'"])
def test_wql_parse_ok(q):
    p = wql.parse(q)
    assert p["fields"]


@pytest.mark.parametrize("q", ["", "SELECT * FROM allWorkers", "SELECT employeeID FROM persons", "SELECT employeeID FROM allWorkers; DROP",
                               "SELECT employeeID FROM allWorkers WHERE employeeID = 'x' OR 1=1"])
def test_wql_parse_rejects(q):
    with pytest.raises(DomainError):
        wql.parse(q)


def test_xml_parser_rejects_entities_and_dtd():
    with pytest.raises(SoapFault):
        parse(b'<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>')
    with pytest.raises(SoapFault):
        parse(b'<a>' * 10 + b'')


def test_ids():
    w = new_wid()
    assert is_wid(w) and len(w) == 32 and w == w.lower()
    assert det_wid("t", "x") == det_wid("t", "x") != det_wid("t", "y")
    assert not is_wid("EMP-10482")


def test_audit_chain_detects_tampering(env):
    db = new_session()
    try:
        tid = db.execute(text("SELECT id FROM tenants WHERE tenant_alias='demo-enterprise'")).scalar()
        assert audit.verify_chain(db, tid)["valid"] is True
    finally:
        db.close()
    # the app role cannot UPDATE audit rows; tampering is simulated with the owner role in a rolled-back transaction
    import os

    from sqlalchemy import create_engine
    eng = create_engine(os.environ["WD_SIM_MIGRATION_DATABASE_URL"])
    with eng.connect() as conn:
        tx = conn.begin()
        conn.execute(text("UPDATE audit_events SET action='TAMPERED' WHERE id=(SELECT max(id) FROM audit_events WHERE tenant_id=:t)"), {"t": tid})
        from sqlalchemy.orm import Session
        s = Session(bind=conn)
        r = audit.verify_chain(s, tid)
        assert r["valid"] is False and r["broken_at_id"]
        tx.rollback()
    eng.dispose()
