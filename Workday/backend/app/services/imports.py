"""Bulk termination imports (Import_Terminate_Employee and console CSV) - asynchronous, chunked, partial-failure aware."""
import hashlib
import json
from datetime import date, datetime

from sqlalchemy import func, select

from app.core.errors import DomainError, conflict, not_found, validation
from app.core.ids import new_wid
from app.models import ImportItem, ImportMessage, ImportProcess, Tenant
from app.services import audit, counters, faults, jobs, profile as profile_svc, workers as wsvc
from app.services.terminations import TerminationInput, initiate

MAX_ITEMS = 5000
SYSTEMIC_CODES = {"SIM-FAULT-UNAVAILABLE", "SIM-FAULT-SERVER", "SIM-SYSTEMIC"}


def submit(ctx, items: list[dict], source: str, chunk_size: int | None = None, validate_only: bool = False) -> ImportProcess:
    """items: normalised dicts {worker_ref_type, worker_ref, termination_date, last_day_of_work?, reason_ref_type, reason_ref,
    auto_complete?, comment?, urgency?, line?}."""
    if not items:
        raise validation("SIM-IMPORT-EMPTY", "The import contains no termination requests.", "items")
    if len(items) > MAX_ITEMS:
        raise validation("SIM-IMPORT-TOO-LARGE", f"An import may contain at most {MAX_ITEMS} items.", "items")
    _, prof = profile_svc.active(ctx.db, ctx.tenant_id)
    seq = counters.next_value(ctx.db, ctx.tenant_id, "import_seq")
    manifest = hashlib.sha256(json.dumps(items, sort_keys=True, default=str).encode()).hexdigest()
    imp = ImportProcess(tenant_id=ctx.tenant_id, wid=new_wid(), header_wid=new_wid(), background_process_id=f"BP-IMPORT-{seq}",
                        source=source, status="QUEUED", total_items=len(items), chunk_size=chunk_size or prof.bulk.chunk_size,
                        manifest_sha256=manifest, validate_only=validate_only, submitted_by=ctx.actor_ref, submitted_logical_at=ctx.now())
    ctx.db.add(imp)
    ctx.db.flush()
    seen: dict[tuple, int] = {}
    for i, it in enumerate(items, start=1):
        row = ImportItem(tenant_id=ctx.tenant_id, import_id=imp.id, seq=i, worker_ref=f"{it['worker_ref_type']}={it['worker_ref']}",
                         request_payload=it, status="PENDING")
        ctx.db.add(row)
        ctx.db.flush()
        key = (it["worker_ref_type"], it["worker_ref"])
        if key in seen:
            _fail(ctx.db, imp, row, "SIM-IMPORT-DUPLICATE-WORKER", f"Duplicate of item {seen[key]} in the same import manifest.", ctx.now(),
                  it.get("line"))
        else:
            seen[key] = i
    jobs.enqueue(ctx.db, "IMPORT_ITEMS", {"import_id": imp.id}, tenant_id=ctx.tenant_id)
    audit.record(ctx, "IMPORT_SUBMITTED", "IMPORT", imp.wid, after={"items": len(items), "source": source, "manifest_sha256": manifest,
                                                                   "chunk_size": imp.chunk_size, "validate_only": validate_only})
    return imp


def _fail(db, imp: ImportProcess, item: ImportItem, code: str, message: str, logical_at: datetime, line: int | None = None) -> None:
    item.status, item.last_error_code = "FAILED", code
    imp.failed_items += 1
    imp.processed_items += 1
    db.add(ImportMessage(tenant_id=imp.tenant_id, wid=new_wid(), import_id=imp.id, item_id=item.id, severity="ERROR", code=code,
                         message=message, line_number=line or item.seq, logical_at=logical_at))


def process_chunk(db, import_id: int) -> dict:
    imp = db.execute(select(ImportProcess).where(ImportProcess.id == import_id).with_for_update()).scalar_one()
    if imp.status in ("COMPLETED", "COMPLETED_WITH_ERRORS", "FAILED", "PAUSED"):
        db.commit()
        return {"status": imp.status}
    from app.services.context import Ctx
    from app.core.ids import new_request_id
    tenant = db.get(Tenant, imp.tenant_id)
    ctx = Ctx(db=db, tenant=tenant, actor_type="IMPORT", actor_ref=f"import:{imp.background_process_id}", surface="WORKER",
              request_id=new_request_id())
    _, prof = profile_svc.active(db, imp.tenant_id)
    imp.status = "PROCESSING"
    items = list(db.execute(select(ImportItem).where(ImportItem.import_id == imp.id, ImportItem.status == "PENDING")
                            .order_by(ImportItem.seq).limit(imp.chunk_size)).scalars())
    done = 0
    for item in items:
        it = item.request_payload
        item.attempts += 1
        item.status = "PROCESSING"
        sp = db.begin_nested()
        try:
            rule = faults.evaluate(ctx, "IMPORT_ITEM", "Import_Terminate_Employee", {"worker_ref": it["worker_ref"], "seq": item.seq})
            if rule and rule.mode == "IMPORT_ITEM_SYSTEMIC_ERROR":
                raise DomainError("SIM-SYSTEMIC", "Systemic failure while processing the item (injected).", 503, kind="unavailable")
            if rule and rule.mode == "IMPORT_ITEM_VALIDATION_ERROR":
                raise validation("SIM-VAL-INJECTED", "Validation error (injected).")
            worker = wsvc.find_worker(ctx, it["worker_ref_type"], it["worker_ref"])
            if worker is None:
                raise validation("SIM-VAL-WORKER-NOT-FOUND", f"Worker {it['worker_ref_type']}={it['worker_ref']} not found.", "Employee_Reference")
            inp = TerminationInput(kind="TERMINATION", termination_date=date.fromisoformat(it["termination_date"]),
                                   last_day_of_work=date.fromisoformat(it["last_day_of_work"]) if it.get("last_day_of_work") else None,
                                   primary_reason_ref=it["reason_ref"], reason_ref_type=it.get("reason_ref_type", "Termination_Subcategory_ID"),
                                   auto_complete=bool(it.get("auto_complete")), comment=it.get("comment"),
                                   urgency=it.get("urgency") or "STANDARD")
            if imp.validate_only:
                sp.rollback()
                item.status = "SUBMITTED"
                imp.processed_items += 1
            else:
                term = initiate(ctx, worker, inp, initiator_type="IMPORT")
                term.bp_event.import_item_id = item.id
                item.bp_event_pk, item.status = term.bp_event_id, "SUBMITTED"
                imp.processed_items += 1
                sp.commit()
            imp.consecutive_systemic_failures = 0
        except DomainError as e:
            sp.rollback()
            _fail(db, imp, item, e.code, e.message, ctx.now(), it.get("line"))
            if e.code in SYSTEMIC_CODES:
                imp.consecutive_systemic_failures += 1
            else:
                imp.consecutive_systemic_failures = 0
        except Exception as e:  # noqa: BLE001 - unexpected errors are systemic, recorded per item
            sp.rollback()
            _fail(db, imp, item, "SIM-SYSTEMIC", f"Unexpected error: {type(e).__name__}", ctx.now(), it.get("line"))
            imp.consecutive_systemic_failures += 1
        done += 1
        if imp.consecutive_systemic_failures >= prof.bulk.systemic_failure_pause_threshold:
            imp.status = "PAUSED"
            imp.pause_reason = f"Paused after {imp.consecutive_systemic_failures} consecutive systemic failures; resume after the cause is fixed."
            db.add(ImportMessage(tenant_id=imp.tenant_id, wid=new_wid(), import_id=imp.id, severity="WARNING", code="SIM-IMPORT-PAUSED",
                                 message=imp.pause_reason, logical_at=ctx.now()))
            break
    if imp.status != "PAUSED":
        remaining = db.execute(select(func.count()).select_from(ImportItem).where(ImportItem.import_id == imp.id, ImportItem.status == "PENDING")).scalar()
        if remaining:
            from datetime import timedelta, timezone
            jobs.enqueue(db, "IMPORT_ITEMS", {"import_id": imp.id}, tenant_id=imp.tenant_id,
                         run_at=datetime.now(timezone.utc) + timedelta(milliseconds=prof.bulk.item_delay_ms))
        else:
            imp.status = "COMPLETED_WITH_ERRORS" if imp.failed_items else "COMPLETED"
            imp.completed_logical_at = ctx.now()
            audit.record(ctx, "IMPORT_COMPLETED", "IMPORT", imp.wid, after={"status": imp.status, "processed": imp.processed_items,
                                                                           "failed": imp.failed_items})
    db.commit()
    return {"processed": done, "status": imp.status}


def resume(ctx, imp: ImportProcess) -> ImportProcess:
    imp = ctx.db.execute(select(ImportProcess).where(ImportProcess.id == imp.id).with_for_update()).scalar_one()
    if imp.status != "PAUSED":
        raise conflict("SIM-IMPORT-NOT-PAUSED", "Only a paused import can be resumed.")
    imp.status, imp.consecutive_systemic_failures, imp.pause_reason = "PROCESSING", 0, None
    jobs.enqueue(ctx.db, "IMPORT_ITEMS", {"import_id": imp.id}, tenant_id=ctx.tenant_id)
    audit.record(ctx, "IMPORT_RESUMED", "IMPORT", imp.wid)
    return imp


def get(ctx, wid: str) -> ImportProcess:
    imp = ctx.db.execute(select(ImportProcess).where(ImportProcess.tenant_id == ctx.tenant_id, ImportProcess.wid == wid.lower())).scalar_one_or_none()
    if imp is None:
        raise not_found("Import process", "Import_Process_Reference")
    return imp


def get_by_background_id(ctx, value: str) -> ImportProcess:
    imp = ctx.db.execute(select(ImportProcess).where(ImportProcess.tenant_id == ctx.tenant_id, ImportProcess.background_process_id == value)).scalar_one_or_none()
    if imp is None:
        raise not_found("Import process", "Import_Process_Reference")
    return imp


def messages(ctx, imp: ImportProcess) -> list[ImportMessage]:
    return list(ctx.db.execute(select(ImportMessage).where(ImportMessage.import_id == imp.id).order_by(ImportMessage.id)).scalars())


def parse_csv(text: str) -> list[dict]:
    import csv
    import io
    required = ["worker_id", "termination_date", "primary_reason_ref_id"]
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or any(r not in reader.fieldnames for r in required):
        raise validation("SIM-IMPORT-CSV-HEADER", f"CSV header must include {required} (optional: last_day_of_work, urgency, comment).", "file")
    out = []
    for n, row in enumerate(reader, start=2):
        for v in row.values():
            if v and str(v).strip()[:1] in ("=", "+", "-", "@") and not str(v).strip()[1:2].isdigit():
                raise validation("SIM-IMPORT-CSV-FORMULA", f"Line {n}: cell values may not start with = + - @ (formula injection).", "file")
        try:
            date.fromisoformat(row["termination_date"].strip())
            if row.get("last_day_of_work"):
                date.fromisoformat(row["last_day_of_work"].strip())
        except ValueError:
            raise validation("SIM-IMPORT-CSV-DATE", f"Line {n}: dates must be YYYY-MM-DD.", "file")
        num = row["worker_id"].strip()
        out.append({"worker_ref_type": "Contingent_Worker_ID" if num.upper().startswith("CW-") else "Employee_ID", "worker_ref": num,
                    "termination_date": row["termination_date"].strip(), "last_day_of_work": (row.get("last_day_of_work") or "").strip() or None,
                    "reason_ref_type": "Termination_Subcategory_ID", "reason_ref": row["primary_reason_ref_id"].strip(),
                    "urgency": (row.get("urgency") or "").strip() or None, "comment": (row.get("comment") or "").strip() or None, "line": n})
    if len(out) > MAX_ITEMS:
        raise validation("SIM-IMPORT-TOO-LARGE", f"An import may contain at most {MAX_ITEMS} rows.", "file")
    return out
