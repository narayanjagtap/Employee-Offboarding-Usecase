"""WDT-BULK-01 (SupportFlo T22): 500 terminations through SOAP Import_Terminate_Employee, chunked background processing, every item
accounted for, no duplicate exits, sequential event ordering. Import acceptance is never reported as completed terminations."""
import time

from lxml import etree
from sqlalchemy import func, select

from app.core.db import new_session
from app.models import Termination
from tests.conftest import drain

W = "{urn:com.workday/bsvc}"


def _hv(n: str) -> str:
    return ('<wd:Terminate_Employee_Information_HV><wd:Business_Process_Parameters><wd:Auto_Complete>true</wd:Auto_Complete>'
            f'</wd:Business_Process_Parameters><wd:Terminate_Employee_Data><wd:Employee_Reference><wd:ID wd:type="Employee_ID">{n}</wd:ID>'
            '</wd:Employee_Reference><wd:Termination_Date>2026-12-31</wd:Termination_Date><wd:Terminate_Event_Data><wd:Primary_Reason_Reference>'
            '<wd:ID wd:type="Termination_Subcategory_ID">TERM_INVOLUNTARY_REDUNDANCY</wd:ID></wd:Primary_Reason_Reference>'
            '</wd:Terminate_Event_Data></wd:Terminate_Employee_Data></wd:Terminate_Employee_Information_HV>')


def test_bulk_500_import(bulk_env):
    env = bulk_env
    workers = [f"EMP-{510001 + i}" for i in range(500)]
    body = '<wd:Import_Terminate_Employee_Request wd:version="v47.1">' + "".join(_hv(n) for n in workers) + "</wd:Import_Terminate_Employee_Request>"
    t0 = time.perf_counter()
    r = env.soap("Staffing", body)
    submit_s = time.perf_counter() - t0
    assert r.status_code == 200, r.text[:1000]
    doc = etree.fromstring(r.content)
    bpid = next(i.text for i in doc.iter(f"{W}ID") if i.get(f"{W}type") == "Background_Process_Instance_ID")
    db = new_session()
    try:
        assert db.execute(select(func.count()).select_from(Termination)).scalar() == 3  # fixture history only: nothing done synchronously
    finally:
        db.close()
    t1 = time.perf_counter()
    drain()
    process_s = time.perf_counter() - t1
    env.login("hr.admin")
    imp = next(i for i in env.c.get("/console/v1/imports").json()["data"] if i["background_process_id"] == bpid)
    assert imp["status"] == "COMPLETED" and imp["processed_items"] == 500 and imp["failed_items"] == 0, imp
    db = new_session()
    try:
        n, distinct = db.execute(select(func.count(), func.count(func.distinct(Termination.worker_job_id)))).one()
        assert n == 503 and distinct == 503
    finally:
        db.close()
    seqs = [e["sequence"] for e in env.get("/v1/workday/events?event_type=EXIT_APPROVED&limit=500").json()["data"]]
    assert len(seqs) >= 500 and seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    # resubmitting the same workers is rejected per item (each already has an approved exit), not duplicated
    r = env.soap("Staffing", '<wd:Import_Terminate_Employee_Request wd:version="v47.1">' + _hv(workers[0]) + "</wd:Import_Terminate_Employee_Request>")
    assert r.status_code == 200
    drain()
    db = new_session()
    try:
        assert db.execute(select(func.count()).select_from(Termination)).scalar() == 503
    finally:
        db.close()
    print(f"\nbulk-500: submit {submit_s:.2f}s, background processing {process_s:.2f}s")
    assert submit_s < 30 and process_s < 300
